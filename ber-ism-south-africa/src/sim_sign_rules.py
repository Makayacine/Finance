"""Which sign rule is fair? A no-momentum simulation.

Three made-up monthly inflation series with no momentum by construction:
- a smoothly moving price;
- a price that is flat most months and jumps at random times;
- a price that rises once a year, in July.

Each runs through the engine under three sign rules. A fair rule flags negative and positive
runs of three about equally often: roughly 1 in 8 months each for a smooth series, by chance.
Writes outputs/sign_rule_simulation.csv.
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ism import momentum_flags  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
T = 3000
IDX = pd.date_range("1800-01-01", periods=T, freq="MS")


def series(kind: str, rng) -> pd.Series:
    if kind == "smooth":                                  # AR(1) inflation, symmetric shocks
        x = np.zeros(T)
        for t in range(1, T):
            x[t] = 2 + 0.3 * (x[t - 1] - 2) + rng.normal(0, 1)
        return pd.Series(x, IDX)
    if kind == "stop-start":                              # flat 75% of months, random-size rises
        jump = rng.random(T) < 0.25
        return pd.Series(np.where(jump, rng.lognormal(1.5, 0.5, T), 0.0), IDX)
    x = np.zeros(T)                                        # one rise a year, in July
    july = IDX.month == 7
    x[july] = rng.normal(8, 2, july.sum())
    return pd.Series(x, IDX)


RULES = {
    "paper's rule": dict(),
    "flat months skipped": dict(skip_flat=True),
    "flat months skipped + median-centred (baseline)": dict(skip_flat=True, centre=True),
}


def main():
    rng = np.random.default_rng(7)
    rows = []
    for kind in ("smooth", "stop-start", "once a year"):
        s = series(kind, rng)
        for rule, kw in RULES.items():
            f = momentum_flags(s, window=122, p=1, k_max=4, seasonal=True, **kw).dropna()
            rows.append({"series": kind, "rule": rule,
                         "negative_run_pct": round(100 * (f.neg_run >= 3).mean(), 1),
                         "positive_run_pct": round(100 * (f.pos_run >= 3).mean(), 1)})
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "outputs" / "sign_rule_simulation.csv", index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
