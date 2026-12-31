"""Veriyi günceller: python -m faizsoku.update

İlk çalıştırmada START'tan bugüne kadar hepsini çeker. Sonrakilerde yeni ayları, deliklerde kalanları ve
BDDK düzeltmiş olabilir diye son birkaç ayı çeker.
"""
import argparse
import sys
import time
from datetime import date

from faizsoku.bddk import GROUPS, TABLES, NotPublished, fetch_report
from faizsoku.checks import all_problems, missing_periods, periods_between
from faizsoku.store import connect, stored_periods, write

START = "2021-01"
RECHECK = 3  # her seferinde yeniden bakılan son ay sayısı
PAUSE = 0.3  # siteyi yormamak için istekler arası bekleme, saniye


def periods_to_fetch(have: set[str], start: str, today: date) -> list[str]:
    recent = set(sorted(have)[-RECHECK:])
    wanted = periods_between(start, f"{today:%Y-%m}")
    return [p for p in wanted if p not in have or p in recent]


def update(db, bank_group: str, start: str, today: date) -> list[str]:
    """Çeker, denetler, yazar. Bulunan sorunları döner; sorunlu ay yazılmaz."""
    problems = []
    for period in periods_to_fetch(stored_periods(db, bank_group), start, today):
        cells = []
        try:
            for table in TABLES:
                cells += fetch_report(period, bank_group, table)
                time.sleep(PAUSE)
        except NotPublished as reason:
            print(f"{period}: henüz yayınlanmamış ({reason})")
            break
        found = all_problems(cells)
        if found:
            problems += found
            continue
        result = write(db, cells)
        print(f"{period}: {result.new} yeni, {result.revised} düzeltilmiş hücre")
    problems += [f"{p}: veri eksik" for p in missing_periods(stored_periods(db, bank_group))]
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="BDDK Aylık Bülten verisini günceller")
    parser.add_argument("--db", default="veri.db")
    parser.add_argument("--grup", choices=GROUPS, default="mevduat_yabanci")
    parser.add_argument("--baslangic", default=START, help="ilk ay, ör. 2021-01")
    args = parser.parse_args()

    problems = update(connect(args.db), args.grup, args.baslangic, date.today())
    for problem in problems:
        print("SORUN", problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
