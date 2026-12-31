from pathlib import Path

from faizsoku.store import connect_readonly

ROOT = Path(__file__).parent.parent


def test_deposit_query_matches_the_readme():
    query = (ROOT / "sql" / "mevduat_vadesi.sql").read_text(encoding="utf-8")
    rows = {r[0]: r[1:] for r in connect_readonly(ROOT / "data" / "bddk.db").execute(query)}
    assert rows["2021-11"] == (23.9, 90.3)
    assert rows["2023-11"] == (14.1, 39.2)
    assert rows["2026-11"] == (15.4, 73.7)
