# The price of a turn

Open [the puzzle](tiny/index.html) in a browser. Can you get from S to E
in nine steps without turning more than four times? Move through the pale
squares, one square at a time. Your first move doesn't count as a turn.

For pencil and paper, print the page: each challenge gets its own blank map.

Open the reveal and slide the price per turn from one extra step to two.
At 4/3 the seven- and eleven-step routes tie. The nine-step route loses
at all three prices. Switch to a four-turn limit and see which route wins now.

Why the difference? The nine-step route saves one turn over the seven-step
route, so that turn has to be worth at least two steps. Compared with the
eleven-step route it saves two steps but costs two turns, so a turn can be
worth at most one step. No single price meets both conditions. The budget
asks a different question: among the routes I can take, which is shortest?

Can you make the **same nine-step route** worth its price? In a copy
of the text grid, insert a row of `.###.` immediately above the bottom row.
Of the three routes, only the long way round gets longer. Can the middle
route tie now? Insert the same row once more. Can it win outright? Solve either map with the
second command below, substituting your copy for `tiny/grid.txt`.

## Regenerate the puzzle

The page works offline, without a server. To rebuild it or solve a new map,
use Python 3.10 or later; no packages are required.

```sh
python3 from_mask.py 5 6 1071375783 --sites --end 19 --output rebuilt
python3 routes.py --grid tiny/grid.txt --output solved
python3 -m unittest -v
```

A text map uses `#` for walls, `.` for open squares, and one each of `S`
and `E`. Each output folder includes the page, drawings, and the route
coordinates in `routes.json` (column then row, counting from zero).

## License

MIT. See [LICENSE](LICENSE).
