from src.database import DatabaseManager

db = DatabaseManager()
conn = db.get_connection()

# List tables
tables = conn.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY table_name").fetchall()
print("Tables:", [t[0] for t in tables])

# List indexes
indexes = conn.execute("SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'").fetchall()
print("Indexes:", [i[0] for i in indexes])

# Sample data from exceptions
print("\nSample row from exceptions:")
row = conn.execute("SELECT * FROM exceptions LIMIT 1").fetchone()
cols = [d[0] for d in conn.execute("SELECT * FROM exceptions LIMIT 1").description]
for c, v in zip(cols, row):
    print(f"  {c:20s}: {v}")

# Sample data from risk_scores
print("\nSample anomalous row from risk_scores:")
row = conn.execute("SELECT * FROM risk_scores WHERE predicted_anomaly = 1 LIMIT 1").fetchone()
cols = [d[0] for d in conn.execute("SELECT * FROM risk_scores LIMIT 1").description]
for c, v in zip(cols, row):
    print(f"  {c:22s}: {v}")

conn.close()
