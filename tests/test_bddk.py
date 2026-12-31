import copy

import pytest

from faizsoku.bddk import Cell, NotPublished, UnexpectedFormat, parse_report

# BDDK'nın Kasım 2026 cevabından kısaltıldı (yabancı sermayeli mevduat bankaları)
PAYLOAD = {
    "success": True,
    "Json": {
        "caption": "Bilanço (milyon TL), Dönem:2026/11",
        "colModels": [
            {"name": n} for n in ("BankaAdi", "BasitSira", "Ad", "BasitFont", "Tp", "Yp", "Toplam")
        ],
        "data": {
            "rows": [
                {"id": "10", "cell": ["Mevduat-Yabancı", 10, "Krediler*", "", 4321686, 1873945, 6195631]},
                {"id": "21", "cell": ["Mevduat-Yabancı", 21, "İştirakler,  Bağlı", "", 2167, 1911, 4078]},
            ]
        },
    },
}


def parse(payload, period="2026-11"):
    return parse_report(payload, period, "mevduat_yabanci", "bilanco")


def test_every_number_becomes_a_cell():
    cells = parse(PAYLOAD)
    assert len(cells) == 6
    assert cells[0] == Cell("2026-11", "mevduat_yabanci", "bilanco", 10, "Krediler*", "Tp", 4321686)


def test_extra_spaces_in_names_are_cleaned():
    assert parse(PAYLOAD)[3].line == "İştirakler, Bağlı"


def test_unpublished_month_is_not_an_error_in_the_data():
    answer = {"success": False, "error": "2026 yılının en son 11 ayına ait veri bulunmaktadır!"}
    with pytest.raises(NotPublished):
        parse(answer, "2026-12")


def test_other_refusals_stop_the_program():
    with pytest.raises(UnexpectedFormat, match="Sistem hatası"):
        parse({"success": False, "error": "Sistem hatası"})


def test_wrong_month_is_refused():
    with pytest.raises(UnexpectedFormat, match="2026-10 istendi"):
        parse(PAYLOAD, "2026-10")


def test_january_is_not_confused_with_november():
    with pytest.raises(UnexpectedFormat):
        parse(PAYLOAD, "2026-01")


def test_wrong_unit_is_refused():
    payload = copy.deepcopy(PAYLOAD)
    payload["Json"]["caption"] = "Bilanço (bin TL), Dönem:2026/11"
    with pytest.raises(UnexpectedFormat, match="Birim"):
        parse(payload)


def test_missing_number_is_refused():
    payload = copy.deepcopy(PAYLOAD)
    payload["Json"]["data"]["rows"][0]["cell"][4] = None
    with pytest.raises(UnexpectedFormat, match="Krediler"):
        parse(payload)


def test_empty_table_is_refused():
    payload = copy.deepcopy(PAYLOAD)
    payload["Json"]["data"]["rows"] = []
    with pytest.raises(UnexpectedFormat, match="boş"):
        parse(payload)
