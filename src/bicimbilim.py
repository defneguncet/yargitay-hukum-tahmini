"""Kelimeleri köke indirmek işe yarıyor mu? → results/bicimbilim.json

Aynı TF-IDF + Lojistik Regresyon, metnin altı farklı yazılışıyla eğitilir; yalnızca kelimelerin yazılışı değişir:
  kelime       görülmemiştir
  ilk5         görül
  kok          görmek
  kok_olumsuz  görmek_DEĞİL   (Türkçede olumsuzluk ektir, düz kök onu siler)
  parca        görül ##memiştir benzeri BERTurk parçaları
  harf         3-5 harflik gruplar
C her yazılış için doğrulama kümesinde seçilir. İkinci deney aynı karşılaştırmayı az veriyle yapar.
Fikir ve kök kuralları yargitay-xai projesinden uyarlandı.
"""
import gzip
import json

import numpy as np
from sklearn.metrics import f1_score
from transformers import AutoTokenizer

from degerlendir import yukle
from egit_tfidf import tfidf_hatti
from kok_bul import KELIME
from ortak import ISLENMIS, MODELLER, SEED, SONUCLAR, tr_kucult

YAZILISLAR = ("kelime", "ilk5", "kok", "kok_olumsuz", "parca", "harf")
TEKRAR = 5


def kokleri_oku():
    with gzip.open(ISLENMIS / "kokler.json.gz", "rt", encoding="utf-8") as f:
        return json.load(f)


def cevirici(yazilis, kokler=None, tok=None):
    """Metni, aralarında boşluk olan birimlere çeviren fonksiyon."""
    kelimeler = lambda t: KELIME.findall(tr_kucult(t))
    if yazilis in ("kelime", "harf"):
        return lambda t: " ".join(kelimeler(t))
    if yazilis == "ilk5":
        return lambda t: " ".join(k[:5] for k in kelimeler(t))
    if yazilis == "parca":
        return lambda t: " ".join(p for p in tok.tokenize(" ".join(KELIME.findall(t)), verbose=False))
    kok = lambda k: kokler.get(k, [k, 0, 0])
    if yazilis == "kok":
        return lambda t: " ".join(kok(k)[0] for k in kelimeler(t))
    return lambda t: " ".join(kok(k)[0] + ("_DEĞİL" if kok(k)[1] else "") for k in kelimeler(t))


def hat(yazilis, C):
    h = tfidf_hatti(C)
    if yazilis == "harf":
        h["tfidf"].set_params(preprocessor=None, lowercase=False, token_pattern=None, analyzer="char_wb", ngram_range=(3, 5))
    else:
        h["tfidf"].set_params(preprocessor=None, lowercase=False, token_pattern=r"\S+")
    return h


def makro(y, p):
    return f1_score(y, p >= 0.5, average="macro")


def fark_araligi(y, p, p0, n=2000):
    """Aynı kararlar üzerinde eşli bootstrap: Makro F1(p) - Makro F1(p0)."""
    r, y = np.random.default_rng(SEED), np.asarray(y)
    f = [makro(y[i], p[i]) - makro(y[i], p0[i]) for i in (r.integers(0, len(y), len(y)) for _ in range(n))]
    return [float(x) for x in np.percentile(f, [2.5, 97.5])]


def main():
    k, kokler, tok = yukle(), kokleri_oku(), AutoTokenizer.from_pretrained(MODELLER / "berturk_olgu")
    tr, va = k["egitim"], k["dogrulama"]
    sonuc = {"kok_cozulemeyen": float(np.mean([not v[2] for v in kokler.values()]))}
    for girdi in ("olgu", "gerekce"):
        s, metinler, secilen = {}, {}, {}
        for yz in YAZILISLAR:
            f = cevirici(yz, kokler, tok)
            m = metinler[yz] = {a: [f(t) for t in d[girdi]] for a, d in k.items()}
            en = None
            for C in (0.3, 1, 3, 10):
                h = hat(yz, C).fit(m["egitim"], tr.label)
                p = makro(va.label, h.predict_proba(m["dogrulama"])[:, 1])
                if en is None or p > en[0]:
                    en = (p, C, h)
            secilen[yz] = en[1]
            s[yz] = {"C": en[1], "dogrulama": en[0], "p": {a: en[2].predict_proba(m[a])[:, 1] for a in ("test", "gelecek")}}
            if yz != "harf":
                s[yz]["sozluk"] = len({b for t in m["egitim"] for b in t.split()})
        for yz in YAZILISLAR:
            for a in ("test", "gelecek"):
                y, p = k[a].label, s[yz]["p"][a]
                s[yz][a] = {"makro_f1": makro(y, p)}
                if yz != "kelime":
                    s[yz][a]["kelimeden_fark_ga"] = fark_araligi(y, p, s["kelime"]["p"][a])
        for yz in YAZILISLAR:
            del s[yz]["p"]
            print(girdi, yz, s[yz], flush=True)
        # Az veriyle: kelimelerin çoğu az sayıda görüldüğünde kök birleştirmek daha çok yardım ediyor mu?
        az = {}
        for n in (250, 500, 1000, 2000, 4000):
            puan = {yz: [] for yz in ("kelime", "ilk5", "kok", "kok_olumsuz")}
            for t in range(TEKRAR):
                i = np.random.default_rng(t).permutation(len(tr))[:n]
                for yz in puan:
                    h = hat(yz, secilen[yz]); h["tfidf"].set_params(min_df=2)
                    h.fit([metinler[yz]["egitim"][j] for j in i], tr.label.iloc[i])
                    puan[yz].append(makro(k["test"].label, h.predict_proba(metinler[yz]["test"])[:, 1]))
            az[n] = {yz: {"ortalama": float(np.mean(x)), "sapma": float(np.std(x, ddof=1)),
                          "kelimeden_iyi": int(sum(a > b for a, b in zip(x, puan["kelime"])))} for yz, x in puan.items()}
            print(girdi, n, {yz: round(x["ortalama"], 3) for yz, x in az[n].items()},
                  {yz: x["kelimeden_iyi"] for yz, x in az[n].items()}, flush=True)
        sonuc[girdi] = {"yazilislar": s, "az_veri": az, "egitim_n": len(tr)}
    (SONUCLAR / "bicimbilim.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
