"""Bounded model check: evaluate all price breakpoints, not interval bounds.

No imports from the route solver or three-witness search.
"""
from fractions import Fraction
from itertools import combinations
import unittest


def price_selected(points):
    prices = {Fraction(0)}
    for a, b in combinations(points, 2):
        if a[1] != b[1]:
            price = Fraction(b[0]-a[0], a[1]-b[1])
            if price >= 0:
                prices.add(price)
    # Between intersections, affine cost order cannot change. The last
    # unbounded interval is represented by one value beyond its boundary.
    ordered = sorted(prices)
    prices.update((a+b)/2 for a, b in zip(ordered, ordered[1:]))
    prices.add(ordered[-1]+1)
    selected = set()
    for price in prices:
        best = min(s+price*t for s, t in points)
        selected.update(p for p in points if p[0]+price*p[1] == best)
    return selected


class ScalarizationTest(unittest.TestCase):
    def test_all_antichains_on_six_by_six_cost_lattice(self):
        count = 0
        for size in range(1, 7):
            for xs in combinations(range(6), size):
                for ys in combinations(range(6), size):
                    points = tuple(zip(xs, reversed(ys)))
                    selected = price_selected(points)
                    for b in points:
                        witnesses = [(a, c) for a in points for c in points
                                     if a[0] < b[0] < c[0]
                                     and (b[0]-a[0])*(b[1]-c[1]) > (c[0]-b[0])*(a[1]-b[1])]
                        self.assertEqual(b not in selected, bool(witnesses), (points, b))
                    count += 1
        self.assertEqual(count, 923)

    def test_a_scalar_score_can_select_the_missing_route(self):
        points = [(7, 5), (9, 4), (11, 2)]
        self.assertEqual(price_selected(points), {(7, 5), (11, 2)})
        # Chebyshev distance from the component-wise ideal, in these units.
        self.assertEqual(min(points, key=lambda p: max(p[0]-7, p[1]-2)), (9, 4))
        self.assertEqual(min(p for p in points if p[1] <= 4), (9, 4))

    def test_collinear_middle_is_supported_at_a_tie(self):
        points = [(0, 4), (2, 2), (4, 0)]
        self.assertEqual(price_selected(points), set(points))


if __name__ == '__main__':
    unittest.main()
