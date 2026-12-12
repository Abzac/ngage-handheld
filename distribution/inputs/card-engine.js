/*! engine: tools/mkdrive.py and the parts of Python's zipfile it uses, in
    JavaScript.  tools/check_mkdrive.py holds the two to the same bytes, so
    keep them in step: each function here is named after its Python twin. */
const engine = (() => {
  'use strict';
  // the drive's window, all of the Pocket's CRAM (NGVM_DRIVE_MAX), and the
  // largest image, reached through it (NGVM_IMAGE_MAX): as mkdrive.py's
  const SECTOR = 512, WINDOW_MB = 32, MAX_MB = 64;
  const LAUNCH_OFF = 0x40, LAUNCH_MAX = 0x1FE - 0x48;
  const LAUNCH_MAGIC = [0x4E, 0x47, 0x56, 0x4D, 0x52, 0x55, 0x4E, 0x00];  // NGVMRUN
  const EMPTY = new Uint8Array(0);

  class NgError extends Error {
    constructor(message, code) { super(message); this.code = code || ''; }
  }
  const fail = (message, code) => { throw new NgError(message, code); };

  // strings as Python counts them, by code point
  const cps = s => Array.from(s);
  const utf8 = new TextEncoder();
  const enc = s => utf8.encode(s);
  const decUtf8 = b => new TextDecoder('utf-8', { fatal: true }).decode(b);
  const WS = '\t\n\x0b\x0c\r\x1c\x1d\x1e\x1f \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005' +
             '\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000';   // str.isspace
  const rstrip = s => { let e = s.length; while (e > 0 && WS.includes(s[e - 1])) e--; return s.slice(0, e); };
  const strip = s => { let b = 0; while (b < s.length && WS.includes(s[b])) b++; return rstrip(s.slice(b)); };
  const ljust = (s, w) => s + ' '.repeat(Math.max(0, w - cps(s).length));
  const latin1 = b => { let s = ''; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode.apply(null, b.subarray(i, i + 8192)); return s; };
  const cat = (...parts) => {
    const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
    let o = 0;
    for (const p of parts) { out.set(p, o); o += p.length; }
    return out;
  };
  const sorted = node => [...node.children.keys()].sort();

  function lfnChecksum(short11) {
    let s = 0;
    for (const c of short11) s = ((((s & 1) << 7) | (s >> 1)) + c) & 0xFF;
    return s;
  }

  class Node {
    constructor(name, isDir, data) {
      this.name = name; this.isDir = isDir; this.data = data || EMPTY;
      this.children = new Map();
      this.cluster = 0;
    }
  }

  // 8.3 aliases in the style Windows makes: NAME~N.EXT when needed
  const ALNUM = /^[A-Z0-9]$/, SAFE = "$%'-_@~`!(){}^#&";
  const clean = s => cps(s.toUpperCase()).filter(c => ALNUM.test(c) || SAFE.includes(c)).join('');
  function shortNames(names) {
    const out = new Map(), used = new Set(), key = c => c[0] + '\0' + c[1];
    for (const n of names) {
      let base = n, ext = '';
      if (cps(n).slice(1).join('').includes('.')) {
        const i = n.lastIndexOf('.');
        base = n.slice(0, i); ext = n.slice(i + 1);
      }
      const b = clean(base), e = cps(clean(ext)).slice(0, 3).join('');
      let cand;
      if (n.toUpperCase() === n && cps(b).length <= 8 && cps(ext).length <= 3 && b === base.toUpperCase() &&
          (b + e) && !used.has(key([b, e]))) {
        cand = [b, e];
      } else {
        for (let i = 1; ; i++) {
          const tail = '~' + i;
          cand = [cps(b).slice(0, 8 - tail.length).join('') + tail, e];
          if (!used.has(key(cand))) break;
        }
      }
      used.add(key(cand));
      out.set(n, cat(enc(ljust(cand[0], 8)), enc(ljust(cand[1], 3))));
    }
    return out;
  }

  function needsLfn(name, short11) {
    let b, e;
    try { b = rstrip(decUtf8(short11.subarray(0, 8))); e = rstrip(decUtf8(short11.subarray(8))); }
    catch (x) { fail('cannot make a short name for ' + name); }
    return name !== b + (e ? '.' + e : '');
  }

  function findApp(tree) {
    // The card's game, as E:\... : what the N-Gage's game starter runs.
    const st = [...tree.children.values()].find(c => !c.isDir && c.name.toLowerCase() === 'ngagegamestarter.txt');
    if (st) {
      for (const line of latin1(st.data).split(/\r\n|[\n\r\x0b\x0c\x1c\x1d\x1e\x85]/)) {
        if (line.toLowerCase().startsWith('path:')) return 'E:' + strip(line.slice(line.indexOf(':') + 1));
      }
    }
    const apps = [];
    const walk = (n, path) => {
      for (const c of n.children.values()) {
        const p = path + '\\' + c.name;
        if (c.isDir) walk(c, p);
        else if (c.name.toLowerCase().endsWith('.app')) apps.push(['E:' + p, c, n]);
      }
    };
    walk(tree, '');
    if (apps.length === 1) return apps[0][0];
    const aif = (n, d) => {
      const want = n.name.toLowerCase().slice(0, -4) + '.aif';
      for (const [k, c] of d.children) if (k.toLowerCase() === want) return c;
      return null;
    };
    const menu = apps.filter(([, n, d]) => wholeApp(n.data) && aif(n, d)).map(([p, n, d]) => [p, aif(n, d)]);
    if (menu.length === 1) return menu[0][0];
    const shown = menu.filter(([, a]) => !aifHidden(a.data)).map(([p]) => p);
    return shown.length === 1 ? shown[0] : null;
  }

  const u16 = (b, p) => b[p] | b[p + 1] << 8;
  const u32 = (b, p) => (b[p] | b[p + 1] << 8 | b[p + 2] << 16) + b[p + 3] * 0x1000000;
  const i32 = (b, p) => b[p] | b[p + 1] << 8 | b[p + 2] << 16 | b[p + 3] << 24;
  const u64 = (b, p) => u32(b, p) + u32(b, p + 4) * 0x100000000;

  function cardinality(d, p) {
    const b = d[p];
    if (b === undefined) throw new RangeError();
    if (!(b & 1)) return [b >> 1, p + 1];
    if (p + 2 > d.length) throw new RangeError();
    if (!(b & 2)) return [u16(d, p) >> 2, p + 2];
    if (p + 4 > d.length) throw new RangeError();
    return [Math.floor(u32(d, p) / 8), p + 4];
  }

  function aifHidden(d) {
    let ver, emb, hidden;
    try {
      if (d.length < 8 || u32(d, 0) !== 0x10000037 || u32(d, 4) !== 0x10003A38) return false;
      if (d.length < 20) throw new RangeError();
      let p = u32(d, 16), n;
      for (let i = 0; i < 2; i++) { [n, p] = cardinality(d, p); p += 6 * n; }
      if (p + 16 > d.length) throw new RangeError();
      ver = i32(d, p); emb = i32(d, p + 4); hidden = i32(d, p + 12);
    } catch (x) { return false; }
    return 1 <= ver && ver <= 3 && 0 <= emb && emb <= 2 && hidden === 1;
  }

  function wholeApp(d) {
    // an application's E32 image (UIDs KDynamicLibraryUid, KUidApp) that
    // holds all the code its header declares
    if (d.length < 0x7C) return false;
    return u32(d, 0) === 0x10000079 && u32(d, 4) === 0x100039CE && u32(d, 100) + u32(d, 48) <= d.length;
  }

  function build(tree, sizeMb, label, app) {
    const total = Math.floor(sizeMb * 1024 * 1024 / SECTOR);
    // pick the smallest cluster that keeps FAT16 within its cluster range
    let spc = 1, clusters = 0;
    for (spc of [1, 2, 4, 8, 16, 32, 64]) {
      clusters = Math.floor(total / spc);
      if (clusters < 65525) break;
    }
    if (clusters < 4085) fail('volume too small for FAT16; use --size-mb 16 or more');
    const reserved = 1, nfats = 2, rootEntries = 512;
    const fatSectors = Math.floor(((clusters + 2) * 2 + SECTOR - 1) / SECTOR);
    const rootSectors = rootEntries * 32 / SECTOR;
    const dataStart = reserved + nfats * fatSectors + rootSectors;
    clusters = Math.floor((total - dataStart) / spc);
    const csize = spc * SECTOR;
    const fat = new Uint16Array(clusters + 2);
    fat[0] = 0xFFF8; fat[1] = 0xFFFF;
    const data = new Map();             // cluster -> bytes
    let nxt = 2;

    const alloc = nbytes => {
      const n = Math.max(1, Math.floor((nbytes + csize - 1) / csize));
      const first = nxt;
      if (first + n > clusters + 2) fail('drive full: raise --size-mb', 'full');
      for (let i = 0; i < n; i++) fat[first + i] = i < n - 1 ? first + i + 1 : 0xFFFF;
      nxt += n;
      return first;
    };

    // fixed date, 2000-01-01: images are reproducible
    const FDATE = ((2000 - 1980) << 9) | (1 << 5) | 1, FTIME = 0;
    const dirent = (short11, attr, cluster, size) => {
      const d = new Uint8Array(32), v = new DataView(d.buffer);
      d.set(short11.subarray(0, 11));
      d[11] = attr;
      v.setUint16(14, FTIME, true); v.setUint16(16, FDATE, true); v.setUint16(18, FDATE, true);
      v.setUint16(20, 0, true); v.setUint16(22, FTIME, true); v.setUint16(24, FDATE, true);
      v.setUint16(26, cluster, true); v.setUint32(28, size, true);
      return d;
    };
    const DOT = enc('.          '), DOTDOT = enc('..         ');

    const entriesFor = (node, parentCluster, selfCluster) => {
      const out = [];
      if (selfCluster !== null) {
        out.push(dirent(DOT, 0x10, selfCluster, 0));
        out.push(dirent(DOTDOT, 0x10, parentCluster, 0));
      }
      const names = sorted(node);
      const shorts = shortNames(names);
      for (const n of names) {
        const ch = node.children.get(n), s11 = shorts.get(n);
        if (needsLfn(n, s11)) {
          const nu = new Uint8Array(n.length * 2 + 2);
          for (let i = 0; i < n.length; i++) { const c = n.charCodeAt(i); nu[2 * i] = c & 0xFF; nu[2 * i + 1] = c >> 8; }
          const u = new Uint8Array(nu.length + (26 - nu.length % 26) % 26).fill(0xFF);
          u.set(nu);
          const parts = [];
          for (let i = 0; i < u.length; i += 26) parts.push(u.subarray(i, i + 26));
          const ck = lfnChecksum(s11);
          for (let k = parts.length; k >= 1; k--) {
            const p = parts[k - 1], e = new Uint8Array(32);
            e[0] = k | (k === parts.length ? 0x40 : 0);
            e.set(p.subarray(0, 10), 1); e[11] = 0x0F; e[12] = 0; e[13] = ck;
            e.set(p.subarray(10, 22), 14); e.set(p.subarray(22, 26), 28);
            out.push(e);
          }
        }
        out.push(dirent(s11, ch.isDir ? 0x10 : 0x20, ch.cluster, ch.isDir ? 0 : ch.data.length));
      }
      return cat(...out);
    };

    // allocate: directories first need their size, which needs their entries
    const place = (node, isRoot) => {
      for (const n of sorted(node)) {
        const ch = node.children.get(n);
        if (ch.isDir) {
          ch.cluster = alloc(entriesFor(ch, 0, 0).length + 32);
        } else if (ch.data.length) {
          ch.cluster = alloc(ch.data.length);
          data.set(ch.cluster, ch.data);
        }
      }
      for (const n of sorted(node)) {
        const ch = node.children.get(n);
        if (ch.isDir) {
          data.set(ch.cluster, entriesFor(ch, isRoot ? 0 : node.cluster, ch.cluster));
          place(ch, false);
          data.set(ch.cluster, entriesFor(ch, isRoot ? 0 : node.cluster, ch.cluster));
        }
      }
    };

    place(tree, true);
    const lab = new Uint8Array(11);
    lab.set(enc(cps(ljust(label.toUpperCase(), 11)).slice(0, 11).join('')).subarray(0, 11));
    const vol = new Uint8Array(32);
    vol.set(lab); vol[11] = 0x08;
    const root = cat(vol, entriesFor(tree, 0, null));
    if (root.length > rootEntries * 32) fail('too many entries in the root directory');

    const img = new Uint8Array(total * SECTOR), v = new DataView(img.buffer);
    img.set([0xEB, 0x3C, 0x90], 0); img.set(enc('NGVM1.0 '), 3);
    v.setUint16(11, SECTOR, true); img[13] = spc; v.setUint16(14, reserved, true); img[16] = nfats;
    v.setUint16(17, rootEntries, true); v.setUint16(19, total < 65536 ? total : 0, true); img[21] = 0xF8;
    v.setUint16(22, fatSectors, true); v.setUint16(24, 32, true); v.setUint16(26, 64, true);
    v.setUint32(28, 0, true); v.setUint32(32, total >= 65536 ? total : 0, true);
    img[36] = 0x80; img[37] = 0; img[38] = 0x29; v.setUint32(39, 0x4E474147, true);
    img.set(lab, 43); img.set(enc('FAT16   '), 54);
    if (app) {
      if (/[^\x00-\x7F]/.test(app)) fail("the game's path has letters the launch record cannot hold: " + app);
      const rec = cat(Uint8Array.from(LAUNCH_MAGIC), enc(app), [0]);
      if (rec.length > LAUNCH_MAX + 8) fail('launch path too long');
      img.set(rec, LAUNCH_OFF);
    }
    img[510] = 0x55; img[511] = 0xAA;
    for (let i = 0; i < nfats; i++) {
      const o = (reserved + i * fatSectors) * SECTOR;
      for (let c = 0; c < fat.length; c++) { img[o + 2 * c] = fat[c] & 0xFF; img[o + 2 * c + 1] = fat[c] >> 8; }
    }
    img.set(root, (reserved + nfats * fatSectors) * SECTOR);
    for (const [c, b] of data) img.set(b, (dataStart + (c - 2) * spc) * SECTOR);
    const used = (nxt - 2) * csize;
    return { img, used };
  }

  // entries: [{path, isDir, data}], from a zip (readZip) or a folder
  function loadTree(entries) {
    const root = new Node('', true);
    for (const { path, isDir, data } of entries) {
      const parts = path.replace(/\\/g, '/').split('/').filter(p => p && p !== '.');
      let n = root;
      parts.forEach((p, i) => {
        const last = i === parts.length - 1;
        if (!n.children.has(p)) n.children.set(p, new Node(p, isDir || !last, last && !isDir ? data : EMPTY));
        n = n.children.get(p);
      });
    }
    return root;
  }

  const JUNK = ['.ds_store', 'thumbs.db', 'desktop.ini'];
  function cardRoot(tree) {
    // the card's contents in a zip or a folder as people make them: a zip
    // made on a Mac carries __MACOSX beside them, and a zip of the game's
    // folder holds that folder, with the card's system/ inside it
    tree.children.delete('__MACOSX');
    let n = tree;
    while (true) {
      const directory = (node, name) => [...node.children.values()].find(c => c.isDir && c.name.toLowerCase() === name);
      const drive = directory(n, 'e');
      if (drive && directory(drive, 'system')) return drive;
      if (directory(n, 'system')) return n;
      const dirs = [...n.children.values()].filter(c => c.isDir);
      if (dirs.length !== 1 || [...n.children.values()].some(c => !c.isDir && !JUNK.includes(c.name.toLowerCase()))) return tree;
      n = dirs[0];
    }
  }

  // main(), without the files: the image and what mkdrive.py prints of it
  function makeImage(tree, { sizeMb = 0, label = 'NGAGE', app = null } = {}) {
    let content = 0;
    const walk = n => { for (const c of n.children.values()) { content += c.data.length; walk(c); } };
    walk(tree);
    const want = Math.max(16, Math.floor((content + 2 * 1024 * 1024 + 1048575) / 1048576) + 1);
    let size = sizeMb || Math.min(WINDOW_MB, want);
    if (size > MAX_MB) fail('the core loads a drive of at most ' + MAX_MB + ' MB (NGVM_IMAGE_MAX)');
    app = app || findApp(tree);
    let r;
    try { r = build(tree, size, label, app); }
    catch (e) {
      if (!(e instanceof NgError) || e.code !== 'full' || sizeMb || want <= size) throw e;
      size = Math.min(MAX_MB, want);
      r = build(tree, size, label, app);
    }
    return { img: r.img, size, content, used: r.used, app };
  }

  // ---------------------------------------------------------------- zipfile
  const CP437 = 'ÇüéâäàåçêëèïîìÄÅÉæÆôöòûùÿÖÜ¢£¥₧ƒáíóúñÑªº¿⌐¬½¼¡«»░▒▓│┤╡╢╖╕╣║╗╝╜╛┐' +
                '└┴┬├─┼╞╟╚╔╩╦╠═╬╧╨╤╥╙╘╒╓╫╪┘┌█▄▌▐▀αßΓπΣσµτΦΘΩδ∞φε∩≡±≥≤⌠⌡÷≈°∙·√ⁿ²■\u00a0';
  const cp437 = b => { let s = ''; for (const c of b) s += c < 0x80 ? String.fromCharCode(c) : CP437[c - 0x80]; return s; };
  const nul = s => { const i = s.indexOf('\0'); return i >= 0 ? s.slice(0, i) : s; };
  const sig = (b, p, s) => p >= 0 && p + 4 <= b.length && u32(b, p) === s;
  const hex4 = n => n.toString(16).padStart(4, '0');

  const CRC = new Int32Array(256);
  for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; CRC[n] = c; }
  function crc32(b) {
    let c = -1;
    for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 0xFF] ^ (c >>> 8);
    return (c ^ -1) >>> 0;
  }

  // _EndRecData and _EndRecData64
  function endRec(b) {
    const n = b.length;
    if (n < 22) return null;
    let at = -1;
    if (sig(b, n - 22, 0x06054b50) && b[n - 2] === 0 && b[n - 1] === 0) at = n - 22;
    else {
      const lo = Math.max(n - 65536 - 22, 0);
      for (let p = n - 4; p >= lo; p--) if (sig(b, p, 0x06054b50)) { at = p; break; }
      if (at < 0 || at + 22 > n) return null;
    }
    const e = { at, size: u32(b, at + 12), offset: u32(b, at + 16), z64: false };
    const loc = at - 20;
    if (sig(b, loc, 0x07064b50)) {
      if (u32(b, loc + 4) !== 0 || u32(b, loc + 16) > 1) fail('zipfiles that span multiple disks are not supported');
      const z = loc - 56;
      if (sig(b, z, 0x06064b50)) { e.size = u64(b, z + 40); e.offset = u64(b, z + 48); e.z64 = true; }
    }
    return e;
  }

  function isZip(b) {
    try { return endRec(b) !== null; } catch (x) { return false; }
  }

  async function inflate(raw) {
    try {
      const s = new Blob([raw]).stream().pipeThrough(new DecompressionStream('deflate-raw'));
      return new Uint8Array(await new Response(s).arrayBuffer());
    } catch (x) { fail('the zip is damaged (a file in it does not decompress)', 'damaged'); }
  }

  // ZipFile(b).infolist(), and z.read() of each file in it
  async function readZip(b) {
    const e = endRec(b);
    if (!e) fail('File is not a zip file', 'notzip');
    let concat = e.at - e.size - e.offset;
    if (e.z64) concat -= 56 + 20;
    const start = e.offset + concat;
    if (start < 0) fail('Bad offset for central directory');
    const cd = b.subarray(start, start + e.size);
    const infos = [];
    for (let p = 0; p < e.size;) {
      if (p + 46 > cd.length) fail('Truncated central directory');
      if (u32(cd, p) !== 0x02014b50) fail('Bad magic number for central directory');
      const flags = u16(cd, p + 8), method = u16(cd, p + 10), crc = u32(cd, p + 16);
      let csize = u32(cd, p + 20), usize = u32(cd, p + 24), off = u32(cd, p + 42);
      const nl = u16(cd, p + 28), xl = u16(cd, p + 30), cl = u16(cd, p + 32);
      const raw = cd.subarray(p + 46, p + 46 + nl);
      let name;
      try { name = flags & 0x800 ? decUtf8(raw) : cp437(raw); } catch (x) { fail('a file name in the zip is not valid UTF-8'); }
      const orig = name;
      name = nul(name);
      if (cd[p + 6] > 63) fail('zip file version ' + (cd[p + 6] / 10).toFixed(1));
      const extra = cd.subarray(p + 46 + nl, p + 46 + nl + xl);
      for (let x = 0; extra.length - x >= 4;) {
        const tp = u16(extra, x), ln = u16(extra, x + 2);
        if (ln + 4 > extra.length - x) fail('Corrupt extra field ' + hex4(tp) + ' (size=' + ln + ')');
        const d = extra.subarray(x + 4, x + 4 + ln);
        if (tp === 0x0001) {
          let q = 0;
          const next = what => { if (q + 8 > d.length) fail('Corrupt zip64 extra field. ' + what + ' not found.'); q += 8; return u64(d, q - 8); };
          if (usize === 0xFFFFFFFF) usize = next('File size');
          if (csize === 0xFFFFFFFF) csize = next('Compress size');
          if (off === 0xFFFFFFFF) off = next('Header offset');
        } else if (tp === 0x7075) {
          if (d.length < 5) fail('Corrupt unicode path extra field (0x7075)');
          if (d[0] === 1 && u32(d, 1) === crc32(raw)) {
            let un;
            try { un = decUtf8(d.subarray(5)); } catch (x) { fail('Corrupt unicode path extra field (0x7075): invalid utf-8 bytes'); }
            if (un) name = nul(un);
          }
        }
        x += ln + 4;
      }
      infos.push({ name, orig, flags, method, crc, csize, usize, off: off + concat });
      p += 46 + nl + xl + cl;
    }
    const out = [];
    for (const z of infos) {
      const isDir = z.name.endsWith('/');
      out.push({ path: z.name, isDir, data: isDir ? EMPTY : await readEntry(b, z) });
    }
    return out;
  }

  async function readEntry(b, z) {
    const p = z.off;
    if (p < 0 || p + 30 > b.length) fail('Truncated file header');
    if (u32(b, p) !== 0x04034b50) fail('Bad magic number for file header');
    const lflags = u16(b, p + 6), nl = u16(b, p + 26), xl = u16(b, p + 28);
    if (z.flags & 0x20) fail('compressed patched data (flag bit 5)');
    if (z.flags & 0x40) fail('strong encryption (flag bit 6)');
    let ln;
    const lraw = b.subarray(p + 30, p + 30 + nl);
    try { ln = lflags & 0x800 ? decUtf8(lraw) : cp437(lraw); } catch (x) { ln = null; }
    if (ln !== z.orig) fail('File name in directory ' + z.orig + ' and header ' + ln + ' differ.');
    if (z.flags & 1) fail(z.name + ' is encrypted, password required for extraction', 'encrypted');
    const start = p + 30 + nl + xl;
    const raw = b.subarray(start, start + z.csize);
    let data;
    if (z.method === 0) data = raw;
    else if (z.method === 8) data = await inflate(raw);
    else fail('compression type ' + z.method + ' (' + z.name + ')', 'method');
    data = data.subarray(0, z.usize);
    if (crc32(data) !== z.crc) fail('Bad CRC-32 for file ' + z.name, 'damaged');
    return data;
  }

  // ---------------------------------------------------------------- md5
  const K = Int32Array.from([
    0xd76aa478, 0xe8c7b756, 0x242070db, 0xc1bdceee, 0xf57c0faf, 0x4787c62a, 0xa8304613, 0xfd469501,
    0x698098d8, 0x8b44f7af, 0xffff5bb1, 0x895cd7be, 0x6b901122, 0xfd987193, 0xa679438e, 0x49b40821,
    0xf61e2562, 0xc040b340, 0x265e5a51, 0xe9b6c7aa, 0xd62f105d, 0x02441453, 0xd8a1e681, 0xe7d3fbc8,
    0x21e1cde6, 0xc33707d6, 0xf4d50d87, 0x455a14ed, 0xa9e3e905, 0xfcefa3f8, 0x676f02d9, 0x8d2a4c8a,
    0xfffa3942, 0x8771f681, 0x6d9d6122, 0xfde5380c, 0xa4beea44, 0x4bdecfa9, 0xf6bb4b60, 0xbebfbc70,
    0x289b7ec6, 0xeaa127fa, 0xd4ef3085, 0x04881d05, 0xd9d4d039, 0xe6db99e5, 0x1fa27cf8, 0xc4ac5665,
    0xf4292244, 0x432aff97, 0xab9423a7, 0xfc93a039, 0x655b59c3, 0x8f0ccc92, 0xffeff47d, 0x85845dd1,
    0x6fa87e4f, 0xfe2ce6e0, 0xa3014314, 0x4e0811a1, 0xf7537e82, 0xbd3af235, 0x2ad7d2bb, 0xeb86d391]);
  const R = [7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21];
  function md5(bytes) {
    let a0 = 0x67452301, b0 = 0xefcdab89 | 0, c0 = 0x98badcfe | 0, d0 = 0x10325476;
    const M = new Int32Array(16);
    const block = (src, off) => {
      for (let i = 0; i < 16; i++) M[i] = i32(src, off + 4 * i);
      let A = a0, B = b0, C = c0, D = d0;
      for (let i = 0; i < 64; i++) {
        let F, g;
        if (i < 16) { F = (B & C) | (~B & D); g = i; }
        else if (i < 32) { F = (D & B) | (~D & C); g = (5 * i + 1) & 15; }
        else if (i < 48) { F = B ^ C ^ D; g = (3 * i + 5) & 15; }
        else { F = C ^ (B | ~D); g = (7 * i) & 15; }
        F = (F + A + K[i] + M[g]) | 0;
        A = D; D = C; C = B;
        const s = R[(i >> 4) * 4 + (i & 3)];
        B = (B + ((F << s) | (F >>> (32 - s)))) | 0;
      }
      a0 = (a0 + A) | 0; b0 = (b0 + B) | 0; c0 = (c0 + C) | 0; d0 = (d0 + D) | 0;
    };
    const n = bytes.length, full = n - n % 64;
    for (let off = 0; off < full; off += 64) block(bytes, off);
    const tail = new Uint8Array(n - full < 56 ? 64 : 128);
    tail.set(bytes.subarray(full));
    tail[n - full] = 0x80;
    const tv = new DataView(tail.buffer), bits = n * 8;
    tv.setUint32(tail.length - 8, bits % 0x100000000, true);
    tv.setUint32(tail.length - 4, Math.floor(bits / 0x100000000), true);
    for (let off = 0; off < tail.length; off += 64) block(tail, off);
    const out = new Uint8Array(16), ov = new DataView(out.buffer);
    [a0, b0, c0, d0].forEach((w, i) => ov.setInt32(4 * i, w, true));
    return Array.from(out, x => x.toString(16).padStart(2, '0')).join('');
  }

  return { NgError, MAX_MB, LAUNCH_OFF, Node, loadTree, cardRoot, findApp, makeImage, readZip, isZip, md5, crc32 };
})();
