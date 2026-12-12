"""Random access to a folder-backed FAT card and its legacy NGEDLT1 sector overlay."""
from bisect import bisect_right
from collections import OrderedDict
import gzip
import hashlib
import os
from pathlib import Path
import re
import struct
import tempfile
import time


class PagedCard:
    def __init__(self, plan, delta_dir):
        self.dir = Path(delta_dir)
        self.ends = []
        self.extents = []
        self.handles = OrderedDict()
        self.sectors = {}
        self.identity = None
        self.changed = False
        self.metrics = None
        with open(plan, 'rb') as f:
            self.size, = struct.unpack('<I', f.read(4))
            if not 512 <= self.size <= 64 * 1024**2 or self.size % 512:
                raise ValueError('Invalid card capacity')
            end = 0
            while header := f.read(12):
                start, length, path_size = struct.unpack('<III', header)
                if not length or start < end or start + length > self.size or path_size >= 4096:
                    raise ValueError('Invalid FAT extent')
                count = path_size or length
                data = f.read(count)
                if len(data) != count:
                    raise ValueError('Incomplete FAT extent')
                end = start + length
                self.ends.append(end)
                self.extents.append((start, os.fsdecode(data) if path_size else data))
        if os.environ.get('NGVM_CARD_METRICS'):
            self.metrics = open(os.environ['NGVM_CARD_METRICS'], 'w', buffering=65536)
            self.metrics.write('kind,offset,bytes,start_ns,elapsed_ns\n')
        try:
            if self.dir.is_dir() and any(re.fullmatch(r'[0-9a-f]{64}\.delta', p.name) for p in self.dir.iterdir()):
                self._restore()
        except BaseException:
            self.close()
            raise

    def base(self, offset, length):
        if offset < 0 or length < 0 or offset + length > self.size:
            raise ValueError('Card range out of bounds')
        result = bytearray(length)
        index = bisect_right(self.ends, offset)
        limit = offset + length
        while index < len(self.ends):
            start, source = self.extents[index]
            if start >= limit: break
            left, right = max(start, offset), min(self.ends[index], limit)
            if isinstance(source, bytes):
                data = source[left-start:right-start]
            else:
                tick = time.monotonic_ns() if self.metrics else 0
                fd = self.handles.get(source)
                if fd is None:
                    if len(self.handles) >= 12:
                        os.close(self.handles.popitem(last=False)[1])
                    fd = os.open(source, os.O_RDONLY | getattr(os,'O_BINARY',0))
                    self.handles[source] = fd
                else:
                    self.handles.move_to_end(source)
                if hasattr(os,'pread'):
                    data = os.pread(fd, right-left, left-start)
                else:
                    os.lseek(fd, left-start, os.SEEK_SET)
                    data = os.read(fd,right-left)
                if len(data) != right-left:
                    raise OSError('File changed while mounted: '+source)
                if self.metrics:
                    self.metrics.write(f'pread,{left},{len(data)},{tick},{time.monotonic_ns()-tick}\n')
            result[left-offset:right-offset] = data
            index += 1
        return result

    def read(self, offset, length):
        data = self.base(offset, length)
        if self.sectors:
            for sector in range(offset//512, (offset+length+511)//512):
                saved = self.sectors.get(sector)
                if saved is not None:
                    start=sector*512
                    lo,hi=max(start,offset),min(start+512,offset+length)
                    data[lo-offset:hi-offset]=saved[lo-start:hi-start]
        return bytes(data)

    def store(self, offset, data):
        if offset % 512 or len(data) % 512:
            raise ValueError('Unaligned dirty block')
        base = self.base(offset,len(data))
        for i in range(0,len(data),512):
            sector = (offset+i)//512
            value = data[i:i+512]
            before = self.sectors.get(sector)
            after = value if value != base[i:i+512] else None
            if before != after:
                self.changed = True
                if after is None:self.sectors.pop(sector)
                else:self.sectors[sector] = after

    def _id(self):
        if self.identity is None:
            tick = time.monotonic_ns() if self.metrics else 0
            digest = hashlib.sha256()
            for pos in range(0,self.size,262144):
                digest.update(self.base(pos,min(262144,self.size-pos)))
            self.identity = digest.hexdigest()
            if self.metrics:self.metrics.write(f'hash,0,{self.size},{tick},{time.monotonic_ns()-tick}\n')
        return self.identity

    def _restore(self):
        digest = self._id()
        path = self.dir/(digest+'.delta')
        if not path.is_file():return
        with gzip.open(path,'rb') as f:
            if f.read(76) != b'NGEDLT1\0'+digest.encode('ascii')+struct.pack('<I',self.size):
                raise ValueError('Invalid MMC delta identity')
            previous = -1
            while raw := f.read(4):
                sector, = struct.unpack('<I',raw)
                data = f.read(512)
                if not previous < sector < self.size//512 or len(data)!=512:
                    raise ValueError('Invalid MMC delta sector')
                self.sectors[sector] = data
                previous = sector

    def flush(self):
        if not self.changed:return
        if not self.sectors and self.identity is None:
            self.changed=False
            return
        tick = time.monotonic_ns() if self.metrics else 0
        digest = self._id()
        path = self.dir/(digest+'.delta')
        self.dir.mkdir(parents=True,exist_ok=True)
        if self.sectors:
            with tempfile.NamedTemporaryFile(dir=self.dir,delete=False) as out:
                tmp=Path(out.name)
                try:
                    with gzip.GzipFile(fileobj=out,mode='wb',compresslevel=1,mtime=0) as f:
                        f.write(b'NGEDLT1\0'+digest.encode('ascii')+struct.pack('<I',self.size))
                        for sector,data in sorted(self.sectors.items()):
                            f.write(struct.pack('<I',sector)+data)
                    out.flush()
                    os.fsync(out.fileno())
                except BaseException:
                    tmp.unlink(missing_ok=True)
                    raise
            try:os.replace(tmp,path)
            finally:tmp.unlink(missing_ok=True)
        else:
            path.unlink(missing_ok=True)
        if os.name!='nt':
            fd=os.open(self.dir,os.O_RDONLY)
            try:
                try:os.fsync(fd)
                except OSError as e:
                    import errno
                    if e.errno not in (errno.EINVAL,errno.ENOTSUP):raise
            finally:os.close(fd)
        self.changed=False
        if self.metrics:self.metrics.write(f'flush,0,{len(self.sectors)*512},{tick},{time.monotonic_ns()-tick}\n')

    def close(self):
        for fd in self.handles.values():os.close(fd)
        self.handles.clear()
        if self.metrics:self.metrics.close()
