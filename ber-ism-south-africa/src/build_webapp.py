"""Build outputs/web/sa_ism_webapp.html from outputs/sa_ism_data.csv (CSV embedded inline)."""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
csv = (root / "outputs" / "sa_ism_data.csv").read_text(encoding="utf-8").strip()
html = (root / "src" / "template_webapp.html").read_text(encoding="utf-8").replace("__CSV__", csv)
out = root / "outputs" / "web" / "sa_ism_webapp.html"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(html, encoding="utf-8")
print("wrote", out, f"{len(html)/1e3:.0f} kB")
