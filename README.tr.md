# Faiz Şoku

[English](README.md) · **Türkçe**

Faiz değişirse Türkiye'deki bankaların net faiz geliri ne olur? Sorunu yaz ya da sürgüyü oynat, cevabı gör. Hesap BDDK'nın herkese açık verisiyle yapılıyor.

**Canlı:** [faiz-soku.vercel.app](https://faiz-soku.vercel.app) · **Neler öğrendim:** [blog yazısı](https://www.aliosmanilik.dev/blog/faiz-soku)

![Faiz 7 puan düşerse net faiz geliri ilk 12 ayda 38 milyar TL artıyor. Altta etkinin kalemlere ve aylara dağılımı.](docs/images/ekran.png)

Yabancı sermayeli mevduat bankaları, TL taraf, Kasım 2026, ilk 12 ay:

| Faiz | Net faiz geliri (şu an yılda yaklaşık 800 milyar TL) |
|---|---|
| +5 puan | yaklaşık −27 milyar TL |
| −7 puan (piyasanın 12 aylık beklentisine yakın) | yaklaşık +38 milyar TL |

## Nasıl çalışıyor?

```
BDDK Aylık Bülten ──► çekme ──► kontroller ──► SQLite
                                                 │
                                   varsayımlar ──┤
                                                 ▼
                             kalemler ("faizi ne zaman yenileniyor?")
                                                 │
                                                 ▼
                   Next.js ekranı ◄── FastAPI ◄── net faiz geliri
```

Bilançodaki her kaleme tek soru soruluyor: **faizi ne zaman yenileniyor?** O güne kadar eski faiz, sonra yeni faiz işliyor. Varlıklarla borçlar arasındaki fark, net faiz gelirine etkiyi veriyor.

| Dosya | İşi |
|---|---|
| [`faizsoku/bddk.py`](faizsoku/bddk.py) | Tabloları indirir |
| [`faizsoku/checks.py`](faizsoku/checks.py) | Veriye güvenilip güvenilmeyeceğine karar verir |
| [`faizsoku/bank.py`](faizsoku/bank.py) | Veriyi kalemlere çevirir; bütün varsayımlar burada |
| [`faizsoku/nii.py`](faizsoku/nii.py) | Hesabın kendisi: dosya, ağ ve veritabanı yok |
| [`faizsoku/explain.py`](faizsoku/explain.py) | Sonucun nedenini cümleyle anlatır |
| [`faizsoku/ask.py`](faizsoku/ask.py) | Yazılan soruyu sürgü ayarlarına çevirir (Gemini) |
| [`api/index.py`](api/index.py) | Ekranın kullandığı FastAPI uçları |

## Yapay zekâ nerede, nerede değil?

**Var:** soru kutusunda. "Faiz 5 puan düşse ama mevduat faizi yarısı kadar inse?" cümlesini Gemini iki ayara çevirir: faiz −5, mevduat %50. Ayarları kod denetler, hesabı kod yapar, ne anladığı ekranda yazar.

**Yok:** sonucun açıklamasında. Önce onu da Gemini'ye yazdırdım. Sayıları kod yerleştirdiği halde bir denemede sebebi yanlış anlattı: faiz düşünce mevduatın "yüksek getiriyi sürdürdüğü" için geliri artırdığını yazdı. Oysa banka mevduata daha az faiz ödüyor. Sebep zaten hesaptan çıktığı için açıklamayı artık kod yazıyor.

Ücretsiz modeller sık sık "yoğunum" dediği için sırayla üç model deneniyor. Hiçbiri cevap vermezse sürgüler çalışmaya devam ediyor.

## Veride çıkan sorunlar

- **Satır numaraları kayıyor.** Kredi tablosunda 18. satır 2021'de "Toplam Krediler", Ocak 2022'den beri "Yurt Dışı Yerleşiklere Kullandırılan Krediler". Numarayla okumak hata vermeden yanlış sonuç üretirdi, o yüzden satırlar adıyla aranıyor.
- **Vade, açılış vadesi.** Mevduat tablosu ne kadar süre kaldığını göstermiyor. 3 ay vadeyle açılmış mevduat önümüzdeki üç aya eşit yayılıyor.
- **Gelir ve tutar aynı şekilde gruplanmamış.** Türlere ayırınca tüketici kredilerinin faizi %29, diğer kredilerinki %73 çıkıyor. Model bütün kredilerin ortalamasını kullanıyor: %35.
- **Bir tabloda tarih yok.** Rasyo tablosu hangi aya ait olduğunu yazmıyor. İçindeki vadesiz mevduat oranı, mevduat tablosundan yeniden hesaplanıp karşılaştırılıyor. 71 ayın hepsinde tuttu.

Kontrolden geçmeyen ay bildirilir, veritabanına yazılmaz.

## Varsayımlar

BDDK bunları yayınlamıyor. İlk dördü ekrandan değiştirilebiliyor.

| Varsayım | Değer | Dayanağı |
|---|---|---|
| Mevduat faizi piyasayı izler | %100 | Yok, temkinli bir seçim |
| Ticari kredilerin tamamı yenilenir | 6 ayda | Yok, veride yazmıyor |
| Değişken faizli tahvillerin payı | %35 | Hazine'nin TL iç borcundaki pay |
| Kart geliri piyasayı izler | %6 | Merkez Bankası'nın tavanı politika faizini çok az izliyor, bakiyenin bir kısmı da faiz ödemiyor |
| Taksitli kredilerin tamamı yenilenir | 12 ayda (kısa), 36 ayda (uzun) | Kredi tablosundaki vade grupları |
| Sabit faizli tahvillerin tamamı yenilenir | 90 ayda | BDDK'nın açıkladığı ortalama kalan vadenin iki katı |

## Ne kadar güvenilir?

- Model yılda 798 milyar TL'den başlıyor, bankaların son üç ayının yıla çevrilmiş hali 805. Bu yalnızca büyük bir kalemin eksik olmadığını gösterir, çünkü ortalama faizler de aynı rakamlardan geliyor.
- Bağımsız kontrol, faizi 3 ay içinde yenilenen varlıkların borçlara oranı: modelde %112, BDDK'da %121. BDDK'nınki dövizi de içeriyor.
- Döviz ve swap maliyeti hesapta yok.
- Bilanço büyümüyor, faiz ilk gün bütün vadelerde aynı miktarda oynuyor.

Öğrenme amaçlı bir model, yatırım tavsiyesi değildir.

## Çalıştırma

Python 3.12+, Node 22 ve pnpm gerekir. İki ayrı terminalde:

```bash
pip install fastapi uvicorn
uvicorn api.index:app --reload      # API dokümanı: localhost:8000/api/py/docs
```

Soru kutusu için API'yi başlatmadan önce `GEMINI_API_KEY` ortam değişkenini tanımla. Olmadan da sürgüler çalışır.

```bash
pnpm install
pnpm dev                            # localhost:3000
```

Testler ve veriyi güncelleme (anahtar gerekmez):

```bash
pip install httpx pytest ruff
pytest && ruff check .
pnpm test && pnpm typecheck
python -m faizsoku.update --db data/bddk.db
```

Python, FastAPI, SQLite, Next.js ve TypeScript ile yapıldı. Projeyi Claude ile birlikte geliştirdim, kodun büyük kısmını o yazdı.
