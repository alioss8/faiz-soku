"""Veriyi SQLite'a yazar. Aynı ayı ikinci kez yazmak kopya oluşturmaz, değişen değeri günceller."""
import sqlite3
from dataclasses import astuple, dataclass
from pathlib import Path

from faizsoku.bddk import Cell

SCHEMA = """
CREATE TABLE IF NOT EXISTS bddk (
    period     TEXT    NOT NULL,
    bank_group TEXT    NOT NULL,
    tbl        TEXT    NOT NULL,
    line_no    INTEGER NOT NULL,
    line       TEXT    NOT NULL,
    col        TEXT    NOT NULL,
    value      REAL    NOT NULL,
    PRIMARY KEY (period, bank_group, tbl, line_no, col)
) WITHOUT ROWID;
"""

UPSERT = """
INSERT INTO bddk (period, bank_group, tbl, line_no, line, col, value) VALUES (?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (period, bank_group, tbl, line_no, col) DO UPDATE SET value = excluded.value, line = excluded.line
WHERE value <> excluded.value OR line <> excluded.line
"""


@dataclass(frozen=True)
class Written:
    new: int
    revised: int  # BDDK'nın sonradan düzelttiği hücreler


def connect(path: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.execute(SCHEMA)
    return db


def connect_readonly(path: str | Path) -> sqlite3.Connection:
    """Site veriyi yalnızca okur; Vercel'de dosya sistemi zaten yazmaya kapalı."""
    return sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro&immutable=1", uri=True)


def write(db: sqlite3.Connection, cells: list[Cell]) -> Written:
    """Hepsi ya da hiçbiri: ortada hata olursa yarım ay kalmaz."""
    with db:
        before_rows = db.execute("SELECT count(*) FROM bddk").fetchone()[0]
        before_changes = db.total_changes
        db.executemany(UPSERT, [astuple(c) for c in cells])
        new = db.execute("SELECT count(*) FROM bddk").fetchone()[0] - before_rows
    return Written(new=new, revised=db.total_changes - before_changes - new)


def latest_period(db: sqlite3.Connection, bank_group: str) -> str:
    return max(stored_periods(db, bank_group))


def stored_periods(db: sqlite3.Connection, bank_group: str) -> set[str]:
    rows = db.execute("SELECT DISTINCT period FROM bddk WHERE bank_group = ?", (bank_group,))
    return {period for (period,) in rows}
