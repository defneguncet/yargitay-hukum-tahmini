"""Söz öbeği modeli: TF-IDF + Lojistik Regresyon, ama öznitelikler kelimeler yerine söz öbekleri.

Üç yazılış karşılaştırılır (hepsi aynı LR, C doğrulama kümesinde seçilir):
  kelime       mevcut TF-IDF modeli: tek kelimeler ve yan yana her kelime ikilisi (egit_tfidf.py)
  obek         metin söz öbeklerine bölünür; öbeğe girmeyen kelimeler tek başına kalır
  yalniz_obek  yalnızca öbekler; tek kelimeler atılır (öbekler tek başına ne kadar bilgi taşıyor?)
Öbek sözlüğünün eşikleri (en az kaç kararda geçtiği, PMI) de doğrulama kümesinde seçilir.
Seçilen öbek modeli models/obek_{girdi}.joblib olarak kaydedilir ve arayüzde kullanılır.
→ results/obek.json, results/olcutler.json ("obek"), results/tahmin_obek_*.csv
"""
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.pipeline import Pipeline

from degerlendir import kaydet, yukle
from obek import AYRAC, Obekleyici, sozluk_ogren
from ortak import MODELLER, SEED, SONUCLAR

C_LER = (0.3, 1, 3, 10)
ESIKLER = [(karar, pmi) for karar in (10, 20, 50) for pmi in (2.0, 3.0, 4.0)]


def hat(sozluk, C, yalniz_obek=False):
    return Pipeline([
        ("tfidf", TfidfVectorizer(analyzer=Obekleyici(sozluk, yalniz_obek), min_df=5, max_df=0.9,
                                  max_features=60000, sublinear_tf=True)),
        ("lr", LogisticRegression(C=C, class_weight="balanced", max_iter=2000, random_state=SEED))])


def makro(y, p):
    return f1_score(y, p >= 0.5, average="macro")


def fark_araligi(y, p, p0, n=2000):
    """Aynı kararlar üzerinde eşli bootstrap: Makro F1(p) - Makro F1(p0)."""
    r, y = np.random.default_rng(SEED), np.asarray(y)
    f = [makro(y[i], p[i]) - makro(y[i], p0[i]) for i in (r.integers(0, len(y), len(y)) for _ in range(n))]
    return [float(x) for x in np.percentile(f, [2.5, 97.5])]


def kelime_tahmini(girdi, kume):
    """Mevcut TF-IDF modelinin kayıtlı tahminleri (aynı sıra)."""
    return pd.read_csv(SONUCLAR / f"tahmin_tfidf_{girdi}_{kume}.csv", dtype={"id": str}).p_bozma.to_numpy()


def kapsam(sozluk, metinler):
    """Metindeki kelimelerin yüzde kaçı bir öbeğin içinde kalıyor?"""
    ob = Obekleyici(sozluk)
    birim = [b for t in metinler for b in ob(t)]
    return sum(b.count(AYRAC) + 1 for b in birim if AYRAC in b) / sum(b.count(AYRAC) + 1 for b in birim)


def main():
    k = yukle()
    tr, va = k["egitim"], k["dogrulama"]
    yol = SONUCLAR / "obek.json"
    sonuc = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}
    for girdi in ("olgu", "gerekce"):
        sozlukler = {e: sozluk_ogren(tr[girdi], *e) for e in ESIKLER}
        s = {"kelime": {a: {"makro_f1": makro(k[a].label, kelime_tahmini(girdi, a))} for a in ("dogrulama", "test", "gelecek")}}
        modeller, izgara = {}, {}
        for yalniz in (False, True):
            ad = "yalniz_obek" if yalniz else "obek"
            en = None
            for e, sz in sozlukler.items():
                ob = Obekleyici(sz, yalniz)
                birim = {a: [ob(t) for t in k[a][girdi]] for a in ("egitim", "dogrulama")}  # bölme bir kez yapılır
                vek = hat(sz, 1, yalniz)["tfidf"].set_params(analyzer=lambda x: x)
                Xtr, Xva = vek.fit_transform(birim["egitim"]), vek.transform(birim["dogrulama"])
                for C in C_LER:
                    lr = hat(sz, C, yalniz)["lr"].fit(Xtr, tr.label)
                    p = makro(va.label, lr.predict_proba(Xva)[:, 1])
                    izgara.setdefault(ad, []).append({"en_az_karar": e[0], "en_az_pmi": e[1], "C": C, "dogrulama": p})
                    if en is None or p > en[0]:
                        en = (p, e, C)
            p, e, C = en
            h = hat(sozlukler[e], C, yalniz).fit(tr[girdi], tr.label)
            modeller[ad] = (e, h)
            print(f"{girdi} {ad}: seçilen en az {e[0]} karar, PMI ≥ {e[1]}, C = {C}, doğrulama {p:.4f}", flush=True)
            s[ad] = {"en_az_karar": e[0], "en_az_pmi": e[1], "C": C, "obek_sayisi": len(sozlukler[e]),
                     "oznitelik": len(h["tfidf"].vocabulary_),
                     "kelime_kapsami": kapsam(sozlukler[e], tr[girdi].head(2000)),
                     "dogrulama": {"makro_f1": makro(va.label, h.predict_proba(va[girdi])[:, 1])}}
            for a in ("test", "gelecek"):
                pa = h.predict_proba(k[a][girdi])[:, 1]
                s[ad][a] = {"makro_f1": makro(k[a].label, pa),
                            "kelimeden_fark_ga": fark_araligi(k[a].label, pa, kelime_tahmini(girdi, a))}
        # Seçilen öbek modeli: arayüz ve diğer analizler için kaydedilir
        e, h = modeller["obek"]
        joblib.dump(h, MODELLER / f"obek_{girdi}.joblib")
        ort = np.asarray(h["tfidf"].transform(tr[girdi]).mean(axis=0)).ravel()  # SHAP referansı
        joblib.dump(ort, MODELLER / f"obek_{girdi}_ortalama.joblib")
        kaydet("obek", girdi, {a: h.predict_proba(d[girdi])[:, 1] for a, d in k.items()})
        # Modelin genel olarak en çok baktığı öbekler
        ad, w = h["tfidf"].get_feature_names_out(), h["lr"].coef_[0]
        obek = np.array([AYRAC in x for x in ad])
        sira = np.argsort(w)
        s["en_etkili"] = {"BOZMA": [[ad[j].replace(AYRAC, " "), float(w[j])] for j in sira[::-1] if obek[j]][:15],
                          "ONAMA": [[ad[j].replace(AYRAC, " "), float(w[j])] for j in sira if obek[j]][:15]}
        s["izgara"] = izgara
        sonuc[girdi] = s
        for x in ("kelime", "obek", "yalniz_obek"):
            print(girdi, x, {a: round(s[x][a]["makro_f1"], 4) for a in ("dogrulama", "test", "gelecek")},
                  {a: s[x][a].get("kelimeden_fark_ga") for a in ("test", "gelecek")}, flush=True)
        yol.write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
