"""Momentum run lengths for every South African CPI leaf, for each model variant.

Window lengths follow the FRBSF replication: 121 regression months plus p lags for the
monthly categories; the periodic categories (quarterly rents, annual school fees) get the
same ten-year span counted in pricing rounds. `short=True` halves the span to five years,
which starts the index in 2013 instead of 2018.
"""
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ism import momentum_flags, monthly_inflation, periodic_flags  # noqa: E402
from sa_categories import LEAVES, PERIODIC  # noqa: E402
from sa_data import meta_and_levels  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "data" / "processed"


def leaf_levels() -> pd.DataFrame:
    _, levels = meta_and_levels("All urban areas")
    return levels[["CPS" + c for c in LEAVES]].rename(columns=lambda c: c[3:])


def flags(levels: pd.DataFrame, p: int, seasonal: bool = True, short: bool = False,
          sa_rule: bool = True, k_max: int = 4) -> dict:
    """`sa_rule` switches on the two SA sign adjustments together: flat months carry no sign,
    and shocks are measured against the window's median shock (see ism.momentum_flags)."""
    span = 60 if short else 120
    pi = monthly_inflation(levels)
    pos, neg = {}, {}
    for c in levels.columns:
        if c in PERIODIC:
            per_year = len(PERIODIC[c])
            f = periodic_flags(levels[c], PERIODIC[c], span * per_year // 12 + 1, 1, k_max,
                               centre=sa_rule)
        else:
            f = momentum_flags(pi[c], span + 1 + p, p, k_max, seasonal,
                               skip_flat=sa_rule, centre=sa_rule)
        pos[c], neg[c] = f.pos_run, f.neg_run
    return {"pos": pd.DataFrame(pos), "neg": pd.DataFrame(neg)}


# Baseline: AR(1), month-of-year dummies, the SA sign rule, ten-year window.
# The others change one choice at a time, for the robustness chart. "flatsigned" is the
# paper's own sign rule: every month's OLS residual, signed against zero.
VARIANTS = {f"ar{p}": dict(p=p) for p in (1, 3, 12)}
VARIANTS |= {"ar1_noseas": dict(p=1, seasonal=False), "ar1_short": dict(p=1, short=True),
             "ar1_flatsigned": dict(p=1, sa_rule=False)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    lv = leaf_levels()
    for name, kw in VARIANTS.items():
        f = flags(lv, **kw)
        for side in ("pos", "neg"):
            f[side].to_parquet(OUT / f"flags_{name}_{side}.parquet")
        print(name, "first reading", f["pos"].dropna(how="all").index.min().date(),
              "categories", f["pos"].notna().any().sum(), flush=True)


if __name__ == "__main__":
    main()
