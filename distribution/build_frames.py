"""Package the optional owner-supplied frames into a ZIP ready to extract on TF-1."""
import argparse
from pathlib import Path
from build import HERE, read, zip_bytes


def build(source, output):
    files = {'BEZELS.md': read(HERE / 'BEZELS.md')}
    for frame in ('Classic', 'QD-Silver', 'QD-Copper'):
        for name in (frame + '.png', 'frames/' + frame + '.cfg'):
            data = (source / name).read_bytes()
            if name.endswith('.cfg'):
                data = data.replace(b'\r\n', b'\n')
            files['N-Gage/appearance/' + name] = data
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(zip_bytes(files))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.source, args.output)
