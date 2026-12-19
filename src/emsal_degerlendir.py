"""Emsal aramasında klasik yöntemle (TF-IDF + LSA) derin öğrenme yöntemlerinin (BERTurk cümle vektörleri) karşılaştırması.

Bu dosya hem burada (klasik yöntemler) hem Colab'da (emsal_bert.py, BERT yöntemleri) aynı ölçütleri kullanmak için
ortaktır. Yalnızca metinler.jsonl.gz dosyasına ihtiyaç duyar (emsal_bert_hazirla.py üretir).

Ölçüt 1 — resmi dava türü (otomatik, büyük):
  Yargıtay sitesinden gelen kararların resmi "dava türü" alanı vardır ("Kasten Yaralama", "İşçi İle İşveren
  İlişkisinden Kaynaklanan" ...). Bir kararın olay anlatımı sorgu yapılır; aynı dava türündeki diğer site kararları
  "ilgili" sayılır. Dava türünü doğrudan ele veren başlık satırları sorgudan silinir. En az 30 kararı olan türlerden
  her birinden en çok 5 sorgu alınır; sorguların yarısı ayar seçimi (karma ağırlık), yarısı ölçüm içindir.
  Ölçütler: P@10 (ilk 10 sonucun kaçı ilgili), nDCG@10, MRR (ilk ilgili sonucun sırası).
Ölçüt 2 — gündelik dil (elle, küçük):
  Avukatın ya da müvekkilin yazabileceği kısa anlatımlar; ilk 20 sonucun kaçının doğru konuda olduğu.
"""
import gzip
import json
import re

import numpy as np

from ortak import tr_kucult

BAS_SATIR = re.compile(r"^\W*(?:SUÇ(?:LAR)?|DAVA(?:\s+TÜRÜ|\s+KONUSU)?|DAVANIN\s+KONUSU|HÜKÜM(?:LER)?|MAHKEMES[İI])\s*:.*$", re.M | re.I)

# Gündelik dil sorguları: (sorgu, ilgili sayılma kuralı)
#   dava : resmi / başlıktaki dava türünde geçen ifadelerden biri; madde: ana maddelerden biri;
#   daire: o konuya bakan uzman hukuk dairesi (arşiv kararlarında dava türü yazmadığı için)
#   Not: emsal_terim.py'deki sözlük bu sorgulara bakılarak düzeltildi; bu ölçütün sayıları iyimserdir.
#   Tarafsız ölçüt, resmi dava türü ölçütüdür.
GUNLUK = [
    ("Müvekkilim 8 yıldır çalıştığı fabrikadan hiçbir sebep gösterilmeden kovuldu, tazminatı ödenmedi.",
     {"dava": ["işçi", "kıdem", "ihbar", "işe iade", "feshin geçersiz"], "madde": ["İş K. 25", "İş K. 17", "İş K. 18", "İş K. 20"], "daire": ["9. Hukuk", "22. Hukuk", "7. Hukuk"]}),
    ("İşçi iki gün üst üste işe gelmeyince işveren iş sözleşmesini feshetti, işçi hastalandığını söylüyor.",
     {"dava": ["işçi", "kıdem", "ihbar", "işe iade", "feshin geçersiz"], "madde": ["İş K. 25", "İş K. 17", "İş K. 18"], "daire": ["9. Hukuk", "22. Hukuk", "7. Hukuk"]}),
    ("Fazla mesai yaptığım halde ücretimi alamadım, hafta tatillerinde de çalıştırıldım.",
     {"dava": ["işçi", "alacak", "ücret", "fazla çalışma"], "madde": ["İş K. 41", "İş K. 46", "İş K. 32"], "daire": ["9. Hukuk", "22. Hukuk", "7. Hukuk"]}),
    ("İşyerinde sigortasız çalıştırıldım, çalıştığım sürenin tespit edilmesini istiyorum.",
     {"dava": ["hizmet tespiti", "sosyal güvenlik", "tespit"], "madde": ["5510 s. K. 86", "506 s. K. 79"], "daire": ["10. Hukuk", "21. Hukuk"]}),
    ("Sanık gece vakti katılanın evine kapıyı kırarak girip altınlarını çalmış.",
     {"dava": ["hırsızlık"], "madde": ["TCK 142", "TCK 141", "TCK 143"]}),
    ("Sanık katılanı bıçakla yaraladı, katılan hastanede tedavi gördü.",
     {"dava": ["yaralama"], "madde": ["TCK 86", "TCK 87"]}),
    ("Sanığın arabasında satışa hazır paketlenmiş esrar ele geçirildi.",
     {"dava": ["uyuşturucu"], "madde": ["TCK 188", "TCK 191"]}),
    ("Sanık sosyal medyada müştekiye küfürlü mesajlar gönderdi.",
     {"dava": ["hakaret"], "madde": ["TCK 125"]}),
    ("Sanık telefonla arayıp kendisini savcı olarak tanıtarak yaşlı kadından para aldı.",
     {"dava": ["dolandırıcılık"], "madde": ["TCK 157", "TCK 158"]}),
    ("Sanık eşini öldürmekle tehdit etti ve evden çıkmasına izin vermedi.",
     {"dava": ["tehdit", "hürriyetinden yoksun"], "madde": ["TCK 106", "TCK 109"]}),
    ("Trafik kazasında yaralanan davacı sürücüden ve sigorta şirketinden maddi ve manevi tazminat istiyor.",
     {"dava": ["tazminat", "trafik", "cismani", "maddi ve manevi"], "madde": ["KTK 85", "KTK 91", "KTK 97", "TBK 49", "BK 41"], "daire": ["17. Hukuk", "4. Hukuk"]}),
    ("Babamız ölmeden önce evini kardeşimize satmış gibi gösterdi, aslında bağışladı; tapunun iptalini istiyoruz.",
     {"dava": ["tapu iptali", "muris muvazaası", "muvazaa"], "madde": ["TMK 706", "TBK 19", "BK 18"], "daire": ["1. Hukuk"]}),
    ("Kiracı aylardır kirayı ödemiyor, evden çıkarılmasını istiyorum.",
     {"dava": ["kira", "tahliye", "kiralananın"], "madde": ["TBK 315", "TBK 350", "TBK 352", "İİK 269"], "daire": ["3. Hukuk", "6. Hukuk", "12. Hukuk"]}),
    ("Eşim beni aldattı ve evi terk etti, boşanmak ve nafaka almak istiyorum.",
     {"dava": ["boşanma", "nafaka"], "madde": ["TMK 161", "TMK 166", "TMK 175"], "daire": ["2. Hukuk"]}),
    ("Aldığım buzdolabı bir ay içinde bozuldu, satıcı değiştirmeyi kabul etmiyor.",
     {"dava": ["tüketici", "ayıplı", "satım"], "madde": ["TKHK 11", "4077 s. TKHK 4", "TBK 219", "TBK 227"], "daire": ["3. Hukuk", "13. Hukuk"]}),
    ("Belediye tarlamıza yol yaptı ama kamulaştırma yapmadı, bedelini istiyoruz.",
     {"dava": ["kamulaştırma", "el atma", "bedel"], "madde": ["Kamulaştırma K. 10", "Kamulaştırma K. 11"], "daire": ["5. Hukuk", "18. Hukuk"]}),
    ("Borçlu verdiğim borcu ödemedi, başlattığım icra takibine itiraz etti.",
     {"dava": ["itirazın iptali", "alacak", "menfi tespit"], "madde": ["İİK 67", "İİK 68", "İİK 72"], "daire": ["11. Hukuk", "19. Hukuk", "3. Hukuk", "12. Hukuk"]}),
    ("Kamu görevlisi kendisine verilen parayı kendi hesabına aktardı.",
     {"dava": ["zimmet", "görevi kötüye"], "madde": ["TCK 247", "TCK 257"]}),
    ("Polis memurlarına karşı gelip görevlerini yapmalarına engel olmak için direndi.",
     {"dava": ["direnme"], "madde": ["TCK 265"]}),
    ("Sanığın evinde ruhsatsız tabanca ve fişekler ele geçirildi.",
     {"dava": ["silah", "6136"], "madde": ["6136 s. K. 13", "6136 s. K. 15"]}),
]


def belge_metni(metin, olay=""):
    """Aramada kullanılan metin: olay anlatımı (yoksa kararın başı), başlık satırları atılmış, en çok 2.000 karakter."""
    t = olay if len(olay) > 300 else metin
    t = BAS_SATIR.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()[:2000]


def metinleri_oku(yol):
    with gzip.open(yol, "rt", encoding="utf-8") as f:
        return [json.loads(s) for s in f]


def dava_sinifi(d):
    return re.sub(r"\s+", " ", re.split(r"\(", tr_kucult(d or ""))[0]).strip()


def olcut1_sorgulari(belgeler, tohum=42, en_az=30, sinif_basina=5):
    """[(belge sırası, sorgu metni, ilgili belge sıraları kümesi, bölüm)] ve site belgelerinin sıraları."""
    site = [i for i, b in enumerate(belgeler) if b["kaynak"] == "site" and b["dava_turu"]]
    sinif = {}
    for i in site:
        sinif.setdefault(dava_sinifi(belgeler[i]["dava_turu"]), []).append(i)
    genel = {"alacak", "tazminat", "itirazın iptali"}   # dava türü olarak çok genel
    r = np.random.default_rng(tohum)
    sorgular = []
    for s, uyeler in sorted(sinif.items()):
        if len(uyeler) < en_az or s in genel:
            continue
        for i in r.choice(uyeler, size=min(sinif_basina, len(uyeler)), replace=False):
            b = belgeler[int(i)]
            q = b["metin"][:1000]
            q = re.sub(re.escape(re.split(r"\(", b["dava_turu"])[0].strip()), " ", q, flags=re.I)  # dava türü adını sil
            sorgular.append((int(i), q, set(uyeler) - {int(i)}))
    sira = r.permutation(len(sorgular))
    return [(*sorgular[j], "ayar" if k % 2 == 0 else "olcum") for k, j in enumerate(sira)], np.array(site)


def ilgili_mi(b, kural):
    """Dava türünde anahtar ifade, ilgili ana madde ya da o konuya bakan uzman daire (arşiv kararlarında dava türü yok)."""
    d = tr_kucult(b.get("dava_turu") or "")
    daire = b.get("daire") or ""
    return (any(x in d for x in kural.get("dava", [])) or bool(set(kural.get("madde", [])) & set(b.get("madde_ana", [])))
            or any(re.search(rf"(?<!\d){re.escape(x)} Dairesi", daire) for x in kural.get("daire", [])))


def p_ndcg_mrr(sira, ilgili, k=10):
    isabet = [int(s) in ilgili for s in sira[:k]]
    p = sum(isabet) / k
    dcg = sum(h / np.log2(j + 2) for j, h in enumerate(isabet))
    idcg = sum(1 / np.log2(j + 2) for j in range(min(k, len(ilgili))))
    mrr = next((1 / (j + 1) for j, s in enumerate(sira[:100]) if int(s) in ilgili), 0.0)
    return p, (dcg / idcg if idcg else 0.0), mrr


class Klasik:
    """Uygulamadaki klasik arama: TF-IDF + LSA (256 boyut)."""

    def __init__(self, belgeler):
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer
        self.vek = TfidfVectorizer(token_pattern=r"(?u)\b[^\W\d_]{2,}\b", min_df=5, max_df=0.4, max_features=50000,
                                   sublinear_tf=True, dtype=np.float32)
        self.X = self.vek.fit_transform([tr_kucult(b["metin"]) for b in belgeler])
        self.svd = TruncatedSVD(256, algorithm="randomized", n_iter=4, random_state=42).fit(self.X)
        Z = self.svd.transform(self.X)
        self.Z = (Z / np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-9)).astype(np.float32)

    def sorgu(self, metinler):
        qt = self.vek.transform([tr_kucult(m) for m in metinler])
        ql = self.svd.transform(qt)
        return qt, (ql / np.maximum(np.linalg.norm(ql, axis=1, keepdims=True), 1e-9)).astype(np.float32)


def sirala(yontem, kl, qt, ql, qd, D, kapsam, a=0.5, aday=1000):
    """Bir sorgu için belge sıraları (kapsam içindeki belgelerden).
    yontem: tfidf | lsa | klasik_karma | yogun | yogun_karma ; qd/D: yoğun (BERT) sorgu ve belge vektörleri."""
    if yontem == "tfidf":
        s = (kl.X[kapsam] @ qt.T).toarray().ravel()
        return kapsam[np.argsort(-s)[:100]]
    if yontem in ("lsa", "klasik_karma"):
        s = kl.Z[kapsam] @ ql
    else:
        s = D[kapsam].astype(np.float32) @ qd
    if yontem in ("lsa", "yogun"):
        return kapsam[np.argsort(-s)[:100]]
    ust = np.argsort(-s)[:aday]
    kel = (kl.X[kapsam[ust]] @ qt.T).toarray().ravel()
    w = 0.3 if yontem == "klasik_karma" else a
    p = w * np.clip(s[ust], 0, 1) + (1 - w) * kel
    return kapsam[ust[np.argsort(-p)][:100]]


def degerlendir(belgeler, kl, yogunlar=None, genislet=None, yazdir=print):
    """yogunlar: {ad: (belge vektörleri D, sorgu kodlayıcı fonksiyon)}. → sonuç sözlüğü"""
    yogunlar = yogunlar or {}
    genislet = genislet or (lambda s: [])
    sorgular, site = olcut1_sorgulari(belgeler)
    tum = np.arange(len(belgeler))
    ek = lambda q: q + " " + " ".join(genislet(q) * (3 if len(q) < 400 else 1))
    q1 = [ek(q) for _, q, _, _ in sorgular]
    q2 = [ek(q) for q, _ in GUNLUK]
    qt1, ql1 = kl.sorgu(q1)
    qt2, ql2 = kl.sorgu(q2)
    yontemler = [("tfidf", None), ("lsa", None), ("klasik_karma", None)]
    for ad in yogunlar:
        yontemler += [(f"{ad}", ad), (f"{ad}+kelime", ad)]
    kod = {ad: (f(q1), f(q2)) for ad, (_, f) in yogunlar.items()}
    sonuc = {"olcut1_sorgu": {"ayar": sum(s[3] == "ayar" for s in sorgular), "olcum": sum(s[3] == "olcum" for s in sorgular)},
             "olcut1_sinif": len({dava_sinifi(belgeler[s[0]]["dava_turu"]) for s in sorgular}), "kapsam_site": int(len(site)),
             "belge": len(belgeler), "yontemler": {}}
    for ad, yad in yontemler:
        tur = "tfidf" if ad == "tfidf" else "lsa" if ad == "lsa" else "klasik_karma" if ad == "klasik_karma" else \
              "yogun_karma" if ad.endswith("+kelime") else "yogun"
        D = yogunlar[yad][0] if yad else None

        def olc(bolum, a):
            m = []
            for j, (_, _, ilgili, b) in enumerate(sorgular):
                if b != bolum:
                    continue
                qd = kod[yad][0][j] if yad else None
                m.append(p_ndcg_mrr(sirala(tur, kl, qt1[j], ql1[j], qd, D, site, a), ilgili))
            return np.mean(m, axis=0)
        a = 0.5
        if tur == "yogun_karma":   # karma ağırlık, ayar sorgularında seçilir
            a = max((0.3, 0.5, 0.7, 0.85), key=lambda x: olc("ayar", x)[1])
        p, nd, mrr = olc("olcum", a)
        isabet = []
        for j, (q, kural) in enumerate(GUNLUK):
            qd = kod[yad][1][j] if yad else None
            sira = sirala(tur, kl, qt2[j], ql2[j], qd, D, tum, a)[:20]
            isabet.append(int(sum(ilgili_mi(belgeler[int(i)], kural) for i in sira)))
        sonuc["yontemler"][ad] = {"p10": float(p), "ndcg10": float(nd), "mrr": float(mrr), "karma_agirlik": a if tur == "yogun_karma" else None,
                                  "gunluk_isabet20": isabet, "gunluk_ortalama": float(np.mean(isabet) / 20)}
        yazdir(f"{ad:28s} P@10 {p:.3f}  nDCG@10 {nd:.3f}  MRR {mrr:.3f}  günlük dil isabet@20 %{100 * np.mean(isabet) / 20:.0f}"
               + (f"  (karma ağırlık {a})" if tur == "yogun_karma" else ""))
    en = max(sonuc["yontemler"], key=lambda k: sonuc["yontemler"][k]["ndcg10"] + sonuc["yontemler"][k]["gunluk_ortalama"])
    sonuc["en_iyi"] = en
    sonuc["gunluk_sorgular"] = [q for q, _ in GUNLUK]
    return sonuc
