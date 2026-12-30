"""Net faiz geliri (NII) hesabı. Dosya, ağ ve veritabanı yok: aynı girdi hep aynı sonucu verir.

Her kaleme tek bir soru sorar: "Faizin ne zaman yenileniyor?" O aya kadar eski faiz, sonra yeni faiz işler.

Varsayımlar:
- Paralel şok: piyasa faizi ilk gün, bütün vadelerde aynı miktarda oynar ve orada kalır.
- Durağan bilanço: vadesi dolan kalem aynı tutarla yenilenir, bilanço büyümez.
- Basit faiz: ay içinde faizin faizi hesaplanmaz.
"""
from dataclasses import dataclass
from enum import Enum

MONTHS = 12
BP_PER_POINT = 100  # 100 baz puan = 1 puan


class Side(Enum):
    ASSET = "varlık"  # faiz kazandırır: kredi, tahvil
    LIABILITY = "borç"  # faiz ödetir: mevduat


@dataclass(frozen=True)
class Item:
    name: str
    side: Side
    amount: float
    rate: float  # yıllık faiz, yüzde: 40 → %40
    reprices_in: int  # faizi kaç ay sonra yenileniyor; 0 = hemen
    beta: float = 1.0  # piyasa 1 puan oynayınca bu kalemin faizi kaç puan oynar

    def __post_init__(self):
        if self.amount < 0:
            raise ValueError(f"{self.name}: tutar eksi olamaz")
        if self.reprices_in < 0:
            raise ValueError(f"{self.name}: yenilenme ayı eksi olamaz")
        if not 0 <= self.beta <= 1.5:
            raise ValueError(f"{self.name}: beta 0 ile 1,5 arasında olmalı")

    @property
    def sign(self) -> int:
        return 1 if self.side is Side.ASSET else -1


def rate_in_month(item: Item, month: int, shock_bp: float) -> float:
    """Kalemin o aydaki yıllık faizi. Aylar 1'den başlar."""
    if month <= item.reprices_in:
        return item.rate  # henüz yenilenmedi, eski faizde kilitli
    return item.rate + shock_bp / BP_PER_POINT * item.beta


def item_interest(item: Item, shock_bp: float = 0, months: int = MONTHS) -> float:
    """Kalemin dönem boyunca NII'ye katkısı: varlıkta artı, borçta eksi."""
    rates = (rate_in_month(item, m, shock_bp) for m in range(1, months + 1))
    return item.sign * sum(item.amount * r / 100 / 12 for r in rates)


def monthly_nii(items: list[Item], shock_bp: float = 0, months: int = MONTHS) -> list[float]:
    return [
        sum(i.sign * i.amount * rate_in_month(i, m, shock_bp) / 100 / 12 for i in items)
        for m in range(1, months + 1)
    ]


def nii(items: list[Item], shock_bp: float = 0) -> float:
    """12 aylık net faiz geliri: alınan faiz eksi ödenen faiz."""
    return sum(item_interest(i, shock_bp) for i in items)


def nim(items: list[Item], shock_bp: float = 0) -> float:
    """Net faiz marjı (%): NII'nin faiz kazandıran varlıklara oranı."""
    assets = sum(i.amount for i in items if i.side is Side.ASSET)
    if assets == 0:
        raise ValueError("Faiz kazandıran varlık yok, marj hesaplanamaz")
    return nii(items, shock_bp) / assets * 100


def impact_by_item(items: list[Item], shock_bp: float) -> dict[str, float]:
    """Şokun NII'ye etkisi hangi kalemden geliyor? Toplamı, NII'deki değişime eşittir."""
    names = [i.name for i in items]
    if len(set(names)) != len(names):
        raise ValueError("Aynı adda iki kalem var")
    return {i.name: item_interest(i, shock_bp) - item_interest(i) for i in items}


def repricing_gap(items: list[Item], within: int) -> float:
    """Yeniden fiyatlama açığı: verilen ay içinde faizi yenilenecek varlıklar eksi borçlar.

    Eksiyse borçlar daha önce yenileniyor demektir: faiz artışı NII'yi düşürür.
    """
    return sum(i.sign * i.amount for i in items if i.reprices_in <= within)
