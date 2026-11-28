import unittest
from fractions import Fraction
from from_mask import from_mask
from routes import Grid, Route, frontier, generate, sample_prices, scalar_cost, weight_interval


def brute_force(grid):
    """Enumerate all simple paths; deliberately different from label pruning."""
    costs = set()
    end = grid.locate('E')

    def visit(cell, seen, heading, turns):
        if cell == end:
            costs.add((len(seen)-1, turns))
            return
        for neighbour, direction in grid.neighbours(cell):
            if neighbour not in seen:
                visit(neighbour, seen | {neighbour}, direction,
                      turns + int(heading is not None and heading != direction))
    start = grid.locate('S')
    visit(start, {start}, None, 0)
    return sorted(a for a in costs if not any(b != a and b[0] <= a[0] and b[1] <= a[1] for b in costs))


class RoutesTest(unittest.TestCase):
    def test_straight_and_corner(self):
        for rows, expected in [(('S.E',), [(2, 0)]), (('S.', '#E'), [(2, 1)]),
                               (('S#E',), []), (('SE',), [(1, 0)])]:
            self.assertEqual([r.cost for r in frontier(Grid(rows))], expected)

    def test_equal_cost_prefixes_with_different_headings(self):
        # Right/down and down/right both reach (1,1) in (2,1), but only
        # down/right can continue to E without another turn. Cell-only
        # cost deduplication loses that prefix in the current neighbour order.
        grid = Grid(('S.#', '..E'))
        self.assertEqual([r.cost for r in frontier(grid)], [(3, 1)])
        self.assertEqual([r.cost for r in frontier(grid)], brute_force(grid))

    def test_invalid_input(self):
        for rows in [(), ('',), ('SE', '.'), ('SS.E',), ('S?E',), ('...',)]:
            with self.assertRaises(ValueError):
                Grid(rows)

    def test_all_three_by_three_wall_patterns(self):
        for mask in range(128):
            cells = ['S'] + ['#' if mask & (1 << i) else '.' for i in range(7)] + ['E']
            grid = Grid(tuple(''.join(cells[i:i+3]) for i in (0, 3, 6)))
            self.assertEqual([r.cost for r in frontier(grid)], brute_force(grid), (mask, grid.rows))

    def test_witnesses_and_independent_weighted_search(self):
        for seed in range(100):
            grid = generate(seed)
            routes = frontier(grid)
            for route in routes:
                self.assertEqual(route.cells[0], grid.locate('S'))
                self.assertEqual(route.cells[-1], grid.locate('E'))
                self.assertEqual(len(route.cells), len(set(route.cells)))
                directions = []
                for a, b in zip(route.cells, route.cells[1:]):
                    self.assertIn(b, [n for n, _ in grid.neighbours(a)])
                    directions.append((b[0]-a[0], b[1]-a[1]))
                self.assertEqual(route.steps, len(directions))
                self.assertEqual(route.turns, sum(a != b for a, b in zip(directions, directions[1:])))
            for weight in [Fraction(0), Fraction(1, 3), Fraction(1), Fraction(7, 2), Fraction(100)]:
                self.assertEqual(scalar_cost(grid, weight),
                                 min((r.steps + weight * r.turns for r in routes), default=None))

    def test_real_unsupported_route_against_all_simple_paths(self):
        grid = from_mask(4, 5, 2061169502, 0, 1)
        routes = frontier(grid)
        self.assertEqual([r.cost for r in routes], [(18, 6), (22, 5), (26, 3)])
        self.assertEqual([r.cost for r in routes], brute_force(grid))
        self.assertIsNone(weight_interval(routes[1], routes))
        self.assertEqual(weight_interval(routes[0], routes), (Fraction(0), Fraction(8, 3)))
        self.assertEqual(weight_interval(routes[2], routes), (Fraction(8, 3), None))

    def test_site_witnesses_against_all_simple_paths(self):
        for rows, expected in [
            (('S..##', '.#..#', '.##..', '...#E', '.#...', '.....'), [(7,5),(9,4),(11,2)]),
            (('....', 'S.#.', '#...', '##..', '#...', 'E.#.', '....'), [(8,6),(12,5),(14,4)])
        ]:
            grid = Grid(rows)
            routes = frontier(grid)
            self.assertEqual([r.cost for r in routes], expected)
            self.assertEqual([r.cost for r in routes], brute_force(grid))
            self.assertIsNone(weight_interval(routes[1], routes))

    def test_slider_samples_cover_close_switches_and_a_tie_only_route(self):
        # The first three tie at 2/3; the third wins alone until 3/4.
        # A quarter-step control misses both the triple tie and that sole win.
        routes = [Route(s, t, ()) for s, t in [(2, 10), (4, 7), (6, 4), (9, 0)]]
        selections = []
        for price in sample_prices(routes):
            scores = [r.steps + price * r.turns for r in routes]
            selections.append(tuple(i for i, x in enumerate(scores) if x == min(scores)))
        self.assertEqual(list(dict.fromkeys(selections)), [(0,), (0, 1, 2), (2,), (2, 3), (3,)])

    def test_exact_weight_intervals(self):
        routes = [Route(10, 6, ()), Route(14, 5, ()), Route(16, 2, ())]
        self.assertEqual(weight_interval(routes[0], routes), (Fraction(0), Fraction(3, 2)))
        self.assertIsNone(weight_interval(routes[1], routes))
        self.assertEqual(weight_interval(routes[2], routes), (Fraction(3, 2), None))
        tied = [Route(10, 6, ()), Route(13, 4, ()), Route(16, 2, ())]
        self.assertEqual(weight_interval(tied[1], tied), (Fraction(3, 2), Fraction(3, 2)))


if __name__ == '__main__':
    unittest.main()
