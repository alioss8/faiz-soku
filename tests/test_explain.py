import pytest
from fastapi.testclient import TestClient

from api import index
from faizsoku.explain import TIMING, explain

client = TestClient(index.app)


def scenario(**params) -> dict:
    return client.get("/api/py/senaryo", params=params).json()


def test_falling_rates():
    first, best, worst = scenario(shock_bp=-700)["explanation"]
    assert first.startswith("İlk ay 3,4 milyar TL azalış var")
    assert "verdiği para aldığı borçtan büyük" in first
    assert "Vadeli mevduat (+190 milyar TL)" in best and "borca daha az faiz ödüyor" in best
    assert "TCMB ve bankalar (−59 milyar TL)" in worst and "paradan daha az faiz kazanıyor" in worst


def test_rising_rates_flip_the_reasons():
    first, best, worst = scenario(shock_bp=500)["explanation"]
    assert "artış var" in first and "verdiği para aldığı borçtan büyük" in first
    assert "TCMB ve bankalar" in best and "paradan daha çok faiz kazanıyor" in best
    assert "Vadeli mevduat" in worst and "borca daha çok faiz ödüyor" in worst


def test_a_bank_that_borrowed_more_gains_first_when_rates_fall():
    result = scenario(shock_bp=-700)
    first = explain({**result, "monthly_change": [1.8]})[0]
    assert "1,8 milyar TL artış" in first and "aldığı borç verdiği paradan büyük" in first


def test_nothing_to_explain():
    assert scenario(shock_bp=0)["explanation"] == []


def test_every_item_has_a_timing():
    names = {i["name"] for i in scenario(shock_bp=100)["items"]}
    assert names - {"Vadesiz mevduat"} == set(TIMING)


@pytest.mark.parametrize("shock_bp", [-700, 500])
def test_only_immediate_items_move_in_the_first_month(shock_bp):
    """Açıklama bunu söylüyor; hesap değişirse cümle de değişmeli."""
    result = scenario(shock_bp=shock_bp)
    immediate = sum(
        i["amount"] * (1 if i["side"] == "varlık" else -1)
        for i in result["items"]
        if TIMING.get(i["name"], "").startswith("hemen")
    )
    assert result["monthly_change"][0] == pytest.approx(immediate * shock_bp / 10000 / 12)
