"""Modelleri karşılaştırır → results/karsilastirma.json

  * Üç tohumun ortalaması ve sapması
  * Ortalama Makro F1 farkının %95 bootstrap güven aralığı ve McNemar testi (ilk tohum)
  * Kalibrasyon: beklenen hata (ECE), doğrulama kümesinde seçilen sıcaklıkla düzeltmeden önce ve sonra
"""
import itertools
import json

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import binomtest
from sklearn.metrics import f1_score

from degerlendir import TAHMIN_KUMELERI, yukle
from ortak import SEED, SONUCLAR

MODELLER_T = {"tfidf": ["tfidf"], **{m: [m, f"{m}_t1", f"{m}_t2"] for m in ("berturk", "berturk_legal")}}


def f1(y, p):
    return f1_score(y, p >= 0.5, average="macro")


def mcnemar(y, a, b):
    a, b = (a >= 0.5) == y, (b >= 0.5) == y
    n1, n2 = int((a & ~b).sum()), int((~a & b).sum())
    return {"yalniz_ilki_dogru": n1, "yalniz_ikincisi_dogru": n2, "p": float(binomtest(n1, n1 + n2).pvalue) if n1 + n2 else 1.0}


def sicaklikla(p, T):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return 1 / (1 + np.exp(-np.log(p / (1 - p)) / T))


def sicaklik_sec(y, p):
    kayip = lambda T: -np.mean(np.log(np.where(y == 1, sicaklikla(p, T), 1 - sicaklikla(p, T))))
    return float(minimize_scalar(kayip, bounds=(0.2, 10), method="bounded").x)


def ece(y, p):
    """Modelin güveni ile gerçek doğruluğu arasındaki ortalama fark (10 aralık)."""
    tahmin = p >= 0.5
    guven, dogru = np.where(tahmin, p, 1 - p), tahmin == y
    kutu = np.minimum(((guven - 0.5) * 20).astype(int), 9)
    return float(sum((kutu == i).mean() * abs(dogru[kutu == i].mean() - guven[kutu == i].mean()) for i in np.unique(kutu)))


def main():
    Y = {a: d.label.to_numpy() for a, d in yukle().items()}
    rng, sonuc = np.random.default_rng(SEED), {}
    for girdi in ("olgu", "gerekce"):
        P = {(x, k): pd.read_csv(SONUCLAR / f"tahmin_{x}_{girdi}_{k}.csv").p_bozma.to_numpy()
             for adlar in MODELLER_T.values() for x in adlar for k in TAHMIN_KUMELERI}
        s = sonuc[girdi] = {"makro_f1": {}, "farklar": {}, "kalibrasyon": {}}
        for m, adlar in MODELLER_T.items():
            s["makro_f1"][m] = {}
            for k in TAHMIN_KUMELERI:
                d = [f1(Y[k], P[x, k]) for x in adlar]
                s["makro_f1"][m][k] = {"ortalama": float(np.mean(d)), "sapma": float(np.std(d, ddof=1)) if len(d) > 1 else None}
            T = sicaklik_sec(Y["dogrulama"], P[m, "dogrulama"])
            s["kalibrasyon"][m] = {"sicaklik": T, **{k: {"once": ece(Y[k], P[m, k]), "sonra": ece(Y[k], sicaklikla(P[m, k], T))}
                                                     for k in ("test", "gelecek")}}
        for k in ("test", "gelecek"):
            y, n = Y[k], len(Y[k])
            D = {m: [] for m in MODELLER_T}
            for i in (rng.integers(0, n, n) for _ in range(1000)):
                for m, adlar in MODELLER_T.items():
                    D[m].append(np.mean([f1(y[i], P[x, k][i]) for x in adlar]))
            s["farklar"][k] = {f"{b} - {a}": {"fark": s["makro_f1"][b][k]["ortalama"] - s["makro_f1"][a][k]["ortalama"],
                                              "ga": np.percentile(np.subtract(D[b], D[a]), [2.5, 97.5]).tolist(),
                                              "mcnemar": mcnemar(y, P[a, k], P[b, k])}
                               for a, b in itertools.combinations(MODELLER_T, 2)}
    (SONUCLAR / "karsilastirma.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(sonuc, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
