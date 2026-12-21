"""Simulate inventory or inspect a recommendation for an eligible weekly origin."""

import argparse
import json
from datetime import date
from pathlib import Path

from smartsupply.data.snapshots import write_json
from smartsupply.forecasting.series import DAY, ORIGINS, load

from .policy import POLICIES, SCENARIOS
from .protocol import protocol
from .signals import at_close
from .study import SPEC, advice, read, run, verify


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="action", required=True)
    for name, help_text in (
        ("protocol", "Show locked retrospective design"),
        ("scenarios", "List simulated parameters"),
        ("simulate", "Run all paired scenarios against local daily-v2"),
        ("compare", "Show cost and service frontiers across scenarios"),
        ("report", "Publish verified local aggregates and draw SVGs"),
        ("charts", "Redraw from public aggregates without sales data"),
    ):
        cmd.add_parser(name, help=help_text)
    results = cmd.add_parser("results", help="Show one scenario's metrics")
    rec = cmd.add_parser("recommend", help="Use post-receipt stock at a review")
    for p in (results, rec):
        p.add_argument("--scenario", choices=SCENARIOS, default="base")
    rec.add_argument("--product", required=True)
    rec.add_argument(
        "--origin", type=date.fromisoformat, choices=ORIGINS, required=True
    )
    rec.add_argument("--policy", choices=POLICIES, default="Buffered")
    rec.add_argument("--on-hand", type=int, required=True, help="After due receipts")
    rec.add_argument(
        "--on-order", type=int, default=0, help="Outstanding after receipts"
    )
    args = parser.parse_args()
    root = Path("data")
    try:
        verify()
        match args.action:
            case "protocol":
                out = protocol()
            case "scenarios":
                out = protocol()["scenarios"]
            case "recommend":
                panel = load(root, args.origin + DAY)
                x = at_close(panel, args.product, args.origin)
                out = advice(
                    args.product,
                    args.origin,
                    x,
                    SCENARIOS[args.scenario],
                    args.policy,
                    args.on_hand,
                    args.on_order,
                )
            case "simulate":
                result = run(root)
                out = {
                    "ledger_sha256": result["ledger_sha256"],
                    "path": "data/inventory",
                }
            case "compare":
                out = {
                    k: {
                        p: {
                            "SCU": v["total_cost"],
                            "fill": v["fill_rate"],
                            "efficient": p in r["frontier"],
                        }
                        for p, v in r["scores"].items()
                    }
                    for k, r in read(root)["scenarios"].items()
                }
            case "results":
                out = read(root)["scenarios"][args.scenario]
            case "report" | "charts":
                from .charts import draw

                folder = SPEC.parent
                path = folder / "results.json"
                if args.action == "report":
                    result = read(root)
                    if path.exists() and json.loads(path.read_text()) != result:
                        raise ValueError(
                            "Published results differ. Review before replacing."
                        )
                    write_json(path, result)
                out = {"charts": draw(folder, json.loads(path.read_text()))}
        print(json.dumps(out, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
