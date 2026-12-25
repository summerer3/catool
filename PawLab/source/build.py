"""Generate the print pack and the lossless solid input to Blender."""
import argparse
from pathlib import Path

from parts import ROOT, slab, cyl, dshaft, write_stl
from clamps import bounce, perch
from comet import comet
from followers import burrow, sundae
from rotary import moving_line, mimi


def gauge():
    test = slab(66, 32, 0, 5, 3)-cyl(2.6, -1, 6, -33, -9)
    for i in range(3):
        x = (i-1)*20
        test -= cyl(6.51+i*.08, -1, 6, x, 6)
        test -= dshaft(-1, 6, .02+i*.06).translate((x-4, -8, 0))
        test -= cyl(1.17+i*.05, -1, 6, x+4, -8)
    write_stl(ROOT, '00_fit', test, (0, 0, 0))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('scratch', type=Path)
    parser.add_argument('numbers', type=int, nargs='*', default=list(range(1, 8)))
    args = parser.parse_args()
    gauge()
    for number in args.numbers:
        make = (moving_line, burrow, sundae, comet, bounce, perch, mimi)[number-1]
        make().save(args.scratch)
