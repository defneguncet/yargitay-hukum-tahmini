"""Emsal karar araması ve karşılaştırma özeti (havuz: emsal_havuz.py).

Arama iki aşamalıdır:
  1. Aday seçimi: filtreler (daire, yıl, sonuç, alan, kanun maddesi, dava türü, metinde geçen ifade) SQLite'ta uygulanır;
     adaylar konu benzerliğine (LSA) göre sıralanır.
  2. Yeniden sıralama: en iyi adayların metinleri TF-IDF ile sorguyla karşılaştırılır.
     Son puan = (konu benzerliği + kelime benzerliği) / 2.
"""
import json
import re
import sqlite3
import threading
import zlib
from collections import Counter, defaultdict

import joblib
import numpy as np

from emsal_havuz import DB, LSA
from emsal_terim import genislet
from ortak import MODELLER, tr_kucult

ANLAMSAL = MODELLER / "emsal_bert"   # Colab'dan gelen model, vektörler ve ayarlar (emsal_bert.py)


class Anlamsal:
    """BERT tabanlı cümle modeliyle anlamsal arama: sorgu vektörü × kararların vektörleri (kosinüs benzerliği).

    Kararların vektörleri Colab'da hesaplanır; burada yalnızca sorgu vektörü işlemcide hesaplanır (~0,2 sn).
    Model, sentence-transformers'ın ortalama havuzlamasıyla (mean pooling) aynı biçimde kullanılır.
    """

    def __init__(self, n):
        self.bilgi = json.loads((ANLAMSAL / "bilgi.json").read_text(encoding="utf-8"))
        V = np.load(ANLAMSAL / "vektor.npy")
        if V.shape[0] != n:
            raise ValueError(f"Anlamsal vektörler {V.shape[0]} karar için, havuzda {n} karar var; Colab adımını yeniden çalıştırın.")
        self.V = V.astype(np.float32)
        self._model = None
        self.kilit = threading.Lock()

    def _yukle(self):
        import torch
        from transformers import AutoModel, AutoTokenizer
        yol = ANLAMSAL / "model"
        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(yol)
        self._model = AutoModel.from_pretrained(yol, torch_dtype=torch.float32).eval()
        if self.bilgi.get("int8"):   # kararlar 8 bitle vektörleştirildiyse sorgu da aynı biçimde
            self._model = torch.quantization.quantize_dynamic(self._model, {torch.nn.Linear}, dtype=torch.qint8)

    def kodla(self, metin):
        with self.kilit:
            if self._model is None:
                self._yukle()
            t = self.torch
            g = self.tok([self.bilgi.get("sorgu_oneki", "") + metin], truncation=True, max_length=self.bilgi.get("uzunluk", 512),
                         return_tensors="pt")
            with t.no_grad():
                h = self._model(**g).last_hidden_state
            m = g["attention_mask"].unsqueeze(-1).float()
            v = ((h * m).sum(1) / m.sum(1).clamp(min=1e-9))[0].numpy()
        return (v / max(np.linalg.norm(v), 1e-9)).astype(np.float32)

ONAMA_TURU = {"Onama", "Düzeltilerek onama", "Temyiz isteminin reddi"}
BOZMA_TURU = {"Bozma", "Kısmen bozma", "Kanun yararına bozma"}
def tr_kucuk(s):
    """Türkçeye uygun küçük harf ve tek boşluk: "İŞÇİ  Alacağı" → "işçi alacağı"."""
    return " ".join((s or "").replace("I", "ı").replace("İ", "i").lower().split())


ALANLAR = "no, id, daire, esas, karar, tarih, yil, alan, sonuc, dava_turu, mahkeme, il, maddeler, madde_ana, gerekce, belirleyici, ozet"


def yon(sonuc):
    return "onama" if sonuc in ONAMA_TURU else "bozma" if sonuc in BOZMA_TURU else "diger"


class Emsal:
    def __init__(self):
        self.con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.con.create_function("tr_kucuk", 1, tr_kucuk, deterministic=True)
        self.kilit = threading.Lock()
        v = joblib.load(LSA)
        self.vek, self.svd = v["vek"], v["svd"]
        self.svd.components_ = self.svd.components_.astype(np.float32)
        self.Z = v["Z"].astype(np.float32)
        self.n = self.Z.shape[0]
        self.anlamsal, self.anlamsal_hata = None, None
        if (ANLAMSAL / "bilgi.json").exists():
            try:
                self.anlamsal = Anlamsal(self.n)
            except (ValueError, OSError) as e:
                self.anlamsal_hata = str(e)

    # ------------------------------------------------------------ yardımcılar
    def _sql(self, q, a=()):
        with self.kilit:
            return self.con.execute(q, a).fetchall()

    def bilgi(self):
        r = dict((x["ad"], x["deger"]) for x in self._sql("SELECT ad, deger FROM bilgi"))
        daire = [dict(x) for x in self._sql(
            "SELECT daire, COUNT(*) n FROM kararlar GROUP BY daire HAVING n >= 30 ORDER BY daire")]
        yil = self._sql("SELECT MIN(yil) a, MAX(yil) b FROM kararlar WHERE yil > 2000")[0]
        maddeler = [[x["madde"], x["n"]] for x in self._sql(
            "SELECT madde, COUNT(*) n FROM madde GROUP BY madde HAVING n >= 20 ORDER BY n DESC LIMIT 400")]
        # Dava türleri: "ALACAK" ile "Alacak" aynı seçenek sayılır; en sık yazılışı gösterilir
        dava = {}
        for x in self._sql("SELECT dava_turu d, COUNT(*) n FROM kararlar WHERE dava_turu <> '' GROUP BY dava_turu"):
            a = tr_kucuk(x["d"])
            t = dava.setdefault(a, [x["d"], 0, 0])
            if x["n"] > t[2]:
                t[0], t[2] = x["d"], x["n"]
            t[1] += x["n"]
        dava_turleri = sorted(([ad, n] for ad, n, _ in dava.values() if n >= 10), key=lambda x: -x[1])[:600]
        a = None
        if self.anlamsal:
            b = self.anlamsal.bilgi
            a = {"ad": b["ad"], "hf": b["hf"], "varsayilan": bool(b.get("klasikten_iyi", True))}
        return {**r, "daireler": daire, "yil_en_az": yil["a"], "yil_en_cok": yil["b"], "maddeler": maddeler, "dava_turleri": dava_turleri,
                "anlamsal": a, "anlamsal_hata": self.anlamsal_hata}

    def metin(self, no):
        r = self._sql("SELECT metin FROM kararlar WHERE no = ?", (int(no),))
        return zlib.decompress(r[0]["metin"]).decode("utf-8") if r else None

    def karar(self, no):
        r = self._sql(f"SELECT {ALANLAR} FROM kararlar WHERE no = ?", (int(no),))
        if not r:
            return None
        return {**self._satir(r[0]), "metin": self.metin(no)}

    @staticmethod
    def _satir(r):
        d = dict(r)
        for a in ("maddeler", "madde_ana", "gerekce"):
            d[a] = json.loads(d[a] or "[]")
        d["yon"] = yon(d["sonuc"])
        # Aralıklı yazılmış başlık artıkları: "Y A R G I T A Y K A R A R I", "Davacı İsteminin Özeti:"
        for a in ("ozet", "belirleyici"):
            if d.get(a):
                d[a] = re.sub(r"^(?:\W*(?:[A-ZÇĞİÖŞÜ]\s){3,}[A-ZÇĞİÖŞÜ]\b\W*)+", "", d[a])
                d[a] = re.sub(r"^\W*(?:Davacı\s+İsteminin\s+Özeti|Davalı\s+Cevabının\s+Özeti)\s*:\s*", "", d[a])
        return d

    def _adaylar(self, f):
        """Filtrelere uyan karar numaraları (None = filtre yok, hepsi)."""
        kosul, arg = [], []
        if f.get("daire"):
            kosul.append("daire = ?"); arg.append(f["daire"])
        if f.get("alan"):
            kosul.append("alan = ?"); arg.append(f["alan"])
        if f.get("sonuclar"):
            kosul.append(f"sonuc IN ({','.join('?' * len(f['sonuclar']))})"); arg += list(f["sonuclar"])
        if f.get("yil_en_az"):
            kosul.append("yil >= ?"); arg.append(int(f["yil_en_az"]))
        if f.get("yil_en_cok"):
            kosul.append("yil <= ?"); arg.append(int(f["yil_en_cok"]))
        if f.get("dava_turu"):
            kosul.append("instr(tr_kucuk(dava_turu), ?) > 0"); arg.append(tr_kucuk(f["dava_turu"].strip()))
        if f.get("madde"):
            # Elle yazılan "iş k. 25" de listedeki "İş K. 25" ile eşleşsin
            kosul.append("no IN (SELECT no FROM madde WHERE tr_kucuk(madde) = ?)"); arg.append(tr_kucuk(f["madde"]).strip())
        if f.get("ifade"):
            # Tam metin araması: tırnak içindeki her parça tam ifade, diğer kelimelerin hepsi geçmeli
            parca = re.findall(r'"([^"]+)"|(\S+)', tr_kucult(f["ifade"]))
            terim = [f'"{(a or b).replace(chr(34), "")}"' for a, b in parca if (a or b).strip('"')]
            if terim:
                kosul.append("no IN (SELECT rowid FROM ara WHERE ara MATCH ?)"); arg.append(" AND ".join(terim))
        if not kosul:
            return None
        return np.array([r[0] for r in self._sql("SELECT no FROM kararlar WHERE " + " AND ".join(kosul), arg)], dtype=np.int64)

    # ------------------------------------------------------------ arama
    def ara(self, sorgu="", filtre=None, kac=50, haric_id=None, yontem=None):
        """yontem: "anlamsal" (BERT), "klasik" (TF-IDF + LSA) ya da None (anlamsal model varsa ve klasikten iyiyse o)."""
        f = filtre or {}
        if yontem is None:
            yontem = "anlamsal" if self.anlamsal and self.anlamsal.bilgi.get("klasikten_iyi", True) else "klasik"
        if yontem == "anlamsal" and not self.anlamsal:
            yontem = "klasik"
        aday = self._adaylar(f)
        sorgu = (sorgu or "").strip()
        if not sorgu and aday is None:
            raise ValueError("Bir dava metni yazın ya da en az bir filtre seçin.")
        eklenen = genislet(sorgu) if sorgu else []
        if sorgu:
            # Kısa, gündelik anlatımlarda eklenen hukuki terimler belirleyicidir; uzun metinlerde etkisi azalır
            qk = tr_kucult(sorgu + " " + " ".join(eklenen * (3 if len(sorgu) < 400 else 1)))
            qt = self.vek.transform([qk])
            ql = self.svd.transform(qt)[0]
            ql /= max(np.linalg.norm(ql), 1e-9)
            idx = np.arange(self.n) if aday is None else aday
            if len(idx) == 0:
                return self._ozetle([], sorgu, f)
            if yontem == "anlamsal":
                qd = self.anlamsal.kodla(sorgu + (" " + " ".join(eklenen) if eklenen else ""))
                yogun = self.anlamsal.V[idx] @ qd
            else:
                yogun = self.Z[idx] @ ql
            ust = idx[np.argsort(-yogun)[:max(1000, kac * 10)]]
            # Yeniden sıralama: aday metinleriyle kelime benzerliği
            metinler = [tr_kucult(self.metin(int(i))) for i in ust]
            kel = (self.vek.transform(metinler) @ qt.T).toarray().ravel()
            ls = self.anlamsal.V[ust] @ qd if yontem == "anlamsal" else self.Z[ust] @ ql
            # Dava türü / suç adı eklenen terimlerle örtüşüyorsa küçük bir öncelik
            dava = [tr_kucult(r[0] or "") for r in self._sql(
                f"SELECT dava_turu FROM kararlar WHERE no IN ({','.join(map(str, ust.tolist()))}) ORDER BY no")]
            dava = dict(zip(sorted(ust.tolist()), dava))
            ek = np.array([0.08 if eklenen and any(t.split()[0][:6] in dava[int(i)] for t in eklenen) else 0.0 for i in ust])
            w = float(self.anlamsal.bilgi.get("karma_agirlik", 0.5)) if yontem == "anlamsal" else 0.3
            puan = w * np.clip(ls, 0, 1) + (1 - w) * kel + ek
            sira = ust[np.argsort(-puan)]
            puanlar = dict(zip(ust.tolist(), puan.tolist()))
        else:
            sira = np.array([r[0] for r in self._sql(
                f"SELECT no FROM kararlar WHERE no IN ({','.join(map(str, aday[:20000]))}) ORDER BY yil DESC, no DESC")])
            puanlar = {}
        satirlar = []
        for i in sira:
            if len(satirlar) == kac:
                break
            r = self._satir(self._sql(f"SELECT {ALANLAR} FROM kararlar WHERE no = ?", (int(i),))[0])
            if haric_id and r["id"] == str(haric_id):
                continue
            r["benzerlik"] = puanlar.get(int(i))
            satirlar.append(r)
        toplam = len(aday) if aday is not None else self.n
        s = self._ozetle(satirlar, sorgu, f, toplam)
        s["eklenen_terimler"] = eklenen
        s["yontem"] = yontem if sorgu else "filtre"
        s["yontem_ad"] = (self.anlamsal.bilgi["ad"] if yontem == "anlamsal" else "Klasik (TF-IDF + LSA)") if sorgu else "Yalnızca filtreler"
        return s

    # ------------------------------------------------------------ karşılaştırma özeti
    def _ozetle(self, k, sorgu, f, toplam=0):
        sonuc = Counter(x["sonuc"] for x in k)
        yonler = Counter(x["yon"] for x in k)
        daire = defaultdict(Counter)
        for x in k:
            daire[x["daire"]][x["yon"]] += 1
        daireler = sorted(({"daire": d, "n": sum(c.values()), "onama": c["onama"], "bozma": c["bozma"]} for d, c in daire.items()),
                          key=lambda x: -x["n"])[:8]
        yil = defaultdict(Counter)
        for x in k:
            if x["yil"]:
                yil[x["yil"]][x["yon"]] += 1
        yillar = [{"yil": y, "onama": c["onama"], "bozma": c["bozma"], "diger": c["diger"]} for y, c in sorted(yil.items())]
        bozmalar = [x for x in k if x["yon"] == "bozma"]
        gerekce = Counter(g for x in bozmalar for g in (x["gerekce"] or ["Diğer / belirlenemedi"]))
        madde = Counter(m for x in k for m in x["madde_ana"])
        dava = Counter(x["dava_turu"] for x in k if x["dava_turu"])
        # Eğilim: en çok karar veren dairede son 3 yıl ile öncesi
        egilim = None
        if daireler and daireler[0]["n"] >= 6:
            d = daireler[0]["daire"]
            ys = [x for x in k if x["daire"] == d and x["yon"] != "diger" and x["yil"]]
            if ys:
                sinir = max(x["yil"] for x in ys) - 2
                yeni = [x for x in ys if x["yil"] >= sinir]
                eski = [x for x in ys if x["yil"] < sinir]
                oran = lambda a: sum(x["yon"] == "bozma" for x in a) / len(a) if a else None
                egilim = {"daire": d, "sinir": sinir, "yeni_n": len(yeni), "yeni_bozma": oran(yeni),
                          "eski_n": len(eski), "eski_bozma": oran(eski)}
        # Çelişen kararlar: aynı dairede, konu olarak çok yakın ama sonucu ters iki karar
        celiski = []
        if sorgu:
            ilk = k[:30]
            for i, a in enumerate(ilk):
                for b in ilk[i + 1:]:
                    if a["daire"] == b["daire"] and {a["yon"], b["yon"]} == {"onama", "bozma"}:
                        celiski.append({"a": a["no"], "b": b["no"], "puan": (a["benzerlik"] or 0) + (b["benzerlik"] or 0)})
            celiski = sorted(celiski, key=lambda x: -x["puan"])[:3]
        genel_kurul = [x["no"] for x in k if re.search(r"Genel\s+Kurul|İçtihad", x["daire"], re.I)]
        # Dairelerin bütün kararlarındaki (kısa, gerekçesiz kararlar dahil) gerçek onama / bozma oranı:
        # benzer kararlar listesi, gerekçeli kararlara ağırlık verdiği için bozma yönüne kayık olabilir
        for d in daireler:
            g = Counter()
            for r in self._sql("SELECT sonuc, SUM(n) n FROM daire_genel WHERE daire = ? GROUP BY sonuc", (d["daire"],)):
                g[yon(r["sonuc"])] += r["n"]
            d["genel_onama"], d["genel_bozma"] = g["onama"], g["bozma"]
        return {"kararlar": k, "toplam_aday": int(toplam), "ozet": {
            "n": len(k), "sonuc": sonuc.most_common(), "yon": dict(yonler), "daireler": daireler, "yillar": yillar,
            "gerekce": gerekce.most_common(8), "bozma_n": len(bozmalar), "maddeler": madde.most_common(10),
            "dava_turleri": dava.most_common(5), "egilim": egilim, "celiski": celiski, "genel_kurul": genel_kurul}}
