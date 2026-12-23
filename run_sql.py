
import duckdb
from pathlib import Path
import re

con = duckdb.connect("zippto.duckdb")
sql = Path("analysis.sql").read_text(encoding="utf-8")

for statement in sql.split(";"):
    statement = statement.strip()
    if not statement:
        continue

    # Remove leading SQL comments before checking the statement.
    cleaned = re.sub(
        r"\A(?:\s*--[^\n]*(?:\n|$)\s*)+",
        "",
        statement
    ).strip()

    try:
        result = con.execute(statement)

        if cleaned.upper().startswith(("SELECT", "WITH")):
            print("\n" + "=" * 65)
            print(cleaned[:180].replace("\n", " "))
            print(result.fetchdf().to_string(index=False))

    except Exception:
        print("\nQUERY FAILED:")
        print(statement[:500])
        raise

con.close()
print("\nSQL analysis finished.")
