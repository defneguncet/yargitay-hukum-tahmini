"""Emsal karar havuzu: bütün ham kararlar → data/emsal/emsal.sqlite ve models/emsal_lsa.joblib

    python src/emsal_havuz.py

1. Arşiv (yaklaşık 90 bin) ve site (14 bin) kararları temizlenir. Aynı karar iki kaynakta varsa daire + esas + karar
   numarasıyla eşleştirilip teke indirilir; site kaydı (resmi dava türü, mahkeme, il bilgisi olduğu için) tercih edilir.
2. Dairelerarası gönderme / geri çevirme gibi ara kararlar ve çok kısa metinler havuza alınmaz.
3. Her karardan sonuç, kanun maddeleri, gerekçe türleri, belirleyici cümle ve olay özeti çıkarılır (emsal_cikar.py).
4. Metinler SQLite'a sıkıştırılarak yazılır; anahtar kelime araması için tam metin dizini (FTS5) kurulur.
5. Konu benzerliği için TF-IDF + LSA (gizli anlam analizi, 256 boyut) vektörleri hesaplanır: ortak kelime olmasa
   da aynı konudaki kararları ("işten çıkarma" / "fesih") yakın bulur.
"""
import gzip
import json
import re
import sqlite3
import time
import zlib
from multiprocessing import Pool

import joblib
import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

from emsal_cikar import bolumler, dava_turu, gerekce_ve_belirleyici, kisalt, maddeler, sonuc_turu
from hukuki import daire_duzelt, mahkeme_turu
from onisleme import govde, temizle
from ortak import HAM_DOSYA, KOK, MODELLER, SITE_DOSYALARI, tr_kucult

DB = KOK / "data" / "emsal" / "emsal.sqlite"
LSA = MODELLER / "emsal_lsa.joblib"
EN_AZ = 400        # karakter; daha kısa kararlar yalnızca usul kalıbıdır
BOYUT = 256


def kimlik(daire, esas, karar):
    sayi = lambda s: "/".join(re.findall(r"\d+", str(s)))
    return f"{'C' if 'Ceza' in str(daire) else 'H'}|{sayi(daire)}|{sayi(esas)}|{sayi(karar)}"


def tarih(t):
    t = str(t or "")
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", t) or re.match(r"(\d{1,2})[./](\d{1,2})[./](\d{4})", t)
    if not m:
        return ""
    a = m.groups()
    return f"{a[0]}-{a[1]}-{a[2]}" if len(a[0]) == 4 else f"{a[2]}-{int(a[1]):02d}-{int(a[0]):02d}"


def isle(satir):
    """Bir ham kayıt → havuz satırı (ya da None)."""
    k, kaynak = satir
    t = govde(temizle(k.get("html") or k.get("content") or ""))
    s = sonuc_turu(t)
    if s == "Ara karar":
        return None
    daire = daire_duzelt(k.get("daire"))
    trh = tarih(k.get("kararTarihi"))
    yil = int(k.get("kararYil") or (trh[:4] if trh else 0) or 0)
    if len(t) < EN_AZ:  # içerik taşımayan kısa karar: yalnızca dairenin genel onama/bozma oranına sayılır
        return {"kisa": True, "anahtar": kimlik(daire, k.get("esasNo"), k.get("kararNo")), "daire": daire, "yil": yil, "sonuc": s}
    gt, bel = gerekce_ve_belirleyici(t, s)
    olay, _ = bolumler(t)
    md = maddeler(t)
    if k.get("mahkemeTuru"):
        mah = mahkeme_turu("MAHKEMESİ : " + k["mahkemeTuru"])
        mah = k["mahkemeTuru"] if mah in ("Diğer", "Belirtilmemiş") else mah
    else:
        mah = mahkeme_turu(t)
    ozet = kisalt(olay or re.sub(r"^\W*(?:[A-ZÇĞİÖŞÜ ]{3,}\s*:[^\n]*\n)+", "", t), 700)
    return {"kisa": False, "anahtar": kimlik(daire, k.get("esasNo"), k.get("kararNo")), "id": str(k["id"]), "kaynak": kaynak,
            "daire": daire, "esas": str(k.get("esasNo") or ""), "karar": str(k.get("kararNo") or ""), "tarih": trh, "yil": yil,
            "alan": "ceza" if "Ceza" in daire else "hukuk", "sonuc": s,
            "dava_turu": (k.get("davaTuru") or dava_turu(t) or "").strip(), "mahkeme": mah, "il": k.get("il") or "",
            "maddeler": [a for a, _ in md][:25], "madde_ana": sorted({b for _, b in md}), "gerekce": gt,
            "belirleyici": kisalt(bel, 900), "ozet": ozet, "metin": t}


def kayitlar():
    for yol in SITE_DOSYALARI:
        with gzip.open(yol, "rt", encoding="utf-8") as f:
            for s in f:
                yield json.loads(s), "site"
    with gzip.open(HAM_DOSYA, "rt", encoding="utf-8") as f:
        for s in f:
            yield json.loads(s), "arsiv"


def main():
    bas = time.time()
    DB.parent.mkdir(parents=True, exist_ok=True)
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
    con.executescript("""
        CREATE TABLE kararlar (no INTEGER PRIMARY KEY, id TEXT, kaynak TEXT, daire TEXT, esas TEXT, karar TEXT, tarih TEXT,
            yil INTEGER, alan TEXT, sonuc TEXT, dava_turu TEXT, mahkeme TEXT, il TEXT, maddeler TEXT, madde_ana TEXT,
            gerekce TEXT, belirleyici TEXT, ozet TEXT, metin BLOB);
        CREATE VIRTUAL TABLE ara USING fts5(metin, content='', tokenize='unicode61 remove_diacritics 0');
        CREATE TABLE madde (no INTEGER, madde TEXT);
        CREATE TABLE daire_genel (daire TEXT, yil INTEGER, sonuc TEXT, n INTEGER);
    """)
    gorulen, no, sayac, metinler = set(), 0, {}, []
    genel = {}  # (daire, yıl, sonuç) → karar sayısı; kısa kararlar dahil
    with Pool(2) as p:
        for r in p.imap(isle, kayitlar(), chunksize=200):
            if r is None:
                sayac["elenen"] = sayac.get("elenen", 0) + 1
                continue
            if r["anahtar"] in gorulen:   # site önce okunduğu için arşivdeki kopyası atlanır
                sayac["tekrar"] = sayac.get("tekrar", 0) + 1
                continue
            gorulen.add(r["anahtar"])
            a = (r["daire"], r["yil"], r["sonuc"])
            genel[a] = genel.get(a, 0) + 1
            if r["kisa"]:
                sayac["kisa"] = sayac.get("kisa", 0) + 1
                continue
            kucuk = tr_kucult(r["metin"])
            con.execute("INSERT INTO kararlar VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (no, r["id"], r["kaynak"], r["daire"], r["esas"], r["karar"], r["tarih"], r["yil"], r["alan"], r["sonuc"],
                         r["dava_turu"], r["mahkeme"], r["il"], json.dumps(r["maddeler"], ensure_ascii=False),
                         json.dumps(r["madde_ana"], ensure_ascii=False), json.dumps(r["gerekce"], ensure_ascii=False),
                         r["belirleyici"], r["ozet"], zlib.compress(r["metin"].encode("utf-8"), 6)))
            con.execute("INSERT INTO ara(rowid, metin) VALUES (?,?)", (no, kucuk))
            con.executemany("INSERT INTO madde VALUES (?,?)", [(no, m) for m in r["madde_ana"]])
            metinler.append(kucuk)
            no += 1
            if no % 10000 == 0:
                print(f"{no} karar ({time.time() - bas:.0f} sn)", flush=True)
    con.executemany("INSERT INTO daire_genel VALUES (?,?,?,?)", [(*a, n) for a, n in genel.items()])
    for a in ("daire", "yil", "sonuc", "alan", "id"):
        con.execute(f"CREATE INDEX i_{a} ON kararlar({a})")
    con.execute("CREATE INDEX i_madde ON madde(madde)")
    con.commit()
    print(f"havuz: {no} karar, {sayac}", flush=True)

    # Konu benzerliği: TF-IDF + LSA
    vek = TfidfVectorizer(token_pattern=r"(?u)\b[^\W\d_]{2,}\b", min_df=5, max_df=0.4, max_features=50000,
                          sublinear_tf=True, dtype=np.float32)
    X = vek.fit_transform(metinler)
    svd = TruncatedSVD(BOYUT, algorithm="randomized", n_iter=4, random_state=42).fit(X)
    Z = svd.transform(X)
    Z /= np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-9)
    svd.components_ = svd.components_.astype(np.float16)
    joblib.dump({"vek": vek, "svd": svd, "Z": Z.astype(np.float16)}, LSA, compress=3)
    con.execute("CREATE TABLE bilgi (ad TEXT, deger TEXT)")
    con.execute("INSERT INTO bilgi VALUES ('olusturma', ?), ('karar_sayisi', ?)", (time.strftime("%Y-%m-%d"), str(no)))
    con.commit()
    con.execute("VACUUM")
    con.close()
    print(f"bitti: {time.time() - bas:.0f} sn; açıklanan varyans {svd.explained_variance_ratio_.sum():.2f}", flush=True)


if __name__ == "__main__":
    main()
