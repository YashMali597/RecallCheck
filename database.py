import json
import sqlite3

from merge import get_key

db = sqlite3.connect("recallcheck.db")
db.execute("pragma foreign_keys = on")

db.executescript("""
create table if not exists recalls (
    id text primary key,
    company text not null,
    product text not null,
    danger text not null,
    reported text not null
);
create table if not exists decisions (
    id integer primary key,
    recall_id text not null references recalls(id),
    item text not null,
    decision text not null check (decision in ('discarded', 'kept', 'unsure')),
    decided_at text not null default current_timestamp
);
""")

with open("recalls.json", encoding="utf-8") as file:
    recalls = json.load(file)

with db:
    for recall in recalls:
        db.execute(
            """insert into recalls (id, company, product, danger, reported)
               values (?, ?, ?, ?, ?)
               on conflict (id) do update set
                   company = excluded.company, product = excluded.product,
                   danger = excluded.danger, reported = excluded.reported""",
            (get_key(recall), recall["recalling_firm"], recall["product_description"],
             recall["classification"], recall["report_date"]),
        )

print("Rows:", db.execute("select count(*) from recalls").fetchone()[0])