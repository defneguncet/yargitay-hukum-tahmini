"""Hukuki söz öbekleri ve yapısal bilgiler: temyizden önce tahmin modelinin öznitelikleri.

Öbek seçimi iki aşamalıdır; ikisi de YALNIZCA eğitim kümesiyle yapılır:
  1. Hukuki süzgeç: istatistikle bulunan kalıplardan (obek.py) şunlar atılır:
       - kurum adları ("hukuk dairesi", "bölge adliye mahkemesi"): bunlar metinden değil, ayrı bir alan olarak
         (daire, yerel mahkeme türü) modele girer; böylece etkileri açıkça görülür
       - anonimleştirme ve adres kalıntıları ("ili ilçesi", "mahallesi çalışma alanında")
       - silinen rakamlardan kalan sıra ekleri ("üncü maddesi", "sayılı kanun")
  2. Sonuca göre sıralama: kalan öbeklerden, AYNI DAİRE İÇİNDE onama ve bozma kararlarında belirgin farklı sıklıkta
     geçenler tutulur (Cochran-Mantel-Haenszel z). Daire sabit tutulmazsa yalnızca dava türünü gösteren ifadeler
     seçilirdi. Eşik doğrulama kümesinde seçilir.
"""
import re

import numpy as np

from obek import AYRAC, parcala
from ortak import tr_kucult

# Öbekte bu köklerle başlayan bir kelime varsa öbek kurum adıdır
KURUM = ("daire", "mahkeme", "adliye", "yargıtay", "başsavcı", "savcılı", "cumhuriyet")
# Anonimleştirme / adres kalıntıları
ADRES = set("ili ilçesi ilçe mahallesi mah köyü köy sokak sokağı caddesi cadde mevkii mevkiinde plaka plakalı "
            "kimlik bulvarı apartmanı daire".split())
# Silinen sayılardan kalan ekler: "54 üncü maddesi" → "üncü maddesi", "5237 sayılı" → "sayılı"
SIRA_EKI = set("inci ıncı uncu üncü nci ncı ncu ncü ıncı sayılı numaralı nolu".split())
# Silinen tarih ve dosya numaralarının kalıntıları: "TARİH günlü kararın", "2019/12 karar sayılı kararı"
TARIH_KALINTISI = set("günlü tarihli tarihinde tarihinden tarihine tarihi tarihinin".split())
NUMARA_KALINTISI = {("esas", "sayılı"), ("karar", "sayılı"), ("esas", "karar"), ("esas", "numaralı"), ("karar", "numaralı")}
# Dairelerarası iş bölümü ve dosya devri: kararın içeriğiyle değil, mahkeme idaresiyle ilgili
IDARI = ("tevdi", "devredil", "gönderil")


def hukuki_mi(obek):
    """obek: kelime demeti. Kurum adı, adres kalıntısı veya rakam artığıyla başlayan öbek değilse True."""
    if any(k.startswith(KURUM) for k in obek):
        return False
    if any(k in ADRES for k in obek) or any(k.startswith(IDARI) for k in obek):
        return False
    if set(zip(obek, obek[1:])) & NUMARA_KALINTISI:
        return False
    return obek[0] not in SIRA_EKI and obek[0] not in TARIH_KALINTISI


def daire_duzelt(d):
    """'(Kapatılan) 13. Hukuk Dairesi' → '(Kapatılan) 13. Hukuk Dairesi' (boşluklar tek tip)."""
    d = re.sub(r"\s+", " ", str(d or "")).strip()
    return re.sub(r"\(Kapatılan\)\s*", "(Kapatılan) ", d)


# Yerel mahkeme türü: karar başlığındaki "MAHKEMESİ :" satırından
MAHKEME_TURLERI = [
    ("Bölge adliye mahkemesi (istinaf)", r"bölge\s+adliye|ceza\s+dairesi|hukuk\s+dairesi"),
    ("Ağır ceza", r"ağır\s+ceza"), ("Asliye ceza", r"asliye\s+ceza"), ("Sulh ceza", r"sulh\s+ceza"),
    ("Çocuk mahkemesi", r"çocuk"), ("İş mahkemesi", r"\biş\b|\(iş\)"), ("Ticaret", r"ticaret"),
    ("Tüketici", r"tüketici"), ("Aile", r"\baile\b"), ("Kadastro", r"kadastro"), ("İcra", r"icra"),
    ("Fikri ve sınai haklar", r"fikri|sınai"), ("Sulh hukuk", r"sulh\s+hukuk"), ("Asliye hukuk", r"asliye\s+hukuk"),
]


def mahkeme_turu(metin):
    """Yerel mahkemenin türü; bulunamazsa 'Belirtilmemiş'."""
    m = re.search(r"MAHKEMES[İI]\s*:\s*([^\n]{3,80})", metin[:600], re.I)
    if not m:
        return "Belirtilmemiş"
    bas = tr_kucult(m.group(1))
    for ad, desen in MAHKEME_TURLERI:
        if re.search(desen, bas):
            return ad
    return "Diğer"


def cmh(X, y, katman):
    """Her sütun (öbek) için daire içi Cochran-Mantel-Haenszel z. Artı = bozma yönü."""
    fark, var = np.zeros(X.shape[1]), np.zeros(X.shape[1])
    for d in np.unique(katman):
        i = katman == d
        N, B = i.sum(), y[i].sum()
        if N < 2 or B in (0, N):
            continue
        Xi = X[i]
        m = np.asarray(Xi.sum(0)).ravel()
        fark += np.asarray(Xi[y[i] == 1].sum(0)).ravel() - m * B / N
        var += B * (N - B) * m * (N - m) / (N * N * (N - 1))
    return fark / np.sqrt(np.maximum(var, 1e-9))


class HukukiObekleyici:
    """TF-IDF analyzer: metni öbeklere böler, yalnızca seçilmiş hukuki öbekleri (ve istenirse kelimeleri) döndürür.

    sozluk : bölme için kullanılan öbekler (hukuki süzgeçten geçmiş)
    secili : modele giren öbekler (sözlüğün daire içi sonuç ayrımına göre seçilmiş alt kümesi)
    kelime : öbeğe girmeyen kelimeler de öznitelik olsun mu (kurum adları hariç)
    """

    def __init__(self, sozluk, secili, kelime=True):
        self.sozluk, self.secili, self.kelime = sozluk, set(secili), kelime

    def birimler(self, metin):
        """[(başlangıç, bitiş, birim, öznitelik mi)]"""
        sonuc = []
        for b, s, u in parcala(metin, self.sozluk):
            if AYRAC in u:
                oz = u in self.secili
            else:
                oz = self.kelime and not u.startswith(KURUM)
            sonuc.append((b, s, u, oz))
        return sonuc

    def __call__(self, metin):
        return [u for *_, u, oz in self.birimler(metin) if oz]


class HukukiModel:
    """Temyizden önce tahmin modeli: hukuki öbekler + daire + yerel mahkeme türü → lojistik regresyon,
    ardından olasılık kalibrasyonu (doğrulama kümesinde, Platt) ve karar eşiği.

    Kalibre olasılık şu anlama gelir: "Model bu kadar emin olduğunda, benzer kararların yaklaşık bu oranı bozuldu."
    """

    def __init__(self, vek, ohe, lr, yapisal=True):
        self.vek, self.ohe, self.lr, self.yapisal = vek, ohe, lr, yapisal
        self.kal = (1.0, 0.0)     # kalibrasyon: p = sigmoid(a * logit + b)
        self.esik = 0.5           # kalibre olasılık bu eşiği geçerse BOZMA
        self.ortalama = None      # SHAP referansı: eğitimde ortalama öznitelik
        self.daireler = {}        # daire → {"n", "bozma", "tek_sonuclu"}

    @staticmethod
    def tablo(metinler, daireler=None, mahkemeler=None):
        metinler = list(metinler)
        daireler = [daire_duzelt(d) for d in (daireler if daireler is not None else [""] * len(metinler))]
        mahkemeler = list(mahkemeler) if mahkemeler is not None else [mahkeme_turu(t) for t in metinler]
        return metinler, np.array([[d or "Bilinmiyor", m] for d, m in zip(daireler, mahkemeler)], dtype=object)

    def ozellik(self, metinler, daireler=None, mahkemeler=None):
        from scipy.sparse import hstack
        t, y = self.tablo(metinler, daireler, mahkemeler)
        X = self.vek.transform(t)
        return hstack([X, self.ohe.transform(y)]).tocsr() if self.yapisal else X.tocsr()

    def adlar(self):
        a = [u.replace(AYRAC, " ") for u in self.vek.get_feature_names_out()]
        if self.yapisal:
            a += [x.replace("x0_", "Daire: ").replace("x1_", "Yerel mahkeme: ") for x in self.ohe.get_feature_names_out()]
        return a

    def logit(self, metinler, daireler=None, mahkemeler=None):
        return self.lr.decision_function(self.ozellik(metinler, daireler, mahkemeler))

    def kalibre(self, z):
        a, b = self.kal
        return 1 / (1 + np.exp(-(a * np.asarray(z) + b)))

    def olasilik(self, metinler, daireler=None, mahkemeler=None):
        p = self.kalibre(self.logit(metinler, daireler, mahkemeler))
        return np.column_stack([1 - p, p])

    def shap(self, metin, daire=None, mahkeme=None):
        """Kesin doğrusal SHAP (logit ölçeğinde): metindeki öbekler için [(başlangıç, bitiş, katkı)] ve
        yapısal bilgiler için [(ad, katkı)]."""
        X = self.ozellik([metin], [daire], None if mahkeme is None else [mahkeme])
        w = self.lr.coef_[0]
        phi = dict(zip(X.indices, w[X.indices] * (X.data - self.ortalama[X.indices])))
        sozluk, birim = self.vek.vocabulary_, self.vek.analyzer.birimler(metin)
        sayi = {}
        for *_, u, oz in birim:
            if oz:
                sayi[u] = sayi.get(u, 0) + 1
        metin_katki = [(b, s, float(phi.get(sozluk.get(u), 0.0) / sayi[u]) if oz else 0.0) for b, s, u, oz in birim]
        yapisal = []
        if self.yapisal:
            # Bir alanın (daire veya mahkeme türü) bütün sütunlarının payı toplanır: seçilen değerin etkisi,
            # eğitimdeki ortalama daireye / mahkemeye göre
            n, ham = len(sozluk), self.ohe.get_feature_names_out()
            secilen = self.tablo([metin], [daire], None if mahkeme is None else [mahkeme])[1][0]
            for alan, onek, deger in (("Daire", "x0_", secilen[0]), ("Yerel mahkeme", "x1_", secilen[1])):
                js = [n + i for i, h in enumerate(ham) if h.startswith(onek)]
                d = sum(w[j] * (X[0, j] - self.ortalama[j]) for j in js)
                yapisal.append((f"{alan}: {deger}", float(d)))
        return metin_katki, yapisal
