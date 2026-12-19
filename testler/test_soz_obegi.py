"""Söz öbeği bölücü ve öbek düzeyinde açıklama."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from aciklama import TfidfModeli, gizle, komsu_agaci, lime, one_cikanlar  # noqa: E402
from soz_obegi import obeklere_bol  # noqa: E402

METIN = ("MAHKEMESİ : İş Mahkemesi. Davacı, iş sözleşmesinin haksız şekilde feshedildiğini ileri sürerek kıdem tazminatının "
         "ödenmesini istemiştir. Mahkemece, 4857 sayılı Kanun'un 41. maddesine göre davanın reddine karar verilmiştir. "
         "Hüküm, davacı vekili tarafından temyiz edilmiştir.")


def obekler(t):
    return [t[b:s] for b, s in obeklere_bol(t)]


def test_kalip_ifadeler_bolunmez():
    o = obekler(METIN)
    assert {"davanın reddine karar verilmiştir", "davacı vekili tarafından temyiz edilmiştir"} <= set(o)
    assert any("41. maddesine" in x for x in o)          # madde numarası maddeden ayrılmaz
    assert any(x.endswith("haksız şekilde") for x in o)  # ilgeç önündeki kelimeden ayrılmaz


def test_her_kelime_tek_bir_obekte():
    import re
    y = obeklere_bol(METIN)
    assert all(a[1] <= b[0] for a, b in zip(y, y[1:]))
    for m in re.finditer(r"\w+", METIN):
        assert sum(b <= m.start() and m.end() <= s for b, s in y) == 1, m.group()


def test_bos_ve_tek_kelimelik_metin():
    assert obeklere_bol("") == [] and obekler("Dava.") == ["Dava"]


def test_gizle():
    assert gizle("hak düşürücü süre", [(0, 3), (4, 12)], [1, 0], "") == "hak  süre"
    assert gizle("a b c", [(0, 3), (4, 5)], [0, 1], "[MASK]") == "[MASK] [MASK] c"


@pytest.mark.parametrize("n", [2, 3, 7, 68])
def test_agac_butun_birimleri_bir_kez_birlestirir(n):
    a = komsu_agaci(n)
    assert a.shape == (n - 1, 4) and a[-1, 3] == n
    assert sorted(a[:, :2].ravel()) == list(range(2 * n - 2))


@pytest.fixture(scope="module")
def model():
    try:
        return TfidfModeli("olgu")
    except FileNotFoundError:
        pytest.skip("model eğitilmemiş")


def test_obek_katkilari_kelime_katkilarinin_toplami(model):
    k, o = model.shap(METIN, "kelime"), model.shap(METIN)
    assert sum(d for *_, d in k) == pytest.approx(sum(d for *_, d in o))
    for b, s, d in o:
        assert d == pytest.approx(sum(x for kb, _, x in k if b <= kb < s))


class Sahte:
    """"reddine" geçerse bozma olasılığı 0,9; geçmezse 0,2."""
    ad, maske = "tfidf", ""

    def olasilik(self, metinler):
        p = np.array([0.9 if "reddine" in m else 0.2 for m in metinler])
        return np.stack([1 - p, p], 1)


def test_lime_dogru_obegi_bulur():
    k = lime(Sahte(), METIN, ornek=500)
    b, s, _ = max(k, key=lambda x: abs(x[2]))
    assert METIN[b:s] == "davanın reddine karar verilmiştir"


def test_one_cikanlar_tekrarlari_birlestirir_ve_cikarinca_olasiligi_verir():
    t = METIN + " Davanın reddine karar verilmiştir."
    k = [(b, s, 1.0 if "reddine" in t[b:s] else 0.0) for b, s in obeklere_bol(t)]
    g, = one_cikanlar(Sahte(), t, k)
    assert g["katki"] == 2 and len(g["yer"]) == 2 and g["sonra"] == 0.2


def test_gercek_kararlarda_hicbir_kelime_disarida_kalmaz(model):
    import pandas as pd
    from ortak import ISLENMIS
    for t in pd.read_csv(ISLENMIS / "test.csv.gz").olgu[:400]:
        y = obeklere_bol(t)
        assert all(a[1] <= b[0] for a, b in zip(y, y[1:]))
        assert not any(c.isalnum() for c in gizle(t, y, [0] * len(y), ""))
        assert sum(d for *_, d in model.shap(t)) == pytest.approx(sum(d for *_, d in model.shap(t, "kelime")))
