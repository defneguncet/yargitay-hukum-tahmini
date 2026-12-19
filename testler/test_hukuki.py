"""Hukuki öbek süzgeci, yerel mahkeme türü, dosya okuma ve ana modelin SHAP hesabı: pytest testler"""
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from dosya import DosyaHatasi, metne_cevir  # noqa: E402
from hukuki import daire_duzelt, hukuki_mi, mahkeme_turu  # noqa: E402

METIN = "MAHKEMESİ : İş Mahkemesi\nDavacı, kıdem tazminatının ödenmesini istemiştir. Davalı, davanın reddini dilemiştir."


@pytest.mark.parametrize("obek,beklenen", [
    ("suçun unsurlarının oluşmadığına", True), ("yeterli delil bulunmadığına", True), ("bozma kararı üzerine", True),
    ("hukuk dairesi", False), ("bölge adliye mahkemesi", False),       # kurum adı → ayrı alan
    ("ili ilçesi", False), ("mahallesi çalışma alanında", False),      # adres / anonimleştirme
    ("üncü maddesi", False), ("sayılı kanun", False),                 # silinen rakamın artığı
    ("günlü kararın", False), ("karar sayılı kararı ile", False),      # tarih / dosya numarası artığı
    ("tevdi edilmiştir", False)])                                     # dairelerarası dosya devri
def test_hukuki_suzgec(obek, beklenen):
    assert hukuki_mi(tuple(obek.split())) is beklenen


def test_mahkeme_turu():
    assert mahkeme_turu(METIN) == "İş mahkemesi"
    assert mahkeme_turu("MAHKEMESİ :ASLİYE CEZA MAHKEMESİ\nSanık ...") == "Asliye ceza"
    assert mahkeme_turu("MAHKEMESİ : Bölge Adliye Mahkemesi 3. Hukuk Dairesi") == "Bölge adliye mahkemesi (istinaf)"
    assert mahkeme_turu("Davacı vekili ...") == "Belirtilmemiş"


def test_daire_duzelt():
    assert daire_duzelt("(Kapatılan)13.  Hukuk Dairesi") == "(Kapatılan) 13. Hukuk Dairesi"


def _zip(dosyalar):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for ad, icerik in dosyalar.items():
            z.writestr(ad, icerik)
    return b.getvalue()


def test_dosya_udf_docx_txt():
    udf = _zip({"content.xml": f"<template><content><![CDATA[{METIN}]]></content></template>"})
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    docx = _zip({"word/document.xml": f'<w:document xmlns:w="{w}"><w:body>'
                 + "".join(f"<w:p><w:r><w:t>{s}</w:t></w:r></w:p>" for s in METIN.split("\n")) + "</w:body></w:document>"})
    for ad, b in (("a.udf", udf), ("a.docx", docx), ("a.txt", METIN.encode("cp1254"))):
        assert "kıdem tazminatının" in metne_cevir(ad, b), ad


def test_dosya_hatalari():
    with pytest.raises(DosyaHatasi):
        metne_cevir("a.doc", b"x")
    with pytest.raises(DosyaHatasi):
        metne_cevir("a.udf", b"zip degil")
    with pytest.raises(DosyaHatasi):
        metne_cevir("a.exe", b"x")


def test_ana_model_shap_tutarli():
    """Metin ve yapısal katkıların toplamı (+ metinde geçmeyen öbeklerin payı) = logit - referans logit."""
    import joblib
    from ortak import MODELLER
    yol = MODELLER / "hukuki_olgu.joblib"
    if not yol.exists():
        pytest.skip("ana model eğitilmemiş")
    m = joblib.load(yol)
    t, d = METIN * 3, "9. Hukuk Dairesi"
    metin_katki, yapisal = m.shap(t, d)
    X = m.ozellik([t], [d])
    w, n = m.lr.coef_[0], len(m.vek.vocabulary_)
    yok = np.ones(n, bool)
    yok[[j for j in X.indices if j < n]] = False
    toplam = sum(x for *_, x in metin_katki) + sum(x for _, x in yapisal) - float(w[:n][yok] @ m.ortalama[:n][yok])
    assert toplam == pytest.approx(float(m.lr.decision_function(X)[0]) - float(m.ortalama @ w + m.lr.intercept_[0]), abs=1e-6)
    p = m.olasilik([t], [d])[0, 1]
    assert 0 < p < 1


def test_aciklama_soz_obegi_duzeyinde():
    """Arayüzdeki açıklama söz öbeğidir; öbeklere toplamak modelin toplam katkısını değiştirmez."""
    from aciklama import Modeller, acikla, one_cikanlar
    from soz_obegi import obeklere_bol
    M, t = Modeller(), METIN + " Hüküm, davalı vekili tarafından temyiz edilmiştir."
    for ad in ("hukuki", "obek"):
        if not M.var(ad, "olgu"):
            pytest.skip("model eğitilmemiş")
        m = M.al(ad, "olgu")
        m.daire = "9. Hukuk Dairesi"
        g, k = acikla(m, t, "shap")
        assert [x[:2] for x in k] == obeklere_bol(g)
        assert sum(x[2] for x in k) == pytest.approx(sum(x[2] for x in m.shap(t, "kelime")))
        if ad == "hukuki":
            assert sum(x[2] for x in k) == pytest.approx(sum(x[2] for x in m.m.shap(t, m.daire)[0]))
            assert len(m.yapisal) == 2
        assert all(0 <= o["sonra"] <= 1 for o in one_cikanlar(m, g, k))


def test_toplama_iki_obege_yayilan_birimi_paylastirir():
    from aciklama import topla
    t = "davanın reddine karar verilmiştir, hüküm temyiz edilmiştir"
    k = topla(t, [(0, len(t), 0.7)])
    assert len(k) > 1 and sum(x[2] for x in k) == pytest.approx(0.7) and all(x[2] > 0 for x in k)
    assert topla("", []) == []
