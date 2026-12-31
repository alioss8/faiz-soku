"""Veri doğru mu geldi? Yazmadan önce sorulan sorular. Boş liste = sorun yok."""
from faizsoku.bddk import Cell

ROUNDING = 2  # BDDK her hücreyi milyona yuvarlıyor; 2021'den beri görülen en büyük fark 1 milyon TL

DEMAND_RATIO = "Vadesiz Mevduat / Toplam Mevduat (%)"
ASSETS, LIABILITIES = "TOPLAM AKTİFLER", "TOPLAM PASİFLER"


def next_period(period: str) -> str:
    year, month = map(int, period.split("-"))
    return f"{year + month // 12}-{month % 12 + 1:02d}"


def periods_between(first: str, last: str) -> list[str]:
    periods = []
    while first <= last:
        periods.append(first)
        first = next_period(first)
    return periods


def missing_periods(have: set[str]) -> list[str]:
    """İlk ve son ay arasında delik var mı?"""
    if not have:
        return []
    return [p for p in periods_between(min(have), max(have)) if p not in have]


def currency_sum_problems(cells: list[Cell]) -> list[str]:
    """TL + yabancı para = toplam mı?"""
    lines: dict[tuple, dict[str, float]] = {}
    for c in cells:
        lines.setdefault((c.period, c.table, c.line_no, c.line), {})[c.column] = c.value
    return [
        f"{period} {table} '{line}': TP {v['Tp']:.0f} + YP {v['Yp']:.0f} ≠ {v['Toplam']:.0f}"
        for (period, table, _, line), v in lines.items()
        if {"Tp", "Yp", "Toplam"} <= v.keys() and abs(v["Tp"] + v["Yp"] - v["Toplam"]) > ROUNDING
    ]


def balance_problems(cells: list[Cell]) -> list[str]:
    """Bilançonun iki tarafı eşit mi?"""
    totals: dict[str, dict[str, float]] = {}
    for c in cells:
        if c.table == "bilanco" and c.column == "Toplam" and c.line in (ASSETS, LIABILITIES):
            totals.setdefault(c.period, {})[c.line] = c.value
    problems = []
    for period, t in totals.items():
        if len(t) < 2:
            problems.append(f"{period}: bilançoda toplam satırı eksik")
        elif abs(t[ASSETS] - t[LIABILITIES]) > ROUNDING:
            problems.append(f"{period}: aktif {t[ASSETS]:.0f}, pasif {t[LIABILITIES]:.0f}, eşit değil")
    return problems


def ratio_problems(cells: list[Cell]) -> list[str]:
    """Rasyo tablosu doğru aya mı ait? Vadesiz mevduat oranını kendimiz hesaplayıp karşılaştırırız."""
    deposits: dict[str, dict[str, float]] = {}
    ratios: dict[str, float] = {}
    periods = {c.period for c in cells if c.table == "rasyolar"}
    for c in cells:
        if c.table == "mevduat_vade" and c.line == "TOPLAM MEVDUAT":
            deposits.setdefault(c.period, {})[c.column] = c.value
        if c.table == "rasyolar" and c.line == DEMAND_RATIO:
            ratios[c.period] = c.value
    problems = []
    for period in sorted(periods):
        amounts = deposits.get(period)
        if not amounts or period not in ratios:
            problems.append(f"{period}: rasyolar mevduat tablosuyla karşılaştırılamadı")
            continue
        ours = amounts["Vadesiz"] / amounts["Toplam"] * 100
        if abs(ours - ratios[period]) > 0.01:
            problems.append(f"{period}: vadesiz oranı rasyolarda {ratios[period]:.2f}, mevduatta {ours:.2f}")
    return problems


def all_problems(cells: list[Cell]) -> list[str]:
    return currency_sum_problems(cells) + balance_problems(cells) + ratio_problems(cells)
