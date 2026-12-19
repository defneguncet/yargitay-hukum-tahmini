"""Söz öbekleri: metni kelimeler yerine kalıp ifadelere ("vekili temyiz dilekçesinde", "hal böyle olunca") böler.

1. Öbek sözlüğü yalnızca eğitim kümesinden öğrenilir: 2-5 kelimelik, en az `en_az_karar` kararda geçen, kelimeleri
   tesadüften çok daha sık yan yana gelen (PMI ≥ `en_az_pmi`) ve durak kelimesiyle başlayıp bitmeyen ifadeler.
   Fikir kalip_ifadeler.py ile aynıdır; orada öbekler yalnızca sayılıyordu, burada modelin öznitelikleri olur.
2. Metin soldan sağa okunur; her konumda sözlükteki EN UZUN öbek alınır, öbeğe girmeyen kelime tek başına kalır.
   Noktalama, rakam, satır sonu ve TARİH / DOSYANO / TUTAR simgeleri öbeği keser.
3. Her birim (öbek veya kelime) metinde tek bir aralığa denk gelir, birimler örtüşmez. Böylece açıklama
   doğrudan öbeği renklendirir; iki kelimelik özniteliklerin katkısını kelimelere bölüştürmek gerekmez.
"""
import math
import re
from collections import Counter

from ortak import tr_kucult

KELIME = re.compile(r"(?u)\b[^\W\d_]{2,}\b")
SIMGE = re.compile(r"(?:TARİH|DOSYANO|TUTAR)(?:['’]\w+)?")
# İki kelime arasında bunlardan biri varsa aynı öbeğe giremezler
KESICI = re.compile(r"[^\w\s'’]|\d|\n")
DURAK = set("ve ile da de bu bir için olarak olan gibi ki veya ya göre kadar daha en çok ise ancak ne her o".split())
UZUNLUKLAR = (2, 3, 4, 5)
AYRAC = "_"   # öznitelik adında öbeğin kelimelerini birleştirir: "hal_böyle_olunca"


def kelimeler(metin):
    """[(başlangıç, bitiş, küçük harfli kelime, bölüm no)]. Aynı bölümdeki kelimeler öbek oluşturabilir.

    Türkçe küçültme harf sayısını korur, konumlar ham metinle örtüşür.
    """
    kucuk, sonuc, bolum, onceki = tr_kucult(metin), [], 0, 0
    simge = [(m.start(), m.end()) for m in SIMGE.finditer(metin)]
    for m in KELIME.finditer(kucuk):
        if KESICI.search(metin, onceki, m.start()):
            bolum += 1
        tek = any(b <= m.start() < s for b, s in simge)
        if tek:  # simge kendi başına bir birimdir ve öbeği iki yandan keser
            bolum += 1
        sonuc.append((m.start(), m.end(), m.group(), bolum))
        if tek:
            bolum += 1
        onceki = m.end()
    return sonuc


def _bolumler(k):
    bas = 0
    for i in range(1, len(k) + 1):
        if i == len(k) or k[i][3] != k[bas][3]:
            yield [x[2] for x in k[bas:i]]
            bas = i


def sozluk_ogren(metinler, en_az_karar=20, en_az_pmi=3.0, uzunluklar=UZUNLUKLAR):
    """Eğitim metinlerinden öbek sözlüğü: {('hal', 'böyle', 'olunca'): pmi}."""
    tekli, coklu, belge, toplam = Counter(), Counter(), Counter(), 0
    for t in metinler:
        gorulen = set()
        for b in _bolumler(kelimeler(t)):
            tekli.update(b)
            toplam += len(b)
            for n in uzunluklar:
                for i in range(len(b) - n + 1):
                    o = tuple(b[i:i + n])
                    coklu[o] += 1
                    gorulen.add(o)
        belge.update(gorulen)
    sozluk = {}
    for o, df in belge.items():
        if df < en_az_karar or o[0] in DURAK or o[-1] in DURAK:
            continue
        pmi = math.log2(coklu[o] / toplam) - sum(math.log2(tekli[w] / toplam) for w in o)
        if pmi >= en_az_pmi:
            sozluk[o] = pmi
    return sozluk


def parcala(metin, sozluk, uzunluklar=UZUNLUKLAR):
    """Metni örtüşmeyen birimlere böler: [(başlangıç, bitiş, birim)]. Birim öbekse kelimeleri AYRAC ile birleşir."""
    k, sonuc, i = kelimeler(metin), [], 0
    en_uzun = max(uzunluklar)
    while i < len(k):
        n = 1
        for u in range(min(en_uzun, len(k) - i), 1, -1):
            if k[i + u - 1][3] == k[i][3] and tuple(x[2] for x in k[i:i + u]) in sozluk:
                n = u
                break
        sonuc.append((k[i][0], k[i + n - 1][1], AYRAC.join(x[2] for x in k[i:i + n])))
        i += n
    return sonuc


class Obekleyici:
    """TfidfVectorizer'ın `analyzer` parametresi: metni öbek ve kelime birimlerine çevirir (joblib ile saklanabilir)."""

    def __init__(self, sozluk, yalniz_obek=False):
        self.sozluk, self.yalniz_obek = sozluk, yalniz_obek

    def __call__(self, metin):
        b = [x[2] for x in parcala(metin, self.sozluk)]
        return [x for x in b if AYRAC in x] if self.yalniz_obek else b
