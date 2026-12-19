"""Arşiv örnekleminden etiketli, tekrarsız eğitim/doğrulama/test kümelerini üretir (data/ilk_surum).

Site kararlarıyla birleştirme bir sonraki adımdır: veri_birlestir.py

Bölme: %70 eğitim, %15 doğrulama, %15 test; sınıfa ve hukuk/ceza ayrımına göre tabakalı.
"""
import collections
import gzip
import json

import numpy as np
import pandas as pd
from scipy.sparse.csgraph import connected_components
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split

from onisleme import etiket, girdiler, govde, olgu_siniri, temizle
from ortak import HAM_DOSYA, ILK_SURUM, SEED

EN_AZ_OLGU = 300   # karakter; bundan kısa metinlerde olaya dair içerik bulunmuyor
BENZERLIK = 0.90   # seri davalar: bu eşiğin üstündeki kararlar tek karar sayılır


def yakin_tekrarlari_at(df):
    X = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, dtype=np.float32).fit_transform(df.olgu)
    n, satirlar, sutunlar = X.shape[0], [], []
    for i in range(0, n, 1000):
        S = (X[i:i + 1000] @ X.T).tocoo()
        k = S.data > BENZERLIK
        satirlar.append(S.row[k] + i)
        sutunlar.append(S.col[k])
    r, c = np.concatenate(satirlar), np.concatenate(sutunlar)
    from scipy.sparse import coo_matrix
    _, grup = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)), directed=False)
    return df.assign(grup=grup).drop_duplicates("grup").drop(columns="grup")


def main():
    sayac, kayitlar, ham = collections.Counter(), [], 0
    with gzip.open(HAM_DOSYA, "rt", encoding="utf-8") as f:
        for satir in f:
            ham += 1
            k = json.loads(satir)
            t = temizle(k["content"])
            y, neden = etiket(t)
            if y is None:
                sayac[neden] += 1
                continue
            if olgu_siniri(govde(t)) is None:
                sayac["olay anlatımı yok (yalnızca usul kalıbı)"] += 1
                continue
            g = girdiler(t)
            g.pop("bolundu")
            if len(g["olgu"]) < EN_AZ_OLGU:
                sayac["olgu metni çok kısa"] += 1
                continue
            kayitlar.append({"id": k["id"], "daire": k["daire"], "esas": k["esasNo"], "karar": k["kararNo"],
                             "yil": int(k["parca"][:4]), "label": y, **g})
    df = pd.DataFrame(kayitlar)
    once = len(df)
    df = yakin_tekrarlari_at(df)
    sayac["yakın tekrar (seri dava)"] = once - len(df)

    df["alan"] = np.where(df.daire.str.contains("Ceza"), "ceza", "hukuk")
    tabaka = df.label.astype(str) + df.alan
    egitim, kalan = train_test_split(df, test_size=0.30, stratify=tabaka, random_state=SEED)
    dogrulama, test = train_test_split(kalan, test_size=0.50, stratify=tabaka[kalan.index], random_state=SEED)
    ILK_SURUM.mkdir(parents=True, exist_ok=True)
    ozet = {"ham": ham, "elenen": dict(sayac.most_common()), "kalan": len(df), "kumeler": {}}
    for ad, d in [("egitim", egitim), ("dogrulama", dogrulama), ("test", test)]:
        d.to_csv(ILK_SURUM / f"{ad}.csv.gz", index=False)
        ozet["kumeler"][ad] = {"toplam": len(d), "onama": int((d.label == 0).sum()), "bozma": int((d.label == 1).sum()),
                               "ceza": int((d.alan == "ceza").sum()),
                               "olgu_medyan_kelime": int(d.olgu.str.split().str.len().median())}
    (ILK_SURUM / "veri_ozeti.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(ozet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
