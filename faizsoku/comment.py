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

# Sırayla denenir: biri cevap vermezse, kotası dolduysa ya da yorumu kontrolden geçmezse sıradakine geçilir
# Hafif model başta: birkaç saniyede cevap veriyor, büyükler yoğun saatte 20 saniyeyi geçiyor
MODELS = ("gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.6-flash")
TIMEOUT = 15  # saniye, model başına
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MAX_SENTENCES, MAX_LENGTH = 5, 900
MIN_WORDS = 5  # işaretler dışında; altı "İlk ay 3 milyar TL azalış." gibi açıklamasız kalıyor

PROMPT = """Bir bankanın hazine ekibine, aşağıdaki senaryonun sonucunu dört kısa cümleyle anlat.

İŞARETLER
{facts}

NASIL OLUŞTU
- {direction}
- Her kalem, faizi yenilenene kadar eski faizde kalır.
- İlk ay yalnızca iki kalem yeni faize geçer: "TCMB ve bankalar" (bankanın verdiği para) ile \
"Repo ve banka borçları" (bankanın aldığı borç). {bigger} Mevduat da krediler de ilk ay hâlâ eski faizdedir.
- Vadeli mevduatın çoğu sonraki üç ayda, ticari krediler {commercial_term} ay içinde yenilenir.
- Taksitli krediler ve sabit faizli tahviller yıllara yayılarak yenilenir.
- {deposit}

CÜMLELER
- Birinci cümle {{FAIZ}} ve {{TOPLAM}} ile bir yıllık net faiz gelirinin nasıl değiştiğini söyler.
- İkinci cümle {{ILK_AY}} ile ilk ayı anlatır: hangi iki kalem hemen değişti, hangisi daha büyük?
- Üçüncü cümle {{EN_COK_ARTIRAN}} için geliri neden yukarı çektiğini açıklar.
- Dördüncü cümle {{EN_COK_AZALTAN}} için geliri neden aşağı çektiğini açıklar.

KURALLAR
- Her cümle yüklemi olan, kendi başına anlaşılan tam bir cümle olsun. Soru sorma.
- Beş işaretin hepsi birer kez geçsin. Cümleye işaretin kendisini yaz, yanındaki metni değil; metni sonra biz
  koyacağız. Örnek: {{HAVA}} = "sıcaklığın 5 derece artması" olsaydı "{{HAVA}} dondurma satışını yükseltiyor."
  yazardın.
- Cümle, metin yerine konunca düzgün okunsun. İşaretin sonuna ek getirme.
- Hiç rakam yazma, sayıyı yazıyla da yazma.
- Yalnızca buradaki bilgiyi kullan. Tavsiye verme, geleceği tahmin etme, başka banka ya da kurum adı anma.
- Sade Türkçe yaz. "Neticesinde", "gerçekleşir" gibi resmî sözler kullanma."""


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


def build_prompt(result: dict) -> str:
    listed = "\n".join(f"- {{{mark}}} = {text}" for mark, text in facts(result).items())
    if result["shock_bp"] > 0:
        direction = "Faiz artınca banka verdiği paradan daha çok kazanır, aldığı borca daha çok faiz öder."
    else:
        direction = "Faiz düşünce banka verdiği paradan daha az kazanır, aldığı borca daha az faiz öder."
    # İlk ay net etki faizle aynı yöndeyse, hemen yenilenen para hemen yenilenen borçtan fazladır
    more_assets = (result["monthly_change"][0] > 0) == (result["shock_bp"] > 0)
    bigger = f"Bu ikisinden {'verdiği para' if more_assets else 'aldığı borç'} daha büyük."
    beta = result["assumptions"]["deposit_beta"]
    follows = "tam" if beta == 1 else "eksik" if beta < 1 else "fazlasıyla"
    return PROMPT.format(
        facts=listed,
        direction=direction,
        bigger=bigger,
        deposit=f"Bu senaryoda mevduat faizi piyasadaki değişimi {follows} izliyor.",
        commercial_term=result["assumptions"]["commercial_term"],
    )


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
    values, prompt = facts(result), build_prompt(result)
    failures, retry = [], ""
    for model in MODELS:
        try:
            sentences = ask(model, prompt + retry)
        except CommentFailed as error:
            failures.append(f"{model}: {error}")
            continue
        found = problems(sentences, set(values))
        if not found:
            return {"sentences": [fill(s, values) for s in sentences], "model": model}
        failures.append(f"{model}: {', '.join(found)}")
        retry = f"\n\nÖnceki deneme reddedildi: {', '.join(found)}. Kurallara uy."
    raise CommentFailed("; ".join(failures))
