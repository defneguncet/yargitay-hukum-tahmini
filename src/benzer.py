"""Benzer kararlar: olay anlatımı en çok benzeyen Yargıtay kararları ve sonuçları.

Dizin bir kez kurulur (python src/benzer.py → models/benzer_olgu.joblib): bütün etiketli kararların olay metinleri
TF-IDF ile vektörleştirilir; benzerlik kosinüs benzerliğidir. Sorgu metni, sıradan kelimelere değil, iki metnin
ortak ve ayırt edici ifadelerine göre eşleşir.
"""
import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from degerlendir import KUMELER, yukle
from hukuki import daire_duzelt
from ortak import MODELLER, tr_kucult

YOL = MODELLER / "benzer_olgu.joblib"


def kur():
    k = yukle()
    import pandas as pd
    d = pd.concat([k[a].assign(kume=a) for a in KUMELER], ignore_index=True)
    vek = TfidfVectorizer(preprocessor=tr_kucult, token_pattern=r"(?u)\b[^\W\d_]{2,}\b", ngram_range=(1, 2),
                          min_df=3, max_df=0.5, max_features=150000, sublinear_tf=True, dtype=np.float32)
    X = vek.fit_transform(d.olgu)
    # Özet: "MAHKEMESİ : ..." başlık satırı atlanır
    ozet = d.olgu.str.replace(r"^\s*MAHKEMES[İI]\s*:[^\n]*?(?:\.\s|\n)", "", regex=True).str.replace(r"^[\W_]+", "", regex=True).str.slice(0, 600)
    bilgi = d.assign(daire=d.daire.map(daire_duzelt), ozet=ozet)[["id", "daire", "esas", "karar", "yil", "label", "alan", "ozet"]]
    joblib.dump({"vek": vek, "X": X, "bilgi": bilgi.to_dict("list")}, YOL, compress=3)
    print(f"{X.shape[0]} karar dizinlendi → {YOL}")


class Benzer:
    def __init__(self):
        v = joblib.load(YOL)
        self.vek, self.X, self.b = v["vek"], v["X"], v["bilgi"]

    def ara(self, metin, kac=5, daire=None, haric=None):
        q = self.vek.transform([metin])
        s = (self.X @ q.T).toarray().ravel()
        if haric is not None:
            s[np.asarray(self.b["id"]) == str(haric)] = -1
        if daire:
            s = np.where(np.asarray(self.b["daire"]) == daire_duzelt(daire), s, -1)
        sira = [i for i in np.argsort(-s)[:kac] if s[i] > 0]
        return [{"benzerlik": float(s[i]), **{a: (int(self.b[a][i]) if a in ("yil", "label") else str(self.b[a][i]))
                                              for a in ("id", "daire", "esas", "karar", "yil", "label", "alan", "ozet")}}
                for i in sira]


if __name__ == "__main__":
    kur()
