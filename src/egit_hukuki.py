"""Temyizden önce tahmin modeli (hukuki öbekler + daire + yerel mahkeme) → models/hukuki_olgu.joblib, results/hukuki.json

Yalnızca olay girdisi kullanılır: büro, Yargıtay karar vermeden önce elindeki dosyayla tahmin ister.
Ayar seçimi (doğrulama kümesinde, Makro F1):
  öbek sözlüğü eşikleri, daire içi ayrım eşiği |z|, öbeğe girmeyen kelimeler katılsın mı,
  daire ve yerel mahkeme bilgisi katılsın mı, C
Sonra olasılık doğrulama kümesinde kalibre edilir (Platt) ve karar eşiği yine doğrulamada seçilir.
Test ve 2025-2026 kümeleri hiçbir seçimde kullanılmaz.
"""
import json

import joblib
import numpy as np
import pandas as pd
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, f1_score, roc_auc_score
from sklearn.preprocessing import OneHotEncoder

from degerlendir import kaydet, yukle
from hukuki import KURUM, HukukiModel, HukukiObekleyici, cmh, daire_duzelt, hukuki_mi, mahkeme_turu
from obek import AYRAC, parcala, sozluk_ogren
from ortak import MODELLER, SEED, SONUCLAR

GIRDI = "olgu"
SOZLUK_ESIKLERI = [(10, 3.0), (20, 3.0), (20, 4.0)]
Z_ESIKLERI = (0.0, 1.0, 2.0, 3.0)
C_LER = (0.3, 1, 3)


def makro(y, p, esik=0.5):
    return f1_score(y, np.asarray(p) >= esik, average="macro")


def ece(y, p, kutu=10):
    """Beklenen kalibrasyon hatası: olasılık kutularında ortalama |tahmin - gerçek oran|."""
    y, p = np.asarray(y), np.asarray(p)
    k = np.minimum((p * kutu).astype(int), kutu - 1)
    return float(sum(abs(p[k == i].mean() - y[k == i].mean()) * (k == i).mean() for i in range(kutu) if (k == i).any()))


def fark_araligi(y, a, b, ea=0.5, eb=0.5, n=2000):
    r, y = np.random.default_rng(SEED), np.asarray(y)
    a, b = np.asarray(a) >= ea, np.asarray(b) >= eb
    f = [f1_score(y[i], a[i], average="macro") - f1_score(y[i], b[i], average="macro")
         for i in (r.integers(0, len(y), len(y)) for _ in range(n))]
    return [float(x) for x in np.percentile(f, [2.5, 97.5])]


def tek_sonuclu(d):
    """Sonucu daireden belli olan kararlar (daire_etkisi.py ile aynı tanım)."""
    t = d.groupby("daire").label.agg(["size", "mean"])
    uc = t.index[(t["size"] >= 10) & ((t["mean"] > 0.9) | (t["mean"] < 0.1))]
    return d.daire.isin(uc).to_numpy()


def main():
    k = yukle()
    for d in k.values():
        d["daire_n"] = d.daire.map(daire_duzelt)
        d["mahkeme"] = d[GIRDI].map(mahkeme_turu)
    tr, va = k["egitim"], k["dogrulama"]
    ytr, yva = tr.label.to_numpy(), va.label.to_numpy()

    ohe = OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=5).fit(tr[["daire_n", "mahkeme"]].to_numpy())
    Ytr, Yva = (ohe.transform(d[["daire_n", "mahkeme"]].to_numpy()) for d in (tr, va))

    en, izgara, bilgi = None, [], {}
    for se in SOZLUK_ESIKLERI:
        tum = sozluk_ogren(tr[GIRDI], *se)
        sozluk = {o: v for o, v in tum.items() if hukuki_mi(o)}
        # Eğitim kararlarında hangi öbek geçiyor? (bölme bu sözlükle yapılır)
        bol = {a: [[u for *_, u in parcala(t, sozluk)] for t in d[GIRDI]] for a, d in (("egitim", tr), ("dogrulama", va))}
        sayac = TfidfVectorizer(analyzer=lambda x: [u for u in x if AYRAC in u], use_idf=False, norm=None, binary=True)
        V = sayac.fit_transform(bol["egitim"])
        ad = sayac.get_feature_names_out()
        z = cmh((V > 0).astype(float).tocsr(), ytr, tr.daire_n.to_numpy())
        bilgi[se] = {"istatistik": len(tum), "hukuki": len(sozluk), "z": dict(zip(ad, z))}
        print(f"sözlük {se}: {len(tum)} kalıp, hukuki süzgeçten {len(sozluk)} geçti", flush=True)
        for ze in Z_ESIKLERI:
            secili = {a for a, x in zip(ad, z) if abs(x) >= ze}
            for kelime in (True, False):
                ob = HukukiObekleyici(sozluk, secili, kelime)
                filtre = lambda units: [u for u in units if (u in ob.secili) if AYRAC in u] + \
                    ([u for u in units if AYRAC not in u and not u.startswith(KURUM)] if kelime else [])
                vek = TfidfVectorizer(analyzer=filtre, min_df=5, max_df=0.9, max_features=60000, sublinear_tf=True)
                Xtr, Xva = vek.fit_transform(bol["egitim"]), vek.transform(bol["dogrulama"])
                for yapisal in (True, False):
                    A, B = (hstack([Xtr, Ytr]).tocsr(), hstack([Xva, Yva]).tocsr()) if yapisal else (Xtr, Xva)
                    for C in C_LER:
                        lr = LogisticRegression(C=C, class_weight="balanced", max_iter=3000, random_state=SEED).fit(A, ytr)
                        p = makro(yva, lr.predict_proba(B)[:, 1])
                        ayar = {"en_az_karar": se[0], "en_az_pmi": se[1], "z": ze, "kelime": kelime, "yapisal": yapisal,
                                "C": C, "oznitelik": int(A.shape[1]), "secili_obek": len(secili), "dogrulama": p}
                        izgara.append(ayar)
                        if en is None or p > en[0]["dogrulama"]:
                            en = (ayar, sozluk, secili)
            print(f"  |z| ≥ {ze}: {len(secili)} öbek; en iyi şimdiye kadar {en[0]['dogrulama']:.4f}", flush=True)

    ayar, sozluk, secili = en
    print("seçilen ayar:", ayar, flush=True)
    vek = TfidfVectorizer(analyzer=HukukiObekleyici(sozluk, secili, ayar["kelime"]), min_df=5, max_df=0.9,
                          max_features=60000, sublinear_tf=True).fit(tr[GIRDI])
    lr = LogisticRegression(C=ayar["C"], class_weight="balanced", max_iter=3000, random_state=SEED)
    m = HukukiModel(vek, ohe, lr, ayar["yapisal"])
    Xtr = m.ozellik(tr[GIRDI], tr.daire_n, tr.mahkeme)
    lr.fit(Xtr, ytr)
    m.ortalama = np.asarray(Xtr.mean(axis=0)).ravel()

    # Kalibrasyon (Platt) ve karar eşiği: doğrulama kümesinde
    zva = m.logit(va[GIRDI], va.daire_n, va.mahkeme)
    pl = LogisticRegression(C=1e6).fit(zva.reshape(-1, 1), yva)
    m.kal = (float(pl.coef_[0][0]), float(pl.intercept_[0]))
    pva = m.kalibre(zva)
    esikler = np.round(np.arange(0.30, 0.71, 0.01), 2)
    m.esik = float(max(esikler, key=lambda e: makro(yva, pva, e)))
    print(f"kalibrasyon a={m.kal[0]:.3f} b={m.kal[1]:.3f}, karar eşiği {m.esik}", flush=True)

    # Daire bilgisi: arayüzde güvenilirlik uyarısı için
    t = tr.groupby("daire_n").label.agg(["size", "mean"])
    m.daireler = {d: {"n": int(r["size"]), "bozma": float(r["mean"]),
                      "tek_sonuclu": bool(r["size"] >= 10 and (r["mean"] > 0.9 or r["mean"] < 0.1))} for d, r in t.iterrows()}
    MODELLER.mkdir(exist_ok=True)
    joblib.dump(m, MODELLER / f"hukuki_{GIRDI}.joblib")

    olas = {a: m.olasilik(d[GIRDI], d.daire_n, d.mahkeme)[:, 1] for a, d in k.items()}
    kaydet("hukuki", GIRDI, olas, m.esik)

    # Değerlendirme: bütün kararlar ve sonucu daireden belli olanlar çıkarılınca
    sonuc = {"ayar": ayar, "esik": m.esik, "kalibrasyon": m.kal,
             "sozluk": {"istatistik": bilgi[(ayar["en_az_karar"], ayar["en_az_pmi"])]["istatistik"],
                        "hukuki": len(sozluk), "secili": len(secili)},
             "izgara": izgara, "kumeler": {}}
    for a in ("dogrulama", "test", "gelecek"):
        d, p, y = k[a], olas[a], k[a].label.to_numpy()
        kal = ~tek_sonuclu(d)
        s = {"n": int(len(d)), "kalan_n": int(kal.sum()), "modeller": {}}
        rakip = {"hukuki": (p, m.esik)}
        for r in ("tfidf", "obek", "berturk"):
            yol = SONUCLAR / f"tahmin_{r}_{GIRDI}_{a}.csv"
            if yol.exists():
                rakip[r] = (pd.read_csv(yol).p_bozma.to_numpy(), 0.5)
        for r, (q, e) in rakip.items():
            s["modeller"][r] = {
                "makro_f1": makro(y, q, e), "makro_f1_kalan": makro(y[kal], q[kal], e), "auc": float(roc_auc_score(y, q)),
                "dogruluk": float(np.mean((q >= e) == y)),
                **({"brier": float(brier_score_loss(y, q)), "ece": ece(y, q)} if r == "hukuki" else {}),
                **({"tfidf_fark_ga": fark_araligi(y, p, rakip["tfidf"][0], m.esik, 0.5),
                    "tfidf_fark_ga_kalan": fark_araligi(y[kal], p[kal], rakip["tfidf"][0][kal], m.esik, 0.5)}
                   if r == "hukuki" and "tfidf" in rakip and a != "dogrulama" else {})}
        if a != "dogrulama":  # kalibrasyon tablosu: olasılık kutusu → gerçek bozma oranı
            kb = np.minimum((p * 5).astype(int), 4)
            s["kalibrasyon"] = [{"aralik": f"%{20 * i}-{20 * (i + 1)}", "n": int((kb == i).sum()),
                                 "ortalama_tahmin": float(p[kb == i].mean()) if (kb == i).any() else None,
                                 "gercek_bozma": float(y[kb == i].mean()) if (kb == i).any() else None} for i in range(5)]
        sonuc["kumeler"][a] = s
        print(a, {r: round(x["makro_f1"], 4) for r, x in s["modeller"].items()},
              "kalanlar:", {r: round(x["makro_f1_kalan"], 4) for r, x in s["modeller"].items()},
              {k2: v for k2, v in s["modeller"]["hukuki"].items() if k2 in ("brier", "ece", "tfidf_fark_ga", "tfidf_fark_ga_kalan")}, flush=True)

    # Modelin genel olarak en çok baktığı öbekler ve yapısal bilgiler
    w, adlar, ham = lr.coef_[0], m.adlar(), vek.get_feature_names_out()
    n, zs = len(ham), bilgi[(ayar["en_az_karar"], ayar["en_az_pmi"])]["z"]
    s_ob = sorted((j for j in range(n) if AYRAC in ham[j]), key=lambda j: w[j])
    satir = lambda j: [adlar[j], float(w[j]), float(zs.get(ham[j], 0))]
    sonuc["en_etkili"] = {"BOZMA": [satir(j) for j in s_ob[::-1][:20]], "ONAMA": [satir(j) for j in s_ob[:20]]}
    if m.yapisal:
        sonuc["yapisal"] = sorted([[adlar[j], float(w[j])] for j in range(n, len(adlar))], key=lambda x: -abs(x[1]))
    (SONUCLAR / "hukuki.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


if __name__ == "__main__":
    main()
