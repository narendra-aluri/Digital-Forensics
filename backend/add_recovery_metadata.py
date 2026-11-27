import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "database" / "forensics.db"

NEW_COLUMNS = {
    "file_name": "TEXT",
    "file_size": "INTEGER",
    "sha256": "TEXT",
    "recovery_status": "TEXT",
    "file_offset": "INTEGER",
    "validation_status": "TEXT",
}

connection = sqlite3.connect(DB_PATH)

try:
    cursor = connection.cursor()

    existing_columns = {
        row[1]
        for row in cursor.execute(
            "PRAGMA table_info(recovered_artifacts)"
        ).fetchall()
    }

    if not existing_columns:
        raise RuntimeError("recovered_artifacts table was not found.")

    for column_name, column_type in NEW_COLUMNS.items():
        if column_name not in existing_columns:
            cursor.execute(
                f"ALTER TABLE recovered_artifacts "
                f"ADD COLUMN {column_name} {column_type}"
            )
            print(f"Added column: {column_name}")
        else:
            print(f"Already exists: {column_name}")

    connection.commit()
    print("\nMigration completed successfully.")

except Exception:
    connection.rollback()
    raise

finally:
    connection.close()