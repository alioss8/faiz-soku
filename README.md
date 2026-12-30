# Faiz Şoku

Faiz değişirse bankanın net faiz gelirine ne olur? Yapım aşamasında.

## Veri

```bash
python -m faizsoku.update
```

[BDDK Aylık Bülten](https://www.bddk.org.tr/BultenAylik/)'den bilanço, kâr-zarar, kredi ve mevduat vade tablolarını 2021'den bugüne çekip `veri.db` dosyasına (SQLite) yazar. Anahtar gerekmez. İlk çalıştırma yaklaşık 5 dakika, sonrakiler birkaç saniye sürer.
