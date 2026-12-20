"""Fixed inner search and one common fit ledger for development only."""

from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

from smartsupply.data.snapshots import write_json

from .backtesting import weekly_labels
from .baselines import MODELS
from .features import FEATURES
from .metrics import score
from .ml_models import PARAMS, fit_predict
from .series import ORIGINS, Panel, calendar_values, history_through
from .supervised import INNER, WEEK, Fold

LIMIT = 46
GRID = {
    "Ridge": ({}, {"alpha": 1.0}, {"alpha": 100.0}),
    "XGBoost": ({}, {"max_depth": 3}, {"min_child_weight": 30}),
}
REMOVALS = (("max_28",), ("month_sin", "month_cos"))


@dataclass(frozen=True)
class Spec:
    family: str
    variant: int
    removed: tuple[str, ...] = ()

    @property
    def columns(self) -> tuple[str, ...]:
        return tuple(k for k in FEATURES if k not in self.removed)

    @property
    def params(self) -> dict:
        return {**PARAMS[self.family], **GRID[self.family][self.variant]}

    def config(self) -> dict:
        return {
            "family": self.family,
            "parameters": self.params,
            "features": list(self.columns),
        }


@dataclass
class Ledger:
    path: Path
    fits: list[dict] = field(default_factory=list)

    def issue(self, spec: Spec, fold: Fold, base: np.ndarray) -> np.ndarray:
        if len(self.fits) >= LIMIT:
            raise ValueError("Development budget exhausted")
        fold.validate()
        record = {
            **spec.config(),
            "origin": fold.origin.isoformat(),
            "rows": len(fold.train),
            "label_end": fold.train.target_end.max().isoformat(),
            "excluded": list(fold.excluded_weeks),
            "status": "started",
        }
        if spec.family == "XGBoost":
            record["base_score"] = float(fold.train.actual_units.mean())
        self.fits.append(record)
        write_json(self.path, {"fits": self.fits})
        out = fit_predict(
            fold, base, (spec.family,), columns=spec.columns, overrides=spec.params
        )[spec.family]
        record.update(
            status="complete",
            clipped=out.clipped,
            fallback=int(out.fallback.sum()),
            train_seconds=out.fit_seconds,
            predict_seconds=out.predict_seconds,
        )
        write_json(self.path, {"fits": self.fits})
        return out.values


def baseline(panel: Panel, fold: Fold) -> np.ndarray:
    events = history_through(panel, fold.origin)
    return np.array(
        [
            MODELS["MA28"](tuple(calendar_values(events[k], fold.origin)))
            for k in fold.current.product_id
        ]
    )


def choose_features(best: Spec, scores: dict[Spec, dict]) -> Spec:
    ref = scores[best]
    qualified = [
        s
        for s, v in scores.items()
        if s.removed
        and v["mae"] < ref["mae"]
        and v["mae"] <= 0.995 * ref["mae"]
        and v["rmse"] <= ref["rmse"]
    ]
    return min(
        qualified, key=lambda s: (scores[s]["mae"], len(s.columns)), default=best
    )


def tune(panel: Panel, inner: list[Fold], ledger: Ledger) -> dict[str, Spec]:
    if tuple(f.origin for f in inner) != INNER or INNER[-1] + WEEK > ORIGINS[0]:
        raise ValueError("Expected the three closed historical folds")
    bases = [baseline(panel, f) for f in inner]
    scores: dict[Spec, dict] = {}
    trials = []

    def trial(spec: Spec) -> None:
        actual = []
        predicted = []
        weeks = {}
        for fold, base in zip(inner, bases, strict=True):
            values = ledger.issue(spec, fold, base).tolist()
            labels, gaps = weekly_labels(panel, fold.origin)
            if gaps:
                raise ValueError("Incomplete inner week")
            y = [labels[k] for k in fold.current.product_id]
            weeks[fold.origin.isoformat()] = score(y, values)
            actual.extend(y)
            predicted.extend(values)
        scores[spec] = score(actual, predicted)
        trials.append({**spec.config(), "weeks": weeks, "pooled": scores[spec]})

    for family, grid in GRID.items():
        for i in range(len(grid)):
            trial(Spec(family, i))
    locked = {}
    for family in GRID:
        options = {
            s: v for s, v in scores.items() if s.family == family and not s.removed
        }
        best = min(
            options, key=lambda s: (options[s]["mae"], options[s]["rmse"], s.variant)
        )
        for removed in REMOVALS:
            trial(replace(best, removed=removed))
        locked[family] = choose_features(
            best, {s: v for s, v in scores.items() if s.family == family}
        )
    write_json(
        ledger.path.with_name("search.json"),
        {"trials": trials, "locked": {k: s.config() for k, s in locked.items()}},
    )
    return locked
