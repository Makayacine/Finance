"""Load Stats SA P0141 CPI (COICOP) workbook into a date x series frame of index levels."""
from pathlib import Path
import zipfile
import pandas as pd

RAW = Path(__file__).resolve().parents[1] / "data" / "raw" / "statssa"
ZIP = RAW / "P0141 - CPI(COICOP) from Jan 2008 (202609).zip"


def load_workbook() -> pd.DataFrame:
    with zipfile.ZipFile(ZIP) as z:
        name = [n for n in z.namelist() if n.endswith(".xlsx")][0]
        with z.open(name) as f:
            df = pd.read_excel(f, dtype={"H03": str})
    return df


def meta_and_levels(area: str = "All urban areas"):
    """Return (meta, levels): one row of metadata per series code, and date x code index levels.

    Only the area's own series are kept. Codes repeat in the workbook's extra-detail blocks
    (Medical industry, Housing, Education services, Vehicles); the first occurrence wins,
    later duplicates with identical values are dropped.
    """
    df = load_workbook()
    df = df[df.H13 == area]
    months = [c for c in df.columns if c.startswith("MO")]
    dates = pd.to_datetime([f"{c[4:]}-{c[2:4]}-01" for c in months])
    df = df.drop_duplicates(subset="H03", keep="first")
    meta = df[["H03", "H04", "H05", "H24"]].rename(
        columns={"H03": "code", "H04": "label", "H05": "detail", "H24": "start"}).set_index("code")
    levels = df.set_index("H03")[months].T
    levels.index = dates
    levels.columns.name = None
    return meta, levels.astype(float)
