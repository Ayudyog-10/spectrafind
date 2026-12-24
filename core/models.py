"""Custom estimators. Kept in their own module so saved model files can name them safely."""

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.decomposition import PCA


class SIMCAClassifier(BaseEstimator, ClassifierMixin):
    """One PCA model per class; a sample is assigned to the class it fits best (smallest residual)."""

    def __init__(self, n_components=2):
        self.n_components = n_components

    def fit(self, X, y):
        X = np.asarray(X, dtype=float)
        y = np.asarray(y).ravel()
        self.classes_ = np.unique(y)
        self.models = {}
        for cls in self.classes_:
            X_cls = X[y == cls]
            k = max(1, min(self.n_components, X_cls.shape[0], X_cls.shape[1]))
            self.models[cls] = PCA(n_components=k).fit(X_cls)
        return self

    def predict(self, X):
        X = np.asarray(X, dtype=float)
        dist = np.column_stack([np.linalg.norm(X - m.inverse_transform(m.transform(X)), axis=1)
                                for m in (self.models[c] for c in self.classes_)])
        return self.classes_[np.argmin(dist, axis=1)]


NOT_IDENTIFIED = "Not identified"


class DDSIMCAClassifier(BaseEstimator, ClassifierMixin):
    """Data-driven SIMCA (Pomerantsev 2008; Pomerantsev & Rodionova 2014) for identification.

    One PCA model per class. For a spectrum x and class model with k components:
      score distance      h = Σ_a t_a² / λ_a          (λ_a = mean of t_a² over the class training set)
      orthogonal distance v = ||x − t Pᵀ||² / p
    h0, v0, N_h and N_v are estimated from cross-validated distances (10-fold) of the class's training spectra.
    The scaled statistic c = N_h·h/h0 + N_v·v/v0 follows χ²(N_h + N_v); h0, v0 are the training means and
    N_h = 2·h0²/var(h), N_v = 2·v0²/var(v) (method of moments, rounded, at least 1). A spectrum is accepted
    by a class when c < χ²_{1−α}(N_h + N_v), so α is the expected rate of rejecting true members.
    predict() returns the accepting class with the smallest c/c_crit, or NOT_IDENTIFIED when no class accepts,
    which is what lets a negative (wrong material) sample be rejected.
    """

    def __init__(self, n_components=2, alpha=0.05):
        self.n_components = n_components
        self.alpha = alpha

    def fit(self, X, y):
        from scipy import stats
        X = np.asarray(X, dtype=float)
        y = np.asarray(y).astype(str).ravel()
        self.classes_ = np.unique(y)
        self.means_, self.loadings_, self.lambdas_ = [], [], []
        self.h0_, self.v0_, self.nh_, self.nv_, self.c_crit_ = [], [], [], [], []
        for cls in self.classes_:
            Xc = X[y == cls]
            n, p = Xc.shape
            if n < 5:
                raise ValueError(f"Class '{cls}' has {n} spectra; DD-SIMCA needs at least 5 per class.")
            k = int(max(1, min(self.n_components, n - 2, p)))
            mean, P, lam = _pca(Xc, k)
            # Distances of each training spectrum from a model fitted without it (10-fold CV), so the
            # acceptance limits describe new spectra; in-sample distances are too small when p >> n.
            h, v = np.empty(n), np.empty(n)
            folds = np.array_split(np.random.default_rng(0).permutation(n), min(10, n))
            for te in folds:
                tr = np.setdiff1d(np.arange(n), te)
                m_, P_, l_ = _pca(Xc[tr], min(k, len(tr) - 1))
                h[te], v[te] = _hv(Xc[te], m_, P_, l_)
            h0, v0 = h.mean(), max(v.mean(), 1e-12)
            nh = max(1, int(round(2 * h0 ** 2 / h.var(ddof=1)))) if h.var(ddof=1) > 0 else 1
            nv = max(1, int(round(2 * v0 ** 2 / v.var(ddof=1)))) if v.var(ddof=1) > 0 else 1
            for lst, val in ((self.means_, mean), (self.loadings_, P), (self.lambdas_, lam), (self.h0_, h0),
                             (self.v0_, v0), (self.nh_, nh), (self.nv_, nv),
                             (self.c_crit_, float(stats.chi2.ppf(1 - self.alpha, nh + nv)))):
                lst.append(val)
        self.h0_, self.v0_ = np.array(self.h0_), np.array(self.v0_)
        self.nh_, self.nv_, self.c_crit_ = np.array(self.nh_), np.array(self.nv_), np.array(self.c_crit_)
        return self

    def distances(self, X):
        """c / c_crit for every class (columns follow classes_); values < 1 mean accepted."""
        X = np.asarray(X, dtype=float)
        out = np.empty((X.shape[0], len(self.classes_)))
        for j in range(len(self.classes_)):
            h, v = _hv(X, self.means_[j], self.loadings_[j], self.lambdas_[j])
            c = self.nh_[j] * h / self.h0_[j] + self.nv_[j] * v / self.v0_[j]
            out[:, j] = c / self.c_crit_[j]
        return out

    def predict(self, X):
        d = self.distances(X)
        best = np.argmin(d, axis=1)
        labels = self.classes_[best].astype(object)
        labels[d[np.arange(len(d)), best] >= 1] = NOT_IDENTIFIED
        return labels.astype(str)


def _pca(X, k):
    mean = X.mean(axis=0)
    _, _, vt = np.linalg.svd(X - mean, full_matrices=False)
    P = vt[:k]
    lam = (((X - mean) @ P.T) ** 2).mean(axis=0)
    lam[lam == 0] = 1e-12
    return mean, P, lam


def _hv(X, mean, P, lam):
    Xc = X - mean
    T = Xc @ P.T
    return ((T ** 2) / lam).sum(axis=1), ((Xc - T @ P) ** 2).sum(axis=1) / X.shape[1]
