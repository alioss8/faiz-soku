"""Sonucun nedenini cümleyle anlatır. Yapay zekâ yok: sebep, hesabın kendisinden çıkıyor.

Bunu önce Gemini'ye yazdırdık. Sayıları kod yerleştirdiği halde bir denemede sebebi yanlış anlattı.
"""
from faizsoku.nii import Side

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


def number(value: float, digits: int = 0) -> str:
    return f"{abs(value):,.{digits}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def billions(value: float) -> str:
    return f"{number(value, 0 if abs(value) >= 10 else 1)} milyar TL"


def explain(result: dict) -> list[str]:
    first = result["monthly_change"][0]
    if round(result["change"], 1) == 0 or round(first, 1) == 0:
        return []
    up = result["shock_bp"] > 0

    def reason(item: dict) -> str:
        if item["side"] == Side.ASSET.value:
            effect = f"banka bu paradan {'daha çok' if up else 'daha az'} faiz kazanıyor"
        else:
            effect = f"banka bu borca {'daha çok' if up else 'daha az'} faiz ödüyor"
        return f"{TIMING[item['name']]} ve {effect}"

    items = sorted(result["items"], key=lambda i: i["impact"])
    worst, best = items[0], items[-1]
    # İlk ayın net etkisi faizle aynı yöndeyse, hemen yenilenen para hemen yenilenen borçtan fazladır
    lent_more = (first > 0) == up
    bigger = "verdiği para aldığı borçtan büyük" if lent_more else "aldığı borç verdiği paradan büyük"
    return [
        f"İlk ay {billions(first)} {'artış' if first > 0 else 'azalış'} var: hemen yeni faize geçen "
        f"kalemlerde bankanın {bigger}. Mevduat ve krediler ilk ay hâlâ eski faizde.",
        f"Bir yılda en çok artıran kalem {best['name']} (+{billions(best['impact'])}): {reason(best)}.",
        f"En çok azaltan kalem {worst['name']} (−{billions(worst['impact'])}): {reason(worst)}.",
    ]
