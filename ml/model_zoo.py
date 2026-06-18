"""Registry of candidate multiclass classifiers to compare."""
from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.preprocessing import LabelEncoder

from ml.config import RANDOM_STATE


class XGBWrapper(BaseEstimator, ClassifierMixin):
    """Module-level wrapper so joblib can pickle XGBClassifier with string labels."""

    def __init__(self, n_estimators=300, max_depth=5, learning_rate=0.05,
                 objective="multi:softprob", num_class=3, eval_metric="mlogloss",
                 random_state=42, n_jobs=-1):
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.learning_rate = learning_rate
        self.objective = objective
        self.num_class = num_class
        self.eval_metric = eval_metric
        self.random_state = random_state
        self.n_jobs = n_jobs

    def _make_xgb(self):
        from xgboost import XGBClassifier
        return XGBClassifier(
            n_estimators=self.n_estimators,
            max_depth=self.max_depth,
            learning_rate=self.learning_rate,
            objective=self.objective,
            num_class=self.num_class,
            eval_metric=self.eval_metric,
            random_state=self.random_state,
            n_jobs=self.n_jobs,
        )

    def fit(self, X, y):
        self._le = LabelEncoder()
        y_enc = self._le.fit_transform(y)
        self._xgb = self._make_xgb()
        self._xgb.fit(X, y_enc)
        self.classes_ = self._le.classes_
        return self

    def predict_proba(self, X):
        return self._xgb.predict_proba(X)

    def predict(self, X):
        return self._le.inverse_transform(self._xgb.predict(X))


def get_candidate_models() -> dict:
    from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression

    candidates = {
        "logistic_regression": LogisticRegression(
            max_iter=1000, C=0.5, random_state=RANDOM_STATE
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=500,
            max_depth=12,
            min_samples_leaf=20,
            max_features="sqrt",
            random_state=RANDOM_STATE,
            n_jobs=-1,
        ),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            max_iter=600,
            max_depth=6,
            learning_rate=0.03,
            l2_regularization=1.0,
            max_leaf_nodes=31,
            min_samples_leaf=25,
            early_stopping=True,
            validation_fraction=0.15,
            n_iter_no_change=20,
            random_state=RANDOM_STATE,
        ),
    }

    try:
        import xgboost  # noqa: F401
        candidates["xgboost"] = XGBWrapper(random_state=RANDOM_STATE)
    except ImportError:
        pass

    try:
        from lightgbm import LGBMClassifier
        candidates["lightgbm"] = LGBMClassifier(
            n_estimators=300, max_depth=6, learning_rate=0.05,
            objective="multiclass", num_class=3,
            random_state=RANDOM_STATE, verbosity=-1,
        )
    except ImportError:
        pass

    try:
        from catboost import CatBoostClassifier
        candidates["catboost"] = CatBoostClassifier(
            iterations=300, depth=6, learning_rate=0.05,
            loss_function="MultiClass", random_state=RANDOM_STATE, verbose=False,
        )
    except ImportError:
        pass

    return candidates
