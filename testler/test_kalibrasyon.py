"""Arayüzde gösterilen olasılığın düzeltilmesi."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
import aciklama  # noqa: E402
from karsilastir import sicaklikla  # noqa: E402


class Sahte(aciklama.BertModeli):
    def __init__(self, *_):
        pass

    def logit(self, metinler):
        return np.array([[0.0, float(m)] for m in metinler])


def test_yalniz_arayuz_duzeltir_ve_karar_degismez(monkeypatch):
    monkeypatch.setattr(aciklama, "BertModeli", Sahte)
    monkeypatch.setattr(aciklama, "kayitli_sicaklik", lambda *_: 1.6)
    z = [-5, -0.1, 0.1, 5]
    ham = aciklama.Modeller().al("berturk", "olgu").olasilik(z)[:, 1]
    duz = aciklama.Modeller(kalibre=True).al("berturk", "olgu").olasilik(z)[:, 1]
    assert ham == pytest.approx(1 / (1 + np.exp(-np.array(z))))
    assert duz == pytest.approx(sicaklikla(ham, 1.6))
    assert ((ham >= 0.5) == (duz >= 0.5)).all() and duz[3] < ham[3]


def test_dosya_yoksa_duzeltme_yapilmaz(monkeypatch, tmp_path):
    monkeypatch.setattr(aciklama, "SONUCLAR", tmp_path)
    assert aciklama.kayitli_sicaklik("berturk", "olgu") == 1.0


def test_suren_aciklama_durdurulabilir():
    """Yeni tahmin veya "Durdur", süren BERTurk hesabını bir sonraki adımda bıraktırır."""
    pytest.importorskip("fastapi")
    import sunucu
    denetle = sunucu.is_denetimi(sunucu.yeni_is())
    denetle()
    sunucu.durdur()
    with pytest.raises(sunucu.Durduruldu):
        denetle()
