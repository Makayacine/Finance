"""Weight the SA momentum flags into ISM series and write them in the FRBSF app's format.

Weights: Stats SA's basket weights for each leaf, one set per basket, price-updated month by
month (a fixed-quantity basket's expenditure shares move with relative prices) and lagged one
month, as in the FRBSF replication. They come from data/weights/sa_cpi_weights.csv
(code, basket_from YYYY-MM, weight). Without that file every leaf gets an equal base weight
and the output is marked as a placeholder.
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ism import ism_from_flags  # noqa: E402
from sa_categories import GROUPS, LEAVES  # noqa: E402
from sa_data import meta_and_levels  # noqa: E402
from sa_flags import OUT, VARIANTS, leaf_levels  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = ROOT / "data" / "weights" / "sa_cpi_weights.csv"


def base_weights() -> tuple[pd.DataFrame, str]:
    if WEIGHTS.exists():
        w = pd.read_csv(WEIGHTS, dtype={"code": str, "basket_from": str})
        return w, "Stats SA basket weights"
    w = pd.DataFrame({"code": list(LEAVES), "basket_from": "2008-01", "weight": 1.0})
    return w, "PLACEHOLDER equal weights"


def expenditure_shares(levels: pd.DataFrame, w: pd.DataFrame) -> pd.DataFrame:
    """Price-updated basket shares by month: w_i,b * I_i,t / I_i,link, link = month before b."""
    out = pd.DataFrame(index=levels.index, columns=levels.columns, dtype=float)
    starts = sorted(w.basket_from.unique())
    for j, b in enumerate(starts):
        b0 = pd.Timestamp(b + "-01")
        b1 = pd.Timestamp(starts[j + 1] + "-01") if j + 1 < len(starts) else None
        link = levels.index[levels.index < b0]
        link = link[-1] if len(link) else levels.index[0]
        wb = w[w.basket_from == b].set_index("code").weight.reindex(levels.columns)
        rel = levels.div(levels.loc[link])
        rows = levels.index[(levels.index >= b0) & ((levels.index < b1) if b1 is not None else True)]
        if j == 0:
            rows = levels.index[(levels.index < b1) if b1 is not None else slice(None)]
        out.loc[rows] = rel.loc[rows].mul(wb, axis=1)
    return out


def build(weights_override: pd.DataFrame | None = None) -> tuple[pd.DataFrame, str, pd.DataFrame]:
    levels = leaf_levels()
    w, source = (weights_override, "override") if weights_override is not None else base_weights()
    shares = expenditure_shares(levels, w).shift(1)      # t-1 shares, as in the US match
    _, all_levels = meta_and_levels("All urban areas")
    headline = all_levels["CPS00000"]
    cols = {"cpi_yoy": 100 * (headline / headline.shift(12) - 1)}
    for name in VARIANTS:
        fl = {s: pd.read_parquet(OUT / f"flags_{name}_{s}.parquet") for s in ("pos", "neg")}
        for g, members in GROUPS.items():
            members = sorted(members)
            live = _live_share(fl, shares, members)
            for k in (2, 3, 4):
                r = ism_from_flags(fl, shares, k=k, members=members)
                r = r[live.reindex(r.index) >= 0.9]   # start once 90% of the group has a reading
                cols[f"ismi_{g}_positive_{name}_k{k}"] = r.positive
                cols[f"ismi_{g}_negative_{name}_k{k}"] = r.negative
                cols[f"ismi_{g}_{name}_k{k}"] = r.ism
    return pd.DataFrame(cols), source, shares


def category_states(shares: pd.DataFrame, name: str = "ar1", k: int = 3) -> pd.DataFrame:
    """Long table: date, code, label, basket share, state (+1 positive run, -1 negative, 0)."""
    fl = {s: pd.read_parquet(OUT / f"flags_{name}_{s}.parquet") for s in ("pos", "neg")}
    live = fl["pos"].notna()
    state = (fl["pos"] >= k).astype(int) - (fl["neg"] >= k).astype(int)
    share = shares.where(live)
    share = share.div(share.sum(axis=1), axis=0)
    df = pd.DataFrame({"state": state.where(live).stack(), "share": share.stack()}).reset_index()
    df.columns = ["date", "code", "state", "share"]
    df["label"] = df.code.map(LEAVES)
    df["date"] = df.date.dt.strftime("%Y-%m")
    return df[["date", "code", "label", "share", "state"]]


def _live_share(fl, shares, members) -> pd.Series:
    w = shares[members]
    return w.where(fl["pos"][members].notna()).sum(axis=1) / w.sum(axis=1)


def main():
    out, source, shares = build()
    out.index.name = "date"
    res = out.dropna(subset=["ismi_headline_ar1_short_k3"]).copy()
    res.index = res.index.strftime("%Y-%m")
    res.round(4).to_csv(ROOT / "outputs" / "sa_ism_data.csv")
    st = category_states(shares)
    st[st.date >= res.index[0]].round(5).to_csv(ROOT / "outputs" / "sa_category_states.csv", index=False)
    live = pd.read_parquet(OUT / "flags_ar1_pos.parquet").iloc[-1].notna()
    pd.DataFrame([{"group": g, "n_categories": int(live[sorted(m)].sum())} for g, m in GROUPS.items()]
                 ).to_csv(ROOT / "outputs" / "sa_groups.csv", index=False)
    print("weights:", source, "| rows", len(res), res.index[0], "->", res.index[-1])
    print(res[["cpi_yoy", "ismi_headline_ar1_k3", "ismi_core_ar1_k3"]].tail(6).round(3).to_string())


if __name__ == "__main__":
    (ROOT / "outputs").mkdir(exist_ok=True)
    main()
