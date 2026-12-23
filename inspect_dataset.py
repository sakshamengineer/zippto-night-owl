
from pathlib import Path
import pandas as pd

ROOT = Path(".")
EXTENSIONS = {".csv", ".xlsx", ".xls", ".parquet", ".json", ".md"}

for file in ROOT.rglob("*"):
    if not file.is_file() or file.suffix.lower() not in EXTENSIONS:
        continue

    print("\n" + "=" * 70)
    print("FILE:", file)
    print("SIZE:", round(file.stat().st_size / 1024, 2), "KB")

    try:
        ext = file.suffix.lower()

        if ext == ".csv":
            df = pd.read_csv(file, nrows=5)
        elif ext in {".xlsx", ".xls"}:
            df = pd.read_excel(file, nrows=5)
        elif ext == ".parquet":
            df = pd.read_parquet(file).head(5)
        elif ext == ".json":
            df = pd.read_json(file).head(5)
        elif ext == ".md":
            print(file.read_text(encoding="utf-8")[:5000])
            continue
        else:
            continue

        print("COLUMNS:", df.columns.tolist())
        print("\nSAMPLE DATA:")
        print(df.to_string(index=False))

    except Exception as e:
        print("Could not inspect:", e)
