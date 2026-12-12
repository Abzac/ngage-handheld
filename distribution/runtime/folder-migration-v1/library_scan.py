"""Compatibility entry used by the RG35XXSP tile to request the game list."""
from pathlib import Path
import runpy
import sys

if __name__ == '__main__':
    library = Path(__file__).resolve().parents[1] / 'library'
    sys.path.insert(0,str(library))
    runpy.run_path(str(library/'library_scan.py'),run_name='__main__')
