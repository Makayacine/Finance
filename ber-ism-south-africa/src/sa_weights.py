"""Stats SA basket weights mapped onto the ISM leaves.

2025 basket (in use from January 2025): Stats SA's "CPI Weights 8D Product Level (2023)"
workbook, 391 products with COICOP-2018 codes, summed to the published leaf they price into.
Every product maps to a leaf. The placements that are not obvious from the names were settled
by rebuilding each published parent index from its children over Jan 2025 - Sep 2026: car
lubricants sit in "Other goods and services" (07222), not "Fuel"; personal effects (1321,
1329) sit in "Personal care" (13100); social protection (1330) in "Other services" (13900).
With them, the largest gap between a published parent and its rebuilt version is 0.09 index points,
inside the 0.1 that 1-dp rounding of the parent and its children can produce.
"""
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw" / "statssa"
W2025 = RAW / "2023 CPI weights 8D product level Feb 25.xlsx"

CLASS_TO_LEAF = {
    "0111": "01110", "0112": "01120", "0113": "01130", "0114": "01140", "0115": "01150",
    "0116": "01160", "0117": "01170", "0118": "01180", "0119": "01190",
    "0122": "01210", "0123": "01210",                                   # hot beverages
    "0121": "01220", "0125": "01220", "0126": "01220", "0129": "01220",  # cold beverages
    "0211": "02110", "0212": "02120", "0213": "02130", "0230": "02200",
    "0312": "03100", "0321": "03200",
    "0431": "04300", "0432": "04300",
    "0441": "04400", "0442": "04400", "0443": "04400", "0444": "04400",
    "0451": "04500", "0452": "04500", "0453": "04500",
    "0511": "05100",
    "0521": "05300", "0531": "05300", "0532": "05300", "0540": "05300", "0551": "05300",
    "0552": "05300",
    "0561": "05600", "0562": "05600",
    "0611": "06100", "0612": "06100", "0613": "06100",
    "0621": "06200", "0622": "06200", "0623": "06200", "0631": "06200", "0632": "06200",
    "0641": "06200",
    "0722": "07221",
    "0721": "07222", "0723": "07222", "0724": "07222",
    "0731": "07300", "0732": "07300", "0733": "07300",
    "0741": "07400",
    "0812": "08100", "0813": "08100", "0814": "08100", "0815": "08100", "0819": "08100",
    "0832": "08300", "0833": "08300", "0839": "08300",
    "0921": "09100", "0922": "09100", "0931": "09100", "0932": "09100",
    "0946": "09400", "0947": "09400", "0961": "09400",
    "0971": "09500", "0972": "09500", "0974": "09500",
    "0980": "09600",
    "1010": "10100", "1020": "10100", "1040": "10400",
    "1111": "11100", "1120": "11200",
    "1211": "12100", "1212": "12100", "1213": "12100", "1214": "12100", "1222": "12200",
    "1312": "13100", "1321": "13100", "1329": "13100", "1330": "13900", "1390": "13900",
}
# Classes split below class level by product code.
PRODUCT_TO_LEAF = {
    "04110101": "04101", "04110301": "04102", "04110201": "04103",   # rentals: house, flat, townhouse
    "04210101": "04201", "04210301": "04202", "04210201": "04203",   # OER: house, flat, townhouse
    "07224101": "07222",                                             # car lubricants
}


def product_leaf(product: str, cls: str) -> str | None:
    if product in PRODUCT_TO_LEAF:
        return PRODUCT_TO_LEAF[product]
    if cls == "0711":                       # motor cars: 071111-071114 new, 071121-071124 used
        return "07101" if product[4] == "1" else "07102"
    return CLASS_TO_LEAF.get(cls)


def weights_2025() -> pd.DataFrame:
    w = pd.read_excel(W2025, dtype=str)
    w["Weight"] = w.Weight.astype(float)
    w["leaf"] = [product_leaf(p.strip(), c.strip()) for p, c in zip(w["Eight digit code"], w["Class"])]
    out = w.dropna(subset=["leaf"]).groupby("leaf").Weight.sum()
    return out.rename_axis("code").reset_index().rename(columns={"Weight": "weight"})


# Stats SA's published hierarchy (all urban areas), parent -> children, codes without "CPS".
# Insurance (12100) and financial services (12200) hang off All items directly because their
# division (12000) only starts in December 2024.
TREE = {
    "00000": ["01000", "02000", "03000", "04000", "05000", "06000", "07000", "08000", "09000",
              "10000", "11000", "12100", "12200", "13000"],
    "01000": ["01100", "01200"],
    "01100": ["01110", "01120", "01130", "01140", "01150", "01160", "01170", "01180", "01190"],
    "01200": ["01210", "01220"],
    "02000": ["02100", "02200"], "02100": ["02110", "02120", "02130"],
    "03000": ["03100", "03200"],
    "04000": ["04100", "04200", "04300", "04400", "04500"],
    "04100": ["04101", "04102", "04103"], "04200": ["04201", "04202", "04203"],
    "05000": ["05100", "05300", "05600"],
    "06000": ["06100", "06200"],
    "07000": ["07100", "07200", "07300", "07400"], "07100": ["07101", "07102"],
    "07200": ["07221", "07222"],
    "08000": ["08100", "08300"],
    "09000": ["09100", "09400", "09500", "09600"],
    "10000": ["10100", "10400"], "11000": ["11100", "11200"], "13000": ["13100", "13900"],
}


def _leaves_under(code: str) -> list:
    if code not in TREE:
        return [code]
    return [leaf for child in TREE[code] for leaf in _leaves_under(child)]


def parent_rebuild_errors(levels: pd.DataFrame, weights: pd.Series,
                          link: str = "2024-12-01", end: str | None = None) -> pd.DataFrame:
    """Rebuild every published parent from its children with the given leaf weights.

    `levels` holds the published indices (columns are codes without "CPS"); `weights` is
    indexed by leaf code. Each child counts with the summed weight of the leaves under it,
    and the index is re-aggregated as a fixed basket from the link month (the December before
    the basket starts) to `end`, exclusive: the next basket's first month, or by default the
    end of the data. Children not yet published at the link month are left out. The gaps are
    in index points per 100 at the link month, so 0.05 is the rounding of a one-decimal index.
    """
    link = pd.Timestamp(link)
    after = levels.index[levels.index > link]
    if end is not None:
        after = after[after < pd.Timestamp(end)]
    rows = []
    for parent, children in TREE.items():
        kids = [c for c in children if pd.notna(levels.loc[link, c])]
        rel = levels.loc[after, kids].div(levels.loc[link, kids])
        w = pd.Series({c: weights.reindex(_leaves_under(c)).sum() for c in kids})
        rebuilt = rel.mul(w / w.sum(), axis=1).sum(axis=1)
        gap = 100 * (rebuilt - levels.loc[after, parent] / levels.loc[link, parent])
        rows.append({"parent": parent, "children": len(kids),
                     "max_gap": gap.abs().max(), "mean_gap": gap.abs().mean()})
    return pd.DataFrame(rows).set_index("parent")


if __name__ == "__main__":
    w = weights_2025()
    print(len(w), "leaves, weight covered", round(w.weight.sum(), 3))
