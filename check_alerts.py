import sqlite3
from src.database import DatabaseManager

db = DatabaseManager()
conn = db.get_connection()
conn.row_factory = sqlite3.Row
cur = conn.cursor()

cur.execute("SELECT alert_type, COUNT(*) as cnt FROM alerts WHERE is_resolved = 0 GROUP BY alert_type ORDER BY cnt DESC")
rows = cur.fetchall()
for r in rows:
    print(f"  {r['alert_type']:40s}: {r['cnt']}")

print()
cur.execute("SELECT COUNT(*) FROM alerts WHERE is_resolved = 0")
print(f"Total unresolved: {cur.fetchone()[0]}")

# Check how many exceptions have >1 alert
cur.execute("""
    SELECT exception_id, COUNT(*) as cnt 
    FROM alerts WHERE is_resolved = 0 
    GROUP BY exception_id 
    HAVING COUNT(*) > 1 
    ORDER BY cnt DESC LIMIT 10
""")
rows = cur.fetchall()
print("\nTop multi-alert exceptions:")
for r in rows:
    print(f"  {r['exception_id']}: {r['cnt']} alerts")

# Total consolidated
cur.execute("""
    SELECT SUM(cnt) FROM (
        SELECT COUNT(*) as cnt 
        FROM alerts WHERE is_resolved = 0 
        GROUP BY exception_id 
        HAVING COUNT(*) > 1
    ) AS sub
""")
print(f"\nTotal alerts in multi-alert groups: {cur.fetchone()[0]}")

conn.close()
