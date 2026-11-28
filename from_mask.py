#!/usr/bin/env python3
"""Reconstruct the corridor grid for a C++ witness (right edge, then down)."""
import argparse
from pathlib import Path
from routes import Grid, export, frontier, weight_interval


def from_mask(width, height, mask, start=0, end=None):
    end = width*height-1 if end is None else end
    if not 0 <= start < width*height or not 0 <= end < width*height or start == end:
        raise ValueError("invalid endpoints")
    edge_count = (width-1)*height + (height-1)*width
    if width < 2 or height < 2 or mask < 0 or mask >= 1 << edge_count:
        raise ValueError('invalid dimensions or mask')
    rows = [['#'] * (2*width+1) for _ in range(2*height+1)]
    bit = 0
    for y in range(height):
        for x in range(width):
            rows[2*y+1][2*x+1] = '.'
            if x+1 < width:
                if mask & (1 << bit):
                    rows[2*y+1][2*x+2] = '.'
                bit += 1
            if y+1 < height:
                if mask & (1 << bit):
                    rows[2*y+2][2*x+1] = '.'
                bit += 1
    rows[2*(start//width)+1][2*(start%width)+1] = 'S'
    rows[2*(end//width)+1][2*(end%width)+1] = 'E'
    return Grid(tuple(''.join(row) for row in rows))



def from_site_mask(width, height, mask, start=0, end=None):
    end = width*height-1 if end is None else end
    if width < 1 or height < 1 or mask < 0 or mask >= 1 << (width*height):
        raise ValueError('invalid dimensions or site mask')
    if not 0 <= start < width*height or not 0 <= end < width*height or start == end:
        raise ValueError('invalid endpoints')
    if not mask & (1 << start) or not mask & (1 << end):
        raise ValueError('both endpoints must be open in the mask')
    cells = ['.' if mask & (1 << i) else '#' for i in range(width*height)]
    cells[start], cells[end] = 'S', 'E'
    return Grid(tuple(''.join(cells[i:i+width]) for i in range(0, len(cells), width)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('width', type=int)
    parser.add_argument('height', type=int)
    parser.add_argument('mask', type=int)
    parser.add_argument('--sites', action='store_true', help='mask bits open cells, not edges')
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--end', type=int)
    parser.add_argument('--output', type=Path, default=Path('compact'))
    args = parser.parse_args()
    make_grid = from_site_mask if args.sites else from_mask
    grid = make_grid(args.width, args.height, args.mask, args.start, args.end)
    routes = frontier(grid)
    if not routes:
        parser.exit(1, 'S and E are disconnected. No output written.\n')
    export(grid, routes, args.output, f'{"site" if args.sites else "edge"} mask {args.width}×{args.height}: {args.mask}; endpoints {args.start}, {args.end if args.end is not None else args.width*args.height-1}')
    for r in routes:
        print(r.cost, weight_interval(r, routes))
