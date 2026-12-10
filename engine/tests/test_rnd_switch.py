"""R&D sizing switch off (owner, 10 Dec 2026: "I'm not applying any rules on the second run but it has the same results").
A parts file's T/W/L are costing sizes (an AI draft writes them with R&D's spares too), so locking them changed nothing.
Off now takes W and L from the part's drawn box (geo, net); T stays the stocked board thickness."""
import unittest

from ladder.run_product import drawn_size


class DrawnSizeTest(unittest.TestCase):
    def test_width_and_length_come_from_the_drawn_box_by_rank(self):
        top = dict(T=6, W=449, L=620, geo=[[21, 589, 25, 457, 603, 609]])        # drawn 568 x 432 x 6
        self.assertEqual(drawn_size(top), dict(W=432, L=568))
        post = dict(T=18, W=15, L=128, geo=[[0, 40, 0, 18, 0, 128]])             # a part whose W is its smallest side keeps it
        self.assertEqual(drawn_size(post), dict(W=18, L=128))

    def test_no_box_or_no_sizes_changes_nothing(self):
        self.assertIsNone(drawn_size(dict(T=6, W=400, L=500)))
        self.assertIsNone(drawn_size(dict(T=None, W=400, L=500, geo=[[0, 1, 0, 1, 0, 1]])))
        self.assertIsNone(drawn_size(dict(T=6, W=400, L=500, geo=[[0, 400, 0, 500, 3, 3]])))   # a flat box: no size


if __name__ == '__main__':
    unittest.main()
