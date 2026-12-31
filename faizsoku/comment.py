"""Senaryonun sonucunu yapay zekâya anlattırır.

Hem sayılar hem sebepler koddan gelir. Kod önce doğru ama sade bir taslak yazar, model onu akıcı hale getirir.
Model sayı yazmaz, sayının yerine {TOPLAM} gibi bir işaret koyar; işareti kod doldurur. İçinde rakam olan
ya da işareti eksik yorum gösterilmez. Hiçbir model cevap vermezse taslağın kendisi gösterilir.
"""
import json
import logging
import os
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from faizsoku.nii import Side

logger = logging.getLogger("uvicorn.error")

# Sırayla denenir: biri cevap vermezse, kotası dolduysa ya da yorumu kontrolden geçmezse sıradakine geçilir
# Hafif model başta: birkaç saniyede cevap veriyor, büyükler yoğun saatte 20 saniyeyi geçiyor
MODELS = ("gemini-3.5-flash-lite", "gemini-3.8-flash")
TIMEOUT = 10  # saniye, model başına
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAX_SENTENCES, MAX_LENGTH = 5, 900
MIN_WORDS = 5  # işaretler dışında; altı "İlk ay 3 milyar TL azalış." gibi açıklamasız kalıyor

PROMPT = """Aşağıdaki taslak doğru ama kuru. Bir bankanın hazine ekibi için dört akıcı cümleyle yeniden yaz.

TASLAK
{draft}

İŞARETLERİN YERİNE GELECEK METİNLER
{facts}

KURALLAR
- Taslaktaki her sebep aynen kalsın. Yeni sebep, tavsiye ya da tahmin ekleme.
- İlk ay ile yılın geri kalanı arasındaki bağı kur: önce kim, sonra kim yeni faize geçiyor?
- Cümleye işaretin kendisini yaz, yerine gelecek metni değil. Beş işaretin hepsi birer kez geçsin.
- Cümle, metin yerine konunca düzgün okunsun. İşaretin sonuna ek getirme.
- Hiç rakam yazma, sayıyı yazıyla da yazma. Soru sorma.
- Sade Türkçe yaz, resmî sözler kullanma."""

TIMING = {
    "TCMB ve bankalar": "hemen yeni faize geçiyor",
    "Repo ve banka borçları": "hemen yeni faize geçiyor",
    "Vadeli mevduat": "çoğu ilk ayın ardından üç ay içinde yeni faize geçiyor",
    "Ticari krediler": "ilk aydan sonra parça parça yeni faize geçiyor",
    "Kredi kartları": "ilk aydan sonra yeni faize geçiyor",
    "Değişken faizli tahviller": "ilk aydan sonra yeni faize geçiyor",
    "Taksitli krediler": "yıllara yayılarak yeni faize geçiyor",
    "Sabit faizli tahviller": "yıllara yayılarak yeni faize geçiyor",
}


class CommentFailed(Exception):
    """Modelden cevap alınamadı."""


def number(value: float, digits: int = 0) -> str:
    return f"{abs(value):,.{digits}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def billions(value: float) -> str:
    return f"{number(value, 0 if abs(value) >= 10 else 1)} milyar TL"


def signed(value: float) -> str:
    return f"{'+' if value > 0 else '−'}{billions(value)}"


def facts(result: dict) -> dict[str, str]:
    """İşaret → yerine gelecek metin."""
    points = result["shock_bp"] / 100
    change, first = result["change"], result["monthly_change"][0]
    items = sorted(result["items"], key=lambda i: i["impact"])
    share = number(change / result["base"] * 100, 1)
    return {
        "FAIZ": f"faizin {number(points, 0 if points % 1 == 0 else 1)} puan "
        + ("artması" if points > 0 else "düşmesi"),
        "TOPLAM": f"{billions(change)} (%{share}) {'artış' if change > 0 else 'azalış'}",
        "ILK_AY": f"ilk ay {billions(first)} {'artış' if first > 0 else 'azalış'}",
        "EN_COK_ARTIRAN": f"{items[-1]['name']} ({signed(items[-1]['impact'])})",
        "EN_COK_AZALTAN": f"{items[0]['name']} ({signed(items[0]['impact'])})",
    }


def draft(result: dict) -> list[str]:
    """Doğru ama sade anlatım, işaretleriyle. Sebepleri model değil bu fonksiyon belirler."""
    up = result["shock_bp"] > 0

    def reason(item: dict) -> str:
        if item["side"] == Side.ASSET.value:
            effect = f"banka bu paradan {'daha çok' if up else 'daha az'} faiz kazanıyor"
        else:
            effect = f"banka bu borca {'daha çok' if up else 'daha az'} faiz ödüyor"
        return f"{TIMING[item['name']]} ve {effect}"

    items = sorted(result["items"], key=lambda i: i["impact"])
    # İlk ayın net etkisi faizle aynı yöndeyse, hemen yenilenen para hemen yenilenen borçtan fazladır
    lent_more = (result["monthly_change"][0] > 0) == up
    bigger = "verdiği para aldığı borçtan büyük" if lent_more else "aldığı borç verdiği paradan büyük"
    return [
        "{FAIZ}, bir yıllık net faiz gelirinde {TOPLAM} demek.",
        f"{{ILK_AY}} var: hemen yeni faize geçen kalemlerde bankanın {bigger}, "
        "mevduat ve krediler ise ilk ay hâlâ eski faizde.",
        f"Geliri en çok yukarı çeken kalem {{EN_COK_ARTIRAN}}: {reason(items[-1])}.",
        f"En çok aşağı çeken kalem {{EN_COK_AZALTAN}}: {reason(items[0])}.",
    ]


def build_prompt(result: dict) -> str:
    listed = "\n".join(f"- {{{mark}}} = {text}" for mark, text in facts(result).items())
    return PROMPT.format(draft="\n".join(draft(result)), facts=listed)


def problems(sentences: list[str], known: set[str]) -> list[str]:
    """Modelin yazdığı ham metin gösterilebilir mi?"""
    text = " ".join(sentences)
    used = set(re.findall(r"\{(.*?)\}", text))
    outside = re.sub(r"\{.*?\}", "", text)
    found = []
    if not 1 <= len(sentences) <= MAX_SENTENCES or len(text) > MAX_LENGTH:
        found.append("uzunluk uygun değil")
    if any(len(re.sub(r"\{.*?\}", "", s).split()) < MIN_WORDS for s in sentences):
        found.append("açıklaması olmayan kısa cümle var")
    if "?" in outside:
        found.append("soru sorulmuş")
    if re.search(r"\d", outside):
        found.append("rakam yazılmış")
    if "{" in outside or "}" in outside:
        found.append("yarım kalmış işaret var")
    if used - known:
        found.append(f"bilinmeyen işaret: {sorted(used - known)}")
    if known - used:
        found.append(f"eksik işaret: {sorted(known - used)}")
    return found


def fill(sentence: str, values: dict[str, str]) -> str:
    filled = re.sub(r"\{(.*?)\}", lambda m: values[m[1]], sentence).strip()
    # "i" büyüyünce "İ" olur; Python bunu bilmez
    return ("İ" if filled[0] == "i" else filled[0].upper()) + filled[1:]


def ask_gemini(model: str, prompt: str) -> list[str]:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise CommentFailed("GEMINI_API_KEY tanımlı değil")
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "thinkingConfig": {"thinkingLevel": "low"},
            "responseMimeType": "application/json",
            "responseSchema": {"type": "ARRAY", "items": {"type": "STRING"}},
        },
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": key}
    request = Request(URL.format(model=model), json.dumps(body).encode(), headers)
    try:
        with urlopen(request, timeout=TIMEOUT) as response:
            answer = json.load(response)
        sentences = json.loads(answer["candidates"][0]["content"]["parts"][-1]["text"])
    except HTTPError as error:
        raise CommentFailed(f"Gemini {error.code} döndü") from error
    except (OSError, KeyError, IndexError, ValueError) as error:
        raise CommentFailed(f"Gemini cevabı okunamadı: {type(error).__name__}") from error
    if not isinstance(sentences, list) or not all(isinstance(s, str) and s.strip() for s in sentences):
        raise CommentFailed("Gemini beklenen biçimde cevap vermedi")
    return sentences


def write_comment(result: dict, ask=ask_gemini) -> dict:
    """model boşsa cümleler kodun taslağıdır."""
    values, prompt = facts(result), build_prompt(result)
    retry = ""
    for model in MODELS:
        try:
            sentences = ask(model, prompt + retry)
        except CommentFailed as error:
            logger.warning("%s: %s", model, error)
            continue
        found = problems(sentences, set(values))
        if not found:
            return {"sentences": [fill(s, values) for s in sentences], "model": model}
        logger.warning("%s: %s", model, ", ".join(found))
        retry = f"\n\nÖnceki deneme reddedildi: {', '.join(found)}. Kurallara uy."
    return {"sentences": [fill(s, values) for s in draft(result)], "model": None}
