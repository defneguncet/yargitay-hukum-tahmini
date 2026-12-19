"""Söz öbeği ayrıştırıcısı ve öbek modelinin SHAP hesabı: pytest testler"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from obek import Obekleyici, parcala, sozluk_ogren  # noqa: E402

SOZLUK = {("davalı", "vekili"): 5.0, ("davalı", "vekili", "tarafından", "temyiz", "edilmiştir"): 9.0,
          ("hal", "böyle", "olunca"): 8.0, ("karar", "verilmiştir"): 4.0}


def test_en_uzun_obek_secilir():
    b = [u for *_, u in parcala("Hüküm davalı vekili tarafından temyiz edilmiştir.", SOZLUK)]
    assert b == ["hüküm", "davalı_vekili_tarafından_temyiz_edilmiştir"]


def test_konumlar_ham_metinle_ortusur():
    t = "Hal Böyle Olunca, DAVALI VEKİLİ itiraz etti."
    for b, s, u in parcala(t, SOZLUK):
        assert t[b:s].replace("I", "ı").replace("İ", "i").lower().split() == u.split("_")


def test_noktalama_rakam_ve_simge_obegi_keser():
    for t in ("davalı. Vekili", "davalı 5 vekili", "davalı TARİH vekili", "davalı\nvekili"):
        assert "davalı_vekili" not in Obekleyici(SOZLUK)(t)


def test_birimler_ortusmez():
    t = "Davalı vekili karar verilmiştir hal böyle olunca davalı vekili tarafından temyiz edilmiştir."
    p = parcala(t, SOZLUK)
    assert all(a[1] <= b[0] for a, b in zip(p, p[1:]))


def test_yalniz_obek():
    assert Obekleyici(SOZLUK, yalniz_obek=True)("Hal böyle olunca mahkeme karar verilmiştir.") == ["hal_böyle_olunca", "karar_verilmiştir"]


def test_sozluk_ogrenme_esikleri():
    metin = ["Hal böyle olunca dava reddedildi."] * 30 + ["Mahkeme dava açtı ve reddedildi."] * 30
    s = sozluk_ogren(metin, en_az_karar=20, en_az_pmi=0.5)
    assert ("hal", "böyle", "olunca") in s
    assert not any(o[0] == "ve" or o[-1] == "ve" for o in s)   # durak kelimesiyle başlayıp biten öbek yok
    assert sozluk_ogren(metin, en_az_karar=100) == {}


def test_obek_shap_modelle_tutarli():
    """SHAP toplamı = karar değeri - referans değeri (metinde geçmeyen özniteliklerin payı dahil)."""
    from aciklama import ObekModeli
    from onisleme import girdiler
    from test_proje import BOZMA
    try:
        m = ObekModeli("olgu")
    except FileNotFoundError:
        pytest.skip("öbek modeli eğitilmemiş")
    t = girdiler(BOZMA)["olgu"]
    katki = sum(d for *_, d in m.shap(t))
    x = m.vek.transform([t])
    w = m.lr.coef_[0]
    yok = np.ones(len(w), bool)
    yok[x.indices] = False
    beklenen = float(m.lr.decision_function(x)[0]) - float(m.ortalama @ w + m.lr.intercept_[0])
    assert katki - float(w[yok] @ m.ortalama[yok]) == pytest.approx(beklenen, abs=1e-6)
