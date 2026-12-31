"""Depodaki gerçek veriyle uçtan uca."""
import pytest
from fastapi.testclient import TestClient

from api.index import app

client = TestClient(app)


def get(**params):
    response = client.get("/api/py/senaryo", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_no_shock_changes_nothing():
    result = get()
    assert result["change"] == 0
    assert result["monthly_change"] == [0] * 12


def test_numbers_on_the_screen_agree_with_each_other():
    result = get(shock_bp=500)
    assert result["shocked"] - result["base"] == pytest.approx(result["change"])
    assert sum(i["impact"] for i in result["items"]) == pytest.approx(result["change"])
    assert sum(result["monthly_change"]) == pytest.approx(result["change"])


def test_model_starts_close_to_the_reported_income():
    result = get()
    assert result["base"] == pytest.approx(result["reported"], rel=0.05)


def test_assumption_from_the_screen_reaches_the_calculation():
    assert get(shock_bp=500, deposit_beta=0.8)["change"] > get(shock_bp=500)["change"]


@pytest.mark.parametrize("params", [{"shock_bp": 5000}, {"deposit_beta": -1}, {"commercial_term": 0}])
def test_nonsense_is_refused(params):
    assert client.get("/api/py/senaryo", params=params).status_code == 422
