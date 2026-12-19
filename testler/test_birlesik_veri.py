"""Birleşik kümelerin denetimi: aynı veya benzer kararlar farklı kümelere düşmemeli."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.feature_extraction.text import TfidfVectorizer

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from degerlendir import KUMELER, yukle  # noqa: E402
from onisleme import RE_BOZMA, RE_ONAMA  # noqa: E402
from ortak import ILK_SURUM, ISLENMIS  # noqa: E402
from veri_birlestir import GELECEK_YIL, kimlik  # noqa: E402

pytestmark = pytest.mark.skipif(not (ISLENMIS / "gelecek.csv.gz").exists(), reason="veri birleştirilmemiş")


@pytest.fixture(scope="module")
def k():
    return yukle()


def test_ayni_karar_iki_kumede_yok(k):
    d = pd.concat(k.values())
    assert not pd.Series([kimlik(*x) for x in zip(d.daire, d.esas, d.karar)]).duplicated().any()


def test_gelecek_yillari_yalniz_gelecek_kumesinde(k):
    assert k["gelecek"].yil.min() >= GELECEK_YIL
    assert all(k[a].yil.max() < GELECEK_YIL for a in KUMELER[:3])


def test_ilk_surumun_bolunmesi_korundu(k):
    for a in KUMELER[:3]:
        eski = pd.read_csv(ILK_SURUM / f"{a}.csv.gz", dtype={"id": str})
        assert set(eski.id) == set(k[a][k[a].kaynak == "arsiv"].id)


def test_siteden_gelen_hicbir_test_kararinin_benzeri_egitimde_yok(k):
    v = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, dtype=np.float32).fit(pd.concat(k.values()).olgu)
    E = v.transform(k["egitim"].olgu)
    for a in KUMELER[1:]:
        d = k[a][k[a].kaynak == "site"]
        assert (v.transform(d.olgu) @ E.T).max() <= 0.9001, a


def test_girdilerde_hukum_yok(k):
    for a, d in k.items():
        ek = [g[len(o):] for o, g in zip(d.olgu, d.gerekce)]
        assert not any(RE_ONAMA.search(x) or RE_BOZMA.search(x) for x in ek), a
