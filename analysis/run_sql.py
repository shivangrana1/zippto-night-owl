"""Runs sql/01_clean.sql and sql/02_answers.sql in DuckDB, prints results, saves outputs/."""
import duckdb, re, json, os
os.chdir(os.path.join(os.path.dirname(__file__), '..'))
con = duckdb.connect('outputs/zippto.duckdb')
con.execute(open('sql/01_clean.sql').read())
print(con.sql("select * from dq_log order by step").df().to_string())
txt = open('sql/02_answers.sql').read()
blocks = re.split(r'^-- (Q\d+)\n', txt, flags=re.M)[1:]
ans = {}
for q, body in zip(blocks[0::2], blocks[1::2]):
    sql = '\n'.join(l for l in body.splitlines() if not l.startswith('--')).strip()
    df = con.sql(sql).df()
    ans[q] = {'query': body.strip(), 'result': json.loads(df.to_json(orient='records'))}
    print('\n###', q, body.splitlines()[0]); print(df.to_string(index=False))
json.dump(ans, open('outputs/answers.json','w'), indent=1)
con.sql("select * from orders_final").df().to_csv('outputs/orders_final.csv.gz', index=False)
con.sql("select * from dq_log order by step").df().to_csv('outputs/dq_log.csv', index=False)
