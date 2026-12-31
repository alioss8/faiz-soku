import pytest

from faizsoku import bank
from faizsoku.bank import Assumptions, Bulletin, build_items, impact_by_name, spread
from faizsoku.bddk import Cell
from faizsoku.nii import Side, item_interest, nii
from faizsoku.store import connect, write

GROUP = "mevduat_yabanci"

LOANS = {  # satır: (kısa, orta-uzun)
    "Tüketici Kredileri": (50, 50),
    "Taksitli Ticari Krediler": (10, 40),
    "Kredi Kartları": (150, 0),
    "Toplam Krediler": (270, 130),
}
DEPOSITS = {"Vadesiz": 60, "BirAyaKadar": 90, "BirAyUcAy": 160, "UcAyAltiAy": 40, "AltiAyBirYil": 20}
DEPOSITS["BirYil"] = 20


@pytest.fixture
def bulletin():
    """Küçük bir banka: 400 kredi, 90 tahvil, 80 Merkez Bankası; 330 vadeli mevduat, 25 repo."""
    cells = []

    def add(period, table, line, column, value):
        cells.append(Cell(period, GROUP, table, len(cells), line, column, value))

    for line, (short, long) in LOANS.items():
        for column, value in (("KisaTp", short), ("OrtaUzunTp", long), ("ToplamTp", short + long)):
            add("2026-11", "krediler", line, column, value)
    for column, value in DEPOSITS.items():
        add("2026-11", "mevduat_vade", bank.DEPOSIT_LINES[0], column, value)
        add("2026-11", "mevduat_vade", bank.DEPOSIT_LINES[1], column, 0)
    for line, value in zip(bank.SECURITIES, (10, 50, 30), strict=True):
        add("2026-11", "bilanco", line, "Tp", value)
    for line, value in zip(bank.CENTRAL_BANK, (60, 0, 20), strict=True):
        add("2026-11", "bilanco", line, "Tp", value)
    for line, value in zip(bank.MARKET_FUNDING, (20, 5, 0), strict=True):
        add("2026-11", "bilanco", line, "Tp", value)

    income = (bank.LOAN_INCOME, *bank.SECURITIES.values(), *bank.CENTRAL_BANK_INCOME)
    for line in (*income, bank.DEPOSIT_COST, *bank.MARKET_FUNDING_COST):
        add("2026-08", "kar_zarar", line, "Tp", 80)  # ağustosa kadar birikmiş
        add("2026-11", "kar_zarar", line, "Tp", 80 + (40 if line == bank.LOAN_INCOME else 5))
    db = connect(":memory:")
    write(db, cells)
    return Bulletin(db, GROUP, "2026-11")


def total(items, name):
    return sum(i.amount for i in items if i.name == name)


def test_flow_is_the_last_three_months_times_four(bulletin):
    assert bulletin.yearly_flow(bank.LOAN_INCOME) == 160


def test_flow_early_in_the_year_uses_what_has_accumulated():
    db = connect(":memory:")
    write(db, [Cell("2026-02", GROUP, "kar_zarar", 1, "Faiz", "Tp", 10)])
    assert Bulletin(db, GROUP, "2026-02").yearly_flow("Faiz") == 60


def test_wrong_line_name_is_not_silently_zero(bulletin):
    with pytest.raises(LookupError, match="0 satır"):
        bulletin.value("krediler", "Olmayan Satır", "ToplamTp")


def test_no_money_is_lost_or_counted_twice(bulletin):
    items = build_items(bulletin, Assumptions())
    assert sum(i.amount for i in items if i.side is Side.ASSET) == pytest.approx(400 + 90 + 80)
    assert sum(i.amount for i in items if i.side is Side.LIABILITY) == pytest.approx(330 + 60 + 25)
    assert total(items, "Kredi kartları") == 150
    assert total(items, "Taksitli krediler") == pytest.approx(150)
    assert total(items, "Ticari krediler") == pytest.approx(100)


def test_yearly_interest_matches_the_income_statement(bulletin):
    items = build_items(bulletin, Assumptions())
    loans = [i for i in items if i.name in ("Kredi kartları", "Taksitli krediler", "Ticari krediler")]
    assert sum(item_interest(i) for i in loans) == pytest.approx(160)


def test_deposit_opened_for_three_months_renews_in_three_parts():
    parts = spread("Mevduat", Side.LIABILITY, 90, 40, 3)
    assert [(p.amount, p.reprices_in) for p in parts] == [(30, 1), (30, 2), (30, 3)]


def test_impacts_add_up_to_the_change_in_net_interest_income(bulletin):
    items = build_items(bulletin, Assumptions())
    assert sum(impact_by_name(items, 500).values()) == pytest.approx(nii(items, 500) - nii(items))


def test_rate_rise_costs_deposits_and_helps_loans(bulletin):
    impact = impact_by_name(build_items(bulletin, Assumptions()), 500)
    assert impact["Vadeli mevduat"] < 0 < impact["Ticari krediler"]
    assert impact["Vadesiz mevduat"] == 0


def test_faster_commercial_loans_soften_a_rate_rise(bulletin):
    slow = build_items(bulletin, Assumptions(commercial_term=12))
    fast = build_items(bulletin, Assumptions(commercial_term=3))
    assert nii(fast, 500) > nii(slow, 500)


def test_floating_share_must_be_a_share():
    with pytest.raises(ValueError):
        Assumptions(floating_securities=35)
