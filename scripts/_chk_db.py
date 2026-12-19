import sqlite3, os, json, datetime
db=os.path.expanduser(r'~/.vindex/vindex.sqlite')
con=sqlite3.connect(db)
cur=con.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables=[r[0] for r in cur.fetchall()]
print('TABLES', tables)
for t in tables:
    if any(k in t.lower() for k in ['trade','order','ledger','position','decision','execution','signal']):
        cur.execute(f"PRAGMA table_info({t})")
        cols=[c[1] for c in cur.fetchall()]
        print('\n==',t,cols)
        try:
            cur.execute(f"SELECT * FROM {t} ORDER BY rowid DESC LIMIT 5")
            rows=cur.fetchall()
            for row in rows[:5]:
                print(row)
        except Exception as e:
            print('err',e)
con.close()
