"""Metni söz öbeklerine böler: "davanın reddine karar verilmiş", "eksik inceleme ile", "iş sözleşmesinin feshi".

Hukukçular tek kelimeye değil söz öbeğine bakar; açıklamalar (SHAP, LIME) bu yüzden öbek düzeyinde hesaplanır.
Her kelime tam olarak bir öbeğe düşer. Sınırlar iki bilgiyle seçilir:
1. Eğitim kararlarında yan yana iki kelimenin ne kadar kalıplaştığı (NPMI) ve öbeğin bütün olarak sık geçip geçmediği.
2. Türkçenin öbek düzeni: ilgeç önündeki kelimeye bağlanır ("vekili tarafından"), tamlayan sonraki isimden ayrılmaz
   ("davanın | reddine" bölünmez), yüklem öbeği kapatır ("... karar verilmiştir |"). Noktalama her zaman sınırdır.
En yüksek puanlı bölme dinamik programlamayla bulunur. Etiket kullanılmaz; öbekler sonuca göre seçilmez.

obek.py ile karıştırılmamalıdır: orada öbekler öbek modellerinin ÖZNİTELİKLERİDİR (PMI, açgözlü eşleme, kalan kelimeler
tek başına durur). Buradaki öbekler yalnızca AÇIKLAMANIN birimidir ve bütün modellerde aynıdır.

Öbek sözlüğünü yeniden üretmek için (yalnızca veri değişirse): python src/soz_obegi.py → data/processed/obekler.json.gz
"""
import gzip
import json
import math
import re
from collections import Counter
from functools import lru_cache

from cumle import cumlelere_bol
from ortak import ISLENMIS, tr_kucult

DOSYA = ISLENMIS / "obekler.json.gz"
EN_UZUN = 6                       # bir öbekteki en çok kelime
EN_AZ_IKILI, EN_AZ_UZUN = 5, 15   # sözlüğe girmek için gereken geçiş sayısı
# Kesme işaretli ekler ("TCK'nun"), madde numaraları ("54/4", "1.083,56") ve "..." ile başlayan ekler tek kelimedir
KELIME = re.compile(r"\w+(?:['’]\w+|[./,](?=\d)\w+)*", re.U)

ILGEC = set("tarafından olarak için ile karşı göre kadar üzerine sonra önce dolayı nedeniyle sebebiyle dair ilişkin rağmen "
            "itibaren gereğince uyarınca hakkında aleyhine lehine yönünden bakımından halinde suretiyle gibi dahi de da ise "
            "şekilde biçimde birlikte ilgili altında üzerinde yönelik mi mı mu mü olan olduğu olduğunu olduğundan edilen eden".split())
ONE_BAKAN = set("ve veya ya ancak bu bir her en çok daha hiç ne söz aynı tüm bütün ilk son şu o anılan işbu fakat ayrıca "
                "sayılı tarihli dava davacı davalı".split())   # öbek sonunda kalınca anlamı yarım bırakanlar
SAYI = set("# on yirmi otuz kırk elli altmış yetmiş seksen doksan yüz iki üç dört beş altı yedi sekiz dokuz".split())
BAGLAC = set("ve veya ancak fakat ayrıca ise".split())
YUKLEM = re.compile(r"(?:m[ıiuü]ş|d[ıiuü]|t[ıiuü]|makta|mekte|yor|acak|ecek|[ıi]r|m[ae]z)?(?:d[ıiuü]r|t[ıiuü]r)$|m[ıiuü]ş$|"
                    r"(?:[ae]rak|[ae]rek|y[ıiuü]p|[lrndt][ıiuü]p|ken)$|"
                    r"(?:d|t)[ıiuü]ğ[ıiuü]n[ıiu](?:n)?$|(?:d|t)[ıiuü]ğ[ıiuü]nd[ae]n$|(?:acağ|eceğ)[ıi]n[ıi]$")
TAMLAYAN = re.compile(r"(?:n[ıiuü]n|[lrştkmzs][ıiuü]n|s[ıi]n[ıi]n)$")


def kelimeler(metin):
    """[(başlangıç, bitiş, sadeleştirilmiş kelime)]; sayılar tek simge olur."""
    d = []
    for m in KELIME.finditer(metin):
        k = tr_kucult(m.group())
        d.append((m.start(), m.end(), "#" if k[0].isdigit() else k.replace("’", "'")))
    return d


def yan_tumceler(metin):
    """Noktalama ve cümle sınırlarıyla ayrılmış kelime dizileri. "54. maddesi", "Av. A.B." bölünmez."""
    for b, s in cumlelere_bol(metin, min_len=1):
        dizi = []
        for kb, ks, k in kelimeler(metin[b:s]):
            if dizi:
                ara = metin[b + dizi[-1][4]:b + kb]
                if re.search(r"[,;:()\[\]\"“”…•\n]|\s[-–]\s", ara) or re.search(r"\.\s", ara) and len(dizi[-1][2]) > 3:
                    yield [x[:3] for x in dizi]
                    dizi = []
            dizi.append((b + kb, b + ks, k, kb, ks))
        if dizi:
            yield [x[:3] for x in dizi]


@lru_cache(maxsize=1)
def sozluk():
    with gzip.open(DOSYA, "rt", encoding="utf-8") as f:
        d = json.load(f)
    return d["ikili"], d["uzun"]


def sinir_puani(sol, sag):
    """İki kelimenin arasında öbek sınırı olması ne kadar doğal? Artı: bölünsün, eksi: birlikte kalsın."""
    p = 0.0
    if sol in SAYI:
        p -= 0.9          # "41 maddesine", "kırk beş saati"
    if sag.startswith(sol[:-2]) and sol[-2:] in ("ıp", "ip", "up", "üp"):
        p -= 0.9          # "bulunup bulunmadığı"
    elif sol == "olup" or YUKLEM.search(sol) and len(sol) > 4:
        p += 0.9
    elif TAMLAYAN.search(sol) and len(sol) > 4:
        p -= 0.35
    if sol in ILGEC:
        p += 0.35
    if sol in ONE_BAKAN:
        p -= 0.45
    if sag in ILGEC:
        p -= 0.9
    if sag in BAGLAC:
        p += 0.35
    return p


def bol(k):
    """Kelime dizisini öbeklere böler: [(ilk, son+1), ...]"""
    ikili, uzun = sozluk()
    n = len(k)
    bag = [ikili.get(f"{k[i]} {k[i + 1]}", -0.05) - 0.25 - sinir_puani(k[i], k[i + 1]) for i in range(n - 1)]
    en, gel = [0.0] + [-math.inf] * n, [0] * (n + 1)
    for s in range(1, n + 1):
        for b in range(max(0, s - EN_UZUN), s):
            p = en[b] + sum(bag[b:s - 1])
            if s - b == 1:
                p -= 0.6      # tek kelime yalnız kalmasın
            elif s - b > 2 and " ".join(k[b:s]) in uzun:
                p += 0.15 * (s - b - 1)
            if p > en[s]:
                en[s], gel[s] = p, b
    r, s = [], n
    while s:
        r.append((gel[s], s))
        s = gel[s]
    return r[::-1]


def obeklere_bol(metin):
    """[(başlangıç, bitiş), ...]: metindeki söz öbeklerinin yerleri, sırayla ve örtüşmeden."""
    return [(d[b][0], d[s - 1][1]) for d in yan_tumceler(metin) for b, s in bol([x[2] for x in d])]


def main():
    from degerlendir import yukle
    tek, cok, toplam = Counter(), Counter(), 0
    for t in yukle()["egitim"].gerekce:           # gerekçeli girdi olay bölümünü de içerir
        for d in yan_tumceler(t):
            k = [x[2] for x in d]
            tek.update(k)
            toplam += len(k)
            for n in range(2, EN_UZUN + 1):
                cok.update(" ".join(k[i:i + n]) for i in range(len(k) - n + 1))
    ikili, uzun = {}, []
    for o, c in cok.items():
        k = o.split()
        if len(k) == 2 and c >= EN_AZ_IKILI:
            p = math.log(c * toplam / (tek[k[0]] * tek[k[1]])) / -math.log(c / toplam)
            ikili[o] = round(p * c / (c + 5), 3)  # az görülenlerin puanı kırpılır
        elif len(k) > 2 and c >= EN_AZ_UZUN:
            uzun.append(o)
    with gzip.open(DOSYA, "wt", encoding="utf-8") as f:
        json.dump({"ikili": ikili, "uzun": dict.fromkeys(sorted(uzun), 1)}, f, ensure_ascii=False)
    print(f"{len(ikili)} ikili, {len(uzun)} uzun öbek → {DOSYA.name} ({DOSYA.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
