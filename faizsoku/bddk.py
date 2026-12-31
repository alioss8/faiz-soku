"""BDDK Aylık Bülten'den tablo çeker.

Site anahtar istemiyor, tabloyu JSON olarak veriyor. Çeviri işi (`parse_report`) ağdan ayrı tutuldu ki
internet olmadan test edilebilsin.

Dikkat: satır numarası kimlik değil. Kredi tablosunda 18. satır 2021'de "Toplam Krediler", 2022'den beri
"Yurt Dışı Yerleşiklere Kullandırılan Krediler". Satırı adıyla ara.
"""
import json
import re
import ssl
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

URL = "https://www.bddk.org.tr/BultenAylik/tr/Home/BasitRaporGetir"
# BDDK'nın sunucusu sertifika zincirinin ara halkasını göndermiyor. Doğrulamayı kapatmak yerine
# eksik halkayı biz veriyoruz.
MISSING_CERT = Path(__file__).parent / "certs" / "globalsign-gcc-r46-ov-tls-ca-2025.pem"

TABLES = {"bilanco": 1, "kar_zarar": 2, "krediler": 3, "mevduat_vade": 10, "rasyolar": 15}
GROUPS = {"sektor": 10001, "mevduat": 10002, "mevduat_yabanci": 10010}
# Rasyo tablosunun başlığında ay ve birim yok. Doğru aya ait olduğunu checks.ratio_problems denetler.
UNDATED_TABLES = {"rasyolar"}
META_COLUMNS = {"BankaAdi", "BasitSira", "Ad", "BasitFont"}


class NotPublished(Exception):
    """İstenen ay henüz yayınlanmamış. Hata değil, beklenen bir durum."""


class UnexpectedFormat(Exception):
    """Sayfanın biçimi değişmiş. Sessizce yanlış veri yazmak yerine dururuz."""


@dataclass(frozen=True)
class Cell:
    period: str  # "2026-11"
    bank_group: str
    table: str
    line_no: int
    line: str
    column: str  # "Tp", "BirAyaKadar"...
    value: float  # milyon TL


def parse_report(payload: dict, period: str, bank_group: str, table: str) -> list[Cell]:
    """BDDK'nın cevabını hücre listesine çevirir. Biçim beklediğimiz gibi değilse hata verir."""
    if not payload.get("success"):
        message = payload.get("error") or "sebep yazmıyor"
        if "en son" in message and "veri bulunmaktadır" in message:
            raise NotPublished(message)
        raise UnexpectedFormat(message)

    report = payload["Json"]
    if table not in UNDATED_TABLES:
        check_caption(report["caption"], period)
    columns = [c["name"] for c in report["colModels"]]
    if not META_COLUMNS <= set(columns):
        raise UnexpectedFormat(f"{table}: beklenen sütunlar yok, gelen: {columns}")

    cells = []
    for row in report["data"]["rows"]:
        if len(row["cell"]) != len(columns):
            raise UnexpectedFormat(f"{table}: satırda {len(row['cell'])}, başlıkta {len(columns)} sütun var")
        values = dict(zip(columns, row["cell"], strict=True))
        for column in columns:
            if column in META_COLUMNS:
                continue
            if not isinstance(values[column], int | float):
                raise UnexpectedFormat(f"{table}, {values['Ad']}, {column}: sayı değil: {values[column]!r}")
            line = " ".join(values["Ad"].split())
            cells.append(
                Cell(period, bank_group, table, int(values["BasitSira"]), line, column, float(values[column]))
            )
    if not cells:
        raise UnexpectedFormat(f"{table} {period}: tablo boş geldi")
    return cells


def check_caption(caption: str, period: str) -> None:
    """Başka bir ayın ya da başka bir birimin verisini yanlışlıkla yazmamak için başlığa bakar."""
    year, month = period.split("-")
    found = re.search(r"Dönem:\s*(\d{4})/(\d{1,2})", caption)
    if not found or (int(found[1]), int(found[2])) != (int(year), int(month)):
        raise UnexpectedFormat(f"{period} istendi, gelen başlık: {caption}")
    if "milyon TL" not in caption:
        raise UnexpectedFormat(f"Birim milyon TL değil: {caption}")


def fetch_report(period: str, bank_group: str, table: str, tries: int = 3) -> list[Cell]:
    year, month = period.split("-")
    form = {
        "tabloNo": TABLES[table],
        "yil": int(year),
        "ay": int(month),
        "paraBirimi": "TL",
        "taraf": GROUPS[bank_group],
    }
    request = Request(URL, urlencode(form).encode(), {"X-Requested-With": "XMLHttpRequest"})
    for attempt in range(1, tries + 1):
        try:
            with urlopen(request, timeout=30, context=ssl_context()) as response:
                payload = json.load(response)
            break
        except OSError:  # bağlantı koptu, zaman aşımı, 5xx
            if attempt == tries:
                raise
            time.sleep(2**attempt)
    return parse_report(payload, period, bank_group, table)


def ssl_context() -> ssl.SSLContext:
    context = ssl.create_default_context()
    context.load_verify_locations(cafile=MISSING_CERT)
    return context
