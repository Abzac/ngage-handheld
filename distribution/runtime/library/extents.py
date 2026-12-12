import hashlib, os, struct
from library_scan import application, card_root
from library_volume import FolderDrive,FileRange
def write_plan(directory,plan,*,hash_card=True):
    app=application(directory)
    launch='E:'+chr(92)+app.relative_to(card_root(directory)).as_posix().replace('/',chr(92))
    volume=FolderDrive.open(directory,launch)
    digest=hashlib.sha256()
    zeros=bytes(262144)
    def gap(size):
        while size:
            n=min(size,len(zeros));digest.update(memoryview(zeros)[:n]);size-=n
    cursor=0
    with plan.open('wb') as out:
        out.write(struct.pack('<I',len(volume)))
        for start,end,source in volume.extents:
            if hash_card:gap(start-cursor)
            path=os.fsencode(source.path) if isinstance(source,FileRange) else b''
            out.write(struct.pack('<3I',start,end-start,len(path)))
            if path:
                out.write(path)
                if hash_card:
                    with source.path.open('rb') as f:
                        for part in iter(lambda:f.read(262144),b''):digest.update(part)
            else:
                out.write(source)
                if hash_card:digest.update(source)
            cursor=end
        if hash_card:gap(len(volume)-cursor)
    return app,digest.hexdigest() if hash_card else None
