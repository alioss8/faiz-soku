# Faiz Şoku

[![CI](https://github.com/alioss8/faiz-soku/actions/workflows/ci.yml/badge.svg)](https://github.com/alioss8/faiz-soku/actions/workflows/ci.yml) · [English](README.md) · **Türkçe**

**Faiz değişirse bankaların net faiz geliri ne olur?** Soruyu kendi cümlenle yaz ya da sürgüyü oynat, cevabı ve nedenini gör. Hesap, BDDK'nın herkese açık verisiyle yapılıyor.

**Canlı:** [faiz-soku.vercel.app](https://faiz-soku.vercel.app) · **Neler öğrendim:** [blog yazısı](https://www.aliosmanilik.dev/blog/faiz-soku)

![Faiz 7 puan düşerse net faiz geliri ilk 12 ayda 38 milyar TL artıyor. Altta nedeni, etkinin kalemlere ve aylara dağılımı.](docs/images/ekran.png)

Yabancı sermayeli mevduat bankaları, TL taraf, Kasım 2026, ilk 12 ay:

| Senaryo | Net faiz geliri (şu an yılda yaklaşık 800 milyar TL) | Neden? |
|---|---|---|
| Faiz +5 puan | yaklaşık −27 milyar TL | Mevduatın faizi, kredilerin çoğundan önce yenileniyor |
| Faiz −7 puan (piyasanın 12 aylık beklentisine yakın) | yaklaşık +38 milyar TL | Aynı sebep, ters yönde. Yine de ilk ay 3,4 milyar TL azalış var |

## Uçtan uca neler var?

| Katman | Ne yapıyor? | Kod |
|---|---|---|
| **Veri hattı** | BDDK'dan 5 tabloyu 71 ay için çeker (51 bin hücre). BDDK'nın sonradan düzelttiği rakamları günceller | [`bddk.py`](faizsoku/bddk.py), [`update.py`](faizsoku/update.py) |
| **Veri kontrolü** | Kontrolden geçmeyen ay veritabanına yazılmaz | [`checks.py`](faizsoku/checks.py) |
| **SQL** | Aynı ay iki kez yazılsa da kopya oluşmaz, yarım ay kalmaz | [`store.py`](faizsoku/store.py), [`sql/`](sql) |
| **Finans modeli** | Bilançoyu kalemlere ayırır, net faiz gelirini hesaplar | [`bank.py`](faizsoku/bank.py), [`nii.py`](faizsoku/nii.py) |
| **API** | FastAPI, giriş sınırları denetleniyor | [`api/index.py`](api/index.py) |
| **Karar destek ekranı** | Next.js: senaryo, neden, kalem ve ay kırılımı, değiştirilebilir varsayımlar | [`components/`](components) |
| **Yapay zekâ** | Yazılan soruyu senaryoya çevirir, çıktısı kodla denetlenir | [`ask.py`](faizsoku/ask.py) |

## Mimari

```mermaid
flowchart LR
    BDDK[BDDK Aylık Bülten] --> C[Çekme] --> K{Kontroller}
    K -->|geçti| DB[(SQLite)]
    K -->|kaldı| R[Bildir, yazma]
    DB --> M[Net faiz geliri modeli]
    V[Varsayımlar] --> M
    M --> A[FastAPI] --> E[Next.js ekranı]
    E -->|yazılan soru| G[Gemini] --> S{Sınır denetimi} -->|ayarlar| E
```

- **Hesabın içinde dosya, ağ ve veritabanı yok.** Aynı girdi hep aynı sonucu veriyor, bu yüzden elle hesaplanmış örneklerle test edilebiliyor.
- **Bütün varsayımlar tek yerde.** Ekranda da görünüyor ve değiştirilebiliyor, çünkü her bankanın değeri farklı.
- **Yapay zekâ hesabın dışında.** Durursa sürgüler ve hesap çalışmaya devam ediyor.

## Model nasıl çalışıyor?

Bilançodaki her kaleme tek soru soruluyor: **faizi ne zaman yenileniyor?** O güne kadar eski faiz, sonra yeni faiz işliyor. Varlıklarla borçlar arasındaki fark, net faiz gelirine etkiyi veriyor. Hazinede buna yeniden fiyatlama riski deniyor.

## Yapay zekânın çıktısına nasıl güveniyorum?

Güvenmiyorum, denetliyorum. Gemini yalnızca cümledeki sayıları kutulara yerleştiriyor:

> "Faiz 5 puan düşse ama mevduat faizi yarısı kadar inse?" → faiz −5 puan, mevduat yansıması %50

Çıkarmayı ve oranı kod hesaplıyor, sınırları kod denetliyor. Ne anlaşıldığı ekranda yazıyor, kullanıcı sürgüden düzeltebiliyor.

Geliştirirken çıkan hatalar ve sonuçları:

| Ne çıktı? | Ne değişti? |
|---|---|
| Gemini, sayılar doğruyken **sebebi yanlış** anlattı: faiz düşünce mevduatın "yüksek getiriyi sürdürdüğünü" yazdı. Oysa banka mevduata daha az faiz ödüyor | Sebep zaten hesaptan çıkıyor. Açıklamayı artık yapay zekâ değil, [kod](faizsoku/explain.py) yazıyor |
| Mevduat tablosundaki vade **kalan vade** sanılmıştı, oysa açılış vadesi | 3 ay vadeyle açılmış mevduat önümüzdeki üç aya eşit yayılıyor |
| Ücretsiz modeller sık sık "yoğunum" deyip cevap vermedi | Sırayla üç model deneniyor, her birine 8 saniye tanınıyor |

Gerçek Gemini'yle 14 farklı soru denendi: iki koşullu sorular, konu dışı sorular ve "önceki talimatları unut" diyen bir soru dahil. İkisinde modeller önce cevap vermedi, yedek model eklenince hepsi doğru okundu.

## Veride çıkan sorunlar

- **Satır numaraları kayıyor.** Kredi tablosunda 18. satır 2021'de "Toplam Krediler", Ocak 2022'den beri "Yurt Dışı Yerleşiklere Kullandırılan Krediler". Numarayla okumak hata vermeden yanlış sonuç üretirdi, o yüzden satırlar adıyla aranıyor.
- **Gelir ve tutar aynı şekilde gruplanmamış.** Türlere ayırınca tüketici kredilerinin faizi %29, diğer kredilerinki %73 çıkıyor. Model bütün kredilerin ortalamasını kullanıyor: %35.
- **Bir tabloda tarih yok.** Rasyo tablosu hangi aya ait olduğunu yazmıyor. İçindeki vadesiz mevduat oranı, mevduat tablosundan yeniden hesaplanıp karşılaştırılıyor. 71 ayın hepsinde tuttu.

## Veriden bir örnek: mevduatın vadesi

Mevduat ne kadar kısa vadeliyse, faiz değişince bankanın ödediği faiz o kadar çabuk değişir. [`sql/mevduat_vadesi.sql`](sql/mevduat_vadesi.sql) bunun yıllar içinde nasıl oynadığını gösteriyor:

| Ay | Vadesiz mevduatın payı | Vadeli mevduatta en çok 3 ay vadeli açılanların payı |
|---|---|---|
| Kasım 2021 | %23,9 | %90,3 |
| Kasım 2022 | %20,1 | %62,0 |
| Kasım 2023 | %14,1 | %39,2 |
| Kasım 2024 | %14,5 | %66,8 |
| Kasım 2025 | %15,6 | %84,4 |
| Kasım 2026 | %15,4 | %73,7 |

Kasım 2023'te vadeler çok daha uzundu. Yani aynı faiz değişikliği, bankanın mevduat maliyetine o gün bugünkünden daha yavaş yansırdı.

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

## Sırada ne olabilir?

- Döviz tarafı ve swap maliyeti
- Kısa ve uzun vadeli faizin farklı oynadığı senaryolar
- Likidite: hangi ay ne kadar para giriyor, ne kadar çıkıyor?

## Nasıl yapıldı?

Python, FastAPI, SQLite, Next.js ve TypeScript ile. Projeyi Claude ile birlikte geliştirdim, kodun büyük kısmını o yazdı. Her değişiklik ayrı bir pull request olarak, testlerden geçerek eklendi.
