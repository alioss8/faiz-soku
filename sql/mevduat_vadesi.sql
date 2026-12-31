-- TL mevduatın ne kadarı vadesiz, vadelinin ne kadarı en çok 3 ay vadeyle açılmış?
WITH mevduat AS (
    SELECT
        period,
        SUM(value) AS toplam,
        SUM(value) FILTER (WHERE col = 'Vadesiz') AS vadesiz,
        SUM(value) FILTER (WHERE col IN ('BirAyaKadar', 'BirAyUcAy')) AS kisa
    FROM bddk
    WHERE tbl = 'mevduat_vade'
      AND line IN (
          'TP Mevduat / Katılım Fonları - Yurt İçi Yerleşik',
          'TP Mevduat / Katılım Fonları - Yurt Dışı Yerleşik'
      )
      AND col <> 'Toplam'
    GROUP BY period
)
SELECT
    period AS ay,
    ROUND(100 * vadesiz / toplam, 1) AS vadesiz_yuzde,
    ROUND(100 * kisa / (toplam - vadesiz), 1) AS kisa_vadeli_yuzde
FROM mevduat
WHERE period LIKE '%-11'
ORDER BY period;
