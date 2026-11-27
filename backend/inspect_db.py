import sqlite3

conn = sqlite3.connect(r'c:\Users\naren\OneDrive\Pictures\Desktop\DF\backend\database\forensics.db')
cursor = conn.cursor()
tables = [row[0] for row in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
print(f"Total tables: {len(tables)}")
for t in tables:
    cols = cursor.execute(f"PRAGMA table_info({t})").fetchall()
    fks = cursor.execute(f"PRAGMA foreign_key_list({t})").fetchall()
    col_names = [f"{c[1]} ({c[2]})" for c in cols]
    count = cursor.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    print(f"\nTable: {t} [rows: {count}]")
    print(f"  Columns: {', '.join(col_names)}")
    if fks:
        print(f"  FKs: {fks}")
conn.close()
