"""Small deterministic fixtures for weekly lost-sales review and audit."""

import csv
import json
from dataclasses import replace
from datetime import date
from io import StringIO
from pathlib import Path

import pytest

from smartsupply.forecasting.series import DAY, ORIGINS, Panel
from smartsupply.inventory.charts import draw
from smartsupply.inventory.policy import (
    BASE,
    SCENARIOS,
    Scenario,
    buffer,
    eoq,
    position,
    recommend,
    reorder_point,
)
from smartsupply.inventory.signals import WEEK, at_close, signal
from smartsupply.inventory.simulation import Ledger, Totals, frontier
from smartsupply.inventory.study import advice, compare, read, verify

FIRST = ORIGINS[0]
X = signal((1,) * 140, FIRST, set())


def example() -> Panel:
    panel = {
        FIRST + i * DAY: {"A": 1, "C": 1 if i % 16 == 0 else 0} for i in range(-90, 57)
    }
    panel[FIRST + WEEK]["NEW"] = 4
    return panel


def test_reorder_position_eoq_and_pack_rounding() -> None:
    assert position(4, 8, 2) == 10
    assert eoq(1000, 10, 2) == 100
    assert reorder_point(X, BASE, 0.9) == 7
    a = recommend("MA28", X, 8, SCENARIOS["pack6"])
    assert (a.quantity, a.target) == (6, 14)
    assert recommend("MA28", X, 15, BASE).quantity == 0
    assert recommend("MA28", X, 8, BASE).quantity == 6
    assert recommend("MA28", X, 7, SCENARIOS["lead2"]).quantity == 14
    assert recommend("Fixed", X, 1000, BASE).quantity == 7
    assert recommend("LastWeek", X, 0, BASE).quantity == 14
    assert recommend("Buffered", X, 0, BASE).safety == 0


@pytest.mark.parametrize(
    "kw",
    [
        {"lead_time": 0},
        {"lead_time": 4},
        {"pack": 0},
        {"service_level": 1},
        {"service_level": 0},
        {"initial_weeks": -1},
        {"holding_cost": float("nan")},
        {"ordering_cost": -1},
        {"shortage_cost": 0},
        {"unit_purchase_cost": -2},
    ],
)
def test_bad_scenario(kw: dict) -> None:
    with pytest.raises(ValueError):
        Scenario(**kw)


def test_invalid_state_and_provider() -> None:
    with pytest.raises(ValueError):
        eoq(1, 1, 0)
    with pytest.raises(ValueError):
        Ledger(2, [1]).advance(X, -1, "Fixed", BASE)
    with pytest.raises(ValueError):
        Ledger(2, [1, 0]).advance(X, 0, "Fixed", BASE)
    with pytest.raises(ValueError):
        signal((1,), FIRST, set(), lambda _: float("nan"))
    with pytest.raises(ValueError):
        advice("A", FIRST, X, BASE, "MA28", 2, 4)
    with pytest.raises(ValueError):
        recommend("bad", X, 4, BASE)
    with pytest.raises(ValueError):
        position(3.2, 0)


def test_uncertainty_uses_whole_blocks_and_excludes_gaps() -> None:
    hist = (1,) * 7 + (2,) * 7 + (4,) * 7
    x = signal(hist, FIRST, set(), lambda h: 7 * h[-1])
    assert x.forecast == 28 and x.errors[1] == (7, 14) and x.errors[2] == (28,)
    g = signal(hist, FIRST, {FIRST})
    assert len(g.errors[1]) == 1 and not g.errors[2]
    assert buffer(tuple(range(20)), 0.9, 100) == (18, False)
    assert buffer((2, 50000), 0.9, 28) == (50000, True)
    assert buffer((0,) * 12, 0.95, 21) == (21, True)
    assert buffer((-3,) * 20, 0.9, 100) == (0, False)
    assert recommend("Buffered", x, 0, BASE).fallback
    assert recommend("CostRatio", X, 0, BASE).quantity == 14


def test_delayed_receipts_cycle_and_terminal_balance() -> None:
    s = SCENARIOS["lead2"]
    state = Ledger(2, [0, 0])
    t = Totals()
    rows = []
    for i, d in enumerate((5, 1, 6, 9, 0)):
        r = state.advance(X, d, "Fixed", s)
        rows.append(r)
        t.add(r, i == 0, i == 4)
    assert [r.receipt for r in rows] == [0, 0, 7, 7, 7]
    assert [r.lost for r in rows] == [3, 1, 0, 1, 0]
    assert [r.closing for r in rows] == [0, 0, 1, 0, 7]
    m = t.metrics(s)
    assert (m["ordered"], m["terminal"], m["outstanding"]) == (35, 7, 14)
    assert m["cycle_service"] == 0.5
    assert m["fill_rate"] == 16 / 21
    assert m["total_cost"] == 36.6
    assert m["zero_closes"] == 3 and m["shortage_weeks"] == 3
    assert m["mean_stock"] == 1.6 and m["max_available"] == 8
    assert t.metrics(replace(s, unit_purchase_cost=2))["total_cost"] == 106.6


def test_zero_demand_and_exact_exhaustion() -> None:
    state = Ledger(0, [0])
    none = signal((0,), FIRST, set())
    t = Totals()
    t.add(state.advance(none, 0, "MA28", BASE), True, True)
    m = t.metrics(BASE)
    assert m["cycle_service"] is None and m["fill_rate"] is None
    assert m["total_cost"] == 0 and m["shortage_weeks"] == 0
    exact = Ledger(5, [0]).advance(none, 5, "MA28", BASE)
    assert exact.closing == exact.lost == 0
    assert not frontier({"none": m})


def test_future_mutation_does_not_change_opening_decisions() -> None:
    original = example()
    changed = example()
    changed[FIRST + DAY] = {"A": 99999, "C": 99, "future": 800}
    changed[ORIGINS[-1] + WEEK + DAY] = {"A": 10**8}
    assert at_close(original, "A", FIRST) == at_close(changed, "A", FIRST)
    with pytest.raises(ValueError):
        at_close(changed, "future", FIRST)
    with pytest.raises(ValueError):
        at_close(changed, "A", ORIGINS[-1] + WEEK)

    def orders(panel: Panel) -> list:
        out = StringIO()
        compare(panel, out, {"base": BASE})
        return [
            (r["product_id"], r["policy"], r["order"], r["buffer"])
            for r in csv.DictReader(StringIO(out.getvalue()))
            if r["origin"] == str(FIRST)
        ]

    assert orders(original) == orders(changed)
    assert at_close(original, "A", FIRST + WEEK) != at_close(changed, "A", FIRST + WEEK)


def test_recommendation_schedule_includes_pending_units() -> None:
    result = advice("A", FIRST, X, SCENARIOS["lead2"], "MA28", 2, 8)
    assert result["recommended_order_quantity"] == 11
    assert result["arrival_date"] == "2011-09-30"
    assert result["inventory_position"] == 10
    assert advice("A", FIRST, X, BASE, "MA28", 20, 0)["arrival_date"] is None


def test_paired_eligibility_frontier_reproduction_and_isolation(tmp_path: Path) -> None:
    verify()
    panel = example()
    a, b = StringIO(), StringIO()
    r = compare(panel, a)
    assert r == compare(panel, b, dict(reversed(list(SCENARIOS.items()))))
    assert a.getvalue() == b.getvalue()
    assert r["weeks"][0]["debut_units"] == 4
    base = r["scenarios"]["base"]
    assert compare(panel, StringIO(), {"base": BASE})["scenarios"]["base"] == base
    for v in r["scenarios"].values():
        scores = v["scores"].values()
        assert {m["cases"] for m in scores} == {23}
        assert len({(m["requested"], m["initial"]) for m in scores}) == 1
    assert r["segments"]["abc/entrant"]["MA28"]["cases"] == 7
    assert len(draw(tmp_path, r)) == 12
    images = {p: p.read_bytes() for p in tmp_path.glob("*.svg")}
    draw(tmp_path, r)
    assert all(p.read_bytes() == old for p, old in images.items())
    panel.pop(FIRST + DAY)
    with pytest.raises(ValueError, match="Incomplete"):
        compare(panel, StringIO())


def test_cost_service_dominance() -> None:
    assert frontier(
        {
            "a": {"total_cost": 1, "fill_rate": 0.5},
            "b": {"total_cost": 1, "fill_rate": 0.6},
            "c": {"total_cost": 2, "fill_rate": 0.7},
            "d": {"total_cost": 3, "fill_rate": 0.7},
        }
    ) == ["b", "c"]


def test_reject_modified_aggregates(tmp_path: Path) -> None:
    folder = tmp_path / "inventory"
    folder.mkdir()
    (folder / "results.json").write_text("{}")
    (folder / "checksums.json").write_text(json.dumps({"results": "bad"}))
    with pytest.raises(ValueError, match="checksum"):
        read(tmp_path)


def test_saved_runs_reject_changed_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from smartsupply.inventory import study

    monkeypatch.setattr(study, "load", lambda _: example())
    result = study.run(tmp_path)
    assert read(tmp_path) == result == study.run(tmp_path)
    ledger = tmp_path / "inventory/ledger.csv"
    ledger.write_text("changed")
    with pytest.raises(ValueError, match="integrity"):
        read(tmp_path)
    with pytest.raises(ValueError, match="differs"):
        study.run(tmp_path)
    assert ledger.read_text() == "changed"


def test_recommend_cli_restricts_prefix(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from smartsupply.inventory import __main__ as cli

    def load_prefix(root: Path, stop: date) -> Panel:
        assert stop == FIRST + DAY
        return example()

    monkeypatch.setattr(cli, "load", load_prefix)
    monkeypatch.setattr(
        "sys.argv",
        [
            "inventory",
            "recommend",
            "--product",
            "A",
            "--origin",
            str(FIRST),
            "--on-hand",
            "3",
        ],
    )
    cli.main()
    r = json.loads(capsys.readouterr().out)
    assert r["inventory_position"] == 3 and r["forecast_units"] == 7
    monkeypatch.setattr(
        "sys.argv",
        [
            "inventory",
            "recommend",
            "--product",
            "NEW",
            "--origin",
            str(FIRST),
            "--on-hand",
            "3",
        ],
    )
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 2
