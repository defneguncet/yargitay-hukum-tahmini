"""Yazılış dönüşümleri ve kalıp ifade ölçümü."""
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from bicimbilim import cevirici, kokleri_oku  # noqa: E402
from kalip_ifadeler import cmh, obekler  # noqa: E402


def test_kok_olumsuzlugu_siler_isaret_korur():
    k = kokleri_oku()
    t = "İstemin kabul edilmediği görülmemiştir."
    assert cevirici("kok", k)(t).split()[-2:] == ["etmek", "görmek"]
    assert cevirici("kok_olumsuz", k)(t).split()[-2:] == ["etmek_DEĞİL", "görmek_DEĞİL"]
    assert cevirici("kelime")(t) == "istemin kabul edilmediği görülmemiştir"
    assert cevirici("kok", k)("olmadığından") == "olmak"


def test_obekler_cumleyi_ve_simgeyi_asmaz():
    o = set(obekler("Dava kabul edilmiştir. Hüküm TARİH tarihinde bozulmuştur."))
    assert {"dava kabul", "kabul edilmiştir", "tarihinde bozulmuştur"} <= o
    assert "edilmiştir hüküm" not in o and "hüküm tarihinde" not in o


def test_daireden_gelen_iliski_sayilmaz():
    """İfade yalnızca hep bozan dairede geçiyorsa (ilk sütun) kanıt değildir; daire içinde ayırıyorsa kanıttır."""
    daire = np.array(["A"] * 50 + ["B"] * 50)
    y = np.array([1] * 50 + [1] * 25 + [0] * 25)
    X = np.stack([daire == "A", (daire == "B") & (y == 1)], 1).astype(int)
    z, beklenen = cmh(csr_matrix(X), y, daire)
    assert abs(z[0]) < 1e-6 and z[1] > 5
    assert beklenen.round(2).tolist() == [1.0, 0.5]
