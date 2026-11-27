import sqlite3

conn = sqlite3.connect(r'c:\Users\naren\OneDrive\Pictures\Desktop\DF\backend\database\forensics.db')
cursor = conn.cursor()

print("=== USERS ===")
for r in cursor.execute("SELECT id, username, email, full_name, role, status FROM users").fetchall():
    print(r)

print("\n=== INVESTIGATIONS ===")
for r in cursor.execute("SELECT id, name, case_number, investigator, status FROM investigations").fetchall():
    print(r)

print("\n=== EVIDENCE ===")
for r in cursor.execute("SELECT id, investigation_id, filename, file_type, status, integrity_verified FROM evidence").fetchall():
    print(r)

conn.close()
