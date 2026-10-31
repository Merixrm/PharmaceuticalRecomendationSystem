"""Learn each pharmacy's buying profile from its purchases alone.

Two views of the pharmacy-product purchase matrix of one time window, both
independent of what the products are (no generic codes or categories):

- personas: non-negative matrix factorization splits every pharmacy's buying
  into a mix of PROFILE_PERSONAS "personas" (for example chronic-disease
  drugs, sports supplements, cosmetics). A product fits a pharmacy when it is
  typical of the personas the pharmacy buys most.
- similar pharmacies: the PROFILE_SIMILAR pharmacies whose purchases are most
  alike (cosine similarity), wherever they are; a product scores by the
  similarity-weighted share of them that bought it recently.

Counts are log-scaled and TF-IDF weighted, so products every pharmacy buys
say little about a pharmacy's profile and best sellers do not dominate it.
"""

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.decomposition import NMF
from sklearn.feature_extraction.text import TfidfTransformer

from config import PROFILE_PERSONAS, PROFILE_SIMILAR, PROFILE_WINDOW_DAYS

KEYS = ["MainAccount_ID", "ProductMain_ID"]


# Personas and similar pharmacies learned from the purchase days up to as_of.
class PharmacyProfiles:
    # Fit on the purchase days (one row per pharmacy, product and day) of the
    # PROFILE_WINDOW_DAYS up to as_of. recent_days is the window, before
    # as_of, of the purchases that similar pharmacies are scored on.
    def __init__(self, days, as_of, personas=PROFILE_PERSONAS, similar=PROFILE_SIMILAR,
                 window=PROFILE_WINDOW_DAYS, recent_days=90, seed=0):
        as_of = pd.Timestamp(as_of).normalize()
        past = days[(days["CreateDate"] <= as_of)
                    & (days["CreateDate"] > as_of - pd.Timedelta(days=window))]
        counts = past.groupby(KEYS).size().reset_index(name="n")
        self.pharmacies = pd.Index(counts["MainAccount_ID"].unique())
        self.products = pd.Index(counts["ProductMain_ID"].unique())
        rows = self.pharmacies.get_indexer(counts["MainAccount_ID"])
        columns = self.products.get_indexer(counts["ProductMain_ID"])
        shape = (len(self.pharmacies), len(self.products))
        matrix = sparse.csr_matrix((np.log1p(counts["n"].to_numpy(np.float32)), (rows, columns)),
                                   shape=shape)
        weighted = TfidfTransformer().fit_transform(matrix).astype(np.float32)

        personas = min(personas, *shape) if min(shape) else 0
        if personas:
            nmf = NMF(personas, init="nndsvda", max_iter=300, random_state=seed)
            weights = nmf.fit_transform(weighted).astype(np.float32)
            self.components = nmf.components_.astype(np.float32)
        else:
            weights = np.zeros((shape[0], 0), np.float32)
            self.components = np.zeros((0, shape[1]), np.float32)
        total = weights.sum(1, keepdims=True)
        # Share of each persona in a pharmacy's buying (rows sum to 1).
        self.mix = np.divide(weights, total, out=np.zeros_like(weights), where=total > 0)
        self._weights = weights
        # The pharmacy-by-product scores are computed on demand, a block of
        # pharmacies at a time, instead of being stored (two dense matrices of
        # every pharmacy and product would not fit the server's memory). The
        # persona fit of a product is scaled by the pharmacy's best fit.
        self._best_fit = np.concatenate([
            (weights[start:start + 2000] @ self.components).max(1)
            for start in range(0, shape[0], 2000)]) if shape[0] else np.zeros(0, np.float32)
        self._bought_window = matrix.tocsr()

        self.neighbors, self.similarity = _most_similar(weighted, similar)
        recent = past[past["CreateDate"] > as_of - pd.Timedelta(days=recent_days)]
        recent = recent[KEYS].drop_duplicates()
        self._bought = np.zeros(shape, np.uint8)
        self._bought[self.pharmacies.get_indexer(recent["MainAccount_ID"]),
                     self.products.get_indexer(recent["ProductMain_ID"])] = 1
        # Similarity weights of each pharmacy's similar pharmacies (rows sum to 1).
        self._similar_weight = self.similarity / np.clip(self.similarity.sum(1, keepdims=True), 1e-9, None)

    # Return the persona fit and similar-pharmacy share of each pharmacy-product
    # pair (arrays of pharmacy and product IDs); 0 where either is unknown.
    # The similar share is the similarity-weighted share of the pharmacy's
    # similar pharmacies that bought the product recently.
    def pair_scores(self, pharmacies, products):
        row = self.pharmacies.get_indexer(pharmacies)
        column = self.products.get_indexer(products)
        fit = np.zeros(len(row), np.float32)
        share = np.zeros(len(row), np.float32)
        valid = np.flatnonzero((row >= 0) & (column >= 0))
        for start in range(0, len(valid), 500000):
            part = valid[start:start + 500000]
            r, c = row[part], column[part]
            raw = np.einsum("ij,ji->i", self._weights[r], self.components[:, c])
            fit[part] = np.divide(raw, self._best_fit[r], out=np.zeros_like(raw),
                                  where=self._best_fit[r] > 0)
            total = np.zeros(len(part), np.float32)
            for k in range(self.neighbors.shape[1]):
                total += self._similar_weight[r, k] * self._bought[self.neighbors[r, k], c]
            share[part] = total
        return fit, share

    # Return a block of pharmacy rows' scores for every product: "persona_fit"
    # or "similar_share".
    def _block(self, score, start, stop):
        if score == "persona_fit":
            fit = self._weights[start:stop] @ self.components
            best = self._best_fit[start:stop, None]
            return np.divide(fit, best, out=np.zeros_like(fit), where=best > 0)
        weight = self._similar_weight[start:stop]
        block = np.zeros((stop - start, len(self.products)), np.float32)
        for k in range(self.neighbors.shape[1]):
            block += weight[:, k:k + 1] * self._bought[self.neighbors[start:stop, k]]
        return block

    # Return, per pharmacy, the limit products with the highest score
    # ("persona_fit" or "similar_share") that it did not buy in the window.
    def top_unbought(self, score, limit):
        n, m = len(self.pharmacies), len(self.products)
        if limit <= 0 or not n or not m:
            return pd.MultiIndex.from_arrays([[], []], names=KEYS)
        limit = min(limit, m)
        pharmacies, products = [], []
        for start in range(0, n, 2000):
            stop = min(start + 2000, n)
            block = self._block(score, start, stop)
            block[block <= 0] = -1
            block[self._bought_window[start:stop].toarray() > 0] = -1
            top = np.argpartition(-block, limit - 1, axis=1)[:, :limit]
            keep = np.take_along_axis(block, top, 1) > 0
            rows = np.broadcast_to(np.arange(start, stop)[:, None], top.shape)
            pharmacies.append(rows[keep])
            products.append(top[keep])
        return pd.MultiIndex.from_arrays(
            [self.pharmacies[np.concatenate(pharmacies)], self.products[np.concatenate(products)]],
            names=KEYS)

    # Return a pharmacy's persona shares, largest first, as [(persona, share)].
    def persona_mix(self, pharmacy_id):
        row = self.pharmacies.get_indexer([pharmacy_id])[0]
        if row < 0:
            return []
        order = np.argsort(-self.mix[row])
        return [(int(k), float(self.mix[row, k])) for k in order if self.mix[row, k] > 0]

    # Return the persona that most makes the product fit the pharmacy, and its
    # share of the pharmacy's buying: (persona, share), or (None, 0.0).
    def best_persona(self, pharmacy_id, product_id):
        row = self.pharmacies.get_indexer([pharmacy_id])[0]
        column = self.products.get_indexer([product_id])[0]
        if row < 0 or column < 0 or not self.mix.shape[1]:
            return None, 0.0
        fit = self.mix[row] * self.components[:, column]
        persona = int(np.argmax(fit))
        return (persona, float(self.mix[row, persona])) if fit[persona] > 0 else (None, 0.0)

    # Return the IDs of the persona's most typical products, most typical first.
    def persona_products(self, persona, limit=10):
        return list(self.products[np.argsort(-self.components[persona])[:limit]])


# Return each row's k most similar other rows (cosine on L2-normalized rows)
# and their similarities, computed in blocks to bound memory.
def _most_similar(matrix, k):
    n = matrix.shape[0]
    k = min(k, n - 1)
    if k <= 0:
        return np.zeros((n, 0), int), np.zeros((n, 0), np.float32)
    transposed = matrix.T.tocsc()
    neighbors = np.zeros((n, k), int)
    similarity = np.zeros((n, k), np.float32)
    for start in range(0, n, 1000):
        block = (matrix[start:start + 1000] @ transposed).toarray()
        block[np.arange(len(block)), np.arange(start, start + len(block))] = -1
        top = np.argpartition(-block, k - 1, axis=1)[:, :k]
        neighbors[start:start + len(block)] = top
        similarity[start:start + len(block)] = np.clip(np.take_along_axis(block, top, 1), 0, None)
    return neighbors, similarity
