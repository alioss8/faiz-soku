from urllib.error import HTTPError

import pytest
from fastapi.testclient import TestClient

from api import index
from faizsoku import ask
from faizsoku.ask import MODELS, NUMBERS, BadQuestion, NoAnswer, check, read_question, to_changes

client = TestClient(index.app)


def answer(**boxes) -> dict:
    return {**dict.fromkeys(NUMBERS), "disarida_kalan": False, **boxes}


@pytest.mark.parametrize(
    ("boxes", "changes"),
    [
        ({"faiz_degisimi": -5, "mevduat_yansimasi": 50}, {"shock_bp": -500, "deposit_beta": 0.5}),
        ({"faiz_eski": 36, "faiz_yeni": 30}, {"shock_bp": -600}),
        ({"faiz_degisimi": -99, "faiz_eski": 36, "faiz_yeni": 28.9}, {"shock_bp": -710}),
        ({"faiz_degisimi": -4, "mevduat_degisimi": -2}, {"shock_bp": -400, "deposit_beta": 0.5}),
        ({"mevduat_yansimasi": 0}, {"deposit_beta": 0}),
        ({"faiz_degisimi": 0}, {"shock_bp": 0}),
        ({"ticari_kredi_ayi": 3, "kart_yansimasi": 10}, {"card_beta": 0.1, "commercial_term": 3}),
    ],
)
def test_boxes_become_settings(boxes, changes):
    assert to_changes(answer(**boxes), shock_bp=100) == changes


def test_deposit_move_uses_the_rate_on_the_screen():
    assert to_changes(answer(mevduat_degisimi=-3.5), shock_bp=-700) == {"deposit_beta": 0.5}


def test_unchanged_deposits_are_plain_zero():
    changes = to_changes(answer(mevduat_degisimi=0), shock_bp=-700)
    assert str(changes["deposit_beta"]) == "0.0"


@pytest.mark.parametrize(
    ("boxes", "message"),
    [
        ({}, "çeviremedim"),
        ({"faiz_degisimi": 40}, "15 puan"),
        ({"faiz_degisimi": -4, "mevduat_degisimi": 2}, "Mevduat"),
        ({"mevduat_degisimi": 2}, "genel faizin"),
        ({"ticari_kredi_ayi": 60}, "36 ay"),
    ],
)
def test_impossible_scenarios_are_explained(boxes, message):
    with pytest.raises(BadQuestion, match=message):
        to_changes(answer(**boxes), shock_bp=0)


@pytest.mark.parametrize("bad", ["metin", None, {"faiz_degisimi": "beş"}, {"faiz_degisimi": True}])
def test_malformed_answers_are_dropped(bad):
    with pytest.raises(NoAnswer):
        check(bad)


def test_next_model_is_asked_when_one_fails():
    asked = []

    def fake(model, _):
        asked.append(model)
        if model == MODELS[0]:
            raise NoAnswer("Gemini 503 döndü")
        return answer(faiz_degisimi=2, disarida_kalan=True)

    assert read_question("soru", 0, ask=fake) == {"changes": {"shock_bp": 200}, "partial": True}
    assert asked == list(MODELS[:2])


@pytest.mark.parametrize("error", [TimeoutError(), HTTPError("url", 429, "kota", None, None)])
def test_timeout_and_quota_mean_no_answer(monkeypatch, error):
    monkeypatch.setenv("GEMINI_API_KEY", "deneme")

    def fail(*_, **__):
        raise error

    monkeypatch.setattr(ask, "urlopen", fail)
    with pytest.raises(NoAnswer):
        ask.ask_gemini(MODELS[0], "soru")


@pytest.mark.parametrize(("error", "status"), [(BadQuestion("Anlamadım"), 400), (NoAnswer("ayrıntı"), 503)])
def test_api_errors(monkeypatch, error, status):
    def fail(*_):
        raise error

    monkeypatch.setattr(index, "read_question", fail)
    response = client.get("/api/py/soru", params={"question": "Faiz artarsa?"})
    assert response.status_code == status
    assert "ayrıntı" not in response.text


def test_api_limits_the_question():
    assert client.get("/api/py/soru", params={"question": "a" * 301}).status_code == 422
