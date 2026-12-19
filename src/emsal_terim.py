"""Gündelik anlatımı kararlarda kullanılan hukuki terimlere bağlayan sorgu genişletme (emsal araması)."""
import re

from ortak import tr_kucult

# Gündelik anlatım → kararlarda kullanılan hukuki terimler. Sorguya eklenir ve arayüzde gösterilir.
# (desen: küçük harfli sorguda aranır, terimler: eklenecek ifadeler)
HUKUKI_TERIM = [
    (r"\bçal(?:dı|mış|ma|an|arak|ın)|\bçalın|hırsız", ["hırsızlık"]),
    (r"(?:ev|konut|iş\s*yer)\w*\s+(?:\w+\s+){0,3}gir|eve\s+gir|kapı\w*\s+kır", ["konut dokunulmazlığının ihlali", "mala zarar verme"]),
    (r"gece\s+vakti|gece\s+(?:yarısı|saat)|\bgece\b", ["gece vakti"]),
    (r"zorla\s+al|tehditle\s+al|gasp|kapkaç", ["yağma"]),
    (r"dolandır|kandır(?:arak|ıp|dı)|sahte\s+vaat", ["dolandırıcılık"]),
    (r"döv|vur(?:du|arak|muş)|darp|yaral", ["kasten yaralama"]),
    (r"öldür(?:dü|müş|en|erek|ülme)|hayatını\s+kaybet|ölümüne", ["kasten öldürme", "ölüme neden olma"]),
    (r"tehdit", ["tehdit"]),
    (r"küfür|sövdü|sövme|hakaret", ["hakaret"]),
    (r"uyuşturucu|esrar|eroin|kokain|metamfetamin|bonzai|hap\b", ["uyuşturucu veya uyarıcı madde"]),
    (r"silah|tabanca|ruhsatsız", ["silah"]),
    (r"cinsel|taciz|istismar", ["cinsel"]),
    (r"zimmet|rüşvet|irtikap|görevi\s+kötüye", ["görevi kötüye kullanma"]),
    (r"işten\s+(?:çıkar|atıl|kovul)|kovuldu|iş\s+akdi\w*\s+(?:sona|bitir)|işine\s+son", ["iş sözleşmesinin feshi", "haklı neden"]),
    (r"tazminat\w*\s+(?:\w+\s+){0,2}(?:kıdem|ihbar)|kıdem|ihbar\s+tazminat", ["kıdem tazminatı", "ihbar tazminatı"]),
    (r"maaş\w*\s+(?:ödenme|verilme)|ücret\w*\s+(?:ödenme|alama)|fazla\s+mesai", ["ücret alacağı", "fazla çalışma"]),
    (r"işe\s+geri|işe\s+iade", ["işe iade", "feshin geçersizliği"]),
    (r"(?:trafik\s+)?kaza\w*|çarp(?:tı|ış|ma)", ["trafik kazası", "zorunlu mali sorumluluk sigortası"]),
    (r"boşan|ayrıl(?:mak|ma)\s+(?:\w+\s+)?(?:eş|koca|karı)", ["boşanma"]),
    (r"nafaka", ["nafaka"]),
    (r"velayet|çocuğ\w*\s+(?:kim\w*|yanında)\s+kal", ["velayet"]),
    (r"miras|muris|ölen\s+(?:baba|anne)", ["miras", "muris muvazaası"]),
    (r"tapu|tapuda|taşınmaz|arsa", ["tapu iptali ve tescil"]),
    (r"kira|kiracı|ev\s+sahibi", ["kira", "tahliye"]),
    (r"bor[çc]\w*\s+(?:\w+\s+)?(?:öde|vermedi)|alacağ|para\w*\s+(?:vermedi|ödemedi)|icra\s+takib", ["alacak", "itirazın iptali", "icra takibi"]),
    (r"çek\b|senet|bono", ["kambiyo senedi"]),
    (r"sigorta\w*\s+(?:prim|giriş|kayd)|sigortasız|sgk", ["hizmet tespiti", "sigortalılık"]),
    (r"doktor|hastane|ameliyat|tedavi\s+hata", ["hekim hatası", "vekalet sözleşmesi"]),
    (r"kamulaştırma\w*\s+(?:\w+\s+)?yap(?:ma|ıl)ma|kamulaştırmasız|el\s+at(?:ıl|tı|ma)|yol\s+yap", ["kamulaştırmasız el atma"]),
    (r"kamulaştır|istimlak", ["kamulaştırma", "bedel tespiti"]),
    (r"ayıplı|bozuk\s+(?:çıktı|mal)|bozul(?:du|muş)|arızal|iade\s+etmek|tüketici|satıcı", ["ayıplı mal", "tüketici"]),
]


CEZA_TERIMI = {"hırsızlık", "konut dokunulmazlığının ihlali", "mala zarar verme", "gece vakti", "yağma", "dolandırıcılık",
               "kasten yaralama", "kasten öldürme", "ölüme neden olma", "tehdit", "hakaret", "uyuşturucu veya uyarıcı madde",
               "silah", "cinsel", "görevi kötüye kullanma"}


def genislet(sorgu):
    """(sorguya eklenen hukuki terimler). Hukuk davası anlatılıyorsa (davacı, tazminat) ceza terimleri eklenmez:
    "kazada yaralanan davacı" kasten yaralama değil, tazminat davasıdır."""
    k = tr_kucult(sorgu)
    hukuk = bool(re.search(r"davacı|davalı|tazminat|alacak|dava\s+açtı|talep\s+etti", k)) and not re.search(r"sanık|şüpheli|suç|katılan|müşteki", k)
    eklenen = []
    for desen, terimler in HUKUKI_TERIM:
        if hukuk:
            terimler = [t for t in terimler if t not in CEZA_TERIMI]
        if terimler and re.search(desen, k):
            eklenen += [t for t in terimler if t not in k and t not in eklenen]
    return eklenen
