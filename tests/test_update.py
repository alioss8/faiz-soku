from datetime import date

import pytest

from faizsoku import update as update_module
from faizsoku.bddk import Cell, NotPublished
from faizsoku.checks import ASSETS, LIABILITIES
from faizsoku.store import Written, connect, stored_periods, write
from faizsoku.update import periods_to_fetch, update

GROUP = "mevduat_yabanci"


def cell(value, period="2026-11", line="Krediler*"):
    return Cell(period, GROUP, "bilanco", 10, line, "Tp", value)


@pytest.fixture
def db():
    return connect(":memory:")


def test_writing_twice_makes_no_copies(db):
    assert write(db, [cell(100)]) == Written(new=1, revised=0)
    assert write(db, [cell(100)]) == Written(new=0, revised=0)
    assert db.execute("SELECT count(*) FROM bddk").fetchone() == (1,)


def test_revision_is_saved_and_counted(db):
    write(db, [cell(100)])
    assert write(db, [cell(105), cell(90, "2026-10")]) == Written(new=1, revised=1)
    assert db.execute("SELECT value FROM bddk WHERE period = '2026-11'").fetchone() == (105,)


def test_first_run_fetches_everything():
    assert periods_to_fetch(set(), "2026-10", date(2026, 12, 30)) == ["2026-10", "2026-11", "2026-12"]


def test_later_runs_fetch_new_missing_and_recent_months():
    have = {f"2026-{m:02d}" for m in range(1, 12)} - {"2026-04"}
    assert periods_to_fetch(have, "2026-01", date(2026, 12, 30)) == [
        "2026-04",
        "2026-09",
        "2026-10",
        "2026-11",
        "2026-12",
    ]


def fake_fetch(last_period, broken=()):
    """BDDK yerine geçer: `last_period`dan sonrası yayınlanmamış, `broken` ayların bilançosu tutmuyor."""

    def fetch(period, bank_group, table):
        if period > last_period:
            raise NotPublished("daha yok")
        if table == "rasyolar":
            return []  # doğruluğu test_checks.py'de
        liabilities = 90 if period in broken else 100
        return [
            Cell(period, bank_group, table, 26, ASSETS, "Toplam", 100),
            Cell(period, bank_group, table, 56, LIABILITIES, "Toplam", liabilities),
        ]

    return fetch


def test_stops_quietly_at_the_unpublished_month(db, monkeypatch):
    monkeypatch.setattr(update_module, "fetch_report", fake_fetch("2026-11"))
    monkeypatch.setattr(update_module, "PAUSE", 0)
    assert update(db, GROUP, "2026-10", date(2026, 12, 30)) == []
    assert stored_periods(db, GROUP) == {"2026-10", "2026-11"}


def test_broken_month_is_reported_and_not_written(db, monkeypatch):
    monkeypatch.setattr(update_module, "fetch_report", fake_fetch("2026-11", broken={"2026-10"}))
    monkeypatch.setattr(update_module, "PAUSE", 0)
    problems = update(db, GROUP, "2026-09", date(2026, 12, 30))
    assert stored_periods(db, GROUP) == {"2026-09", "2026-11"}
    assert any("eşit değil" in p for p in problems)
    assert "2026-10: veri eksik" in problems
