# Faiz Şoku

Faiz değişirse bankanın net faiz gelirine ne olur? Yapım aşamasında.

## Veri

```bash
python -m faizsoku.update --db data/bddk.db
```

[BDDK Aylık Bülten](https://www.bddk.org.tr/BultenAylik/)'den bilanço, kâr-zarar, kredi ve mevduat vade tablolarını 2021'den bugüne çekip SQLite dosyasına yazar. Anahtar gerekmez. İlk çalıştırma yaklaşık 5 dakika, sonrakiler birkaç saniye sürer.

## Çalıştırma

Python 3.12+, Node 22 ve pnpm gerekir. İki ayrı terminalde:

```bash
pip install fastapi uvicorn
uvicorn api.index:app --reload
```

```bash
pnpm install
pnpm dev
```

Site http://localhost:3000, API dokümanı http://localhost:8000/api/py/docs adresinde açılır.
