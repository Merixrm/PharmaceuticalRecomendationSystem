"""Score basket additions by how often generics were bought in the same invoice.

For a generic a in the basket and a candidate c, the score is the smoothed
share of the training invoices with a that also contained c:
    together(a, c) / (invoices(a) + COOCCURRENCE_SMOOTHING)
and a candidate keeps its best score over the basket. Unlike the FP-Growth
rules, which need a minimum support and confidence and so match only a small
share of baskets, this gives almost every basket a signal, while the
smoothing keeps generics with few invoices from producing loud guesses.
"""

import numpy as np
import pandas as pd
from scipy import sparse

from config import COOCCURRENCE_MIN_PAIRS, COOCCURRENCE_SMOOTHING


# Generic-to-generic co-purchase counts of the training invoices.
class CooccurrenceIndex:
    # Count, over distinct generics per invoice, how often each pair was bought together.
    def __init__(self, train_data, smoothing=COOCCURRENCE_SMOOTHING,
                 min_pairs=COOCCURRENCE_MIN_PAIRS):
        self.smoothing = smoothing
        self.min_pairs = min_pairs
        invoices = train_data[["SalesOrders_ID", "Generic_ID"]].dropna().drop_duplicates()
        self.generics = pd.Index(invoices["Generic_ID"].unique())
        self.position = {generic: i for i, generic in enumerate(self.generics)}
        if invoices.empty:
            self.counts = sparse.csr_matrix((0, 0))
            self.invoices = np.zeros(0)
            return
        rows = invoices["SalesOrders_ID"].astype("category").cat.codes.to_numpy()
        columns = invoices["Generic_ID"].map(self.position).to_numpy()
        matrix = sparse.csr_matrix((np.ones(len(rows), dtype=np.float32), (rows, columns)),
                                   shape=(rows.max() + 1, len(self.generics)))
        self.counts = (matrix.T @ matrix).tocsr()
        self.invoices = np.asarray(self.counts.diagonal()).ravel()

    # Return {candidate generic: score in [0, 1)} for the generics of a basket,
    # leaving out the basket's own generics.
    def scores(self, basket):
        basket = set(basket)
        result = {}
        for generic in basket:
            i = self.position.get(generic)
            if i is None:
                continue
            start, end = self.counts.indptr[i], self.counts.indptr[i + 1]
            others, together = self.counts.indices[start:end], self.counts.data[start:end]
            keep = (others != i) & (together >= self.min_pairs)
            share = together[keep] / (self.invoices[i] + self.smoothing)
            for j, value in zip(others[keep], share):
                candidate = self.generics[j]
                if candidate not in basket and value > result.get(candidate, 0.0):
                    result[candidate] = float(value)
        return result
