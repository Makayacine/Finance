"""Build the two-page client brief: fill src/template_brief.html from the outputs, print to PDF.

Every data-dependent number in the text is computed here from outputs/*.csv. The narrative was written for the
September 2026 data; the assertions below fail loudly if a data update breaks its premises.
Run from anywhere: python src/build_brief.py  (needs Microsoft Edge for the PDF).
"""
from datetime import date
from pathlib import Path
from string import Template
import subprocess
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from sa_build import WEIGHTS  # noqa: E402
from sa_flags import leaf_levels  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "brief"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def pct(x, signed=True, dp=0):
    v = round(100 * x, dp) + 0.0            # + 0.0 turns -0.0 into 0.0
    s = f"{v:.{dp}f}%"
    return (f"+{s}" if v > 0 else s.replace("-", "\u2212")) if signed else s


def month(ts, fmt="%B %Y"):
    return pd.Timestamp(ts + "-01" if isinstance(ts, str) else ts).strftime(fmt)


def contributions(t: str) -> pd.Series:
    """Each category's contribution to y/y CPI inflation at month t, percentage points."""
    lv = leaf_levels()
    w = pd.read_csv(WEIGHTS, dtype={"code": str, "basket_from": str})
    latest_basket = w.basket_from.max()
    w = w[w.basket_from == latest_basket].set_index("code").weight
    t = pd.Timestamp(t + "-01")
    t12 = t - pd.DateOffset(months=12)
    link = pd.Timestamp(latest_basket + "-01") - pd.DateOffset(months=1)
    assert t12 >= link, "contributions use the latest basket, so t-12 must fall inside it"
    sh = w * lv.loc[t12, w.index] / lv.loc[link, w.index]
    sh = sh / sh.sum()
    return 100 * sh * (lv.loc[t, w.index] / lv.loc[t12, w.index] - 1)


FRIENDLY = {"11100": "restaurants", "01110": "cereals", "07221": "fuel", "04500": "electricity",
            "04400": "municipal tariffs", "12200": "bank charges", "03100": "clothing",
            "04101": "house rentals", "04201": "owners' equivalent rent on houses",
            "09400": "recreation services", "05600": "household maintenance",
            "08100": "phones and computers", "06200": "health services", "01170": "vegetables",
            "07101": "new vehicles", "02130": "beer", "07300": "transport fares",
            "13900": "other services", "01130": "fish"}


def listing(codes) -> str:
    names = [FRIENDLY.get(c, c) for c in codes]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def positive(states: pd.DataFrame, m: str) -> pd.Series:
    """Basket shares of the categories in positive momentum in month m, largest first."""
    x = states[(states.date == m) & (states.state == 1)].set_index("code").share
    return x.sort_values(ascending=False)


def values() -> dict:
    d = pd.read_csv(ROOT / "outputs" / "sa_ism_data.csv", index_col=0)
    ism = d.ismi_headline_ar1_k3.dropna()
    pos, neg = d.ismi_headline_positive_ar1_k3, d.ismi_headline_negative_ar1_k3
    latest = ism.index[-1]
    yr = latest[:4]
    st = pd.read_csv(ROOT / "outputs" / "sa_category_states.csv", dtype={"code": str})

    n_words = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}

    # The 2026 spell of positive readings, and how it compares with earlier spells
    sign = (ism > 0).astype(int)
    spell_id = (sign != sign.shift()).cumsum()
    spells = [(g.index[0], g.index[-1], len(g)) for _, g in ism.groupby(spell_id) if (g > 0).all()]
    this = [s for s in spells if s[0] >= f"{yr}-01"]
    assert len(this) == 1 and this[0][2] in n_words, "story describes one positive spell this year"
    s0, s1, s_len = this[0]
    longer = [s for s in spells if s[0] < s0 and s[2] >= s_len]
    assert longer, "story says an earlier spell was at least as long"
    prior_spell_year = longer[-1][0][:4]
    spell = ism.loc[s0:s1]
    peak_m = spell.idxmax()
    assert ism.loc[f"{yr}-01":].idxmax() == peak_m, "story calls the spell's peak this year's high"
    breadth_m = pos.loc[s0:s1].idxmax()
    assert breadth_m < peak_m, "story says breadth peaked before net momentum"
    wider = pos.loc[:breadth_m].dropna().iloc[:-1]
    prior_breadth_m = wider[wider >= pos[breadth_m]].index[-1]
    a, b = positive(st, breadth_m), positive(st, peak_m)
    first_only = [c for c in a.index if c not in b.index][:2]
    joined = [c for c in b.index if c not in a.index][:1]
    housing = ["04101", "04102", "04103", "04201", "04202", "04203"]
    housing_pts = 100 * b.reindex(housing).fillna(0).sum()

    # Latest month: back below zero, which goods drag it down, what is still positive
    assert ism[latest] < 0, "story says the index has turned negative"
    assert abs(round(100 * pos[latest], 1) - round(100 * neg[latest], 1) - round(100 * ism[latest], 1)) < 0.05, \
        "the KPI tiles must subtract after rounding"
    last_neg = ism.loc[:latest].iloc[:-1]
    last_neg_m = last_neg[last_neg < 0].index[-1]
    from sa_categories import GOODS
    neg_now = st[(st.date == latest) & (st.state == -1)].set_index("code").share.sort_values(ascending=False)
    neg_goods = [c for c in neg_now.index if c in GOODS][:2]
    still_all = positive(st, latest)
    assert len(still_all) in n_words, "story calls the positive list short"

    # CPI spike: trough before the CPI peak, and the peak
    cpi = d.cpi_yoy.loc[f"{yr}-01":]
    spike_m = cpi.idxmax()
    base_m = cpi.loc[:spike_m].idxmin()
    c = contributions(spike_m) - contributions(base_m)
    assert c.idxmax() == "07221", "story says fuel drove the CPI rise"

    fc = pd.read_csv(ROOT / "outputs" / "sa_forecast_table.csv")
    tests = fc[fc.spec == "cpi_yoy + ISM"]
    clear = tests[tests.t_ISM.abs() > 2]
    assert len(tests) == 4 and len(clear) == 1 and (clear.variant.iloc[0], clear.h.iloc[0]) == ("ar1_short", 24) \
        and clear.b_ISM.iloc[0] > 0, "story says one clear, positive link in four tests: five-year window, 24 months"
    f = clear.iloc[0]
    us = pd.read_csv(ROOT / "outputs" / "us_replication_summary.csv")
    u = us[(us.series == "headline") & (us.ar == 1) & (us.k == 3) & (us.part == "ism")].iloc[0]
    corr = lambda v: f"{d[f'ismi_headline_{v}_k3'].corr(d.ismi_headline_ar1_k3):.2f}"  # noqa: E731

    baskets = sorted(pd.read_csv(WEIGHTS, dtype={"basket_from": str}).basket_from.unique())
    if len(baskets) == 1:
        weights_note = (f"Stats SA's {baskets[0][:4]} basket, valued at each month's prices and "
                        "lagged one month; earlier years use the same basket.")
    else:
        years = ", ".join(b[:4] for b in baskets[:-1]) + f" and {baskets[-1][:4]}"
        weights_note = (f"Stats SA's baskets in force ({years}), valued at each month's prices "
                        "and lagged one month.")

    return {
        "issue_month": date.today().strftime("%B %Y"),
        "headline": "A fuel shock that spread, then faded",
        "standfirst": (f"Fuel prices lifted headline CPI inflation from {d.cpi_yoy[base_m]:.1f}% in "
                       f"{month(base_m, '%B')} to {d.cpi_yoy[spike_m]:.1f}% in {month(spike_m, '%B')}. "
                       f"Our momentum index shows the pressure spread beyond fuel: from {month(s0, '%B')} "
                       f"to {month(s1, '%B')} more of the CPI basket was in positive momentum than in "
                       f"negative, the longest such run since the {prior_spell_year} inflation surge. "
                       f"By {month(latest, '%B')} the index had turned negative again."),
        "spell_start": month(s0, "%B"), "spell_end": month(s1, "%B"), "spell_len": n_words[s_len],
        "breadth_month": month(breadth_m, "%B"), "breadth_long": month(breadth_m),
        "pos_breadth": pct(pos[breadth_m], False), "neg_breadth": pct(neg[breadth_m], False),
        "prior_breadth_long": month(prior_breadth_m),
        "peak_month": month(peak_m, "%B"), "next_month": month(peak_m, "%B"),
        "housing_pts": f"{housing_pts:.0f}",
        "first_only": listing(first_only), "joined": listing(joined),
        "first_cap": listing(first_only)[:1].upper() + listing(first_only)[1:],
        "peak_year": yr, "pos_peak": pct(pos[peak_m], False),
        "last_neg_month": month(last_neg_m, "%B"), "neg_goods": listing(neg_goods),
        "still_positive": listing(still_all.index[:2]), "n_still": n_words[len(still_all)],
        "corr_ar3": corr("ar3"), "corr_ar12": corr("ar12"),
        "latest_long": month(latest), "latest_short": month(latest, "%b %Y"),
        "latest_month": month(latest, "%B"),
        "ism_latest": pct(ism[latest], dp=1), "pos_latest": pct(pos[latest], False, 1),
        "neg_latest": pct(neg[latest], False, 1), "cpi_latest": f"{d.cpi_yoy[latest]:.1f}%",
        "peak": pct(ism[peak_m], dp=1), "peak_short": month(peak_m, "%b"), "peak_long": month(peak_m),
        "base_short": month(base_m, "%B"), "spike_short": month(spike_m, "%B"),
        "cpi_rise": f"{d.cpi_yoy[spike_m] - d.cpi_yoy[base_m]:.1f}",
        "fuel_pp": f"{c['07221']:.1f}", "fares_pp": f"{c['07300']:.1f}",
        "goods_latest": pct(d.ismi_goods_ar1_k3[latest]),
        "services_latest": pct(d.ismi_services_ar1_k3[latest]),
        "admin_latest": pct(d.ismi_administered_ar1_k3[latest]),
        "housing_latest": pct(d.ismi_housing_ar1_k3[latest]),
        "n_cats": int(st[st.date == latest].shape[0]),
        "start_short": month(ism.index[0], "%b %Y"), "start_long": month(ism.index[0]),
        "short_start_long": month(d.ismi_headline_ar1_short_k3.dropna().index[0]),
        "coef24": f"{f.b_ISM / 10:.1f}", "t24": f"{f.t_ISM:.1f}",
        "data_span": f"January 2008 to {month(latest)}",
        "weights_note": weights_note,
        "us_corr": f"{u['corr']:.3f}", "us_months": int(u["months"]),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    v = values()
    html = Template((ROOT / "src" / "template_brief.html").read_text(encoding="utf-8")).substitute(v)
    page = OUT / "sa_ism_brief.html"
    page.write_text(html, encoding="utf-8")
    pdf = OUT / "sa_ism_brief.pdf"
    fresh = OUT / "sa_ism_brief.new.pdf"
    fresh.unlink(missing_ok=True)
    # Edge exits cleanly without writing when the target is open elsewhere, so print to a new
    # file first, then swap it in. A private profile keeps the run apart from other Edge windows.
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--user-data-dir={OUT / '.edge-profile'}", "--virtual-time-budget=5000",
                    f"--print-to-pdf={fresh}", page.as_uri()],
                   check=True, capture_output=True, timeout=120)
    if not fresh.exists():
        raise RuntimeError("Edge did not write the PDF")
    try:
        fresh.replace(pdf)
    except PermissionError:
        raise RuntimeError(f"{pdf.name} is open in another program; close it and re-run. "
                           f"The updated brief is in {fresh.name} meanwhile.") from None
    print("wrote", pdf)
    for k in ("headline", "standfirst", "ism_latest", "peak", "peak_long", "breadth_long",
              "pos_breadth", "neg_breadth", "prior_breadth_long", "housing_pts", "pos_peak", "first_cap",
              "joined", "neg_goods", "still_positive", "n_still", "cpi_rise", "fuel_pp", "fares_pp",
              "coef24", "t24", "us_corr", "corr_ar3", "corr_ar12"):
        print(f"  {k}: {v[k]}")


if __name__ == "__main__":
    main()
