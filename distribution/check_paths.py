"""Verify distribution paths in filenames, text, binaries and nested release archives."""
import bz2
import gzip
import io
import lzma
from pathlib import Path
import re
import sys
import tarfile
import zipfile


OLD = re.compile(rb'(?:n[ _-]?gage|ngh4?)[ _/-]*(?:poc|proof[ _-]+of[ _-]+concept)(?![a-z])', re.I)


def check(label, data):
    def contains(raw):
        return OLD.search(raw) or (b'\0' in raw and OLD.search(raw.replace(b'\0', b'')))
    if contains(label.encode('utf-8')) or contains(data):
        raise ValueError('Obsolete directory spelling in ' + label)
    if data.startswith((b'PK\x03\x04', b'PK\x05\x06')):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for entry in archive.infolist():
                check(label+'!'+entry.filename,archive.read(entry))
    elif data.startswith(b'\x1f\x8b'):
        check(label+'!gzip',gzip.decompress(data))
    elif data.startswith(b'\xfd7zXZ\x00'):
        check(label+'!xz',lzma.decompress(data))
    elif data.startswith(b'BZh') and label.lower().endswith(('.bz2','.tbz2')):
        check(label+'!bz2',bz2.decompress(data))
    elif data[257:262] == b'ustar':
        with tarfile.open(fileobj=io.BytesIO(data),mode='r:') as archive:
            for entry in archive:
                if entry.isfile():check(label+'!'+entry.name,archive.extractfile(entry).read())


if __name__ == '__main__':
    for arg in sys.argv[1:]:
        path=Path(arg)
        check(path.name,path.read_bytes())
        print('Checked',path.name)
