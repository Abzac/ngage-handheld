"""Host-backed Symbian C: drive. All paths are relative to one phone's root.

The reference and libretro machines use the same EKA1 file-server dispatch.
The return value PASS hands a request for another drive back to the ROM.
"""
import errno
import fnmatch
import hashlib
import json
import os
import stat
import struct
import tempfile
from pathlib import Path, PureWindowsPath


PASS = 0x7fffffff
EPOCH_US = 62168256000000000
FIRST_HANDLE = 0x40100000
MAX_PATH = 256                     # KMaxFileName, UTF-16 code units
MAX_TRANSFER = 32 * 1024 * 1024     # Largest single guest descriptor on this machine
CURRENT_POS = (0xffffffff, 0x80000000)


class FsError(Exception):
    def __init__(self, number):
        self.number = number


class Descriptors:
    """EKA1 descriptors in the active client's address space."""
    def __init__(self, read, write):
        self.read = read
        self.write = write

    def word(self, address):
        return struct.unpack('<I', self.read(address, 4))[0]

    def parts(self, d):
        if not d:
            raise FsError(-6)
        word = self.word(d)
        kind, length = word >> 28, word & 0x0fffffff
        if kind in (0, 3):
            addr = d + (4 if kind == 0 else 8)
        elif kind in (1, 2, 4):
            addr = self.word(d + (4 if kind == 1 else 8)) + (4 if kind == 4 else 0)
        else:
            raise FsError(-6)
        return kind, length, addr

    def capacity(self, d):
        kind, _, _ = self.parts(d)
        if kind not in (2, 3, 4):
            raise FsError(-6)
        return self.word(d + 4)

    def take(self, d, length):
        _, n, addr = self.parts(d)
        if length > n or length > MAX_TRANSFER:
            raise FsError(-6)
        return self.read(addr, length)

    def path(self, d):
        _, n, addr = self.parts(d)
        if n > MAX_PATH:
            raise FsError(-28)
        return self.read(addr, n * 2).decode('utf-16le')

    def put(self, d, data, unit=1):
        kind, _, addr = self.parts(d)
        n = len(data) // unit
        if n > self.capacity(d):
            raise FsError(-9)
        if data:
            self.write(addr, data)
        self.write(d, struct.pack('<I', kind << 28 | n))
        if kind == 4:
            self.write(addr - 4, struct.pack('<I', n))

    def put_word(self, d, value):
        self.put(d, struct.pack('<I', value & 0xffffffff))


def signed(word):
    return word - (1 << 32) if word >= 1 << 31 else word


def linked(path):
    # Windows junctions and other reparse points must not redirect a guest path.
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


def component(name, pattern=False):
    forbidden = '<>:"|/\\' if pattern else '<>:"|/\\*?'
    if (not name or name.endswith((' ', '.')) or
            any(ord(c) < 32 or c in forbidden for c in name) or
            (not pattern and PureWindowsPath(name).is_reserved())):
        raise FsError(-28)


def guest_path(name, cwd):
    """Keep the drive when parsing rooted, drive-relative and session-relative names."""
    text = name.replace('/', '\\')
    if text.startswith('\\\\') or '\x00' in text:
        raise FsError(-28)
    drive, base = cwd
    if len(text) >= 2 and text[1] == ':':
        letter, text = text[0].upper(), text[2:]
        if letter not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
            raise FsError(-28)
        if letter != drive:
            base = ()
        drive = letter
    parts = [] if text.startswith('\\') else list(base)
    for part in text.split('\\'):
        if not part or part == '.':
            continue
        if part == '..':
            if not parts:
                raise FsError(-28)
            parts.pop()
        else:
            parts.append(part)
    return drive, tuple(parts)


def guest_name(path, directory=False):
    drive, parts = path
    name = drive + ':\\' + '\\'.join(parts)
    return name + ('\\' if directory and parts else '')


def attributes(path):
    info = path.stat()
    flags = 0x10 if stat.S_ISDIR(info.st_mode) else 0x20
    flags |= getattr(info, 'st_file_attributes', 0) & 7
    if not info.st_mode & stat.S_IWUSR:
        flags |= 1
    return flags


def file_uids(path):
    # E32 checked-UID header. Never treat arbitrary save bytes as type UIDs.
    import binascii
    if not path.is_file():
        return (0, 0, 0)
    with path.open('rb') as f:
        header = f.read(16)
    if len(header) == 16:
        a, b, c, check = struct.unpack('<4I', header)
        crc = binascii.crc_hqx(header[:12:2], 0) | binascii.crc_hqx(header[1:12:2], 0) << 16
        if check == crc:
            return a, b, c
    return (0, 0, 0)


def entry(path, types=(0, 0, 0)):
    info = path.stat()
    encoded = path.name.encode('utf-16le')
    size = info.st_size if path.is_file() else 0
    return struct.pack('<IIq4I', attributes(path), size, EPOCH_US + info.st_mtime_ns // 1000,
                       *types, len(encoded) // 2) + encoded


class OpenFile:
    def __init__(self, path, mode, f):
        self.path, self.mode, self.f = path, mode, f
        self.locks = set()

    def close(self):
        self.f.close()


class OpenDir:
    def __init__(self, records):
        self.records = records
        self.pos = 0

    def close(self):
        pass


class HostDrive:
    def __init__(self, root, memory, trace=False):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.mem = memory
        self.trace = trace
        self.handles = {}
        self.last = FIRST_HANDLE
        self.default = ('C', ())
        self.sessions = {}
        self.boot_paths = set() if os.environ.get('NGVM_FOLDER_SNAPSHOT') else None
        self.boot_dirs = set()

    def fingerprint(self, parts, listing):
        path = self.local(parts)
        if path.is_file():
            digest = hashlib.sha256()
            with path.open('rb') as f:
                for block in iter(lambda: f.read(65536), b''):
                    digest.update(block)
            return digest.hexdigest()
        if path.is_dir():
            if listing:
                return sorted(p.name.casefold() for p in path.iterdir() if not linked(p))
            return 'directory'
        return None

    def boot_state(self):
        paths, self.boot_paths = self.boot_paths, None
        handles = []
        for (session, number), obj in self.handles.items():
            if isinstance(obj, OpenFile):
                info = ['file', obj.path.relative_to(self.root).parts, obj.mode,
                        obj.f.tell(), sorted(obj.locks)]
            else:
                info = ['dir', [r.hex() for r in obj.records], obj.pos]
            handles.append([session, number, info])
        dependencies = [(p, p in self.boot_dirs, self.fingerprint(p, p in self.boot_dirs))
                        for p in sorted(paths)]
        return json.dumps([1, self.last, self.default, list(self.sessions.items()),
                           dependencies, handles], separators=(',', ':')).encode()

    def restore_boot_state(self, data):
        # Reopen through local() to enforce the same C: boundary as guest I/O.
        # Stage all handles before publishing any to the live file server.
        handles = {}
        try:
            version, last, default, sessions, dependencies, saved = json.loads(data)
            if version != 1 or last < FIRST_HANDLE or not dependencies:
                return False
            for parts, listing, previous in dependencies:
                if self.fingerprint(parts, listing) != previous:
                    return False
            for session, number, info in saved:
                if not FIRST_HANDLE < number <= last or (session, number) in handles:
                    return False
                if info[0] == 'file':
                    _, parts, mode, pos, locks = info
                    path = self.local(parts)
                    obj = OpenFile(path, mode, path.open('r+b' if mode & 0x200 else 'rb', buffering=0))
                    handles[session, number] = obj
                    obj.f.seek(pos)
                    obj.locks = set(map(tuple, locks))
                elif info[0] == 'dir':
                    obj = OpenDir([bytes.fromhex(r) for r in info[1]])
                    handles[session, number] = obj
                    obj.pos = info[2]
                else:
                    return False
            restored_sessions = {s: (d, tuple(p)) for s, (d, p) in sessions}
            self.default = (default[0], tuple(default[1]))
            self.sessions, self.handles, self.last = restored_sessions, handles, last
            self.boot_paths = None
            handles = {}
            return True
        except (OSError, ValueError, TypeError, IndexError, FsError):
            return False
        finally:
            for obj in handles.values():
                obj.close()

    def close(self):
        for item in self.handles.values():
            item.close()
        self.handles.clear()
        self.sessions.clear()

    def local(self, parts):
        current = self.root
        for name in parts:
            component(name)
            if current.is_dir():
                matches = [p for p in current.iterdir() if p.name.casefold() == name.casefold()]
                if len(matches) > 1:
                    raise FsError(-20)
                current = matches[0] if matches else current / name
            else:
                current = current / name
            if linked(current):
                raise FsError(-21)
        return current

    def handle(self, session, out, item):
        try:
            self.last += 1
            self.mem.put_word(out, self.last)
            self.handles[session, self.last] = item
        except Exception:
            item.close()
            raise

    def files_open(self, path):
        return [v for v in self.handles.values() if isinstance(v, OpenFile) and v.path == path]

    def open_file(self, session, path, op, mode, h):
        if not path.parent.is_dir():
            raise FsError(-12)
        if path.is_dir():
            raise FsError(-28)
        if self.mem.capacity(h) < 4:
            raise FsError(-6)
        write = bool(mode & 0x200)
        for other in self.files_open(path):
            if (mode & 3) == 0 or (other.mode & 3) == 0 or (
                    (mode & 3) == 1 and other.mode & 0x200 or (other.mode & 3) == 1 and write):
                raise FsError(-14)
        flags = {27: 'r+b' if write else 'rb', 28: 'x+b', 29: 'w+b'}[op]
        self.handle(session, h, OpenFile(path, mode, path.open(flags, buffering=0)))

    def rename(self, src, dest, replace=False, owner=None):
        if src == self.root or dest == self.root:
            raise FsError(-21)
        if not src.exists():
            raise FsError(-1)
        if any(f is not owner for f in self.files_open(src)) or self.files_open(dest) and src != dest:
            raise FsError(-14)
        if src == dest:
            return
        if not replace and dest.exists():
            raise FsError(-11)
        if not dest.parent.is_dir():
            raise FsError(-12)
        if owner and os.name == 'nt':
            # Windows CRT handles cannot be renamed while open. Retain the position.
            where = owner.f.tell()
            owner.f.close()
            try:
                src.rename(dest)
                owner.path = dest
            finally:
                owner.f = owner.path.open('r+b' if owner.mode & 0x200 else 'rb', buffering=0)
                owner.f.seek(where)
        else:
            os.replace(src, dest) if replace else src.rename(dest)
            if owner:
                owner.path = dest

    def directory(self, session, parts, pattern, mask, uids, h):
        component(pattern, pattern=True)
        directory = self.local(parts)
        if self.boot_paths is not None:
            self.boot_paths.add(tuple(parts))
            self.boot_dirs.add(tuple(parts))
        if not directory.is_dir():
            raise FsError(-12)
        entries = []
        for p in sorted(directory.iterdir(), key=lambda p: p.name.casefold()):
            if linked(p) or not (p.is_file() or p.is_dir()):
                continue
            if not fnmatch.fnmatchcase(p.name.casefold(), pattern.casefold() if pattern != '*.*' else '*'):
                continue
            flags = attributes(p)
            if mask & 0x08000000:
                if flags & mask & 0x37:
                    continue
            elif mask & 0x40000000:
                if flags & (mask & 0x37) != mask & 0x37:
                    continue
            elif flags & 0x16 & ~mask:
                continue
            types = file_uids(p) if any(uids) or mask & 0x10000000 else (0, 0, 0)
            if all(not wanted or wanted == got for wanted, got in zip(uids, types)):
                entries.append(entry(p, types))
        self.handle(session, h, OpenDir(entries))

    def set_metadata(self, path, timestamp, add, remove):
        info = path.stat()
        if timestamp:
            os.utime(path, ns=(info.st_atime_ns, (timestamp - EPOCH_US) * 1000))
        if (add | remove) & 1:
            mode = info.st_mode
            path.chmod(mode & ~0o222 if add & 1 else mode | stat.S_IWUSR)

    def on_handle(self, session, op, a, b, c, h, item):
        m = self.mem
        if op == 26:
            item.close()
            del self.handles[session, h]
            return 0
        if isinstance(item, OpenDir):
            if op not in (47, 48):
                return -5
            if item.pos == len(item.records):
                if op == 48:
                    m.put(a, b'')
                return -25
            if op == 47:
                m.put(a, item.records[item.pos])
                item.pos += 1
                return 0
            buf = bytearray()
            capacity = m.capacity(a)
            while item.pos < len(item.records):
                record = item.records[item.pos]
                padded = (len(record) + 3) & ~3
                if len(buf) + padded > capacity:
                    if not buf:
                        return -9
                    break
                buf.extend(record.ljust(padded, b'\0'))
                item.pos += 1
            m.put(a, bytes(buf))
            return -25 if item.pos == len(item.records) else 0
        f = item.f
        if op in (31, 32):
            if b > MAX_TRANSFER:
                return -6
            pos = f.tell() if c in CURRENT_POS else c
            for other in self.files_open(item.path):
                if other is not item and any(pos < end and start < pos + b for start, end in other.locks):
                    return -22
            if op == 31:
                if b > m.capacity(a):
                    return -6
                f.seek(pos)
                m.put(a, f.read(min(b, max(0, os.fstat(f.fileno()).st_size - pos))))
            else:
                if not item.mode & 0x200:
                    return -21
                data = m.take(a, b)
                f.seek(pos)
                if f.write(data) != len(data):
                    return -26
        elif op in (33, 34):
            span = (a, a + b)
            if op == 33:
                if any(a < end and start < a + b for other in self.files_open(item.path)
                       for start, end in other.locks):
                    return -22
                item.locks.add(span)
            elif span in item.locks:
                item.locks.remove(span)
            else:
                return -1
        elif op == 35:
            if b > 3:
                return -6
            pos = f.seek(signed(a), (0, 0, 1, 2)[b])
            m.put_word(c, pos)
        elif op == 36:
            if item.mode & 0x200:
                os.fsync(f.fileno())
        elif op == 37:
            m.put_word(a, os.fstat(f.fileno()).st_size)
        elif op == 38:
            if not item.mode & 0x200:
                return -21
            if signed(a) < 0:
                return -6
            f.truncate(a)
        elif op == 39:
            m.put_word(a, attributes(item.path))
        elif op == 40:
            self.set_metadata(item.path, 0, a, b)
        elif op == 41:
            m.put(a, struct.pack('<q', EPOCH_US + item.path.stat().st_mtime_ns // 1000))
        elif op in (42, 43):
            stamp, = struct.unpack('<q', m.take(a, 8))
            self.set_metadata(item.path, stamp, b if op == 43 else 0, c if op == 43 else 0)
        elif op == 45:
            drive, parts = guest_path(m.path(a), self.sessions.get(session, self.default))
            if drive != 'C':
                return -6
            self.rename(item.path, self.local(parts), owner=item)
        elif op == 80:
            m.put_word(a, 2)
            # Same NOR flash capabilities as the kernel's internal drive.
            m.put(b, struct.pack('<4I', 6, 0, 0x11, 0x04))
        else:
            return -5
        return 0

    def request(self, session, op, a, b, c, h):
        m = self.mem
        if op in (-2, -1):
            for key in [k for k in self.handles if k[0] == session]:
                self.handles.pop(key).close()
            self.sessions.pop(session, None)
            return PASS
        if op == 26 or 31 <= op <= 45 or op in (47, 48, 80):
            item = self.handles.get((session, h))
            if item is None:
                return -8 if FIRST_HANDLE < h <= self.last else PASS
            return self.on_handle(session, op, a, b, c, h, item)
        cwd = self.sessions.get(session, self.default)
        if op in (12, 14):
            m.put(a, guest_name(self.default if op == 12 else cwd, True).encode('utf-16le'), 2)
            return 0
        if op not in (11, 13, 15, 16, 17, 19, 20, 21, 22, 23, 27, 28, 29, 30, 46, 58, 59, 60, 68):
            if (session, h) in self.handles:
                return -5
            return PASS
        raw = m.path(a)
        target = guest_path(raw, cwd)
        drive, parts = target
        if op in (13, 15):
            if drive == 'C':
                self.local(parts)
            if op == 13:
                self.default = target
            else:
                self.sessions[session] = target
            # Let the ROM observe changes of working directory on its drives.
            return 0 if drive == 'C' else PASS
        if drive != 'C':
            if op in (20, 21) and guest_path(m.path(b), cwd)[0] == 'C':
                return -6
            return PASS
        if self.trace:
            print('[host-c]', op, guest_name(target), flush=True)
        if op == 46:
            is_path = raw.endswith(('\\', '/')) or not parts
            pattern = '*' if is_path else parts[-1]
            uids = struct.unpack('<3I', m.take(c, 12)) if c else (0, 0, 0)
            self.directory(session, parts if is_path else parts[:-1], pattern, b, uids, h)
            return 0
        path = self.local(parts)
        if self.boot_paths is not None:
            self.boot_paths.add(tuple(parts))
        if op in (27, 28, 29):
            self.open_file(session, path, op, b, h)
        elif op == 30:
            if not path.is_dir():
                return -12
            fd, tmp = tempfile.mkstemp(dir=path)
            p = Path(tmp)
            f = os.fdopen(fd, 'r+b', buffering=0)
            try:
                m.put(c, guest_name((drive, parts + (p.name,))).encode('utf-16le'), 2)
                self.handle(session, h, OpenFile(p, b, f))
            except Exception:
                f.close()
                p.unlink()
                raise
        elif op == 16:
            directory = path if raw.endswith(('\\', '/')) else path.parent
            directory.mkdir(parents=bool(b))
        elif op == 17:
            if not parts:
                return -21
            path.rmdir()
        elif op == 19:
            if self.files_open(path):
                return -14
            path.unlink()
        elif op in (20, 21):
            dest_drive, dest_parts = guest_path(m.path(b), cwd)
            if dest_drive != drive:
                return -6
            self.rename(path, self.local(dest_parts), op == 21)
        elif op == 22:
            m.put(b, entry(path, file_uids(path)))
        elif op == 23:
            stamp = struct.unpack('<q', m.take(b, 8))[0] if b else 0
            self.set_metadata(path, stamp, c, h)
        elif op == 60:
            m.put_word(b, bool(self.files_open(path)))
        elif op in (11, 58, 59):
            if op != 11 and not path.exists():
                return -1
            m.put(b, guest_name((drive, path.relative_to(self.root).parts)).encode('utf-16le'), 2)
        elif op == 68:
            if c > MAX_TRANSFER or c > m.capacity(h):
                return -6
            with path.open('rb') as f:
                f.seek(b)
                m.put(h, f.read(min(c, max(0, os.fstat(f.fileno()).st_size - b))))
        return 0

    def dispatch(self, *args):
        try:
            return self.request(*args)
        except FsError as e:
            return e.number
        except (ValueError, UnicodeError, OverflowError, struct.error):
            return -6
        except OSError as e:
            return {errno.ENOENT: -1, errno.ENOTDIR: -12, errno.EEXIST: -11,
                    errno.ENOTEMPTY: -14, errno.EACCES: -21, errno.EPERM: -21,
                    errno.EISDIR: -28, errno.ENOSPC: -26, errno.EROFS: -21,
                    errno.EINVAL: -6, errno.ENAMETOOLONG: -28}.get(e.errno, -2)
