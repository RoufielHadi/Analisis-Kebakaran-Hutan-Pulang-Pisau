"""Replay the archived analysis without requesting new Earth Engine exports."""
import hashlib

import matplotlib
matplotlib.use("Agg")
import pandas as pd

from analisis_raster import analyze
from referensi import ROOT, audit_sites
from ringkasan import summarize
import analisis_pendukung as plots


def verify_archive():
    manifest = ROOT / "SHA256SUMS.txt"
    if not manifest.is_file():
        raise FileNotFoundError("Run this entry point in the extracted Zenodo archive.")
    lines = manifest.read_text(encoding="utf-8").splitlines()
    if not lines:
        raise ValueError("Empty archive manifest")
    for line in lines:
        digest, name = line.split("  ", 1)
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Archive integrity check failed for {name}")


def replay():
    verify_archive()
    # Preserve published tables, including when a check fails.
    out = ROOT / "reproduced"
    out.mkdir(exist_ok=True)
    points = pd.read_csv(ROOT / "data/reference_2019.csv")
    sites = audit_sites(points, dest=out)
    tables = ["ringkasan_grid.csv", "hansen_grid.csv", "jiki/matched_windows.csv"]
    for grid in ("native", "250"):
        analyze(grid, folder=ROOT / "data/gee/merged", sites=sites, output=out)
        tables.extend(f"{grid}/{file}.csv" for file in (
            "annual", "coverage", "sensitivity", "reference_summary",
            "reference_sites_2019", "hansen", "sequence_2015_2016"))
    summarize(out)
    plots.OUT = out
    plots.DEST = out / "jiki"
    plots.DEST.mkdir(exist_ok=True)
    plots.compare_windows()
    for lang in ("id", "en"):
        plots.trend(lang)
        plots.examples(lang)
    for name in tables:
        pd.testing.assert_frame_equal(
            pd.read_csv(ROOT / "expected" / name), pd.read_csv(out / name),
            check_exact=False, rtol=1e-6, atol=1e-8, obj=name)
    print(f"Verified {len(tables)} tables. Regenerated four figures.")
    print(pd.read_csv(out / "ringkasan_grid.csv").to_string(index=False))


if __name__ == "__main__":
    replay()
