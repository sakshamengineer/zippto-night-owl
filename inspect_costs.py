
import pandas as pd
import json

for file in [
    "data/raw/stores.csv",
    "data/raw/cost_rider_by_hour.csv",
]:
    df = pd.read_csv(file)
    print(f"\n--- {file} ---")
    print("Columns:", df.columns.tolist())
    print(df.head().to_string(index=False))

with open("data/raw/cost_sheet.json", encoding="utf-8") as f:
    print("\n--- cost_sheet.json ---")
    print(json.dumps(json.load(f), indent=2))
