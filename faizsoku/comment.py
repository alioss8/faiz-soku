"""Senaryonun sonucunu yapay zekâya anlattırır.

Model sayı yazmaz. Sayının geleceği yere {TOPLAM} gibi bir işaret koyar, sayıyı kod yerleştirir. İçinde
rakam olan ya da bilinmeyen bir işaret kullanan yorum gösterilmez. Artış mı azalış mı olduğu da işaretin
içinde geldiği için tutarların yönünü model değiştiremez.
"""
import json
import os
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen

MODEL = "gemini-3.8-flash"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
TRIES = 2
REQUIRED = {"FAIZ", "TOPLAM"}
MAX_SENTENCES, MAX_LENGTH = 5, 900

PROMPT = """Bir bankanın hazine ekibine, aşağıdaki senaryonun sonucunu 3-4 kısa cümleyle anlat.

SONUÇ
{facts}

NASIL OLUŞTU
- Her kalem, faizi yenilenene kadar eski faizde kalır.
- "TCMB ve bankalar" ile "Repo ve banka borçları" hemen yenilenir.
- Vadeli mevduatın çoğu ilk üç ayda, ticari krediler {commercial_term} ayda yenilenir.
- Taksitli krediler ve sabit faizli tahviller yıllara yayılarak yenilenir.
- Vadesiz mevduata faiz ödenmez. Kredi kartı faizinin tavanını Merkez Bankası belirler, piyasayı az izler.

KURALLAR
- Hiç rakam yazma, sayıyı yazıyla da yazma. Sayı gereken yere yukarıdaki işareti koy: {{TOPLAM}}
- İşaretlerin yerine tam olarak yanlarındaki metin gelecek. Cümleyi ona göre kur, işaretin sonuna ek getirme.
- {{FAIZ}} ve {{TOPLAM}} mutlaka geçsin. Diğerlerini gerekiyorsa kullan.
- İlk cümle sonucu söylesin, sonrakiler nedenini anlatsın: hangi taraf önce yenileniyor?
- Yalnızca buradaki bilgiyi kullan. Tavsiye verme, geleceği tahmin etme, başka banka ya da kurum adı anma.
- Sade Türkçe yaz, süslü söz kullanma."""


class CommentFailed(Exception):
    """Gösterilebilecek bir yorum alınamadı."""


def number(value: float, digits: int = 0) -> str:
    return f"{abs(value):,.{digits}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def billions(value: float) -> str:
    return f"{number(value, 0 if abs(value) >= 10 else 1)} milyar TL"


def signed(value: float) -> str:
    return f"{'+' if value > 0 else '−'}{billions(value)}"


def facts(result: dict) -> dict[str, str]:
    """İşaret → yerine gelecek metin."""
    points = result["shock_bp"] / 100
    change, monthly = result["change"], result["monthly_change"]
    items = sorted(result["items"], key=lambda i: i["impact"])
    strongest = max(range(len(monthly)), key=lambda m: abs(monthly[m]))
    share = number(change / result["base"] * 100, 1)
    return {
        "FAIZ": f"faizin {number(points, 0 if points % 1 == 0 else 1)} puan "
        + ("artması" if points > 0 else "düşmesi"),
        "TOPLAM": f"{billions(change)} (%{share}) {'artış' if change > 0 else 'azalış'}",
        "ILK_AY": f"ilk ay {billions(monthly[0])} {'artış' if monthly[0] > 0 else 'azalış'}",
        "EN_GUCLU_AY": f"{strongest + 1}. ay ({signed(monthly[strongest])})",
        "EN_COK_ARTIRAN": f"{items[-1]['name']} ({signed(items[-1]['impact'])})",
        "EN_COK_AZALTAN": f"{items[0]['name']} ({signed(items[0]['impact'])})",
    }


def build_prompt(result: dict) -> str:
    listed = "\n".join(f"- {{{mark}}} = {text}" for mark, text in facts(result).items())
    return PROMPT.format(facts=listed, commercial_term=result["assumptions"]["commercial_term"])


def problems(sentences: list[str], known: set[str]) -> list[str]:
    """Modelin yazdığı ham metin gösterilebilir mi?"""
    text = " ".join(sentences)
    used = set(re.findall(r"\{(.*?)\}", text))
    outside = re.sub(r"\{.*?\}", "", text)
    found = []
    if not 1 <= len(sentences) <= MAX_SENTENCES or len(text) > MAX_LENGTH:
        found.append("uzunluk uygun değil")
    if re.search(r"\d", outside):
        found.append("rakam yazılmış")
    if "{" in outside or "}" in outside:
        found.append("yarım kalmış işaret var")
    if used - known:
        found.append(f"bilinmeyen işaret: {sorted(used - known)}")
    if REQUIRED - used:
        found.append(f"eksik işaret: {sorted(REQUIRED - used)}")
    return found


def fill(sentence: str, values: dict[str, str]) -> str:
    filled = re.sub(r"\{(.*?)\}", lambda m: values[m[1]], sentence).strip()
    # "i" büyüyünce "İ" olur; Python bunu bilmez
    return ("İ" if filled[0] == "i" else filled[0].upper()) + filled[1:]


def ask_gemini(prompt: str) -> list[str]:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise CommentFailed("GEMINI_API_KEY tanımlı değil")
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.3,
            "responseMimeType": "application/json",
            "responseSchema": {"type": "ARRAY", "items": {"type": "STRING"}},
        },
    }
    headers = {"Content-Type": "application/json", "x-goog-api-key": key}
    try:
        with urlopen(Request(URL, json.dumps(body).encode(), headers), timeout=25) as response:
            answer = json.load(response)
        sentences = json.loads(answer["candidates"][0]["content"]["parts"][-1]["text"])
    except HTTPError as error:
        raise CommentFailed(f"Gemini {error.code} döndü") from error
    except (OSError, KeyError, IndexError, ValueError) as error:
        raise CommentFailed(f"Gemini cevabı okunamadı: {type(error).__name__}") from error
    if not isinstance(sentences, list) or not all(isinstance(s, str) and s.strip() for s in sentences):
        raise CommentFailed("Gemini beklenen biçimde cevap vermedi")
    return sentences


def write_comment(result: dict, ask=ask_gemini) -> list[str]:
    values, prompt = facts(result), build_prompt(result)
    found: list[str] = []
    for _ in range(TRIES):
        retry = f"\n\nÖnceki denemen reddedildi: {', '.join(found)}. Kurallara uy." if found else ""
        sentences = ask(prompt + retry)
        found = problems(sentences, set(values))
        if not found:
            return [fill(s, values) for s in sentences]
    raise CommentFailed(f"Yorum kontrolden geçmedi: {', '.join(found)}")
