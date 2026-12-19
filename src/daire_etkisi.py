"""Sonucu daireden belli olan kararlar başarıyı ne kadar şişiriyor? → results/daire_etkisi.json

Bazı dairelerde kullanılan kararların neredeyse tamamı bozmadır: onamaları olay anlatımı içermeyen kısa kalıplar
olduğu için elenmiştir. Bu daireler (kümede en az 10 karar, %90'dan fazlası aynı sonuç) çıkarılıp Makro F1
yeniden hesaplanır.
"""
import json

import pandas as pd
from sklearn.metrics import f1_score

from degerlendir import yukle
from ortak import SONUCLAR


def main():
    k, sonuc = yukle(), {}
    for a in ("test", "gelecek"):
        d = k[a]
        t = d.groupby("daire").label.agg(["size", "mean"])
        uc = t.index[(t["size"] >= 10) & ((t["mean"] > 0.9) | (t["mean"] < 0.1))]
        kalan = ~d.daire.isin(uc)
        s = sonuc[a] = {"daireler": {x: [int(t.loc[x, "size"]), float(t.loc[x, "mean"])] for x in uc}, "cikan": int((~kalan).sum()),
                        "kalan": int(kalan.sum()), "kalan_bozma": float(d.label[kalan].mean())}
        for g in ("olgu", "gerekce"):
            for m in ("cogunluk", "bicim", "tfidf", "berturk", "berturk_legal"):
                y = SONUCLAR / f"tahmin_{m}_{g}_{a}.csv"
                if y.exists():
                    p = pd.read_csv(y).p_bozma >= 0.5
                    s.setdefault(g, {})[m] = [f1_score(d.label, p, average="macro"), f1_score(d.label[kalan], p[kalan], average="macro")]
        print(a, json.dumps(s, ensure_ascii=False))
    (SONUCLAR / "daire_etkisi.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
