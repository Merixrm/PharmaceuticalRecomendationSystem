"""Check the co-occurrence scores used for basket suggestions."""

from pathlib import Path
import sys
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cooccurrence import CooccurrenceIndex


class CooccurrenceTests(unittest.TestCase):
    # A is in 10 invoices, 6 of them with B and 3 with C; D appears with A only
    # twice (below min_pairs). Scores are smoothed shares, the best per candidate.
    def test_scores(self):
        rows = []
        for invoice in range(10):
            rows.append((invoice, "A"))
            if invoice < 6:
                rows.append((invoice, "B"))
            if invoice < 3:
                rows += [(invoice, "C"), (invoice, "C")]
            if invoice < 2:
                rows.append((invoice, "D"))
        rows += [(20, "E"), (20, "B"), (21, "E"), (21, "B"), (22, "E"), (22, "B")]
        data = pd.DataFrame(rows, columns=["SalesOrders_ID", "Generic_ID"])
        index = CooccurrenceIndex(data, smoothing=10, min_pairs=3)
        scores = index.scores({"A"})
        self.assertAlmostEqual(scores["B"], 6 / 20)
        self.assertAlmostEqual(scores["C"], 3 / 20)
        self.assertNotIn("D", scores)
        self.assertNotIn("A", scores)
        both = index.scores({"A", "E"})
        self.assertAlmostEqual(both["B"], 6 / 20)
        self.assertNotIn("E", both)
        self.assertEqual(index.scores({"unknown"}), {})


if __name__ == "__main__":
    unittest.main()
