"""Hangi kalıp ifadeler bozma, hangileri onama kararlarında daha sık? → results/kalip_ifadeler.json

1. PMI: 2-5 kelimelik öbeğin kelimeleri tesadüften çok daha sık mı yan yana? (kalıp mı, rastgele komşuluk mu)
2. Cochran-Mantel-Haenszel z: ifadeyi içeren kararlar AYNI DAİRE içinde daha mı sık bozulmuş? Daire sabit
   tutulmazsa "iş sözleşmesi" gibi ifadeler yalnızca dava türünü gösterirdi.
İfadeler yalnızca eğitim kümesinden seçilir; test ve gelecek kümeleri, örüntünün orada da sürüp sürmediğini
ölçmek için kullanılır. Fikir yargitay-xai projesinden uyarlandı (orada daire sabit tutulmuyordu).
"""
import json
import re

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer

from cumle import cumlelere_bol
from degerlendir import yukle
from kok_bul import KELIME
from ortak import SONUCLAR, tr_kucult

DURAK = set("ve ile da de bu bir için olarak olan gibi ki veya ya göre kadar daha en çok ise ancak ne her o".split())
# Ön işlemenin koyduğu simgeler, noktalama ve rakam öbeği keser
KESICI = re.compile(r"\b(?:TARİH|DOSYANO|TUTAR)\b(?:['’]\w+)?|[^\w\s'’]|\d+")
EN_AZ_KARAR, EN_AZ_PMI, KAC = 50, 3.0, 12


def obekler(metin, uzunluklar=(2, 3, 4, 5)):
    for b, s in cumlelere_bol(metin):
        for bolum in KESICI.split(metin[b:s]):
            k = KELIME.findall(tr_kucult(bolum))
            for n in uzunluklar:
                for i in range(len(k) - n + 1):
                    yield " ".join(k[i:i + n])


def cmh(X, y, katman):
    """Her ifade (sütun) için (z, aynı dairelerden beklenen bozma oranı). z artıysa ifade bozma yönündedir."""
    fark, var, beklenen = np.zeros(X.shape[1]), np.zeros(X.shape[1]), np.zeros(X.shape[1])
    for d in np.unique(katman):
        i = katman == d
        N, B = i.sum(), y[i].sum()
        m = np.asarray(X[i].sum(0)).ravel()
        beklenen += m * B / N
        if N < 2 or B in (0, N):
            continue
        fark += np.asarray(X[i][y[i] == 1].sum(0)).ravel() - m * B / N
        var += B * (N - B) * m * (N - m) / (N * N * (N - 1))
    return fark / np.sqrt(np.maximum(var, 1e-9)), beklenen / np.maximum(np.asarray(X.sum(0)).ravel(), 1)


def ayikla(sira, ad, X):
    """Aynı kararlarda geçen veya ortak kelime ikilisi olan ifadelerden yalnızca birini tutar, en uzun biçimiyle."""
    X, kalan, ikililer = X.tocsc(), [], set()
    n = np.asarray(X.sum(0)).ravel()
    gecen = lambda j: X[:, j].toarray().ravel().astype(bool)
    for j in sira:
        k, g = ad[j].split(), gecen(j)
        if ikililer & set(zip(k, k[1:])) or any((g & o).sum() > 0.5 * (g | o).sum() for _, o in kalan):
            continue
        uzun = [u for u in sira if f" {ad[j]} " in f" {ad[u]} " and n[u] >= 0.9 * n[j]]
        j = max(uzun, key=lambda u: len(ad[u].split()))
        k = ad[j].split()
        ikililer |= set(zip(k, k[1:]))
        kalan.append((j, gecen(j)))
        if len(kalan) == KAC:
            break
    return [j for j, _ in kalan]


def main():
    kumeler, sonuc = yukle(), {}
    tr = kumeler["egitim"]
    for girdi in ("olgu", "gerekce"):
        sayac = CountVectorizer(analyzer=lambda t: list(obekler(t)), min_df=EN_AZ_KARAR).fit(tr[girdi])
        tekli = CountVectorizer(analyzer=lambda t: KELIME.findall(tr_kucult(t))).fit(tr[girdi])
        ad = sayac.get_feature_names_out()
        X = sayac.transform(tr[girdi])
        u = np.asarray(tekli.transform(tr[girdi]).sum(0)).ravel(); u = dict(zip(tekli.get_feature_names_out(), u / u.sum()))
        gecis, toplam = np.asarray(X.sum(0)).ravel(), tr[girdi].str.split().str.len().sum()
        pmi = np.array([np.log2(g / toplam) - sum(np.log2(u[w]) for w in a.split()) for a, g in zip(ad, gecis)])
        uygun = np.array([not ({a.split()[0], a.split()[-1]} & DURAK) for a in ad]) & (pmi >= EN_AZ_PMI)
        var = {a: (sayac.transform(d[girdi]) > 0).astype(int).tocsr() for a, d in kumeler.items() if a != "dogrulama"}
        olcum = {a: cmh(V, kumeler[a].label.to_numpy(), kumeler[a].daire.to_numpy()) for a, V in var.items()}
        z = olcum["egitim"][0]

        def satir(j):
            s = {"ifade": ad[j], "pmi": float(pmi[j])}
            for a, V in var.items():
                i = V[:, j].toarray().ravel().astype(bool)
                s[a] = {"n": int(i.sum()), "bozma": float(kumeler[a].label[i].mean()) if i.any() else None,
                        "beklenen": float(olcum[a][1][j]) if i.any() else None, "z": float(olcum[a][0][j])}
            return s
        sira = [j for j in np.argsort(-z) if uygun[j]]
        # |z| > 4: binlerce ifade denendiği için 1,96 yerine çok daha sıkı bir eşik
        secim = {"BOZMA": ayikla([j for j in sira[:600] if z[j] > 4], ad, var["egitim"]),
                 "ONAMA": ayikla([j for j in sira[::-1][:600] if z[j] < -4], ad, var["egitim"])}
        # Örüntü yeni kararlarda sürüyor mu? Bütün anlamlı kalıplarda, kümede en az 20 kez geçenler arasında
        guclu = [j for j in sira if abs(z[j]) > 4]
        suren = {}
        for a in ("test", "gelecek"):
            d = kumeler[a]
            karisik = (d.groupby("daire").label.transform("nunique") == 2).to_numpy()   # tek sonuçlu daire yön göstermez
            n, za = np.asarray(var[a][karisik].sum(0)).ravel(), olcum[a][0]
            for s, yon in (("BOZMA", 1), ("ONAMA", -1)):
                g = [j for j in guclu if n[j] >= 20 and z[j] * yon > 0]
                suren[f"{s}_{a}"] = {"n": len(g), "ayni_yon": float(np.mean([za[j] * yon > 0 for j in g])),
                                     "ters_ve_guclu": float(np.mean([za[j] * yon < -2 for j in g]))}
        sonuc[girdi] = {"aday": int(uygun.sum()), "guclu": len(guclu), "suren": suren,
                        **{s: [satir(j) for j in js] for s, js in secim.items()}}
        print(girdi, sonuc[girdi]["aday"], len(guclu), suren)
        for s in ("BOZMA", "ONAMA"):
            print("\n", girdi, s, sonuc[girdi]["aday"])
            for r in sonuc[girdi][s]:
                print(f"  {r['ifade']:55s}", "  ".join(f"{a} n{r[a]['n']} %{100 * (r[a]['bozma'] or 0):.0f} (beklenen %{100 * (r[a]['beklenen'] or 0):.0f}) z{r[a]['z']:.1f}" for a in var))
    (SONUCLAR / "kalip_ifadeler.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
