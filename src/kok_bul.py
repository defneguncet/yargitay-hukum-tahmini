"""Kümelerdeki bütün kelimelerin kökünü Zeyrek ile bulur → data/processed/kokler.json.gz

Yalnızca yeni veri eklendiğinde çalıştırılır ve zeyrek paketini ister; sonuç dosyası hazır olduğu için
deneyler (bicimbilim.py) zeyrek olmadan çalışır. Yöntem yargitay-xai projesinden uyarlandı.

Bir kelimenin birden çok çözümü olabilir. En sade çözüm seçilir; hukuk dilinde neredeyse hiç geçmeyen
2. kişi ve emir kipleri ile özel adlar geri plana atılır. Kayıt: kelime → [kök, olumsuz mu (0/1), çözüldü mü (0/1)]
"""
import csv
import gzip
import json
import logging
import re
import sys

from ortak import ISLENMIS, tr_kucult

KELIME = re.compile(r"(?u)\b[^\W\d_]{2,}\b")
NADIR = {"P2sg", "P2pl", "A2sg", "A2pl", "Imp"}
OLUMSUZ = {"Neg", "WithoutHavingDoneSo", "Unable"}
# Sözlükte sıfat olarak da duran "olmadık" gibi biçimler: olumsuzluk eki görünür kalsın diye fiil çözümü yeğlenir
KALIPLASMIS = re.compile(r"m[ae]d[ıi]k$")


def ceza(p):
    c = sum(m in NADIR for m in p.morphemes)
    return c + (p.lemma[:1].isupper() or p.pos == "Prop") + 3 * bool(KALIPLASMIS.search(p.lemma))


def coz(cozucu, k):
    try:
        ham = cozucu.analyze(k)
    except Exception:
        ham = []
    adaylar = [p for g in ham for p in (g if isinstance(g, list) else [g]) if p.pos != "Unk"]
    if not adaylar:
        return [k, 0, 0]
    p = max(adaylar, key=lambda p: (-ceza(p), -len(p.morphemes), len(p.lemma)))
    return [tr_kucult(p.lemma), int(bool(OLUMSUZ & set(p.morphemes))), 1]


def main():
    import zeyrek
    logging.getLogger("zeyrek").setLevel(logging.ERROR)
    csv.field_size_limit(2**31 - 1)
    kelimeler = set()
    for a in ("egitim", "dogrulama", "test", "gelecek"):
        with gzip.open(ISLENMIS / f"{a}.csv.gz", "rt", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                kelimeler.update(KELIME.findall(tr_kucult(r["olgu"] + " " + r["gerekce"])))
    cozucu, sozluk = zeyrek.MorphAnalyzer(), {}
    for i, k in enumerate(sorted(kelimeler)):
        sozluk[k] = coz(cozucu, k)
        if i % 10000 == 0:
            print(i, "/", len(kelimeler), flush=True)
    with gzip.open(ISLENMIS / "kokler.json.gz", "wt", encoding="utf-8") as f:
        json.dump(sozluk, f, ensure_ascii=False)
    print(len(sozluk), "kelime, çözülemeyen", sum(not x[2] for x in sozluk.values()))


if __name__ == "__main__":
    sys.exit(main())
