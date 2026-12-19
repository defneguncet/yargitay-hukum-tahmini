"""Etiketleme, sızıntı temizliği ve SHAP hesabının doğruluğu: pytest testler"""
import re
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from onisleme import RE_BOZMA, RE_ONAMA, etiket, girdiler, sizinti_sil  # noqa: E402

OLAY = ("MAHKEMESİ : İş Mahkemesi\nTaraflar arasındaki davada verilen karar temyiz edilmekle dosya incelendi, gereği düşünüldü:\n"
        "Davacı, kıdem tazminatının ödenmesini istemiştir. Davalı, işçinin devamsızlık yaptığını savunarak davanın reddini dilemiştir. "
        "Mahkemece tanık anlatımlarına dayanılarak davanın kabulüne karar verilmiştir. Hüküm davalı vekilince temyiz edilmiştir.\n")
ONAMA = OLAY + "Dosyadaki yazılara göre yerinde bulunmayan temyiz itirazlarının reddiyle usul ve yasaya uygun hükmün ONANMASINA, 01.02.2018 gününde oybirliğiyle karar verildi."
BOZMA = OLAY + "Devamsızlık tutanakları değerlendirilmeden eksik inceleme ile karar verilmesi hatalı olup bozmayı gerektirmiştir.\nSONUÇ: Hükmün BOZULMASINA, 01.02.2018 gününde karar verildi."


def test_etiket():
    assert etiket(ONAMA) == (0, None)
    assert etiket(BOZMA) == (1, None)


def test_karma_ve_duzeltilerek_onama_elenir():
    assert etiket(BOZMA + " Diğer hükmün ONANMASINA karar verildi.")[0] is None
    assert etiket(OLAY + "Hükmün DÜZELTİLEREK ONANMASINA karar verildi.")[0] is None


def test_onceki_bozma_etiketi_etkilemez():
    t = ONAMA.replace("Davacı, kıdem", "Önceki hükmün bozulmasına karar verilmişti. Davacı, kıdem")
    assert etiket(t) == (0, None)


@pytest.mark.parametrize("t", [ONAMA, BOZMA])
def test_hukum_girdiye_sizmaz(t):
    g = girdiler(t)
    assert g["bolundu"] and "kıdem tazminatının" in g["olgu"]
    for x in (g["olgu"], g["gerekce"]):
        assert not RE_ONAMA.search(x) and not RE_BOZMA.search(x)
    assert "Dosyadaki yazılara" not in g["olgu"]
    assert not re.search("temyiz itiraz|bozmayı", g["gerekce"])


def test_iki_sinifin_olgu_girdisi_ayni():
    assert girdiler(ONAMA)["olgu"] == girdiler(BOZMA)["olgu"]


def test_gerekce_korunur():
    assert "X kuralı uygulanmalıdır." in sizinti_sil("X kuralı uygulanmalıdır. Hükmün BOZULMASINA karar verildi.")


def test_tfidf_shap_modelle_tutarli():
    """SHAP toplamı = karar değeri - referans değeri (metinde geçmeyen özniteliklerin payı dahil)."""
    from aciklama import TfidfModeli
    try:
        m = TfidfModeli("olgu")
    except FileNotFoundError:
        pytest.skip("model eğitilmemiş")
    t = girdiler(BOZMA)["olgu"]
    katki = sum(d for *_, d in m.shap(t))
    x = m.vek.transform([t])
    w = m.lr.coef_[0]
    yok = np.ones(len(w), bool)
    yok[x.indices] = False
    beklenen = float(m.lr.decision_function(x)[0]) - float(m.ortalama @ w + m.lr.intercept_[0])
    assert katki - float(w[yok] @ m.ortalama[yok]) == pytest.approx(beklenen, abs=1e-6)
