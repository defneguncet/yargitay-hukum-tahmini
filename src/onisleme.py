"""Karar metnini temizler, hüküm etiketini çıkarır ve model girdilerini üretir.

Her karardan iki girdi üretilir:
  * olgu    : Yargıtay'ın değerlendirmesi başlamadan önceki kısım (taraflar, suç/dava,
              yerel mahkeme kararı, temyiz). Sonuca dair hiçbir ifade içermez.
  * gerekce : olgu + Yargıtay'ın değerlendirmesi. Hüküm fıkrası ve sonucu doğrudan
              söyleyen yan cümleler (ör. "temyiz itirazlarının reddiyle") silinir.
"""
import html
import re

I = re.IGNORECASE

# "gereği düşünüldü" ve türevleri: incelemenin başladığı yer
RE_GEREGI = re.compile(
    r"(gere[ğg]i\s+(?:\w+\s+){0,3}d[üu][şs][üu]n[üu]ld[üu]|dosya\s+görüşüldü|(?:karar\s+tespit\s+edildi))\s*[:;.,]?", I)
# Hukuk dairelerinde olayı özetleyen bölümün kapanış cümlesi
RE_TEMYIZ = re.compile(r"temyiz\s+(?:edilmiştir|etmiştir|olunmuştur|isteminde bulunmuştur|"
                       r"yoluna başvur(?:muş|ulmuş)tur|talebinde bulunmuştur)\s*\.?", I)
# 2021 sonrası başlıklı karar düzeninde gerekçe başlıkları
RE_BASLIK = re.compile(r"^\s*(?:(?:[IVX]+|[A-ZÇ]|\d)\s*[.)-]\s*)?"
                       r"(?:(?:DE[ĞG]ERLEND[İI]RME(?:\s+VE\s+)?)?\s*(?:HUKUK[İIÎ]\s+)?GEREK[ÇC]E|"
                       r"De[ğg]erlendirme(?:\s+ve\s+Gerek[çc]e)?|Gerek[çc]e|[İI]lgili\s+Hukuk)\s*:?\s*$", re.M)
# Değerlendirmenin tipik açılışları (yukarıdaki işaretler hiç yoksa veya sonrasında kalırsa)
RE_DEGER = re.compile(
    r"(dosyadaki\s+(?:yazı|bilgi|belge)|dosya\s+(?:içeriğine|kapsamına)|yapılan\s+(?:yargılamaya|duruşmaya|incelemede)|"
    r"toplanan\s+delillere|tarafların\s+iddia|vicdani\s+kanının|temyiz\s+isteğinin\s+reddi\s+nedenleri|"
    r"hükmolunan\s+ceza|\bdava(?:nın)?\s+(?:yasal|hukuki)\s+dayana|uyuşmazlık,)", I)
RE_KARSIOY = re.compile(r"^\W*(?:KAR[ŞS]I\s*OY|M\s*U\s*H\s*A\s*L\s*E\s*F\s*E\s*T|(?:\(?M\)?)\s*KAR[ŞS]I OY)\b.*", re.M | re.S)

RE_ONAMA = re.compile(r"onanmas[ıi]n", I)
RE_BOZMA = re.compile(r"bozulmas[ıi]n", I)
RE_DUZELT = re.compile(r"düzelt(?:il|mek)\w*\s*(?:\w+\s+){0,4}(?:onan|onay)|düzeltil\w+\s+(?:ve\s+)?değişti", I)
RE_KARARDUZELTME = re.compile(r"karar(?:ın)?\s+düzelt(?:me|il)\w*\s+(?:iste|tale|yolu\w*\s+ba|dile)", I)

# Sonucu doğrudan ele veren ifadeler. Bu ifadelerden birini içeren yan cümle atılır.
SIZINTI = re.compile(
    r"onan(?:ma|arak|mış|acak|dı|ır)|\bonama|\bonay(?:lan)|boz(?:ul|ma|arak|mayı|up|du|muş)|"
    r"temyiz\s+(?:\w+\s+){0,3}(?:itiraz|istem|iste[kğ]|neden|sebep|talep|taleb)\w*[^,;.]{0,80}"
    r"(?:redd|yerinde|kabul|değil|görül)|"
    r"(?:itiraz|istem|neden|sebep)\w*\s+(?:\w+\s+){0,4}(?:yerinde|redd|kabul)|"
    r"yerinde\s+(?:bulunma|görülme|görül|olma|değil)|(?:esastan\s+)?redd(?:i|iyle|ine)\s+(?:ile\s+)?(?:hükm|usul|karar)|"
    r"(?:usul|yasa|kanun|hukuk|isteme|tebliğname)\w*\s+(?:ve\s+\w+\s+)?(?:kısmen\s+)?(?:uygun|aykırı)|"
    r"isabet(?:siz|li)|bir\s+isabetsizlik|doğru\s+(?:görülme|bulunma|değil|olma)|"
    r"(?:hükm|karar)\w*\s+(?:kaldırıl|ortadan)|oy\s*(?:birliği|çokluğu)|sair\s+(?:temyiz|yön)|"
    r"CMUK\W*n?\w*\s*\W*321|HUMK\W*n?\w*\s*\W*428|\b321\.?\s*madde|\b428\.?\s*madde|\b438\.?\s*madde|"
    r"\b37[01]\W{0,3}(?:/\d\W*)?\s*(?:inci|nci|\.)?\s*madde|\b30[234]\W{0,3}(?:/\d\W*)?\s*(?:inci|nci|üncü|\.)?\s*madde", I)


def temizle(ham: str) -> str:
    """HTML etiketlerini atar, boşlukları düzenler, satır yapısını korur."""
    if re.search(r"<(?:html|br|p|font|b)\b", ham, I):
        ham = re.sub(r"<br\s*/?>|</p>|</li>", "\n", ham, flags=I)
        ham = re.sub(r"<[^>]+>", " ", ham)
    t = html.unescape(ham).replace("\r", "\n").replace("​", "")
    t = re.sub(r"[ \t\xa0]+", " ", t)
    return re.sub(r"\s*\n\s*", "\n", t).strip()


def govde(t: str) -> str:
    """Daire/esas no başlığını ve karşı oy yazısını çıkarır."""
    m = re.search(r"[\"“”']?İçtihat Metni[\"“”']?", t[:400])
    if m:
        t = t[m.end():]
    m = RE_KARSIOY.search(t)
    if m and m.start() > len(t) * 0.3:
        t = t[:m.start()]
    return t.strip()


def olgu_siniri(t: str):
    """(anlatım başlangıcı, anlatım sonu) döndürür; olay anlatımı yoksa None.

    Anlatım "gereği düşünüldü"den sonra başlar; yeni düzende gerekçe başlığıyla,
    eski düzende "... temyiz edilmiştir." cümlesiyle biter.
    """
    g = RE_GEREGI.search(t)
    bas = g.end() if g else 0
    m = RE_BASLIK.search(t, bas)
    if m and m.start() - bas > 200:
        return bas, m.start()
    k = RE_TEMYIZ.search(t, bas)
    if not k:
        return None
    d = RE_DEGER.search(t, bas, k.start())
    # Değerlendirme, temyiz cümlesinden önce başlamışsa (ikinci bir dava özeti vb.) orada kes
    if d and re.search(r"gerekirken|isabetsiz|boz(?:ma|ul)|hatalı", t[d.start():k.start()], I):
        return (bas, d.start()) if d.start() - bas > 200 else None
    return bas, k.end()


def etiket(t: str):
    """(etiket, eleme nedeni) döndürür. Etiket 0 = onama, 1 = bozma."""
    g = govde(t)
    if re.search(r"kanun\s+yararına\s+boz", g, I):
        return None, "kanun yararına bozma"
    sinir = olgu_siniri(g)
    deg = g[sinir[1] if sinir else 0:]
    if RE_KARARDUZELTME.search(g) and re.search(r"karar\s+düzeltme\s+(?:iste|tale|dile)", g, I):
        return None, "karar düzeltme"
    o, b = bool(RE_ONAMA.search(deg)), bool(RE_BOZMA.search(deg))
    if o and b:
        return None, "kısmi onama/bozma"
    if not o and not b:
        return None, "onama/bozma hükmü yok"
    if o and RE_DUZELT.search(deg):
        return None, "düzeltilerek onama"
    return int(b), None


RE_PARCA = re.compile(r"(?<=[,;:\n])|(?<=[a-zçğıöşü)]\.)\s+")


def sizinti_sil(deg: str) -> str:
    """Hüküm fıkrasını keser ve sonucu ele veren yan cümleleri siler."""
    ms = [m.start() for r in (RE_ONAMA, RE_BOZMA) for m in r.finditer(deg)]
    if ms:
        deg = deg[:max(ms)]  # son hükümden sonrası: harç, tarih, oy birliği vb.
        kes = max(deg.rfind(","), deg.rfind("\n"), deg.rfind(". "), deg.rfind(";"))
        deg = deg[:kes + 1] if kes >= 0 else ""
    deg = re.sub(r"\n\W*(?:SONUÇ|S O N U Ç|[IVX]+\.\s*KARAR)\b[\s\S]{0,40}$", "\n", deg)
    return "".join(p for p in RE_PARCA.split(deg) if p and not SIZINTI.search(p))


# Dairelere özgü şablon başlıkları: hukuki içerik taşımaz ama hangi dairenin yazdığını ele verir
RE_SABLON = re.compile(
    r"(?:\b[A-Za-z0-9IVX]{1,4}\s*[).-]\s*)*(?:"
    r"(?:Davac[ıi]\w*|Davalı\w*)\s+(?:\w+\s+){0,2}(?:İstem|Cevab|Cevap|Taleb|Talep|Savunma)\w*\s+(?:Özeti|özeti)|"
    r"(?:Yerel\s+|İlk\s+Derece\s+|Bölge\s+Adliye\s+)?Mahkeme\w*\s+Karar\w*\s+(?:Özeti|özeti)|"
    r"(?:İstinaf\s+)?(?:Başvurusunun\s+)?Özeti|Temyiz(?:\s+Başvurusu)?(?=\s*:))\s*:?|"
    r"\b(?:Y\s*A\s*R\s*G\s*I\s*T\s*A\s*Y\s+)?K\s*A\s*R\s*A\s*R(?:\s*I)?\b\s*:?|"
    r"\b(?:HUKUK[ÎİI]\s+SÜREÇ|OLAY\s+VE\s+OLGULAR|TEMYİZ\s+SEBEPLERİ|TEMYİZ\s+EDENLER|İSTİNAF\s+SEBEPLERİ)\b\s*:?|"
    r"\b[IVX]{1,4}\s*[.)-]\s*(?=[A-ZÇĞİÖŞÜ])|^\s*[A-ZÇĞİÖŞÜ][.)]\s*", re.M)


def sadelestir(t: str) -> str:
    """Kimlik/numara türü bilgileri genelleştirir; model tarihe veya dosya numarasına tutunmasın."""
    t = RE_SABLON.sub(" ", t)
    t = re.sub(r"\b\d{1,2}\s*[./]\s*\d{1,2}\s*[./]\s*\d{2,4}\b", "TARİH", t)
    t = re.sub(r"\b(?:19|20)\d{2}\s*/\s*\d+(?:-\d+)*\b", "DOSYANO", t)
    t = re.sub(r"\b\d{1,3}(?:\.\d{3})*(?:,\d+)?\s*(?:TL|YTL|lira)\b", "TUTAR", t, flags=I)
    t = re.sub(r"\b(?:\d{11}|0\d{10})\b", "KİMLİKNO", t)
    t = re.sub(r"(?<=[a-zçğıöşü])\.(?=[A-ZÇĞİÖŞÜ0-9])", ". ", t)
    t = re.sub(r"\.{2,}|…|-{3,}|_{2,}", " ", t)
    return re.sub(r"\s+", " ", t).strip()


RE_UST = re.compile(r"^\W*(?:Asıl\s+)?(?:(?:İLK DERECE |BÖLGE ADLİYE |İNCELENEN KARARIN )?MAHKEME\w*|"
                    r"SUÇ(?:LAR)?|HÜKÜM(?:LER)?|DAVA(?:\s+TÜRÜ|\s+KONUSU)?)\s*:.*$", re.M | I)


def girdiler(t: str) -> dict:
    """Ham veya temizlenmiş karar metninden iki model girdisini üretir.

    Usule ilişkin kalıp giriş ("Tetkik Hâkimi tarafından düzenlenen rapor ...") ve
    tebliğname görüşü atılır; yalnızca MAHKEMESİ / SUÇ / HÜKÜM satırları korunur.
    Karar düzeni tanınmazsa (serbest metin) metnin tamamı kullanılır.
    """
    g = govde(temizle(t))
    s = olgu_siniri(g)
    if s is None:
        metin = sadelestir(sizinti_sil(g) if RE_ONAMA.search(g) or RE_BOZMA.search(g) else g)
        return {"olgu": metin, "gerekce": metin, "bolundu": False}
    ust = " ".join(x.strip() + "." for x in RE_UST.findall(g[:s[0]])) if s[0] else ""
    olgu = ust + "\n" + g[s[0]:s[1]]
    return {"olgu": sadelestir(olgu), "gerekce": sadelestir(olgu + "\n" + sizinti_sil(g[s[1]:])), "bolundu": True}
