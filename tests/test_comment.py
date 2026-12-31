from urllib.error import HTTPError

import pytest
from fastapi.testclient import TestClient

from api import index
from faizsoku import comment
from faizsoku.comment import (
    MODELS,
    TIMING,
    CommentFailed,
    build_prompt,
    draft,
    facts,
    fill,
    problems,
    write_comment,
)

RESULT = {
    "shock_bp": -700,
    "base": 797.9,
    "change": 37.6,
    "monthly_change": [-3.4, 3.1, 4.8, 6.5, 1.8],
    "items": [
        {"name": "TCMB ve bankalar", "side": "varlık", "impact": -58.6},
        {"name": "Vadeli mevduat", "side": "borç", "impact": 190.1},
        {"name": "Kredi kartları", "side": "varlık", "impact": -6.1},
    ],
}
GOOD = [
    "{FAIZ} bir yıllık net faiz gelirinde {TOPLAM} getiriyor.",
    "{ILK_AY} var, çünkü önce borçlar yenileniyor.",
    "Yukarı çeken {EN_COK_ARTIRAN}, aşağı çeken {EN_COK_AZALTAN}.",
]


def test_facts_carry_the_direction():
    assert facts(RESULT) == {
        "FAIZ": "faizin 7 puan düşmesi",
        "TOPLAM": "38 milyar TL (%4,7) artış",
        "ILK_AY": "ilk ay 3,4 milyar TL azalış",
        "EN_COK_ARTIRAN": "Vadeli mevduat (+190 milyar TL)",
        "EN_COK_AZALTAN": "TCMB ve bankalar (−59 milyar TL)",
    }


def test_direction_flips_with_the_result():
    flipped = facts({**RESULT, "shock_bp": 250, "change": -13.4})
    assert flipped["FAIZ"] == "faizin 2,5 puan artması"
    assert flipped["TOPLAM"] == "13 milyar TL (%1,7) azalış"


def test_numbers_are_put_in_by_code():
    assert write_comment(RESULT, ask=lambda *_: GOOD) == {
        "sentences": [
            "Faizin 7 puan düşmesi bir yıllık net faiz gelirinde 38 milyar TL (%4,7) artış getiriyor.",
            "İlk ay 3,4 milyar TL azalış var, çünkü önce borçlar yenileniyor.",
            "Yukarı çeken Vadeli mevduat (+190 milyar TL), aşağı çeken TCMB ve bankalar (−59 milyar TL).",
        ],
        "model": MODELS[0],
    }


@pytest.mark.parametrize(
    ("sentences", "reason"),
    [
        (["{FAIZ} sonucu {TOPLAM} var, yani 38 milyar."], "rakam"),
        (["{FAIZ} sonucu {TOPLAM} ve {KAR} var."], "bilinmeyen"),
        (["Net faiz geliri artıyor."], "eksik"),
        (["{FAIZ} sonucu {TOPLAM} var {ILK"], "yarım"),
        ([*GOOD * 2], "uzunluk"),
        ([], "uzunluk"),
        ([*GOOD[:2], "{EN_COK_ARTIRAN}, {EN_COK_AZALTAN}."], "kısa"),
        ([*GOOD, "Peki bu kalem geliri neden yukarı çekti?"], "soru"),
    ],
)
def test_bad_comments_are_caught(sentences, reason):
    assert any(reason in p for p in problems(sentences, set(facts(RESULT))))


def test_next_model_is_told_what_was_wrong():
    asked = []

    def ask(model, prompt):
        asked.append((model, prompt))
        return GOOD if len(asked) == 2 else ["38 milyar artar."]

    assert write_comment(RESULT, ask=ask)["model"] == MODELS[1]
    assert [model for model, _ in asked] == list(MODELS[:2])
    assert "rakam yazılmış" in asked[1][1]


def test_next_model_is_used_when_one_does_not_answer():
    def ask(model, _):
        if model != MODELS[-1]:
            raise CommentFailed("Gemini 429 döndü")
        return GOOD

    assert write_comment(RESULT, ask=ask)["model"] == MODELS[-1]


def test_timeout_and_quota_errors_become_comment_failures(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "deneme")
    for error in (TimeoutError(), HTTPError("url", 429, "kota", None, None)):

        def fail(*_, error=error, **__):
            raise error

        monkeypatch.setattr(comment, "urlopen", fail)
        with pytest.raises(CommentFailed):
            comment.ask_gemini(MODELS[0], "soru")


def test_draft_is_shown_when_no_comment_passes():
    written = write_comment(RESULT, ask=lambda *_: ["38 milyar artar."])
    assert written["model"] is None
    assert written["sentences"][0].startswith("Faizin 7 puan düşmesi, bir yıllık")


@pytest.mark.parametrize("shock_bp", [-700, 500])
@pytest.mark.parametrize("deposit_beta", [0, 0.6, 1])
def test_draft_passes_our_own_checks(shock_bp, deposit_beta):
    params = {"shock_bp": shock_bp, "deposit_beta": deposit_beta}
    result = TestClient(index.app).get("/api/py/senaryo", params=params).json()
    assert problems(draft(result), set(facts(result))) == []


def test_reasons_follow_the_side_and_the_shock():
    falling, rising = draft(RESULT), draft({**RESULT, "shock_bp": 700, "monthly_change": [3.4]})
    assert "borca daha az faiz ödüyor" in falling[2]
    assert "paradan daha az faiz kazanıyor" in falling[3]
    assert "borca daha çok faiz ödüyor" in rising[2]
    # İlk ay iki yönde de aynı sebep: hemen yenilenen para, borçtan fazla
    assert "verdiği para aldığı borçtan büyük" in falling[1]
    assert falling[1] == rising[1]


def test_every_item_has_a_timing():
    result = TestClient(index.app).get("/api/py/senaryo", params={"shock_bp": 100}).json()
    assert {i["name"] for i in result["items"]} - {"Vadesiz mevduat"} == set(TIMING)


def test_turkish_capital_letter():
    assert fill("{ILK_AY} görülüyor.", facts(RESULT)).startswith("İlk ay")


def test_prompt_lists_every_mark():
    prompt = build_prompt(RESULT)
    assert all(f"- {{{mark}}} = " in prompt for mark in facts(RESULT))


@pytest.mark.parametrize(("model", "seconds"), [("gemini", 86400), (None, 60)])
def test_draft_is_not_cached_for_long(monkeypatch, model, seconds):
    monkeypatch.setattr(index, "write_comment", lambda _: {"sentences": ["x"], "model": model})
    response = TestClient(index.app).get("/api/py/yorum", params={"shock_bp": 500})
    assert response.headers["cache-control"] == f"public, s-maxage={seconds}"


def test_api_does_not_ask_when_nothing_changes():
    assert TestClient(index.app).get("/api/py/yorum").status_code == 422


def test_only_immediate_items_move_in_the_first_month():
    """Yapay zekâya bunu söylüyoruz; model değişirse cümle de değişmeli."""
    run = TestClient(index.app).get("/api/py/senaryo", params={"shock_bp": -700}).json()
    immediate = sum(
        i["amount"] * (1 if i["side"] == "varlık" else -1)
        for i in run["items"]
        if i["name"] in ("TCMB ve bankalar", "Repo ve banka borçları")
    )
    assert run["monthly_change"][0] == pytest.approx(immediate * -0.07 / 12)
