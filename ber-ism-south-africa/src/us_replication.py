"""Check the ISM engine against FRBSF's published US index (ism_data.csv).

Inputs: BEA's monthly flat file (NipaDataM.txt) and series register, and the FRBSF CSV, all in
data/raw. The engine settings that reproduce FRBSF exactly were found on the housing index,
whose four categories are unambiguous: log monthly inflation, OLS AR(p) over 121 + p months,
in-window residuals, nominal spending weights at t-1. FRBSF does not publish its category
lists; src/us_categories.py holds the best-fitting sets.
Writes outputs/us_replication_summary.csv.
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from ism import all_flags, ism_from_flags  # noqa: E402
from us_categories import us_categories  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BEA = ROOT / "data" / "raw" / "bea"


def load_bea() -> tuple[pd.DataFrame, dict]:
    """(date x series values, nominal code -> price code) for tables 2.4.4U and 2.4.5U."""
    reg = pd.read_csv(BEA / "SeriesRegister.txt")
    reg.columns = [c.lstrip("%") for c in reg.columns]
    line = {}
    for code, tl in zip(reg.SeriesCode, reg["TableId:LineNo"]):
        for part in str(tl).split("|"):
            t, ln = part.split(":")
            if t in ("U20404", "U20405") and int(ln) <= 368:
                line.setdefault(t, {}).setdefault(int(ln), code)
    price_of = {line["U20405"][ln]: line["U20404"].get(ln) for ln in line["U20405"]}
    want = set(price_of) | {v for v in price_of.values() if v}
    chunks = []
    for ch in pd.read_csv(BEA / "NipaDataM.txt", chunksize=500_000, dtype=str):
        ch.columns = [c.lstrip("%") for c in ch.columns]
        chunks.append(ch[ch.SeriesCode.isin(want)])
    m = pd.concat(chunks)
    m["Value"] = pd.to_numeric(m.Value.str.replace(",", ""), errors="coerce")
    m["date"] = pd.to_datetime(m.Period.str.replace("M", "-") + "-01")
    return m.pivot(index="date", columns="SeriesCode", values="Value"), price_of


def main():
    W, price_of = load_bea()
    pub = pd.read_csv(ROOT / "data" / "raw" / "frbsf" / "ism_data.csv", parse_dates=["date"])
    pub = pub.set_index("date")
    cats = us_categories()
    members = sorted(set().union(*cats.values()))
    prices = W[[price_of[c] for c in members]].set_axis(members, axis=1)
    prices = prices.where(prices > 0)
    weights = W[members].shift(1)
    rows = []
    for p in (1, 3, 12):
        fl = all_flags(prices, window=121 + p, p=p, k_max=4)
        for series, mem in cats.items():
            for k in (2, 3, 4):
                ours = ism_from_flags(fl, weights, k=k, members=mem)
                for part, col in (("positive", f"ismi_{series}_positive_ar{p}_k{k}"),
                                  ("negative", f"ismi_{series}_negative_ar{p}_k{k}"),
                                  ("ism", f"ismi_{series}_ar{p}_k{k}")):
                    j = pd.concat([ours[part], pub[col]], axis=1, join="inner").dropna()
                    d = (j.iloc[:, 0] - j.iloc[:, 1]).abs()
                    rows.append({"series": series, "ar": p, "k": k, "part": part,
                                 "months": len(j), "exact_share": round(float((d <= 0.0006).mean()), 3),
                                 "corr": round(float(np.corrcoef(j.iloc[:, 0], j.iloc[:, 1])[0, 1]), 4),
                                 "mean_abs_diff": round(float(d.mean()), 4)})
        print(f"AR({p}) done", flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "outputs" / "us_replication_summary.csv", index=False)
    view = out[(out.part == "ism") & (out.k == 3)].pivot(index="series", columns="ar",
                                                          values=["exact_share", "corr"])
    print(view.to_string())


if __name__ == "__main__":
    main()
