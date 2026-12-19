"""Hukuk metinleri için Türkçe cümle bölücü (yargitay-xai projesinden alındı).

Basit bölücüler ("." + boşluk) Yargıtay metinlerinde çok hata yapar:
    "TCK'nun 54/4. maddesi"  → madde numarasından sonra bölmemeli
    "1412 sayılı CMUK'nun 321. maddesi", "2. bendi"        → sıra sayısı
    "md.", "vb.", "Av.", "A.Ş.", "E.", "K."                  → kısaltmalar
    "sanık ...'ün"                                          → anonimleştirme noktaları
    "görülmemiştir.Ancak;"                                  → noktadan sonra boşluk yok ama yeni cümle
    "gereği düşünüldü:I. HUKUKÎ SÜREÇ"                       → bölüm başlıkları
Bu modül bunları kurallarla ele alır ve (başlangıç, bitiş) karakter aralıkları döndürür.
"""
import re

_ABBR = {
    "md", "mad", "madde", "vb", "vs", "av", "dr", "doç", "prof", "yrd", "no", "s", "e", "k", "t", "ltd", "şti",
    "a.ş", "c", "f", "b", "bkz", "örn", "hz", "st", "say", "sy", "tic", "san", "müd", "bşk", "gn", "yön", "tbmm",
    "hmk", "cmk", "tck", "tbk", "tmk", "iik", "humk", "cmuk", "sk", "y", "hd", "cd", "hgk", "cgk", "esas", "karar",
}
_UP = "A-ZÇĞİÖŞÜÂÎÛ"
_ROMAN_HEAD = re.compile(rf"(?<![{_UP}a-zçğıöşü])(I{{1,3}}|IV|V|VI{{0,3}}|IX|X)\s*[.\-]\s*(?=[{_UP}]{{3,}})")
_CANDIDATE = re.compile(rf"([.!?;:])(\s*)(?=[\"“'(]?[{_UP}])|([.!?])(\s+)(?=\d)|\n+")


def _protected(text: str, i: int) -> bool:
    """text[i] bir noktaysa, cümle sonu sayılmaması gereken bir durum mu?"""
    if text[i] != ".":
        return False
    if text[max(0, i - 2):i + 3].count(".") >= 3:          # "..." anonimleştirme / üç nokta
        return True
    if text[:i].rstrip().endswith("]"):                     # "[SAYI] . Ceza Dairesi" (anonimleştirilmiş sıra sayısı)
        return True
    j = i - 1
    while j >= 0 and (text[j].isalnum() or text[j] in "/.'’"):
        j -= 1
    prev = text[j + 1:i]
    if not prev:
        return False
    if re.fullmatch(r"[\d/]+", prev):                       # 54/4.  321.  2.
        return True
    if re.fullmatch(rf"[{_UP}]", prev):                     # tek büyük harf: A. B. (baş harfler)
        return True
    if re.fullmatch(r"(I{1,3}|IV|V|VI{0,3}|IX|X)", prev):   # bölüm numarası "II." (başlık kesimi ayrıca yapılır)
        return True
    low = prev.lower().replace("’", "'").split("'")[0]
    return low.rstrip(".") in _ABBR


def cumlelere_bol(text: str, min_len: int = 3, min_clause: int = 25) -> list[tuple[int, int]]:
    """";" ve ":" yalnızca önceki parça en az `min_clause` karakterse sınır sayılır:
    "HÜKÜM : Mahkumiyet" ve "Ancak; Sanığın ..." bölünmez, "gereği düşünüldü: I. ..." bölünür."""
    cand = []
    for m in _CANDIDATE.finditer(text):
        if m.group(0).startswith("\n"):
            cand.append((m.end(), "n"))
        else:
            g = 1 if m.group(1) else 3
            if not _protected(text, m.start(g)):
                cand.append((m.end(), m.group(g)))
    for m in re.finditer(r"\[…\]\s*", text):                # uzun metinde okunmayan orta bölümün yeri
        cand.append((m.end(), "h"))
    for m in _ROMAN_HEAD.finditer(text):                    # "...:I. HUKUKÎ SÜREÇ" → başlıktan önce böl
        cand.append((m.start(), "h"))
    cand.sort()
    bounds, last = [], 0
    for pos, kind in cand:
        if not (0 < pos < len(text)):
            continue
        if kind in ";:" and len(text[last:pos].strip()) < min_clause:
            continue
        if kind == "n" and re.search(r":\s*$", text[last:pos]):
            continue  # "MAHKEMESİ :\nAsliye Ceza" gibi başlık alanları
        bounds.append(pos); last = pos
    spans, start = [], 0
    for c in bounds + [len(text)]:
        seg = text[start:c]
        a = start + (len(seg) - len(seg.lstrip()))
        b = start + len(seg.rstrip())
        if b - a >= min_len:
            spans.append((a, b))
        start = c
    return spans
