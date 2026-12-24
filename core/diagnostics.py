"""Out-of-model detection with Hotelling T² and Q residuals.

A PCA model is fitted on the calibration spectra exactly as the regression or classification model
sees them (after preprocessing and scaling). For every new spectrum:

  T² = sum_a t_a² / λ_a        distance inside the model plane (unusual combination of known variation)
  Q  = ||x - t Pᵀ||²            distance from the model plane (variation the calibration never contained)

Limits:
  T²: k(n²-1) / (n(n-k)) · F(1-α; k, n-k)            (new observations; Jackson 1991)
  Q : g · χ²(1-α; h), g = var(Q)/(2·mean(Q)), h = 2·mean(Q)²/var(Q)   (Box 1954 / Nomikos–MacGregor),
      with mean and variance of Q from cross-validated (10-fold) residuals of the calibration spectra

A prediction for a spectrum outside either 95 % limit is reported but flagged as outside the model:
its value should not be used without investigation.
"""

import numpy as np
from scipy import stats


class OutlierModel:
    def __init__(self, mean, loadings, eigenvalues, n_train, q_mean, q_var, t2_limits=None, q_limits=None):
        self.mean = np.asarray(mean, dtype=float)
        self.loadings = np.asarray(loadings, dtype=float)          # k x p
        self.eigenvalues = np.asarray(eigenvalues, dtype=float)    # k
        self.n_train = int(n_train)
        self.q_mean, self.q_var = float(q_mean), float(q_var)
        k, n = len(self.eigenvalues), self.n_train
        self.t2_limits = t2_limits or {a: float(k * (n * n - 1) / (n * (n - k)) * stats.f.ppf(1 - a, k, n - k))
                                       for a in (0.05, 0.01)}
        if q_limits is None:
            if self.q_var > 0 and self.q_mean > 0:
                g, h = self.q_var / (2 * self.q_mean), 2 * self.q_mean ** 2 / self.q_var
                q_limits = {a: float(g * stats.chi2.ppf(1 - a, h)) for a in (0.05, 0.01)}
            else:
                q_limits = {a: float(self.q_mean * 3 + 1e-12) for a in (0.05, 0.01)}
        self.q_limits = q_limits

    @property
    def n_components(self):
        return len(self.eigenvalues)

    @classmethod
    def fit(cls, X, n_components=None, explained=0.95, max_components=10):
        X = np.asarray(X, dtype=float)
        n, p = X.shape
        if n < 4:
            raise ValueError("At least 4 calibration measurements are needed for T²/Q limits.")
        mean = X.mean(axis=0)
        u, s, vt = np.linalg.svd(X - mean, full_matrices=False)
        var = s ** 2 / (n - 1)
        top = max(1, min(n - 2, p - 1, max_components)) if p > 1 else 1
        if n_components is None:
            frac = np.cumsum(var) / var.sum() if var.sum() > 0 else np.ones_like(var)
            n_components = int(np.searchsorted(frac, explained) + 1)
        k = int(max(1, min(n_components, top)))
        P = vt[:k]
        # Q limit from cross-validated residuals (10-fold): in-sample residuals are too small when there are
        # more variables than samples, which would flag ordinary new spectra.
        q = np.empty(n)
        for te in np.array_split(np.random.default_rng(0).permutation(n), min(10, n)):
            tr = np.setdiff1d(np.arange(n), te)
            m_ = X[tr].mean(axis=0)
            _, _, vt_ = np.linalg.svd(X[tr] - m_, full_matrices=False)
            P_ = vt_[:min(k, len(tr) - 1)]
            E = (X[te] - m_) - ((X[te] - m_) @ P_.T) @ P_
            q[te] = (E ** 2).sum(axis=1)
        return cls(mean, P, var[:k], n, q.mean(), q.var(ddof=1))

    def evaluate(self, X):
        X = np.asarray(X, dtype=float)
        Xc = X - self.mean
        T = Xc @ self.loadings.T
        t2 = ((T ** 2) / self.eigenvalues).sum(axis=1)
        q = ((Xc - T @ self.loadings) ** 2).sum(axis=1)
        t2_95, q_95 = self.t2_limits[0.05], self.q_limits[0.05]
        return dict(t2=t2, q=q, t2_limit=t2_95, q_limit=q_95,
                    t2_over=t2 > t2_95, q_over=q > q_95, outside=(t2 > t2_95) | (q > q_95),
                    t2_over_99=t2 > self.t2_limits[0.01], q_over_99=q > self.q_limits[0.01])

    def to_dict(self):
        return dict(mean=self.mean.tolist(), loadings=self.loadings.tolist(), eigenvalues=self.eigenvalues.tolist(),
                    n_train=self.n_train, q_mean=self.q_mean, q_var=self.q_var,
                    t2_limits={str(k): v for k, v in self.t2_limits.items()},
                    q_limits={str(k): v for k, v in self.q_limits.items()})

    @classmethod
    def from_dict(cls, d):
        return cls(d["mean"], d["loadings"], d["eigenvalues"], d["n_train"], d["q_mean"], d["q_var"],
                   {float(k): v for k, v in d["t2_limits"].items()}, {float(k): v for k, v in d["q_limits"].items()})
