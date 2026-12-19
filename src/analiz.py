"""Hata analizi, genel olarak etkili öbekler ve açıklamaların sadakat (silme) testi → results/analiz.json"""
import json
from collections import Counter

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from aciklama import KELIME, Modeller, acikla, gizle, yalin, BAGLAC
from degerlendir import yukle
from ortak import SEED, SONUCLAR

ACIK_AD = {"tfidf": "TF-IDF + LR", "berturk": "BERTurk"}


def sil(metin, katki, secilen):
    """Seçilen öbekleri (veya kelimeleri) metinden çıkarır."""
    return gizle(metin, [k[:2] for k in katki], [i not in set(secilen) for i in range(len(katki))], "")


def silme_testi(model, metinler, yontem, k=5, kelime=True, daireler=None):
    """Tahmini destekleyen en etkili k söz öbeği silinince modelin kendi tahminine verdiği olasılık ne kadar düşüyor?

    İki karşılaştırma yapılır, ikisinde de en az aynı sayıda kelime silinir: rastgele öbekler ve (kelime=True ise)
    kelime düzeyindeki açıklamanın en etkili bulduğu tek tek kelimeler.
    """
    rng, dusus, silinen = np.random.default_rng(SEED), [], []
    for n, t in enumerate(metinler):
        if daireler is not None:
            model.daire = daireler[n]
        g, katki = acikla(model, t, yontem)
        p = model.olasilik([g])[0]
        c = int(p[1] >= model.esik)
        yon = 1 if c == 1 else -1
        en_etkili = lambda kat, n: [i for i in np.argsort([-yon * x[2] for x in kat])[:n] if yon * kat[i][2] > 0]
        sira = en_etkili(katki, k)
        if not sira:
            continue
        uz = [len(KELIME.findall(g[b:s])) for b, s, _ in katki]
        adet, rst = sum(uz[i] for i in sira), []
        for i in rng.permutation(len(katki)):
            if sum(uz[j] for j in rst) >= adet:
                break
            rst.append(int(i))
        metin = [sil(g, katki, sira), sil(g, katki, rst)]
        if kelime:
            _, kel = acikla(model, t, yontem, "kelime")
            metin.append(sil(g, kel, en_etkili(kel, adet)))
        dusus.append(p[c] - model.olasilik(metin)[:, c])
        silinen.append(adet)
    d = np.array(dusus)
    return {"en_etkili": float(d[:, 0].mean()), "rastgele": float(d[:, 1].mean()),
            "kelime": float(d[:, 2].mean()) if kelime else None, "n": len(d), "k": k, "silinen_kelime": float(np.mean(silinen))}


def kuresel_obekler(model, metinler, en_az=0.01, kac=15):
    """Eğitim kararlarının en az %1'inde geçen öbekler arasında, geçtiği kararlarda ortalama SHAP katkısı en büyük olanlar."""
    toplam, adet = Counter(), Counter()
    for t in metinler:
        bu = Counter()
        for b, s, d in model.shap(t):
            bu[yalin(t[b:s])] += d
        toplam.update(bu)
        adet.update(bu.keys())
    ort = {o: toplam[o] / n for o, n in adet.items() if n >= en_az * len(metinler) and " " in o}
    sira = sorted(ort, key=ort.get)
    return {"ONAMA": [[o, ort[o], adet[o]] for o in sira[:kac]], "BOZMA": [[o, ort[o], adet[o]] for o in sira[::-1][:kac]]}


def main():
    k, M = yukle(), Modeller()
    te = k["test"]
    sonuc = {}

    lr = M.al("tfidf", "olgu")
    sonuc["kuresel"] = kuresel_obekler(lr, k["egitim"].olgu)

    P = {}
    for girdi in ("olgu", "gerekce"):
        for m in ("tfidf", "berturk"):
            yol = SONUCLAR / f"tahmin_{m}_{girdi}_test.csv"
            if yol.exists():
                P[m, girdi] = pd.read_csv(yol).p_bozma.to_numpy()
    y = te.label.to_numpy()
    sonuc["mcnemar"], sonuc["kirilim"] = {}, {}
    for girdi in ("olgu", "gerekce"):
        if ("berturk", girdi) not in P:
            continue
        a, b = (P["tfidf", girdi] >= .5) == y, (P["berturk", girdi] >= .5) == y
        n1, n2 = int((a & ~b).sum()), int((~a & b).sum())
        sonuc["mcnemar"][girdi] = {"yalniz_tfidf_dogru": n1, "yalniz_bert_dogru": n2, "ikisi_de_yanlis": int((~a & ~b).sum()),
                                   "ikisi_de_dogru": int((a & b).sum()), "p": float(binomtest(n1, n1 + n2).pvalue)}

    # Hata oranı nerede yoğunlaşıyor? (olgu girdisi)
    uz = te.olgu.str.split().str.len()
    grup = pd.cut(uz, [0, 100, 200, 400, 10**6], labels=["≤100 kelime", "101–200", "201–400", ">400"])
    for m in ("tfidf", "berturk"):
        if (m, "olgu") not in P:
            continue
        hata = (P[m, "olgu"] >= .5).astype(int) != y
        sonuc["kirilim"][m] = {"uzunluk": {str(g): [float(hata[(grup == g).to_numpy()].mean()), int((grup == g).sum())]
                                          for g in grup.cat.categories},
                               "guven": {f"{int(a*100)}–{int(b*100)}%": [float(hata[i].mean()), int(i.sum())]
                                         for a, b in ((.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, 1.001))
                                         for gv in [np.maximum(P[m, "olgu"], 1 - P[m, "olgu"])]
                                         for i in [(gv >= a) & (gv < b)]}}

    # Belirgin hatalar: iki modelin ortalama olarak en emin olduğu yanlışlar
    ort = np.mean([P[m, "olgu"] for m in ("tfidf", "berturk") if (m, "olgu") in P], axis=0)
    hatalar = []
    for sinif in (0, 1):
        aday = [i for i in np.argsort(-np.abs(ort - y)) if y[i] == sinif and 400 < len(te.olgu[i]) < 2500][:4]
        for i in aday:
            h = {"daire": te.daire[i], "esas": te.esas[i], "karar": te.karar[i], "gercek": sinif, "olgu": te.olgu[i],
                 "gerekce": te.gerekce[i], "p": {m: float(P[m, "olgu"][i]) for m in ("tfidf", "berturk") if (m, "olgu") in P}}
            g, kat = acikla(lr, te.olgu[i], "shap")
            yon = 1 if ort[i] >= .5 else -1
            enb, gorulen = [], set()
            for b, s, d in sorted(kat, key=lambda x: -yon * x[2]):
                if yalin(g[b:s]) not in gorulen and yon * d > 0:
                    gorulen.add(yalin(g[b:s]))
                    enb.append(BAGLAC.sub("", g[b:s]))
                if len(enb) == 6:
                    break
            hatalar.append({**h, "yaniltan": enb})
    sonuc["hatalar"] = hatalar

    sonuc["sadakat"] = {}
    for m, n in (("hukuki", 100), ("tfidf", 100), ("berturk", 20)):
        if not M.var(m, "olgu"):
            continue
        sec = te.sample(n, random_state=SEED)
        for yontem in ("shap", "lime"):
            sonuc["sadakat"][f"{m}_{yontem}"] = s = silme_testi(
                M.al(m, "olgu"), sec.olgu.tolist(), yontem, kelime=m != "berturk",
                daireler=sec.daire.tolist() if m == "hukuki" else None)
            print(m, yontem, s, flush=True)
    (SONUCLAR / "analiz.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({a: sonuc[a] for a in ("mcnemar", "kirilim", "kuresel")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
