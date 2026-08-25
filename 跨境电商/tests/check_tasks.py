import sqlite3
import glob
import os

# Find the database
db_paths = glob.glob(r"d:\跨境电商全域业务智能 Agent\agents\采购Agent\**\*.db", recursive=True)
print("Found databases:", db_paths)

for db_path in db_paths:
    print(f"\n--- {db_path} ---")
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [r[0] for r in c.fetchall()]
    print("Tables:", tables)
    
    # Look for bitable-related tables
    for t in tables:
        if 'bitable' in t.lower() or 'task' in t.lower() or 'feishu' in t.lower():
            c.execute(f"SELECT * FROM [{t}] LIMIT 10")
            rows = c.fetchall()
            c.execute(f"PRAGMA table_info([{t}])")
            cols = [r[1] for r in c.fetchall()]
            print(f"\n  Table: {t}")
            print(f"  Columns: {cols}")
            for row in rows:
                print(f"  {row}")
    conn.close()
