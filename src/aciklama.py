"""Modelleri yükler, tahmin yapar; SHAP / LIME ile söz öbeği, çıkarma yöntemiyle cümle düzeyinde açıklama üretir.

Açıklamanın birimi bütün modellerde varsayılan olarak söz öbeğidir (soz_obegi.py). birim="kelime" yalnızca karşılaştırma deneyi içindir.

Katkı işareti: pozitif = BOZMA yönü, negatif = ONAMA yönü.
"""
import json
import re
import subprocess
from collections import Counter

import joblib
import numpy as np

from cumle import cumlelere_bol
from obek import parcala
from ortak import AZAMI_UZUNLUK, BAS, MODELLER, SONUCLAR, bert_girdisi, tr_kucult
from soz_obegi import obeklere_bol

KELIME = re.compile(r"\w+", re.U)


def birimler(metin, birim="obek"):
    """Açıklamada tek parça sayılan yerler: [(başlangıç, bitiş), ...]"""
    return obeklere_bol(metin) if birim == "obek" else [m.span() for m in KELIME.finditer(metin)]


def gizle(metin, yerler, acik, maske):
    """`acik` değeri 0 olan birimleri metinden çıkarır; maske verilmişse her kelimenin yerine onu koyar."""
    parca, yer = [], 0
    for (b, s), a in zip(yerler, acik):
        if not a:
            parca += [metin[yer:b], KELIME.sub(maske, metin[b:s]) if maske else ""]
            yer = s
    return "".join(parca) + metin[yer:]


def komsu_agaci(n):
    """Komşu birimleri ikişer ikişer birleştiren ağaç (SHAP bölümleme yöntemi bu sırayla ayrıntıya iner)."""
    grup, satir = [(i, 1) for i in range(n)], []
    while len(grup) > 1:
        yeni = []
        for i in range(0, len(grup) - 1, 2):
            (a, x), (b, y) = grup[i], grup[i + 1]
            satir.append([a, b, len(satir) + 1, x + y])
            yeni.append((n + len(satir) - 1, x + y))
        grup = yeni + (grup[-1:] if len(grup) % 2 else [])
    return np.array(satir, float)


def topla(metin, katki, birim="obek"):
    """Modelin kendi birimlerindeki katkıları açıklama birimlerine taşır; toplam katkı değişmez.

    Bir model birimi iki söz öbeğine yayılabilir ("hükmün davalı vekilince"). Bu yüzden katkı önce birimin
    kelimelerine eşit paylaştırılır, sonra her söz öbeğinin içindeki kelimeler toplanır.
    """
    kel = []
    for b, s, d in katki:
        yer = [(b + m.start(), b + m.end()) for m in KELIME.finditer(metin[b:s])]
        kel += [(kb, ks, d / len(yer)) for kb, ks in yer]
    if birim == "kelime":
        return [(b, s, float(d)) for b, s, d in kel]
    bas, deger = np.array([k[0] for k in kel]), np.array([k[2] for k in kel])
    return [(b, s, float(deger[(bas >= b) & (bas < s)].sum()) if kel else 0.0) for b, s in obeklere_bol(metin)]


class TfidfModeli:
    ad, maske, esik = "tfidf", "", 0.5

    def __init__(self, girdi):
        h = joblib.load(MODELLER / f"tfidf_{girdi}.joblib")
        self.hat, self.vek, self.lr = h, h["tfidf"], h["lr"]
        # LinearSHAP'in referans noktası: eğitimde modelin ortalama özniteliği
        self.ortalama = joblib.load(MODELLER / f"tfidf_{girdi}_ortalama.joblib")

    def olasilik(self, metinler):
        return self.hat.predict_proba(list(metinler))

    def gorulen(self, metin):
        return metin

    def shap(self, metin, birim="obek"):
        """Doğrusal modelin kesin SHAP değerleri: w_j (x_j - E[x_j]).

        İki kelimelik öbeklerin katkısı, öbeği oluşturan kelimelere eşit paylaştırılır;
        söz öbeğinin katkısı içindeki kelimelerin toplamıdır. Toplam, birimden bağımsız olarak aynı kalır.
        Metinde geçmeyen özniteliklerin katkısı metin üzerinde gösterilemez.
        """
        x = self.vek.transform([metin])
        phi = dict(zip(x.indices, self.lr.coef_[0][x.indices] * (x.data - self.ortalama[x.indices])))
        sozluk = self.vek.vocabulary_
        # Türkçe küçük harfe çevirme harf sayısını korur, konumlar ham metinle örtüşür
        kel = [(m.start(), m.end(), m.group()) for m in re.finditer(self.vek.token_pattern, tr_kucult(metin))]
        yerler = {}
        for i in range(len(kel)):
            for n in (1, 2):
                if i + n <= len(kel):
                    j = sozluk.get(" ".join(k[2] for k in kel[i:i + n]))
                    if j in phi:
                        yerler.setdefault(j, []).append(range(i, i + n))
        deger = np.zeros(len(kel))
        for j, ler in yerler.items():
            for r in ler:
                deger[list(r)] += phi[j] / len(ler) / len(r)
        if birim == "kelime":
            return [(b, s, float(d)) for (b, s, _), d in zip(kel, deger)]
        yer, bas = obeklere_bol(metin), np.array([k[0] for k in kel])
        return [(b, s, float(deger[(bas >= b) & (bas < s)].sum())) for b, s in yer]


class ObekModeli(TfidfModeli):
    """Öznitelikleri kalıp ifadeler olan TF-IDF + LR (egit_obek.py). Raporda karşılaştırma için durur, arayüzde yoktur."""
    ad = "obek"

    def __init__(self, girdi):
        h = joblib.load(MODELLER / f"obek_{girdi}.joblib")
        self.hat, self.vek, self.lr = h, h["tfidf"], h["lr"]
        self.sozluk = self.vek.analyzer.sozluk
        self.ortalama = joblib.load(MODELLER / f"obek_{girdi}_ortalama.joblib")

    def shap(self, metin, birim="obek"):
        """Kesin doğrusal SHAP: w_j (x_j - E[x_j]); öznitelik metinde birkaç kez geçiyorsa geçtiği yerlere eşit bölünür."""
        x = self.vek.transform([metin])
        phi = dict(zip(x.indices, self.lr.coef_[0][x.indices] * (x.data - self.ortalama[x.indices])))
        sozluk, parca = self.vek.vocabulary_, parcala(metin, self.sozluk)
        sayi = Counter(u for *_, u in parca)
        return topla(metin, [(b, s, float(phi.get(sozluk.get(u), 0.0) / sayi[u])) for b, s, u in parca], birim)


class HukukiModeli:
    """Temyizden önce tahmin modeli, arayüzün ana modeli (egit_hukuki.py).

    Daire her istekte `daire` ile verilir; SHAP, LIME, cümle ve "çıkarılırsa" hesapları aynı daireyle yapılır.
    shap() metin dışı bilgilerin (daire, yerel mahkeme) katkısını `yapisal` alanına yazar.
    """
    ad, maske = "hukuki", ""

    def __init__(self, girdi):
        self.m = joblib.load(MODELLER / f"hukuki_{girdi}.joblib")
        self.daire, self.yapisal = None, []

    @property
    def esik(self):
        return self.m.esik

    def olasilik(self, metinler):
        metinler = list(metinler)
        return self.m.olasilik(metinler, [self.daire] * len(metinler))

    def gorulen(self, metin):
        return metin

    def shap(self, metin, birim="obek"):
        katki, self.yapisal = self.m.shap(metin, self.daire)
        return topla(metin, katki, birim)


def ekran_karti_uygun(gereken_mb=900):
    """Kartta yeterli boş bellek var mı? (Örneğin eğitim sürerken yoktur, o zaman işlemci kullanılır.)"""
    try:
        c = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10)
        return int(c.stdout.split()[0]) > gereken_mb
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return False


class BertModeli:
    ad, maske, esik = "berturk", "[MASK]", 0.5
    kontrol = None   # uzun açıklamada her adımda çağrılır; hesabı durdurmak için istisna fırlatır (sunucu.py)
    sicaklik = 1.0   # 1: ham olasılık; büyüdükçe olasılıklar 0,5'e yaklaşır, tahmin edilen sınıf değişmez

    def __init__(self, girdi, ekran_karti=True):
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        yol = MODELLER / f"berturk_{girdi}"
        self.torch = torch
        self.cihaz = "cuda" if ekran_karti and ekran_karti_uygun() and torch.cuda.is_available() else "cpu"
        self.tok = AutoTokenizer.from_pretrained(yol)
        self.model = AutoModelForSequenceClassification.from_pretrained(yol).to(self.cihaz).eval()
        self.uzunluk = getattr(self.model.config, "azami_uzunluk", AZAMI_UZUNLUK)
        self.kucuk = getattr(self.model.config, "kucuk_harf", False)

    def logit(self, metinler, b=16):
        t, cikti = self.torch, []
        dizi = [bert_girdisi(self.tok, str(m), self.uzunluk, self.kucuk)[0] for m in metinler]
        with t.no_grad(), t.autocast(self.cihaz, dtype=t.float16, enabled=self.cihaz == "cuda"):
            for i in range(0, len(dizi), b):
                if self.kontrol:
                    self.kontrol()
                p = dizi[i:i + b]
                n = max(map(len, p))
                ids = t.full((len(p), n), self.tok.pad_token_id)
                for s, d in enumerate(p):
                    ids[s, :len(d)] = t.tensor(d)
                z = self.model(input_ids=ids.to(self.cihaz),
                               attention_mask=(ids != self.tok.pad_token_id).long().to(self.cihaz)).logits
                cikti.append(z.float().cpu().numpy())
        return np.concatenate(cikti)

    def olasilik(self, metinler):
        z = self.logit(metinler) / self.sicaklik
        e = np.exp(z - z.max(1, keepdims=True))
        return e / e.sum(1, keepdims=True)

    def gorulen(self, metin):
        """Modelin gerçekten okuduğu metin: uzun kararlarda baş ve son bölüm."""
        _, konum = bert_girdisi(self.tok, metin, self.uzunluk, self.kucuk)
        konum = konum[1:-1]
        if len(konum) < self.uzunluk - 2:
            return metin
        bas, son = konum[BAS - 1][1], konum[BAS][0]
        return metin if son - bas <= 1 else metin[:bas] + " […] " + metin[son:]

    def shap(self, metin, birim="obek", degerlendirme=300):
        """Bölümleme yöntemiyle SHAP (Owen değerleri). Gizlenen öbeğin her kelimesi [MASK] olur."""
        import shap
        yerler = birimler(metin, birim)
        n = len(yerler)

        def fark(acik):
            z = self.logit([gizle(metin, yerler, a, self.maske) for a in np.asarray(acik)])
            return z[:, 1] - z[:, 0]
        if n < 2:
            d = fark([[1] * n, [0] * n])
            return [(b, s, float(d[0] - d[1])) for b, s in yerler]
        ac = shap.Explainer(fark, shap.maskers.Partition(np.zeros((1, n)), clustering=komsu_agaci(n)), algorithm="partition")
        e = ac(np.ones((1, n)), max_evals=degerlendirme, silent=True)
        return [(b, s, float(d)) for (b, s), d in zip(yerler, e.values[0])]


def lime(model, metin, birim="obek", ornek=None, kac=40):
    """Birimleri rastgele gizleyip tahminin nasıl değiştiğine doğrusal bir model uydurur.

    LIME kitaplığı metni kendisi kelimelere böler; birimler ona "0 1 2 ..." diye numarayla verilir, gizlediği
    numaralar gerçek metinde karşılık gelen öbeğe çevrilir.
    """
    from lime.lime_text import LimeTextExplainer
    yerler = birimler(metin, birim)

    def olasilik(diziler):
        acik = [[x != "x" for x in d.split(" ")] for d in diziler]
        return np.concatenate([model.olasilik([gizle(metin, yerler, a, model.maske) for a in acik[i:i + 100]])
                               for i in range(0, len(acik), 100)])
    ac = LimeTextExplainer(class_names=["ONAMA", "BOZMA"], bow=False, split_expression=" ", mask_string="x", random_state=42)
    e = ac.explain_instance(" ".join(map(str, range(len(yerler)))), olasilik, num_features=kac,
                            num_samples=ornek or (400 if model.ad == "berturk" else 1500))
    d = dict(e.as_map()[1])
    return [(b, s, float(d.get(i, 0))) for i, (b, s) in enumerate(yerler)]


BAGLAC = re.compile(r"^(?:ve|veya|ya da)\s+(?=\w)")


def yalin(obek):
    """Öbeğin listelerde görünen biçimi: baştaki bağlaç atılır, aynı öbeğin tekrarları birleşsin diye küçültülür."""
    return BAGLAC.sub("", tr_kucult(re.sub(r"\s+", " ", obek)))


def one_cikanlar(model, metin, katki, kac=5):
    """Her yönde en etkili `kac` öbek. Aynı öbeğin geçtiği yerler toplanır.

    "sonra": öbek metinden (geçtiği her yerden) çıkarılınca modelin verdiği bozma olasılığı.
    """
    grup = {}
    for i, (b, s, d) in enumerate(katki):
        g = grup.setdefault(yalin(metin[b:s]), {"obek": BAGLAC.sub("", metin[b:s]), "katki": 0.0, "yer": []})
        g["katki"] += d
        g["yer"].append(i)
    sirali = sorted(grup.values(), key=lambda g: -abs(g["katki"]))
    esik = 0.03 * abs(sirali[0]["katki"]) if sirali else 0     # en güçlü öbeğin yanında sönük kalanlar listelenmez
    secilen = [g for yon in (1, -1) for g in [x for x in sirali if yon * x["katki"] > max(esik, 1e-6)][:kac]]
    if secilen:
        yerler = [k[:2] for k in katki]
        p = model.olasilik([gizle(metin, yerler, [i not in g["yer"] for i in range(len(yerler))], "") for g in secilen])[:, 1]
        for g, x in zip(secilen, p):
            g["sonra"] = float(x)
    return secilen


def cumle(model, metin):
    """Cümle metinden çıkarılınca bozma olasılığı ne kadar değişiyor? (olasılık farkı)"""
    yerler = cumlelere_bol(metin)
    if len(yerler) < 2:
        return [(b, s, 0.0) for b, s in yerler]
    p = model.olasilik([metin, *(metin[:b] + " " + metin[s:] for b, s in yerler)])[:, 1]
    return [(b, s, float(p[0] - x)) for (b, s), x in zip(yerler, p[1:])]


def kayitli_sicaklik(ad, girdi):
    """karsilastir.py'nin doğrulama kümesinde seçtiği düzeltme katsayısı; dosya yoksa 1 (düzeltme yok)."""
    try:
        d = json.loads((SONUCLAR / "karsilastirma.json").read_text(encoding="utf-8"))
        return float(d[girdi]["kalibrasyon"][ad]["sicaklik"])
    except (OSError, KeyError, ValueError):
        return 1.0


class Modeller:
    """Modelleri ilk kullanımda yükler ve bellekte tutar.

    kalibre=True (arayüz): BERTurk'ün aşırı güvenli olasılıkları düzeltilir. Deneyler ham olasılıkla çalışır.
    """

    def __init__(self, ekran_karti=True, kalibre=False):
        self._m, self._ekran_karti, self._kalibre = {}, ekran_karti, kalibre

    def var(self, ad, girdi):
        if ad in ("tfidf", "obek", "hukuki"):
            return (MODELLER / f"{ad}_{girdi}.joblib").exists()
        # Test tahminleri eğitimin en sonunda yazılır; eğitim sürerken ara kayıt kullanılmaz
        # Ağırlık dosyası yoksa (ör. büyük dosyalar kopyalanmadıysa) BERTurk atlanır, diğer modeller çalışır
        yol = MODELLER / f"berturk_{girdi}"
        agirlik = (yol / "model.safetensors").exists() or (yol / "pytorch_model.bin").exists()
        return agirlik and (yol / "config.json").exists() and (SONUCLAR / f"tahmin_berturk_{girdi}_test.csv").exists()

    def al(self, ad, girdi):
        if (ad, girdi) not in self._m:
            sinif = {"tfidf": TfidfModeli, "obek": ObekModeli, "hukuki": HukukiModeli}.get(ad)
            self._m[ad, girdi] = sinif(girdi) if sinif else BertModeli(girdi, self._ekran_karti)
            if self._kalibre and ad == "berturk":
                self._m[ad, girdi].sicaklik = kayitli_sicaklik(ad, girdi)
        return self._m[ad, girdi]


def acikla(model, metin, yontem, birim="obek"):
    """(modelin okuduğu metin, [(başlangıç, bitiş, katkı), ...])"""
    g = model.gorulen(metin)
    if yontem == "cumle":
        return g, cumle(model, g)
    return g, model.shap(g, birim) if yontem == "shap" else lime(model, g, birim)
