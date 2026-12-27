import importlib.util
import unittest

from scripts.lean_domain_lora import batches, solve, stats
from scripts.lean_domains import DOMAINS, GROUPS, domain


class DomainFit(unittest.TestCase):
    def test_partition(self):
        paths = [group + "/" + s + ".lean" for spec in GROUPS.values() for group in spec.split()[:1] for s in "abc"]
        groups = list(batches(paths))
        self.assertEqual([x for x, _ in groups], list(DOMAINS))
        self.assertEqual(sorted(i for _, stages in groups for stage in stages for i in stage), list(range(len(paths))))
        for group, (a, b) in groups:
            self.assertEqual((len(a), len(b)), (2, 1))
            self.assertTrue(all(domain(paths[i]) == group for i in a + b))
        for bad in ["../Main.lean", "Unseen.lean", "Lib/General/../Main.lean", "Main.txt"]:
            with self.assertRaises(ValueError):
                domain(bad)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "scipy optional")
    def test_boundaries_and_addition(self):
        import numpy as np

        a, b = np.array([0, 1, 1]), np.array([2, 0])
        x = np.eye(3)

        def pair(parts):
            return stats(parts, (1,), x, x)

        gram, cross, n = pair([a, b])
        self.assertEqual(n, 3)
        self.assertEqual(cross[1, 2], 0)
        for total, u, v in zip((gram, cross, n), pair([a]), pair([b]), strict=True):
            np.testing.assert_allclose(total, u + v)
        left, right, gain = solve(gram, cross, x, x, 2, 0.05)
        self.assertEqual((left.shape, right.shape), ((2, 3), (3, 2)))
        self.assertGreater(gain, 0)
        with self.assertRaises(ValueError):
            solve(gram, cross, x, x, 4, 0.05)
