"""Cümle bölücü ve cümle düzeyinde açıklama."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from aciklama import cumle  # noqa: E402
from cumle import cumlelere_bol  # noqa: E402

ZOR = ("Sanık hakkında TCK'nun 54/4. maddesi uyarınca müsaderesine karar verilmesi gerekirken yazılı şekilde "
       "hüküm tesisi yasaya aykırıdır. 1412 sayılı CMUK'nun 321. maddesi gereğince işlem yapılmalıdır. "
       "Davacı vekili Av. A.B. temyiz etmiştir. Sanık ...'ün beyanı alınmıştır.Ancak; bilirkişi raporu "
       "yetersizdir. Dosya incelendi, gereği düşünüldü:I. HUKUKÎ SÜREÇ Yerel mahkeme kararı verilmiştir.")


def test_hukuk_metnine_ozgu_noktalar():
    c = [ZOR[a:b] for a, b in cumlelere_bol(ZOR)]
    assert len(c) == 7, c
    assert c[2] == "Davacı vekili Av. A.B. temyiz etmiştir."
    assert c[6].startswith("I. HUKUKÎ SÜREÇ")


def test_okunmayan_bolum_iki_cumleyi_birlestirmez():
    t = "Davacı tazminat istemiş ve […] karar temyiz edilmiştir."
    assert len(cumlelere_bol(t)) == 2


class SahteModel:
    """"kabul" geçerse bozma olasılığı 0,9; geçmezse 0,2."""

    def olasilik(self, metinler):
        p = np.array([0.9 if "kabul" in m else 0.2 for m in metinler])
        return np.stack([1 - p, p], 1)


def test_tahmini_tasiyan_cumle_bulunur():
    t = "Davacı alacak istemiştir. Mahkemece davanın kabulüne karar verilmiştir. Hüküm temyiz edilmiştir."
    k = cumle(SahteModel(), t)
    assert [round(d, 3) for *_, d in k] == [0, 0.7, 0]
    assert t[k[1][0]:k[1][1]] == "Mahkemece davanın kabulüne karar verilmiştir."


def test_tek_cumlede_hata_vermez():
    assert cumle(SahteModel(), "Mahkemece davanın kabulüne karar verilmiştir.")[0][2] == 0
