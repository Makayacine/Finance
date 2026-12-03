"""In-sample forecast test for South Africa, after Table 1 of Lansing and Shapiro (2026).

y/y CPI inflation h months ahead on current y/y inflation, with and without the ISM (or its
positive and negative shares). Overlapping horizons, so standard errors are Newey-West with
h lags. The SA sample is short (the baseline ISM starts in mid-2018), so the five-year-window
variant, which starts in 2013, is reported alongside.
"""
from pathlib import Path

import pandas as pd
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[1]


def regress(d: pd.DataFrame, y: str, xs: list, h: int):
    df = pd.concat([d[y].shift(-h).rename("target"), d[xs]], axis=1).dropna()
    m = sm.OLS(df.target, sm.add_constant(df[xs])).fit(cov_type="HAC", cov_kwds={"maxlags": h})
    return m, len(df), df.index[0], df.index[-1]


def table(variant: str = "ar1", k: int = 3) -> pd.DataFrame:
    d = pd.read_csv(ROOT / "outputs" / "sa_ism_data.csv", index_col=0)
    ism, pos, neg = (f"ismi_headline_{variant}_k{k}", f"ismi_headline_positive_{variant}_k{k}",
                     f"ismi_headline_negative_{variant}_k{k}")
    d = d.rename(columns={ism: "ISM", pos: "S_pos", neg: "S_neg"})
    rows = []
    for h in (12, 24):
        sample = d.dropna(subset=["ISM"])
        for spec in (["cpi_yoy"], ["cpi_yoy", "S_pos", "S_neg"], ["cpi_yoy", "ISM"]):
            m, n, a, b = regress(sample, "cpi_yoy", spec, h)
            row = {"variant": variant, "h": h, "spec": " + ".join(spec), "n": n,
                   "sample": f"{a} to {b}", "adj_r2": round(m.rsquared_adj, 3)}
            for x in spec:
                row[f"b_{x}"] = round(m.params[x], 3)
                row[f"t_{x}"] = round(m.tvalues[x], 2)
            rows.append(row)
    return pd.DataFrame(rows)


def main():
    out = pd.concat([table("ar1"), table("ar1_short")], ignore_index=True)
    out.to_csv(ROOT / "outputs" / "sa_forecast_table.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(out.to_string(index=False))


if __name__ == "__main__":
    main()
