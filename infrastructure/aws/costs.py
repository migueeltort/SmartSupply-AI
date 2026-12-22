"""Planning envelopes in USD, not quotes. See docs/aws.md for assumptions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    hourly: float
    monthly: float
    allowance: int = 0


SCENARIOS = {
    "EC2": Scenario(0.022 + 0.005, 20 * 0.10 + 2 * 0.10 + 0.30),
    "Lightsail": Scenario(12 / 730, 0, 3000),
    "ECS": Scenario(
        0.5 * 0.05 + 0.006 + 0.025 + 0.03 + 0.01 + 3 * 0.005,
        20 * 0.15 + 2 * 0.10 + 1,
    ),
}


def estimate(name: str, hours: int, outbound_gb: int) -> float:
    """One billing month. Assume resources removed at the end of the run."""
    if hours not in range(1, 731) or outbound_gb < 0:
        raise ValueError("Check hours and traffic")
    plan = SCENARIOS[name]
    return (
        plan.hourly * hours
        + plan.monthly * hours / 730
        + max(0, outbound_gb - plan.allowance) * 0.10
    )


if __name__ == "__main__":
    for key in SCENARIOS:
        for gb in (2, 200):
            print(key, gb, [round(estimate(key, h, gb), 2) for h in (24, 168, 730)])
