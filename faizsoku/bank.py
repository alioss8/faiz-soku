"""BDDK verisini hesabın anlayacağı kalemlere çevirir. Yalnızca TL taraf.

BDDK tutarı ve açılış vadesini veriyor, "faizi ne zaman yenileniyor?" sorusunu vermiyor. O boşluğu
`Assumptions` dolduruyor: her varsayım tek yerde, ekranda gösteriliyor ve değiştirilebiliyor.
"""
from dataclasses import dataclass

from faizsoku.nii import Item, Side, item_interest

LAST_MONTHS = 3  # ortalama faizler son 3 ayın gelir ve giderinden hesaplanır


@dataclass(frozen=True)
class Assumptions:
    """Beta: piyasa faizi 1 puan oynayınca kalemin faizi kaç puan oynar."""

    deposit_beta: float = 1.0
    # Kart faizinin tavanını TCMB belirliyor. Politika faizi %50'den %36'ya inerken aylık tavan sadece
    # 0,17 puan (yılda yaklaşık 2 puan) indi, yani değişimin %15'i yansıdı.
    # Bakiyenin de yaklaşık %40'ı faiz ödüyor: 0,15 x 0,40 = 0,06.
    card_beta: float = 0.06
    # Hazine'nin TL iç borcunun %35'i değişken faizli (8,3 trilyonun 2,9'u, Kasım 2026)
    floating_securities: float = 0.35
    # Kredilerin tamamen yenilenmesi kaç ay sürer
    commercial_term: int = 6
    short_loan_term: int = 12
    long_loan_term: int = 36
    # Sabit faizli tahviller: BDDK'ya göre ortalama kalan vade 1.353 gün; hepsi iki katında dolar sayılıyor
    fixed_securities_term: int = 90

    def __post_init__(self):
        if not 0 <= self.floating_securities <= 1:
            raise ValueError("Değişken faizli tahvil payı 0 ile 1 arasında olmalı")


# Mevduat dilimi → en uzun açılış vadesi (ay)
DEPOSIT_TERMS = {"BirAyaKadar": 1, "BirAyUcAy": 3, "UcAyAltiAy": 6, "AltiAyBirYil": 12, "BirYil": 24}
DEPOSIT_LINES = (
    "TP Mevduat / Katılım Fonları - Yurt İçi Yerleşik",
    "TP Mevduat / Katılım Fonları - Yurt Dışı Yerleşik",
)

SECURITIES = {  # bilanço satırı → kâr-zarar satırı
    "Gerçeğe Uygun Değer Farkı K/Z Yan. Menk. Değ.": (
        "Gerçeğe Uygun Değer Farkı K/Z Yan. Menk. Değ. Alınan Faizler"
    ),
    "GUD Farkı Diğer Kapsamlı Gelire Yan. Menk. Değ.": (
        "GUD Farkı Diğer Kapsamlı Gelire Yansıtılan Menkul Değerlerden Alınan Faizler"
    ),
    "İtfa Edilmiş Maliyeti Üzerinden Değerlenen Menkul Değerler": (
        "İtfa Edilmiş Maliyeti Üzerinden Değerlenen Menkul Değerlerden Alınan Faizler"
    ),
}
CENTRAL_BANK = ("T.C. Merkez Bankasından Alacaklar", "Bankalardan Alacaklar", "Zorunlu Karşılıklar")
CENTRAL_BANK_INCOME = (
    "Bankalardan Alınan Faizler (Gelirler)",
    "Diğer Faiz ve Faiz Benzeri Gelirler (Diğer Gelirler)",
)
MARKET_FUNDING = ("Repo İşlemlerinden Sağlanan Fonlar", "Bankalara Borçlar", "Para Piyasalarına Borçlar")
MARKET_FUNDING_COST = (
    "Repo İşlemlerine Verilen Faizler",
    "Bankalara Verilen Faizler (Giderler)",
    "Para Piy.İşl.Verilen Faizler",
)
LOAN_INCOME = "Kredilerden Alınan Faizler (Kar Payları)"
DEPOSIT_COST = "Mevduata Verilen Faizler (Katılım Fonlarına Ödenen Kar Payları)"
SENSITIVE_RATIO = (
    "3 Aya Kadar Vadede Faize Duyarlı Aktifler / 3 Aya Kadar Vadede Faize Duyarlı Pasifler (%)"
)
NET_INTEREST = "NET FAİZ (KAR PAYI) GELİRİ (GİDERİ) (15-23)"


class Bulletin:
    """Bir bankacılık grubunun BDDK tablolarını adıyla okur."""

    def __init__(self, db, bank_group: str, period: str):
        self.db, self.bank_group, self.period = db, bank_group, period

    def value(self, table: str, line: str, column: str, period: str | None = None) -> float:
        rows = self.db.execute(
            "SELECT value FROM bddk WHERE bank_group = ? AND period = ? AND tbl = ? AND line = ? AND col = ?",
            (self.bank_group, period or self.period, table, line, column),
        ).fetchall()
        if len(rows) != 1:
            raise LookupError(f"{period or self.period} {table} '{line}' {column}: {len(rows)} satır bulundu")
        return rows[0][0]

    def yearly_flow(self, *lines: str) -> float:
        """Son 3 ayın faizini yıla çevirir. Kâr-zarar tablosu ocaktan beri birikerek gelir."""
        year, month = self.period.split("-")
        if int(month) <= LAST_MONTHS:
            start = None  # yılın başındayız: birikenin tamamı
        else:
            start = f"{year}-{int(month) - LAST_MONTHS:02d}"
        total = sum(self.value("kar_zarar", line, "Tp") for line in lines)
        if start is None:
            return total * 12 / int(month)
        return (total - sum(self.value("kar_zarar", line, "Tp", start) for line in lines)) * 12 / LAST_MONTHS


def spread(name: str, side: Side, amount: float, rate: float, term: int, beta: float = 1.0) -> list[Item]:
    """Tutarı eşit parçalara böler, her ay bir parça yenilenir.

    BDDK açılış vadesini yazıyor. 3 ay vadeli açılmış mevduatın bir kısmı bu ay, bir kısmı üçüncü ay dolar.
    """
    part = amount / term
    return [Item(name, side, part, rate, reprices_in=month, beta=beta) for month in range(1, term + 1)]


def build_items(bulletin: Bulletin, a: Assumptions) -> list[Item]:
    b = bulletin
    asset, debt = Side.ASSET, Side.LIABILITY

    def loan(line, column="ToplamTp"):
        return b.value("krediler", line, column)

    def rate_of(flow, amount):
        return flow / amount * 100 if amount else 0.0

    # Krediler. Tür bazında faiz gelirleri tutarlarla aynı grupta değil (tüketici %29, diğer %73 çıkıyor),
    # o yüzden hepsine toplam kredinin ortalama faizi veriliyor. Şokun etkisi bundan değişmez.
    total = loan("Toplam Krediler")
    loan_rate = rate_of(b.yearly_flow(LOAN_INCOME), total)
    cards = loan("Kredi Kartları")
    installment = ("Tüketici Kredileri", "Taksitli Ticari Krediler")
    short = sum(loan(line, "KisaTp") for line in installment)
    long = sum(loan(line, "OrtaUzunTp") for line in installment)
    items = [Item("Kredi kartları", asset, cards, loan_rate, reprices_in=1, beta=a.card_beta)]
    items += spread("Taksitli krediler", asset, short, loan_rate, a.short_loan_term)
    items += spread("Taksitli krediler", asset, long, loan_rate, a.long_loan_term)
    items += spread("Ticari krediler", asset, total - cards - short - long, loan_rate, a.commercial_term)

    securities = sum(b.value("bilanco", line, "Tp") for line in SECURITIES)
    securities_rate = rate_of(b.yearly_flow(*SECURITIES.values()), securities)
    floating = securities * a.floating_securities
    items += spread("Değişken faizli tahviller", asset, floating, securities_rate, 3)
    items += spread(
        "Sabit faizli tahviller", asset, securities - floating, securities_rate, a.fixed_securities_term
    )

    central = sum(b.value("bilanco", line, "Tp") for line in CENTRAL_BANK)
    central_rate = rate_of(b.yearly_flow(*CENTRAL_BANK_INCOME), central)
    items.append(Item("TCMB ve bankalar", asset, central, central_rate, reprices_in=0))

    amounts = {c: sum(b.value("mevduat_vade", line, c) for line in DEPOSIT_LINES) for c in DEPOSIT_TERMS}
    deposit_rate = rate_of(b.yearly_flow(DEPOSIT_COST), sum(amounts.values()))
    for column, term in DEPOSIT_TERMS.items():
        items += spread("Vadeli mevduat", debt, amounts[column], deposit_rate, term, a.deposit_beta)
    demand = sum(b.value("mevduat_vade", line, "Vadesiz") for line in DEPOSIT_LINES)
    items.append(Item("Vadesiz mevduat", debt, demand, 0.0, reprices_in=0, beta=0.0))

    funding = sum(b.value("bilanco", line, "Tp") for line in MARKET_FUNDING)
    funding_rate = rate_of(b.yearly_flow(*MARKET_FUNDING_COST), funding)
    items.append(Item("Repo ve banka borçları", debt, funding, funding_rate, reprices_in=0))
    return items


def impact_by_name(items: list[Item], shock_bp: float) -> dict[str, float]:
    """Şokun etkisi, aynı adlı parçalar toplanmış halde."""
    impact: dict[str, float] = {}
    for item in items:
        impact[item.name] = impact.get(item.name, 0) + item_interest(item, shock_bp) - item_interest(item)
    return impact
