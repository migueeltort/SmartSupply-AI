"""All errors are forecast minus actual, on paired SKU-week totals."""

from collections.abc import Sequence
from math import fsum, isfinite, sqrt


def score(actual: Sequence[int], predicted: Sequence[float]) -> dict:
    if len(actual) != len(predicted):
        raise ValueError("Different panel sizes")
    if any(
        v is None or not isfinite(v) or v < 0
        for col in (actual, predicted)
        for v in col
    ):
        raise ValueError("Missing or invalid value on the scoring panel")
    errors = [p - y for p, y in zip(predicted, actual, strict=True)]
    count = len(errors)
    volume = sum(actual)
    absolute = fsum(map(abs, errors))
    return {
        "n": count,
        "volume": volume,
        "mae": absolute / count if count else None,
        "rmse": sqrt(fsum(e * e for e in errors) / count) if count else None,
        "wape": 100 * absolute / volume if volume else None,
        "bias": fsum(errors) / count if count else None,
    }
