"""İki veri kaynağını birleştirir ve eğitim/doğrulama/test/gelecek kümelerini üretir.

Kaynaklar
  arsiv : ilk sürümün kümeleri (data/ilk_surum). Bölünmesi aynen korunur; böylece ilk sürümde
          eğitilen BERTurk modelleri yeni test kümelerinde de hiçbir eğitim kararını görmemiş olur.
  site  : karararama.yargitay.gov.tr'den toplanan kararlar (data/raw/site_*.jsonl.gz). Arşivle aynı
          ön işlemeden geçer. Resmi karar türüyle çelişen kural etiketleri atılır.

2025 ve sonrası kararlar "gelecek" kümesidir: eğitimde ve ayar seçiminde kullanılmaz.
"""
import collections
import gzip
import json
import re

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split

from onisleme import etiket, girdiler, govde, olgu_siniri, temizle
from ortak import ILK_SURUM, ISLENMIS, SEED, SITE_DOSYALARI, SONUCLAR
from veri_hazirla import BENZERLIK, EN_AZ_OLGU

GELECEK_YIL = 2025
RESMI = {"ONAMA": 0, "BOZMA": 1}


def kimlik(daire, esas, karar):
    """Kaynaklar farklı id ve yazım kullandığı için kararı daire + esas + karar numarasıyla tanır."""
    sayi = lambda s: "/".join(re.findall(r"\d+", str(s)))
    return "Ceza" in str(daire), sayi(daire), sayi(esas), sayi(karar)


def site_oku():
    sayac, kayitlar, gorulen, ham = collections.Counter(), [], set(), 0
    for yol in SITE_DOSYALARI:
        with gzip.open(yol, "rt", encoding="utf-8") as f:
            for satir in f:
                k = json.loads(satir)
                if k["id"] in gorulen:
                    continue
                gorulen.add(k["id"])
                ham += 1
                t = temizle(k["html"])
                y, neden = etiket(t)
                if y is None:
                    sayac[neden] += 1
                elif y != RESMI.get(k["ustKararTuru"].upper()):
                    sayac["kural etiketi resmi karar türüyle çelişiyor"] += 1
                elif olgu_siniri(govde(t)) is None:
                    sayac["olay anlatımı yok (yalnızca usul kalıbı)"] += 1
                else:
                    g = girdiler(t)
                    g.pop("bolundu")
                    if len(g["olgu"]) < EN_AZ_OLGU:
                        sayac["olgu metni çok kısa"] += 1
                        continue
                    kayitlar.append({"id": str(k["id"]), "daire": k["daire"], "esas": k["esasNo"], "karar": k["kararNo"],
                                     "yil": int(k["kararYil"]), "label": y, **g,
                                     "alan": "ceza" if "Ceza" in k["daire"] else "hukuk", "kaynak": "site"})
    return pd.DataFrame(kayitlar), sayac, ham


def benzer_gruplar(metinler):
    """Benzerliği eşiği aşan metinleri aynı gruba koyar."""
    X = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, dtype=np.float32).fit_transform(metinler)
    satir, sutun = [], []
    for i in range(0, X.shape[0], 1000):
        S = (X[i:i + 1000] @ X.T).tocoo()
        k = S.data > BENZERLIK
        satir.append(S.row[k] + i)
        sutun.append(S.col[k])
    r, c = np.concatenate(satir), np.concatenate(sutun)
    return connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(X.shape[0],) * 2), directed=False)[1]


def main():
    arsiv = pd.concat([pd.read_csv(ILK_SURUM / f"{a}.csv.gz", dtype={"id": str}).assign(kume=a)
                       for a in ("egitim", "dogrulama", "test")], ignore_index=True).assign(kaynak="arsiv")
    site, sayac, ham = site_oku()

    var = {kimlik(*x) for x in zip(arsiv.daire, arsiv.esas, arsiv.karar)}
    k = [kimlik(*x) for x in zip(site.daire, site.esas, site.karar)]
    ayni = np.array([x in var for x in k]) | pd.Series(k).duplicated().to_numpy()
    sayac["aynı karar iki kaynakta da var"] = int(ayni.sum())
    site = site[~ayni].sort_values("yil", kind="stable")  # benzerlerden en eskisi kalsın

    # Arşiv kararları önde: benzer bir arşiv kararı varsa siteden gelen atılır
    d = pd.concat([arsiv, site], ignore_index=True)
    d["grup"] = benzer_gruplar(d.olgu)
    tekrar = d.duplicated("grup") & (d.kaynak == "site")
    sayac["yakın tekrar (seri dava)"] += int(tekrar.sum())
    d = d[~tekrar].drop(columns="grup").reset_index(drop=True)

    yeni = d.kume.isna()
    d.loc[yeni & (d.yil >= GELECEK_YIL), "kume"] = "gelecek"
    bol = d[d.kume.isna()]
    tabaka = bol.label.astype(str) + bol.alan
    egitim, kalan = train_test_split(bol.index, test_size=0.30, stratify=tabaka, random_state=SEED)
    dogrulama, test = train_test_split(kalan, test_size=0.50, stratify=tabaka[kalan], random_state=SEED)
    for ad, i in (("egitim", egitim), ("dogrulama", dogrulama), ("test", test)):
        d.loc[i, "kume"] = ad

    ilk = json.loads((ILK_SURUM / "veri_ozeti.json").read_text(encoding="utf-8"))
    elenen = collections.Counter(ilk["elenen"]) + sayac
    ozet = {"ham": ilk["ham"] + ham, "ham_kaynak": {"arsiv": ilk["ham"], "site": ham}, "elenen": dict(elenen.most_common()),
            "elenen_site": dict(sayac.most_common()), "kalan": len(d), "kumeler": {}}
    ISLENMIS.mkdir(parents=True, exist_ok=True)
    SONUCLAR.mkdir(exist_ok=True)
    for ad in ("egitim", "dogrulama", "test", "gelecek"):
        x = d[d.kume == ad].drop(columns="kume")
        x.to_csv(ISLENMIS / f"{ad}.csv.gz", index=False)
        ozet["kumeler"][ad] = {"toplam": len(x), "onama": int((x.label == 0).sum()), "bozma": int((x.label == 1).sum()),
                               "ceza": int((x.alan == "ceza").sum()), "site": int((x.kaynak == "site").sum()),
                               "yillar": f"{x.yil.min()}–{x.yil.max()}",
                               "olgu_medyan_kelime": int(x.olgu.str.split().str.len().median())}
    (SONUCLAR / "veri_ozeti.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(ozet, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
