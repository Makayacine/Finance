"""Inflation Shock Momentum (ISM) index, after Lansing and Shapiro (2026), FRBSF WP 2026-10.

For each category i and each month t:
  1. Fit an AR(p) by OLS to the category's monthly inflation over the window that ends in t.
  2. M+_{i,t} = 1 if that window's last k residuals are all > 0; M-_{i,t} = 1 if all < 0.
  3. S+_t = sum_i w_{i,t} M+_{i,t}, S-_t = sum_i w_{i,t} M-_{i,t}, with w the expenditure shares.
  4. ISM_t = S+_t - S-_t.

The same engine serves the US check and the South African build. `seasonal=True` adds
eleven month-of-year dummies to every window's regression, for price data that is not
seasonally adjusted (the paper's PCE data is).
"""
import numpy as np
import pandas as pd


def monthly_inflation(prices: pd.DataFrame) -> pd.DataFrame:
    """Annualised monthly log inflation, in percent. Scale does not move a residual's sign."""
    return 1200 * np.log(prices).diff()


def momentum_flags(pi: pd.Series, window: int = 120, p: int = 1, k_max: int = 4,
                   seasonal: bool = False, skip_flat: bool = False,
                   centre: bool = False) -> pd.DataFrame:
    """Run length of same-signed residuals at each window end, for one category.

    Returns columns pos_run and neg_run: how many of the window's last k_max residuals,
    counting back from its last month, are consecutively > 0 (or < 0). A category has
    k-month positive momentum at t when pos_run >= k.
    `window` counts months of inflation; the AR(p) uses the window's last window - p as
    dependent observations, the first p supplying lags only.
    `skip_flat=True` (SA-specific) drops months in which the index did not move from the
    sign sequence: an unchanged price is no news, not a negative shock against a positive
    expectation. Runs then count the category's most recent price changes.
    `centre=True` (SA-specific) measures each shock against the window's median shock rather
    than zero. A sign test needs shocks that are as likely to be positive as negative; OLS
    residuals average zero, but for a price that sits still and then jumps, most of them sit
    on one side of zero. Centring on the median restores the balance. It changes little for
    smoothly moving prices, whose median shock is close to zero anyway. With an odd number of
    shocks, the median shock itself is then exactly zero and carries no sign.
    """
    y = pi.to_numpy(dtype=float)
    months = pi.index.month.to_numpy()
    n = len(y)
    pos = np.full(n, np.nan)
    neg = np.full(n, np.nan)
    for t in range(window - 1, n):
        seg = y[t - window + 1: t + 1]
        if np.isnan(seg).any():
            continue
        Y = seg[p:]
        cols = [np.ones(len(Y))] + [seg[p - j: len(seg) - j] for j in range(1, p + 1)]
        if seasonal:
            m = months[t - window + 1 + p: t + 1]
            cols += [(m == mo).astype(float) for mo in range(2, 13)]
        X = np.column_stack(cols)
        beta, *_ = np.linalg.lstsq(X, Y, rcond=None)
        resid = Y - X @ beta
        if skip_flat:
            resid = resid[np.abs(Y) > 1e-9]
        if centre and len(resid):
            resid = resid - np.median(resid)
        tail = resid[-k_max:][::-1]                    # newest first
        # Residuals within a hair of zero carry no sign: a flat month fitted exactly flat.
        tol = 1e-9 * max(1.0, np.abs(Y).max())
        sgn = np.where(tail > tol, 1, np.where(tail < -tol, -1, 0))
        pos[t] = _run(sgn, 1)
        neg[t] = _run(sgn, -1)
    return pd.DataFrame({"pos_run": pos, "neg_run": neg}, index=pi.index)


def periodic_flags(prices: pd.Series, obs_months: list, window_obs: int, p: int = 1,
                   k_max: int = 4, centre: bool = False) -> pd.DataFrame:
    """Run lengths for a category priced only in fixed calendar months (SA-specific).

    Stats SA re-prices rents quarterly and school fees once a year, so their index is flat
    in between and a month-by-month residual carries no news. Here the AR(p) runs on the
    change between consecutive pricing months, over the last `window_obs` of them, runs are
    counted in pricing rounds, and each reading is held until the next pricing month.
    """
    lv = prices[prices.index.month.isin(obs_months)]
    x = np.log(lv).diff()
    y = x.to_numpy(dtype=float)
    n = len(y)
    pos = pd.Series(np.nan, index=lv.index)
    neg = pd.Series(np.nan, index=lv.index)
    for t in range(window_obs - 1, n):
        seg = y[t - window_obs + 1: t + 1]
        if np.isnan(seg).any():
            continue
        Y = seg[p:]
        X = np.column_stack([np.ones(len(Y))] + [seg[p - j: len(seg) - j] for j in range(1, p + 1)])
        beta, *_ = np.linalg.lstsq(X, Y, rcond=None)
        resid = Y - X @ beta
        if centre:
            resid = resid - np.median(resid)
        tail = resid[-k_max:][::-1]
        tol = 1e-9 * max(1.0, np.abs(Y).max())
        sgn = np.where(tail > tol, 1, np.where(tail < -tol, -1, 0))
        pos.iloc[t] = _run(sgn, 1)
        neg.iloc[t] = _run(sgn, -1)
    out = pd.DataFrame({"pos_run": pos, "neg_run": neg}).reindex(prices.index)
    # Hold each reading until the next pricing month; leave the warm-up period empty.
    first = out.pos_run.first_valid_index()
    if first is not None:
        out.loc[first:] = out.loc[first:].ffill()
    return out


def _run(sgn: np.ndarray, s: int) -> int:
    r = 0
    for v in sgn:
        if v != s:
            break
        r += 1
    return r


def all_flags(prices: pd.DataFrame, window: int = 120, p: int = 1, k_max: int = 4,
              seasonal: bool = False) -> dict:
    """Run lengths for every category: {'pos': date x category, 'neg': date x category}."""
    pi = monthly_inflation(prices)
    pos, neg = {}, {}
    for c in pi.columns:
        f = momentum_flags(pi[c], window, p, k_max, seasonal)
        pos[c], neg[c] = f.pos_run, f.neg_run
    return {"pos": pd.DataFrame(pos), "neg": pd.DataFrame(neg)}


def ism_from_flags(flags: dict, weights: pd.DataFrame, k: int = 3,
                   members=None) -> pd.DataFrame:
    """S+, S- and ISM for one run length k, over `members` (default: every category).

    Weights are renormalised each month over the members that have a momentum reading,
    so a category that has not yet built a full window neither counts nor dilutes.
    """
    cols = list(members) if members is not None else list(flags["pos"].columns)
    pos = flags["pos"][cols]
    neg = flags["neg"][cols]
    w = weights.reindex(index=pos.index, columns=cols)
    live = pos.notna() & w.notna()
    w = w.where(live, 0.0)
    tot = w.sum(axis=1)
    share = w.div(tot.where(tot != 0), axis=0)
    s_pos = (share * (pos >= k)).sum(axis=1)
    s_neg = (share * (neg >= k)).sum(axis=1)
    out = pd.DataFrame({"positive": s_pos, "negative": s_neg})
    out["ism"] = out.positive - out.negative
    out["n_categories"] = live.sum(axis=1)
    return out[tot > 0]
