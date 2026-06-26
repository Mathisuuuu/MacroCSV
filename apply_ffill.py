"""Applique ffill sur tous les CSV output/ existants."""
from pathlib import Path
import pandas as pd

OUTPUT_DIR = Path(__file__).parent / "output"

for f in sorted(OUTPUT_DIR.glob("*.csv")):
    df = pd.read_csv(f, index_col="date", parse_dates=True)
    df = df.sort_index()
    df = df[~df.index.duplicated(keep="last")]
    full_idx = pd.date_range(df.index.min(), df.index.max(), freq="D")
    df = df.reindex(full_idx)
    df = df.ffill()
    df.index.name = "date"
    df.to_csv(f)
    print(f"  {f.name:10s}  {df.shape[1]} col × {len(df)} lignes")
