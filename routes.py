#!/usr/bin/env python3
"""Find every efficient distance/turn trade-off on a four-neighbour grid.

No third-party dependencies. The first step has no turn penalty.
"""
from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass
from fractions import Fraction
import heapq
from itertools import groupby, pairwise
import json
from pathlib import Path
import random

DIRECTIONS = ((1, 0), (0, 1), (-1, 0), (0, -1))


@dataclass(frozen=True)
class Grid:
    rows: tuple[str, ...]

    def __post_init__(self):
        if not self.rows or not self.rows[0] or len({len(r) for r in self.rows}) != 1:
            raise ValueError('grid must be a nonempty rectangle')
        if set(''.join(self.rows)) - set('#.SE'):
            raise ValueError('only # . S E are allowed')
        for marker in 'SE':
            if sum(row.count(marker) for row in self.rows) != 1:
                raise ValueError(f'grid needs exactly one {marker}')

    def locate(self, marker):
        return next((x, y) for y, row in enumerate(self.rows)
                    for x, cell in enumerate(row) if cell == marker)

    def neighbours(self, position):
        x, y = position
        for direction, (dx, dy) in enumerate(DIRECTIONS):
            nx, ny = x + dx, y + dy
            if 0 <= ny < len(self.rows) and 0 <= nx < len(self.rows[0]) and self.rows[ny][nx] != '#':
                yield (nx, ny), direction


def dominates(a, b):
    return a[0] <= b[0] and a[1] <= b[1]


@dataclass(frozen=True)
class Route:
    steps: int
    turns: int
    cells: tuple[tuple[int, int], ...]

    @property
    def cost(self):
        return self.steps, self.turns


def frontier(grid: Grid) -> list[Route]:
    """Multi-label search. Prune only at equal cell AND arrival direction.

    An arrival heading is part of state: it determines the next turn cost.
    One witness is kept per distinct efficient cost pair, not every path.
    """
    start, end = grid.locate('S'), grid.locate('E')
    # Labels: (cell, arrival heading, steps, turns, parent index).
    labels = [(start, -1, 0, 0, None)]
    active = {(start, -1): [0]}
    queue = deque([0])
    while queue:
        index = queue.popleft()
        cell, heading, steps, turns, _ = labels[index]
        if index not in active[(cell, heading)]:
            continue
        if cell == end:
            continue
        for neighbour, direction in grid.neighbours(cell):
            cost = steps + 1, turns + int(heading != -1 and heading != direction)
            state = neighbour, direction
            peers = active.setdefault(state, [])
            if any(dominates(labels[i][2:4], cost) for i in peers):
                continue
            peers[:] = [i for i in peers if not dominates(cost, labels[i][2:4])]
            peers.append(len(labels))
            queue.append(len(labels))
            labels.append((neighbour, direction, *cost, index))
    ends = sorted((i for (cell, _), ids in active.items() if cell == end for i in ids),
                  key=lambda i: labels[i][2:4])
    result = []
    for index in ends:
        cost = labels[index][2:4]
        if any(dominates(route.cost, cost) for route in result):
            continue
        cells = []
        parent = index
        while parent is not None:
            cells.append(labels[parent][0])
            parent = labels[parent][4]
        result.append(Route(*cost, tuple(reversed(cells))))
    return result


def weight_interval(route: Route, routes: list[Route]):
    """Exact nonnegative lambda interval minimizing steps + lambda * turns.

    (low, None) means unbounded above. None means no weight selects it,
    even as a tie. Fractions avoid rounding away single-weight solutions.
    """
    low, high = Fraction(0), None
    for other in routes:
        slope = route.turns - other.turns
        intercept = other.steps - route.steps
        if slope > 0:
            bound = Fraction(intercept, slope)
            high = bound if high is None else min(high, bound)
        elif slope < 0:
            low = max(low, Fraction(intercept, slope))
        elif intercept < 0:
            return None
    return None if high is not None and low > high else (low, high)


def scalar_cost(grid: Grid, weight: Fraction):
    """Independent ordinary Dijkstra, useful for checking weighted claims."""
    start, end = grid.locate('S'), grid.locate('E')
    best = {(start, -1): Fraction(0)}
    queue = [(Fraction(0), start, -1)]
    while queue:
        cost, cell, heading = heapq.heappop(queue)
        if cost != best[(cell, heading)]:
            continue
        if cell == end:
            return cost
        for neighbour, direction in grid.neighbours(cell):
            nxt = cost + 1 + weight * int(heading != -1 and heading != direction)
            key = neighbour, direction
            if key not in best or nxt < best[key]:
                best[key] = nxt
                heapq.heappush(queue, (nxt, neighbour, direction))
    return None


def scatter(seed: int, width=13, height=11, density=.28):
    rng = random.Random(seed)
    rows = [['#' if rng.random() < density else '.' for _ in range(width)] for _ in range(height)]
    rows[0][0], rows[-1][-1] = 'S', 'E'
    return Grid(tuple(''.join(row) for row in rows))



def generate(seed: int, width=8, height=6, loop_chance=.12):
    """Depth-first maze, then independently open some remaining interior walls."""
    rng = random.Random(seed)
    rows = [['#'] * (2 * width + 1) for _ in range(2 * height + 1)]
    seen = {(0, 0)}
    stack = [(0, 0)]
    rows[1][1] = '.'
    while stack:
        x, y = stack[-1]
        choices = [(x+dx, y+dy) for dx, dy in DIRECTIONS
                   if 0 <= x+dx < width and 0 <= y+dy < height and (x+dx, y+dy) not in seen]
        if not choices:
            stack.pop()
            continue
        nx, ny = rng.choice(choices)
        rows[y+ny+1][x+nx+1] = '.'
        rows[2*ny+1][2*nx+1] = '.'
        seen.add((nx, ny))
        stack.append((nx, ny))
    for y in range(1, 2*height):
        for x in range(1, 2*width):
            if (x+y) % 2 == 1 and rows[y][x] == '#' and rng.random() < loop_chance:
                rows[y][x] = '.'
    rows[1][1], rows[-2][-2] = 'S', 'E'
    return Grid(tuple(''.join(row) for row in rows))


def svg(grid, route=None, *, worksheet_source=False):
    unit, pad = 28, 18
    width, height = len(grid.rows[0]) * unit + 2 * pad, len(grid.rows) * unit + 2 * pad
    title = 'Street grid' if route is None else f'{route.steps} steps, {route.turns} turns'
    if route is not None:
        names = {(1, 0): 'right', (-1, 0): 'left', (0, 1): 'down', (0, -1): 'up'}
        moves = (names[(bx-ax, by-ay)] for (ax, ay), (bx, by) in pairwise(route.cells))
        instructions = ', '.join(f'{direction} {sum(1 for _ in run)}'
                                 for direction, run in groupby(moves))
        title += f'. From S: {instructions}.'
    map_id = ' id="street-map"' if worksheet_source else ''
    parts = [f'<svg{map_id} xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{title}">',
             f'<title>{title}</title>']
    if worksheet_source:
        parts.append('<g id="street-cells">')
    parts.append(f'<rect width="{width}" height="{height}" fill="#f7f2e7"/>')
    for y, row in enumerate(grid.rows):
        for x, cell in enumerate(row):
            color = '#253d43' if cell == '#' else '#e1dfd3'
            parts.append(f'<rect x="{pad+x*unit+1}" y="{pad+y*unit+1}" width="26" height="26" rx="3" fill="{color}"/>')
    if route:
        points = ' '.join(f'{pad+x*unit+unit/2},{pad+y*unit+unit/2}' for x, y in route.cells)
        parts.append(f'<polyline points="{points}" fill="none" stroke="#ad3c22" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')
    for marker in 'SE':
        x, y = grid.locate(marker)
        cx, cy = pad+x*unit+unit/2, pad+y*unit+unit/2
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="11" fill="#253d43"/><text x="{cx}" y="{cy+4}" text-anchor="middle" font-family="sans-serif" font-size="12" fill="white">{marker}</text>')
    if worksheet_source:
        parts.append('</g>')
    parts.append('</svg>')
    return '\n'.join(parts)



def street_table(grid):
    """A navigable map, without relying on color, punctuation, or solution data."""
    names = {'.': 'Open', '#': 'Wall', 'S': 'Start', 'E': 'End'}
    columns = ''.join(f'<th scope="col">{x}</th>' for x in range(len(grid.rows[0])))
    rows = []
    for y, row in enumerate(grid.rows):
        cells = ''.join(f'<td>{names[cell]}</td>' for cell in row)
        rows.append(f'<tr><th scope="row">{y}</th>{cells}</tr>')
    return ('<table><caption>Street grid by row and column</caption>'
            f'<thead><tr><td></td>{columns}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>')


def cost_chart(routes):
    """A lower-envelope picture; the connecting line is NOT an available route."""
    min_s, max_s = min(r.steps for r in routes), max(r.steps for r in routes)
    min_t, max_t = min(r.turns for r in routes), max(r.turns for r in routes)
    def point(r):
        return (75 + 350 * (r.steps-min_s)/max(1, max_s-min_s),
                220 - 140 * (r.turns-min_t)/max(1, max_t-min_t))
    supported = [r for r in routes if weight_interval(r, routes) is not None]
    line = ' '.join(f'{point(r)[0]},{point(r)[1]}' for r in supported)
    parts = ['<svg id="cost-chart" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 300" role="img" aria-label="Route trade-offs: fewer steps is left, fewer turns is down. The dashed lower envelope connects price-supported routes; it is not an available route.">',
             '<path d="M50 45 V245 H465" fill="none" stroke="#253d43"/>',
             '<g fill="#253d43" font-family="sans-serif" font-size="20"><text x="15" y="30">Turns ↓ fewer</text><text x="215" y="285">← fewer steps</text></g>',
             f'<polyline points="{line}" fill="none" stroke="#778881" stroke-width="2" stroke-dasharray="6 5"/>']
    for i, route in enumerate(routes):
        x, y = point(route)
        color = '#ad3c22' if weight_interval(route, routes) is None else '#253d43'
        parts.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{color}"/><text x="{x}" y="{y-15}" text-anchor="middle" font-family="sans-serif" font-size="20" fill="{color}">R{i+1} ({route.steps}, {route.turns})</text>')
    return ''.join(parts) + '</svg>'


def sample_prices(routes):
    """Visit every distinct winner set, including ties lasting just one price."""
    boundaries = {Fraction(0)}
    for route in routes:
        interval = weight_interval(route, routes)
        if interval:
            boundaries.add(interval[0])
    ordered = sorted(boundaries)
    prices = [ordered[0]]
    for left, right in pairwise(ordered):
        integer = Fraction(int(left) + 1)
        # A mediant is strictly inside the interval with a small denominator.
        interior = (integer if integer < right else
                    Fraction(left.numerator + right.numerator, left.denominator + right.denominator))
        prices.extend([interior, right])
    prices.append(Fraction(int(ordered[-1]) + 1))
    return prices


def worksheet(grid, routes):
    width, height = len(grid.rows[0]) * 28 + 36, len(grid.rows) * 28 + 36
    sheet_questions = ['Fewest steps', 'Fewest turns']
    prompt = 'Do your routes tie at any price? Show how you know.'
    if len(routes) > 2:
        middle = next((r for r in routes if weight_interval(r, routes) is None),
                      routes[len(routes) // 2])
        sheet_questions.append(f'Shortest with at most {middle.turns} turns')
        prompt = ('Can a nonnegative price make your third route cheapest, even in a tie? '
                  'Compare it with each of your other routes.')
    sheet_maps = ''.join(
        f'<figure><figcaption>{question}</figcaption>'
        f'<svg viewBox="0 0 {width} {height}"><use href="#street-cells"/></svg>'
        '<p>Steps ______ &nbsp; Turns ______</p></figure>'
        for question in sheet_questions)
    return (f'<section class="worksheet">{sheet_maps}'
            f'<p>Score = steps + (price × turns). {prompt}</p></section>')


def export(grid, routes, destination, source):
    destination.mkdir(parents=True, exist_ok=True)
    (destination / 'grid.txt').write_text('\n'.join(grid.rows) + '\n')
    (destination / 'puzzle.svg').write_text(svg(grid))
    data, cards = [], []
    for i, route in enumerate(routes):
        interval = weight_interval(route, routes)
        if interval is None:
            lower = max((Fraction(route.steps-r.steps, r.turns-route.turns), j+1)
                        for j, r in enumerate(routes) if r.turns > route.turns)
            upper = min((Fraction(r.steps-route.steps, route.turns-r.turns), j+1)
                        for j, r in enumerate(routes) if r.turns < route.turns)
            interval_text = (f'No price selects this route, even in a tie. To beat or tie route {lower[1]} '
                             f'needs a price of at least {lower[0]}; to beat or tie route {upper[1]} '
                             f'needs a price of at most {upper[0]}. Those requirements conflict.')
        elif interval[0] == interval[1]:
            interval_text = f'Ties for best only at a turn price of {interval[0]}; never wins outright.'
        elif interval[1] is None:
            interval_text = f'Optimal for turn prices at least {interval[0]}.'
        else:
            interval_text = f'Optimal for turn prices {interval[0]} to {interval[1]} (endpoints included).'
        data.append({'steps': route.steps, 'turns': route.turns, 'cells': route.cells,
                     'weight_interval': None if interval is None else [str(interval[0]), None if interval[1] is None else str(interval[1])]})
        (destination / f'route-{i+1}.svg').write_text(svg(grid, route))
        cards.append(f'<article><p class="score"></p><h3>Route {i+1}: {route.steps} steps · {route.turns} turns</h3>{svg(grid, route)}<p>{interval_text}</p></article>')
    (destination / 'routes.json').write_text(json.dumps({'source': source, 'grid': grid.rows, 'routes': data}, indent=2) + '\n')
    prices = sample_prices(routes)
    budget_options = ''.join(f'<option value="{n}">{n}</option>' for n in range(min(r.turns for r in routes), max(r.turns for r in routes)+1))
    script = (Path(__file__).with_name('interaction.js').read_text()
              .replace('PRICE_DATA', json.dumps([[p.numerator, p.denominator] for p in prices]))
              .replace('ROUTE_DATA', json.dumps([{'steps': r.steps, 'turns': r.turns} for r in routes])))
    page = '''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>The price of a turn</title>
<style>
:root{color-scheme:light}*{box-sizing:border-box}body{margin:0;background:#f7f2e7;color:#253d43;font:18px/1.55 system-ui,sans-serif}
main{max-width:1100px;margin:auto;padding:30px 20px 70px}h1{font-size:clamp(2rem,6vw,4rem);line-height:1.05;letter-spacing:-.05em;margin-bottom:20px}h2{margin-top:40px}p{max-width:740px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:24px}article{border-top:2px solid;padding-top:12px}h3{font-size:1rem}svg{display:block;width:100%;max-width:480px}summary{cursor:pointer;font-weight:700;padding:15px 0}summary:focus-visible{outline:3px solid #ad3c22}code{font-size:.9em}a{color:inherit}.chosen{border-color:#ad3c22}.score{min-height:1.6em;font-weight:650;color:#ad3c22;font-size:.9rem}fieldset{border:1px solid #a5aba3;padding:16px;max-width:650px}fieldset label{display:inline-block;margin:8px 20px 8px 0}input[type=range]{display:block;width:min(100%,450px);margin:18px 0;accent-color:#ad3c22}select{font:inherit;padding:6px}#result{font-weight:650}input:focus-visible,select:focus-visible{outline:3px solid #ad3c22;outline-offset:4px}[hidden]{display:none!important}
.map-scroll{max-width:100%;overflow-x:auto}table{border-collapse:collapse;font-size:1rem}caption{text-align:left;font-weight:600}th,td{padding:.2em .2em;text-align:center;border:1px solid #778881}
.worksheet{display:none}
@media print{
  @page{margin:15mm}
  body{background:white;color:black;font:12pt/1.4 sans-serif}
  main{max-width:none;padding:0}h1{font-size:28pt;margin:0 0 6mm}
  main>details,main>p:last-child{display:none}
  .worksheet{display:block}.worksheet figure{margin:4mm 0;display:grid;grid-template-columns:50mm 1fr;column-gap:8mm;align-items:end;break-inside:avoid}
  .worksheet svg{grid-column:1;grid-row:1/3;width:100%;height:49mm}
  .worksheet figcaption,.worksheet figure p{grid-column:2}.worksheet figcaption{font-weight:bold}.worksheet figure p{align-self:start}
  #street-map{position:absolute;width:0;height:0}
  #street-cells rect[fill="#f7f2e7"]{fill:white}
  #street-cells rect[fill="#e1dfd3"]{fill:white;stroke:#888}
}
</style><main><h1>The price of a turn</h1>
<p>Go from S to E through the pale squares. Move up, down, left or right, never diagonally. Each move costs one step. Changing direction costs one turn; the first move is free of turns.</p>
<p>Find the shortest route. Then find the route with the fewest turns. Can you find a useful compromise? Two routes count as equivalent here if their step and turn totals match.</p>
PUZZLE
WORKSHEET
<details><summary>Read the map as a table</summary><div class="map-scroll">STREET_TABLE</div></details>
<details><summary>Reveal all efficient trade-offs</summary>
<p>A route is <em>efficient</em> if no other route is at least as good on both counts and strictly better on one. These are all efficient cost pairs, with one example path each.</p>
<section id="controls" hidden aria-label="Compare route choices">
<fieldset><legend>How do you choose?</legend><label><input type="radio" name="mode" value="price" checked> Price each turn</label><label><input type="radio" name="mode" value="budget"> Limit the number of turns</label></fieldset>
<div id="price-control"><label for="price">Price per turn: <output id="price-value" for="price">0.00</output> extra steps</label><input id="price" type="range" min="0" max="MAX_PRICE" step="1" value="0"><p>Each stop is a sample price. Some stops land exactly where routes tie.</p></div>
<div id="budget-control" hidden><label for="budget">Allow at most</label> <select id="budget">BUDGET_OPTIONS</select> turns</div>
<p id="result" role="status" aria-live="polite"></p></section>
<div class="grid">CARDS</div>
<h2>What does a turn cost?</h2>CHART
<p>A weighted score, <code>steps + price × turns</code>, seems to offer every compromise. But some efficient routes can never win at any nonnegative price, even as a tie. A hard turn budget can select routes that a price cannot. Not every map has such a route; the intervals on the route cards tell you whether yours does.</p><p>The dashed line is not another route. It connects price-supported choices. Mixing routes over many journeys could achieve averages on that line, but an average turn count does not guarantee a turn limit on each journey.</p>
</details><p><a href="grid.txt">Text grid</a> · <a href="routes.json">Route data</a></p></main><script>SCRIPT</script></html>'''
    (destination / 'index.html').write_text(page.replace('PUZZLE', svg(grid, worksheet_source=True)).replace('WORKSHEET', worksheet(grid, routes)).replace('STREET_TABLE', street_table(grid)).replace('CARDS', ''.join(cards)).replace('MAX_PRICE', str(len(prices) - 1)).replace('BUDGET_OPTIONS', budget_options).replace('CHART', cost_chart(routes)).replace('SCRIPT', script))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--grid', type=Path, help='solve an ASCII # . S E grid instead of generating one')
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--search', type=int, default=1, help='number of consecutive seeds to try')
    parser.add_argument('--output', type=Path, default=Path('output'))
    args = parser.parse_args()
    if args.search < 1:
        parser.error('--search must be positive')
    if args.grid:
        if args.search != 1:
            parser.error('--search cannot be used with --grid')
        try:
            grid = Grid(tuple(args.grid.read_text().splitlines()))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        routes = frontier(grid)
        if not routes:
            parser.exit(1, 'S and E are disconnected. No output written.\n')
        export(grid, routes, args.output, 'supplied grid (see grid.txt)')
        print(json.dumps({'frontier': [r.cost for r in routes], 'output': str(args.output)}))
        return
    best = None
    for seed in range(args.seed, args.seed + args.search):
        grid = generate(seed)
        routes = frontier(grid)
        if not routes:
            continue
        unsupported = sum(weight_interval(route, routes) is None for route in routes)
        rank = (unsupported > 0, len(routes), unsupported)
        if best is None or rank > best[0]:
            best = rank, seed, grid, routes
    if best is None:
        parser.exit(1, 'No connected map found. Try more seeds.\n')
    _, seed, grid, routes = best
    export(grid, routes, args.output, f'maze seed {seed}; 8×6 cells; loop chance 0.12')
    print(json.dumps({'seed': seed, 'frontier': [r.cost for r in routes],
                      'unsupported': [r.cost for r in routes if weight_interval(r, routes) is None],
                      'output': str(args.output)}))


if __name__ == '__main__':
    main()
