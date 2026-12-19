"""Başlangıç modelleri: çoğunluk, yalnızca biçim (uzunluk + daire) ve TF-IDF + Lojistik Regresyon."""
import joblib
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from degerlendir import kaydet, yukle
from ortak import MODELLER, SEED, tr_kucult


def log_uzunluk(x):
    return np.log1p(x.iloc[:, 0].str.len().to_numpy()).reshape(-1, 1)


def tfidf_hatti(C):
    return Pipeline([
        ("tfidf", TfidfVectorizer(preprocessor=tr_kucult, token_pattern=r"(?u)\b[^\W\d_]{2,}\b", ngram_range=(1, 2),
                                  min_df=5, max_df=0.9, max_features=60000, sublinear_tf=True)),
        ("lr", LogisticRegression(C=C, class_weight="balanced", max_iter=2000, random_state=SEED))])


def main():
    MODELLER.mkdir(exist_ok=True)
    k = yukle()
    tr, va = k["egitim"], k["dogrulama"]
    for girdi in ("olgu", "gerekce"):
        cogunluk = DummyClassifier(strategy="most_frequent").fit(tr[[girdi]], tr.label)
        kaydet("cogunluk", girdi, {a: cogunluk.predict_proba(d[[girdi]])[:, 1] for a, d in k.items()})

        bicim = Pipeline([("x", ColumnTransformer([
            ("uzunluk", Pipeline([("log", FunctionTransformer(log_uzunluk)), ("olcek", StandardScaler())]), [girdi]),
            ("daire", OneHotEncoder(handle_unknown="ignore"), ["daire"])])),
            ("lr", LogisticRegression(class_weight="balanced", max_iter=2000))]).fit(tr, tr.label)
        kaydet("bicim", girdi, {a: bicim.predict_proba(d)[:, 1] for a, d in k.items()})

        adaylar = {C: tfidf_hatti(C).fit(tr[girdi], tr.label) for C in (0.3, 1, 3, 10)}
        puan = {C: f1_score(va.label, m.predict(va[girdi]), average="macro") for C, m in adaylar.items()}
        C = max(puan, key=puan.get)
        print(girdi, "doğrulama Makro F1:", {c: round(p, 4) for c, p in puan.items()}, "seçilen C =", C)
        m = adaylar[C]
        joblib.dump(m, MODELLER / f"tfidf_{girdi}.joblib")
        ort = np.asarray(m["tfidf"].transform(tr[girdi]).mean(axis=0)).ravel()  # SHAP referansı
        joblib.dump(ort, MODELLER / f"tfidf_{girdi}_ortalama.joblib")
        kaydet("tfidf", girdi, {a: m.predict_proba(d[girdi])[:, 1] for a, d in k.items()})


if __name__ == "__main__":
    main()
