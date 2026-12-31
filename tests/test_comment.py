import pytest
from fastapi.testclient import TestClient

from api import index
from faizsoku.comment import CommentFailed, build_prompt, facts, fill, problems, write_comment

RESULT = {
    "shock_bp": -700,
    "base": 797.9,
    "change": 37.6,
    "monthly_change": [-3.4, 3.1, 4.8, 6.5, 1.8],
    "items": [
        {"name": "TCMB ve bankalar", "impact": -58.6},
        {"name": "Vadeli mevduat", "impact": 190.1},
        {"name": "Kredi kartları", "impact": -6.1},
    ],
    "assumptions": {"commercial_term": 6},
}
GOOD = ["{FAIZ} net faiz gelirinde {TOPLAM} getiriyor.", "En büyük destek {EN_COK_ARTIRAN}."]


def test_facts_carry_the_direction():
    assert facts(RESULT) == {
        "FAIZ": "faizin 7 puan düşmesi",
        "TOPLAM": "38 milyar TL (%4,7) artış",
        "ILK_AY": "ilk ay 3,4 milyar TL azalış",
        "EN_GUCLU_AY": "4. ay (+6,5 milyar TL)",
        "EN_COK_ARTIRAN": "Vadeli mevduat (+190 milyar TL)",
        "EN_COK_AZALTAN": "TCMB ve bankalar (−59 milyar TL)",
    }


def test_direction_flips_with_the_result():
    flipped = facts({**RESULT, "shock_bp": 250, "change": -13.4})
    assert flipped["FAIZ"] == "faizin 2,5 puan artması"
    assert flipped["TOPLAM"] == "13 milyar TL (%1,7) azalış"


def test_numbers_are_put_in_by_code():
    assert write_comment(RESULT, ask=lambda _: GOOD) == [
        "Faizin 7 puan düşmesi net faiz gelirinde 38 milyar TL (%4,7) artış getiriyor.",
        "En büyük destek Vadeli mevduat (+190 milyar TL).",
    ]


@pytest.mark.parametrize(
    ("sentences", "reason"),
    [
        (["{FAIZ} sonucu {TOPLAM} var, yani 38 milyar."], "rakam"),
        (["{FAIZ} sonucu {TOPLAM} ve {KAR} var."], "bilinmeyen"),
        (["Net faiz geliri artıyor."], "eksik"),
        (["{FAIZ} sonucu {TOPLAM} var {ILK"], "yarım"),
        ([*GOOD * 3], "uzunluk"),
        ([], "uzunluk"),
    ],
)
def test_bad_comments_are_caught(sentences, reason):
    assert any(reason in p for p in problems(sentences, set(facts(RESULT))))


def test_second_try_is_told_what_was_wrong():
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return GOOD if len(prompts) == 2 else ["38 milyar artar."]

    assert len(write_comment(RESULT, ask=ask)) == 2
    assert "rakam yazılmış" in prompts[1]


def test_comment_that_never_passes_is_not_shown():
    with pytest.raises(CommentFailed, match="rakam"):
        write_comment(RESULT, ask=lambda _: ["38 milyar artar."])


def test_turkish_capital_letter():
    assert fill("{ILK_AY} görülüyor.", facts(RESULT)).startswith("İlk ay")


def test_prompt_lists_every_mark():
    prompt = build_prompt(RESULT)
    assert all(f"- {{{mark}}} = " in prompt for mark in facts(RESULT))


def test_api_hides_the_reason_from_visitors(monkeypatch):
    def fail(_):
        raise CommentFailed("gizli ayrıntı")

    monkeypatch.setattr(index, "write_comment", fail)
    response = TestClient(index.app).get("/api/py/yorum", params={"shock_bp": 500})
    assert response.status_code == 503
    assert "gizli" not in response.text
    assert "cache-control" not in response.headers


def test_api_does_not_ask_when_nothing_changes():
    assert TestClient(index.app).get("/api/py/yorum").status_code == 422
