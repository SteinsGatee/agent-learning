import unittest
import numpy as np

from blend import compress


class SmallCoreTest(unittest.TestCase):
    def test_same_error_as_full_rank_decomposition(self):
        r = np.random.default_rng(440)
        a, b, c, d = [r.normal(size=shape) for shape in [(35, 4), (4, 27), (35, 4), (4, 27)]]
        for w in (0, 0.25, 0.5, 0.75, 1):
            u, v = compress(a, b, c, d, w)
            target = (1 - w) * (a @ b) + w * (c @ d)
            left, s, vt = np.linalg.svd(target, full_matrices=False)
            projected = (left[:, :4] * s[:4]) @ vt[:4]
            np.testing.assert_allclose(u @ v, projected, atol=1e-10)
            self.assertEqual(u.shape, a.shape)
            self.assertEqual(v.shape, b.shape)


if __name__ == "__main__":
    unittest.main()
