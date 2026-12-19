"""Tek bir Yargıtay kararından emsal araştırması için bilgi çıkarır (kurallarla, ek model gerekmez).

  sonuç          : Onama, Bozma, Kısmen bozma, Düzeltilerek onama, Temyiz isteminin reddi, Düşme, Karar düzeltme,
                   Kanun yararına bozma, Diğer
  kanun maddeleri: "TCK 142/1-b", "4857 s. İş K. 25/II" → hem ayrıntılı hem ana madde ("TCK 142")
  gerekçe türleri: bozma kararlarında Yargıtay'ın neden bozduğu (eksik inceleme, delil değerlendirmesi, ...)
  belirleyici    : kararın sonucunu taşıyan cümle (bozmada "... gerekirken ... bozmayı gerektirmiştir")
  dava türü      : site kayıtlarında resmi alan; arşivde "SUÇ :" / "DAVA :" başlığından
"""
import re

from cumle import cumlelere_bol
from onisleme import RE_BOZMA, RE_DUZELT, RE_KARARDUZELTME, RE_ONAMA, olgu_siniri

I = re.IGNORECASE

# ---------------------------------------------------------------- sonuç
def sonuc_turu(govde_metni):
    g = govde_metni
    s = olgu_siniri(g)
    deg = g[s[1]:] if s else g[len(g) // 3:]
    if re.search(r"kanun\s+yararına\s+boz", g, I):
        return "Kanun yararına bozma"
    if RE_KARARDUZELTME.search(g) and re.search(r"karar\s+düzeltme\s+(?:iste|tale|dile)", g, I):
        return "Karar düzeltme"
    o, b = bool(RE_ONAMA.search(deg)), bool(RE_BOZMA.search(deg))
    if o and b:
        return "Kısmen bozma"
    if o:
        return "Düzeltilerek onama" if RE_DUZELT.search(deg) else "Onama"
    if b:
        return "Bozma"
    son = deg[-1500:]
    if re.search(r"GÖNDER[İi]LMES[İi]NE|DEVRED[İi]LMES[İi]NE|GER[İi]\s+ÇEVR[İi]LMES[İi]NE|[İI]ADES[İI]NE|TEVD[İi][İi]NE", son):
        return "Ara karar"  # dairelerarası gönderme, geri çevirme: emsal değeri yok, havuza alınmaz
    if re.search(r"düşmesine", son, I):
        return "Düşme"
    if re.search(r"temyiz\s+(?:\w+\s+){0,3}(?:isteminin|isteğinin|talebinin|dilekçesinin|başvurusunun)\s+(?:\w+\s+){0,2}reddine", son, I):
        return "Temyiz isteminin reddi"
    return "Diğer"


# ---------------------------------------------------------------- kanun maddeleri
KANUNLAR = {  # sayı → kısa ad
    "5237": "TCK", "765": "765 s. TCK", "5271": "CMK", "1412": "CMUK", "6100": "HMK", "1086": "HUMK", "4857": "İş K.",
    "1475": "1475 s. İş K.", "6098": "TBK", "818": "BK", "4721": "TMK", "2004": "İİK", "6102": "TTK", "6762": "6762 s. TTK",
    "5510": "5510 s. K.", "506": "506 s. K.", "2918": "KTK", "6502": "TKHK", "4077": "4077 s. TKHK", "3402": "Kadastro K.",
    "2942": "Kamulaştırma K.", "7036": "İş Mahkemeleri K.", "5521": "5521 s. İş Mah. K.", "6325": "Arabuluculuk K.",
    "492": "Harçlar K.", "5326": "Kabahatler K.", "6136": "6136 s. K.", "5607": "Kaçakçılık K.", "3713": "TMK (Terör)",
    "6284": "6284 s. K.", "2577": "İYUK", "6356": "Sendikalar K.", "854": "Deniz İş K.", "5953": "Basın İş K.",
    "6831": "Orman K.", "3194": "İmar K.", "2863": "Kültür Varlıkları K.", "5846": "FSEK", "6769": "SMK",
    "7201": "Tebligat K.", "5941": "Çek K.", "3167": "3167 s. Çek K.", "5684": "Sigortacılık K.", "634": "KMK",
    "2709": "Anayasa", "4734": "KİK", "213": "VUK", "6183": "AATUHK", "5395": "ÇKK", "1136": "Avukatlık K.",
    "2644": "Tapu K.", "3091": "3091 s. K.", "4483": "4483 s. K.", "7201": "Tebligat K.", "5275": "5275 s. K.",
    "6216": "6216 s. K.", "5651": "5651 s. K.", "4733": "4733 s. K.", "5366": "5366 s. K.", "2820": "2820 s. K.",
    "193": "GVK", "3065": "KDVK", "5520": "KVK", "4447": "İşsizlik Sigortası K.", "657": "DMK", "2547": "YÖK K.",
    "5018": "5018 s. K.", "6306": "6306 s. K.", "2886": "DİK", "4688": "4688 s. K.", "6331": "İSG K.", "4857/": "İş K.",
    "2985": "2985 s. K.", "775": "Gecekondu K.", "3194/": "İmar K.", "5403": "Toprak Koruma K.", "4342": "Mera K.",
    "6292": "6292 s. K.", "2565": "2565 s. K.", "2559": "PVSK", "5442": "İl İdaresi K.", "1774": "Kimlik Bildirme K.",
    "6458": "YUKK", "5682": "Pasaport K.", "5549": "5549 s. K.", "4208": "4208 s. K.", "5188": "5188 s. K.",
    "7499": "7499 s. K.", "5352": "Adli Sicil K.", "6545": "6545 s. K.", "4925": "4925 s. K.", "3628": "3628 s. K.",
    "1593": "Umumi Hıfzıssıhha K.", "1219": "1219 s. K.", "5258": "5258 s. K.", "2828": "SHÇEK K.", "5378": "Engelliler K.",
}
KISALTMA = {  # metindeki kısaltma → kısa ad
    "TCK": "TCK", "CMK": "CMK", "CMUK": "CMUK", "HMK": "HMK", "HUMK": "HUMK", "TBK": "TBK", "BK": "BK", "TMK": "TMK",
    "MK": "TMK", "İİK": "İİK", "IIK": "İİK", "TTK": "TTK", "KTK": "KTK", "TKHK": "TKHK", "İYUK": "İYUK", "FSEK": "FSEK",
    "SMK": "SMK", "KMK": "KMK", "VUK": "VUK", "AATUHK": "AATUHK", "ÇKK": "ÇKK",
}
TAM_AD = [  # tam adla anılan kanunlar
    (r"Türk\s+Ceza\s+Kanunu", "TCK"), (r"Ceza\s+Muhakemes[iı]\s+Kanunu", "CMK"), (r"Hukuk\s+Muhakemeleri\s+Kanunu", "HMK"),
    (r"Türk\s+Borçlar\s+Kanunu", "TBK"), (r"Türk\s+Medeni\s+Kanunu", "TMK"), (r"İcra\s+ve\s+İflas\s+Kanunu", "İİK"),
    (r"Türk\s+Ticaret\s+Kanunu", "TTK"), (r"İş\s+Kanunu", "İş K."), (r"Karayolları\s+Trafik\s+Kanunu", "KTK"),
    (r"Tüketicinin\s+Korunması\s+Hakkında\s+Kanun", "TKHK"), (r"Kamulaştırma\s+Kanunu", "Kamulaştırma K."),
]
_EK = r"(?:['’](?:n[ıiuü]n|[ıiuü]n|y[ae]|[ıiuü]|d[ae]|t[ae]|n[ıiuü]|ndaki|nde|nda))?"
_NO = r"(\d{1,4}(?:\s*/\s*(?:\d{1,3}|[IVX]{1,5}))?(?:\s*-\s*[a-zçğ](?:\b|-\d))?)"
RE_SAYILI = re.compile(r"\b(\d{3,4})\s+sayılı\s+(?:[^\d.;,]{0,80}?)(?:Kanun|Yasa|KHK)\w*" + _EK + r"\s+(?:\w+\s+){0,2}?" + _NO
                       + r"\s*(?:\.|nci|inci|ncı|ıncı|üncü|uncu|ncü|ncu)?\s*(?:madde|md\b|mad\.)", I)
RE_KISA = re.compile(r"(?<![\wÇĞİÖŞÜçğıöşü])(" + "|".join(sorted(map(re.escape, KISALTMA), key=len, reverse=True)) + r")"
                     + _EK + r"\s*(?:\w+\s+)?(?:\d+\s*sayılı\s+)?" + r"(?:m(?:adde)?\.?\s*)?" + _NO
                     + r"(?!\s*(?:sayılı|/\s*\d{4}|\s*(?:TL|lira|yıl|gün|ay)\b))")
# "4857 sayılı İş Kanunu'nun 25/II-g" ya da "25 II- (g)": "madde" kelimesi olmadan, fıkra/bent ile
RE_SAYILI_BENT = re.compile(r"\b(\d{3,4})\s+sayılı\s+(?:[^\d.;,]{0,80}?)(?:Kanun|Yasa)\w*" + _EK
                            + r"\s+(\d{1,3}\s*[/ ]\s*(?:[IVX]{1,5}|\d{1,2})(?:\s*-\s*\(?[a-zçğ]\)?)?)(?!\d)", I)
RE_TAM = [(re.compile(d + _EK + r"\s+(?:\w+\s+){0,2}?" + _NO + r"\s*(?:\.|nci|inci|ncı|ıncı|üncü|uncu|ncü|ncu)?\s*(?:madde|md\b)", I), k)
          for d, k in TAM_AD]


# Hüküm formülünde geçen usul maddeleri ("CMUK 321 uyarınca BOZULMASINA"): her kararda geçer, konu bilgisi taşımaz
FORMUL = {"CMUK 321", "CMUK 322", "CMUK 326", "CMUK 317", "CMUK 310", "CMUK 305", "CMK 302", "CMK 303", "CMK 304",
          "CMK 305", "CMK 307", "CMK 309", "CMK 298", "CMK 286", "HMK 370", "HMK 371", "HMK 353", "HMK 355", "HMK 356",
          "HMK 357", "HMK 361", "HMK 362", "HMK 366", "HMK 369", "HMK 3", "HUMK 428", "HUMK 429", "HUMK 432", "HUMK 438",
          "HUMK 440", "HUMK 442", "HUMK 388", "İİK 366", "Harçlar K. 13",
          # istinaf ve temyiz usulü (Bölge Adliye Mahkemesi kararlarının incelenmesi)
          "CMK 280", "CMK 288", "CMK 289", "CMK 294", "CMK 295", "CMK 296", "CMK 299", "CMK 300", "CMK 301",
          "HMK 341", "HMK 345", "HMK 346", "HMK 352", "HMK 364", "HMK 367", "HMK 373"}


def _duzelt_no(no):
    no = re.sub(r"\s+", "", no)
    return no.rstrip("-")


def maddeler(metin):
    """[(ayrıntılı, ana)] ör. ("TCK 142/1-b", "TCK 142"), metindeki sırayla, tekrarsız."""
    bulunan = []
    for r in (RE_SAYILI, RE_SAYILI_BENT):
        for m in r.finditer(metin):
            k = KANUNLAR.get(m.group(1))
            if k:
                bulunan.append((m.start(), k, re.sub(r"(\d)\s+([IVX\d])", r"\1/\2", m.group(2)).replace("(", "").replace(")", "")))
    for m in RE_KISA.finditer(metin):
        bulunan.append((m.start(), KISALTMA[m.group(1).upper() if m.group(1).upper() in KISALTMA else m.group(1)], m.group(2)))
    for r, k in RE_TAM:
        for m in r.finditer(metin):
            bulunan.append((m.start(), k, m.group(1)))
    sonuc, gorulen = [], set()
    for _, k, no in sorted(bulunan):
        no = _duzelt_no(no)
        ana = no.split("/")[0].split("-")[0]
        if not ana.isdigit() or int(ana) == 0 or int(ana) > 1000:
            continue
        ayrinti = f"{k} {no}"
        if f"{k} {ana}" in FORMUL:
            continue
        if ayrinti not in gorulen:
            gorulen.add(ayrinti)
            sonuc.append((ayrinti, f"{k} {ana}"))
    return sonuc


# ---------------------------------------------------------------- gerekçe türleri (bozma)
GEREKCE_TURLERI = [
    ("Eksik inceleme / araştırma", r"eksik\s+(?:inceleme|araştırma|soruşturma)|araştırılmadan|incelenmeden|getirtilmeden|celbedilmeden|"
                                   r"toplanmadan|yeterli\s+(?:araştırma|inceleme)\s+yapılmadan|keşif\s+yapılmadan|tespit\s+edilmeden|"
                                   r"belirlenmeden|saptanmadan"),
    ("Delillerin değerlendirilmesi", r"deliller\w*\s+(?:\w+\s+){0,4}değerlendiril(?:me|meksizin)|tanık\w*\s+(?:\w+\s+){0,6}(?:dinlen(?:me|il)|değerlendiril)|"
                                     r"bilirkişi\s+rapor\w*\s+(?:\w+\s+){0,8}(?:hükme\s+esas|yetersiz|denetime|çelişki|elverişli\s+değil)|"
                                     r"denetime\s+(?:elverişli|açık)\s+olmayan|çelişki\w*\s+giderilmeden|delil\s+durumuna"),
    ("Hesaplama hatası", r"hesapla\w*\s+(?:\w+\s+){0,5}(?:hata|yanlış|eksik|fazla)|fazla(?:ya)?\s+hükmedil|eksik\s+hesap|"
                         r"faiz\w*\s+(?:\w+\s+){0,5}(?:başlangıç|türü|oran|yürütül)|alacağ\w+\s+(?:\w+\s+){0,4}(?:fazla|eksik)\s+"),
    ("Hukuki niteleme / yanlış uygulama", r"yanlış\s+(?:nitelendirme|uygulama|yorum|değerlendirme)|hukuki\s+nitele|suç\w*\s+vasf|"
                                          r"suçun\s+(?:yasal\s+)?unsurlar|nitelikli\s+hal|yerine\s+(?:\w+\s+){0,6}uygulanması|"
                                          r"uygulanması\s+gerekirken|hatalı\s+(?:değerlendirme|nitelendirme)|kanuna\s+aykırı\s+olarak"),
    ("Usul hatası", r"tebligat|taraf\s+teşkili|savunma\s+hakkı|savunması\s+alınmadan|ek\s+savunma|görev(?:li|siz)|yetki(?:li|siz)\s+mahkeme|"
                    r"dava\s+şartı|ıslah|kısa\s+karar|hüküm\s+fıkrası|duruşma\s+(?:açılmadan|yapılmadan)|usule\s+aykırı|"
                    r"usulden\s+redd|hukuki\s+dinlenilme|hukuki\s+yarar"),
    ("Zamanaşımı / hak düşürücü süre", r"zamanaşımı|zaman\s+aşımı|hak\s+düşürücü\s+süre"),
    ("Ceza tayini ve hesabı", r"hak\s+yoksunluğ|TCK\W{0,4}(?:n[ıi]n\s+)?53|53\.\s*madde|hükmün\s+açıklanmasının\s+geri|"
                              r"adli\s+para\s+ceza|takdiri\s+indirim|62\.\s*madde|teşebbüs|temel\s+ceza|alt\s+(?:sınır|had)|"
                              r"cezanın\s+(?:belirlen|hesaplan|tayin)|ertelen|seçenek\s+yaptırım|lehe\s+(?:kanun|hüküm|olan)|"
                              r"zincirleme\s+suç|haksız\s+tahrik|iyi\s+hal"),
    ("Vekalet ücreti / yargılama gideri", r"vek[aâ]let\s+ücret|yargılama\s+gider|harç"),
    ("Gerekçe eksikliği", r"gerekçe\w*\s+(?:\w+\s+){0,3}(?:gösterilmeden|gösterilmemesi|yazılmadan|yetersiz)|gerekçesiz|"
                          r"yasal\s+ve\s+yeterli\s+gerekçe|denetime\s+olanak\s+(?:verecek|vermeyecek)"),
]
GEREKCE_RE = [(ad, re.compile(d, I)) for ad, d in GEREKCE_TURLERI]
RE_SONUC_HATASI = re.compile(r"(?:kabul\w*|redd\w*|reddi)\s+(?:\w+\s+){0,3}gerekirken|karar\s+verilmesi\s+gerekirken", I)
RE_BOZMA_CUMLESI = re.compile(r"gerekirken|bozmayı\s+gerektir|bozulmasını\s+gerektir|isabetsiz|doğru\s+görülmemiş|"
                              r"yasaya\s+aykırı|usul\s+ve\s+yasaya\s+aykırı|hatalı\s+olup|yerinde\s+görülmüş|"
                              r"doğru\s+değildir|isabet\s+görülmemiştir|kabule\s+göre\s+de", I)
RE_ONAMA_CUMLESI = re.compile(r"olduğundan|anlaşıldığından|dikkate\s+alındığında|gözetildiğinde|nazaran|"
                              r"bulunmadığından|isabetli\s+olup|yerinde\s+olduğu|gerektiğinden", I)
RE_FORMUL = re.compile(r"BOZULMASINA|ONANMASINA|oy\s*birliği|oybirliğiyle|istem\s+gibi|CMUK\W{0,5}\w*\s*321|8/1\.\s*madde", I)
RE_KALIP = re.compile(r"dosyadaki\s+yazılara,?\s+kararın\s+dayandığı|temyiz\s+itirazlarının\s+reddi|oybirliğiyle|"
                      r"tetkik\s+hâkimi|tebliğname|duruşma\s+günü|harcın\s+istek|iadesine", I)


def bolumler(govde_metni):
    """(olay anlatımı, Yargıtay değerlendirmesi)"""
    s = olgu_siniri(govde_metni)
    if s:
        return govde_metni[s[0]:s[1]], govde_metni[s[1]:]
    return "", govde_metni


def gerekce_ve_belirleyici(govde_metni, sonuc):
    """(gerekçe türleri, belirleyici cümle)."""
    _, deg = bolumler(govde_metni)
    cumleler = [deg[b:s] for b, s in cumlelere_bol(deg)]
    if sonuc in ("Bozma", "Kısmen bozma", "Kanun yararına bozma"):
        aday = [c for c in cumleler if RE_BOZMA_CUMLESI.search(c) and len(c) > 60 and not RE_FORMUL.search(c)]
        if not aday:  # gerekçe, hüküm formülünden önceki cümlelerde
            formul = [i for i, c in enumerate(cumleler) if RE_FORMUL.search(c)]
            if formul and formul[0] > 0:
                onceki = [c for c in cumleler[max(0, formul[0] - 3):formul[0]] if len(c) > 40 and not RE_KALIP.search(c)]
                aday = [" ".join(onceki)] if onceki else []
        turler = []
        for c in aday or cumleler:
            for ad, r in GEREKCE_RE:
                if ad not in turler and r.search(c):
                    turler.append(ad)
        if not turler and any(RE_SONUC_HATASI.search(c) for c in aday):
            turler.append("Kabul / red sonucu hatalı")
        sira = sorted(aday, key=lambda c: (("gerekirken" in c.lower()) + ("bozmayı" in c.lower()), len(c)), reverse=True)
        bel = sira[0] if sira else ""
        return turler, bel
    aday = [c for c in cumleler if RE_ONAMA_CUMLESI.search(c) and not RE_KALIP.search(c) and 60 < len(c)]
    return [], (max(aday, key=len) if aday else "")


def dava_turu(metin):
    m = re.search(r"^\W*(?:SUÇ(?:LAR)?|DAVA(?:\s+TÜRÜ|\s+KONUSU)?|DAVANIN\s+KONUSU)\s*:\s*([^\n]{3,160})", metin[:1500], re.M | I)
    if not m:
        return ""
    t = re.split(r"\s+(?:HÜKÜM|TEMYİZ\s+EDEN|KARAR|DAVACI|DAVALI)\s*:", m.group(1))[0]
    return t.strip(" .:-")


def kisalt(t, n=700):
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"
