from faizsoku.bddk import Cell
from faizsoku.checks import (
    ASSETS,
    LIABILITIES,
    balance_problems,
    currency_sum_problems,
    missing_periods,
    periods_between,
    ratio_problems,
)


def row(line, tl, fx, total, line_no=1):
    return [
        Cell("2026-11", "sektor", "bilanco", line_no, line, column, value)
        for column, value in (("Tp", tl), ("Yp", fx), ("Toplam", total))
    ]


def test_periods_cross_the_new_year():
    assert periods_between("2025-11", "2026-02") == ["2025-11", "2025-12", "2026-01", "2026-02"]


def test_hole_between_months_is_found():
    assert missing_periods({"2025-11", "2026-01", "2026-02"}) == ["2025-12"]


def test_no_hole():
    assert missing_periods({"2026-01", "2026-02"}) == []
    assert missing_periods(set()) == []


def test_real_row_with_rounding_passes():
    # Kasım 2026, nakit değerler: 15.444 + 87.525 = 102.969, BDDK 102.968 yazıyor
    assert currency_sum_problems(row("Nakit", 15444, 87525, 102968)) == []


def test_wrong_total_is_found():
    assert len(currency_sum_problems(row("Krediler", 100, 50, 170))) == 1


def test_balance_sheet_must_balance():
    good = row(ASSETS, 60, 40, 100, 26) + row(LIABILITIES, 50, 50, 100, 56)
    bad = row(ASSETS, 60, 40, 100, 26) + row(LIABILITIES, 50, 60, 110, 56)
    assert balance_problems(good) == []
    assert "eşit değil" in balance_problems(bad)[0]


def test_missing_total_line_is_found():
    assert "eksik" in balance_problems(row(ASSETS, 60, 40, 100, 26))[0]


def ratio_month(ratio):
    def cell(table, line, column, value):
        return Cell("2026-11", "sektor", table, 1, line, column, value)

    return [
        cell("mevduat_vade", "TOPLAM MEVDUAT", "Vadesiz", 2393579),
        cell("mevduat_vade", "TOPLAM MEVDUAT", "Toplam", 6691151),
        cell("rasyolar", "Vadesiz Mevduat / Toplam Mevduat (%)", "Rasyo", ratio),
    ]


def test_ratio_table_of_another_month_is_found():
    assert ratio_problems(ratio_month(35.77231)) == []
    assert "vadesiz oranı" in ratio_problems(ratio_month(34.9))[0]


def test_ratio_table_that_cannot_be_checked_is_reported():
    assert "karşılaştırılamadı" in ratio_problems(ratio_month(35.77231)[2:])[0]
