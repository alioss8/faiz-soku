import pytest

from faizsoku.nii import Item, Side, impact_by_item, item_interest, monthly_nii, nii, nim, repricing_gap

LOAN = Item("Sabit kredi", Side.ASSET, 100, 50, reprices_in=36)


def deposit(beta=1.0, reprices_in=1):
    return Item("Mevduat", Side.LIABILITY, 100, 40, reprices_in=reprices_in, beta=beta)


def bank(**kw):
    return [LOAN, deposit(**kw)]


def test_soksuz_nii():
    assert nii(bank()) == pytest.approx(10)
    assert nim(bank()) == pytest.approx(10)


@pytest.mark.parametrize(
    ("shock_bp", "expected"),
    [
        (-1000, 10 + 10 * 11 / 12),  # mevduat 11 ay boyunca 10 puan ucuz
        (1500, 10 - 15 * 11 / 12),  # 11 ay boyunca 15 puan pahalı: zarar
    ],
)
def test_ilk_ay_eski_faiz_isler(shock_bp, expected):
    assert nii(bank(), shock_bp) == pytest.approx(expected)


def test_hepsi_yenilenince_aylik_sonuc_oturur():
    months = monthly_nii(bank(), 1500)
    assert months[0] * 12 == pytest.approx(10)  # ilk ay hiçbir şey değişmedi
    assert months[-1] * 12 == pytest.approx(-5)  # yeni düzende yıllık 5 zarar


def test_beta_sokun_bir_kismini_yansitir():
    # 15 puanın 0,6'sı = 9 puan → mevduat %49
    assert monthly_nii(bank(beta=0.6), 1500)[-1] * 12 == pytest.approx(1)
    assert nii(bank(beta=0.6), 1500) == pytest.approx(10 - 9 * 11 / 12)


def test_yil_icinde_yenilenmeyen_kalem_etkilenmez():
    assert item_interest(LOAN, 1500) == item_interest(LOAN)
    assert nii(bank(reprices_in=12), 1500) == pytest.approx(10)


def test_hemen_yenilenen_kalem_tum_yil_etkilenir():
    assert nii(bank(reprices_in=0), 1500) == pytest.approx(-5)


def test_kalem_etkileri_toplam_degisime_esit():
    items = bank(beta=0.6) + [Item("Değişken kredi", Side.ASSET, 40, 48, reprices_in=3)]
    impact = impact_by_item(items, 500)
    assert sum(impact.values()) == pytest.approx(nii(items, 500) - nii(items))
    assert impact["Sabit kredi"] == 0
    assert impact["Mevduat"] < 0 < impact["Değişken kredi"]


def test_aylik_toplam_yillik_niiye_esit():
    assert sum(monthly_nii(bank(beta=0.7), 500)) == pytest.approx(nii(bank(beta=0.7), 500))


def test_yeniden_fiyatlama_acigi():
    assert repricing_gap(bank(), within=1) == -100
    assert repricing_gap(bank(), within=36) == 0


def test_acik_eksiyse_faiz_artisi_niiyi_dusurur():
    items = bank()
    assert repricing_gap(items, 3) < 0
    assert nii(items, 100) < nii(items) < nii(items, -100)


@pytest.mark.parametrize("bad", [{"amount": -1}, {"reprices_in": -1}, {"beta": 2}])
def test_sacma_girdi_reddedilir(bad):
    with pytest.raises(ValueError):
        Item(**({"name": "x", "side": Side.ASSET, "amount": 1, "rate": 1, "reprices_in": 1} | bad))


def test_varlik_yoksa_marj_hesaplanmaz():
    with pytest.raises(ValueError):
        nim([deposit()])


def test_ayni_adli_kalemler_reddedilir():
    with pytest.raises(ValueError):
        impact_by_item([LOAN, LOAN], 100)
