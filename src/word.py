"""Emsal karar dosyası (.docx): ek kütüphane olmadan, Office Open XML ile yazılır.

Belge düzeni: başlık, araştırma bilgisi, özet tablo, ardından her karar için künye, sonuç, maddeler, gerekçe türü,
belirleyici gerekçe, olay özeti ve (istenirse) tam metin. Başlıklar Word'ün "Başlık 1/2" stillerindedir; böylece
Word'de gezinti bölmesinde ve içindekiler tablosunda görünür.
"""
import io
import re
import zipfile
from datetime import datetime
from xml.sax.saxutils import escape

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
_GECERSIZ = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _t(metin):
    return escape(_GECERSIZ.sub("", str(metin)))


def _run(metin, kalin=False, italik=False, boyut=None, renk=None):
    ozellik = ("<w:b/>" if kalin else "") + ("<w:i/>" if italik else "") + \
              (f'<w:sz w:val="{boyut}"/>' if boyut else "") + (f'<w:color w:val="{renk}"/>' if renk else "")
    satirlar = str(metin).split("\n")
    icerik = '<w:br/>'.join(f'<w:t xml:space="preserve">{_t(s)}</w:t>' for s in satirlar)
    return f"<w:r>{f'<w:rPr>{ozellik}</w:rPr>' if ozellik else ''}{icerik}</w:r>"


def _p(*parcalar, stil=None, hiza=None, once=None, sonra=None):
    ppr = (f'<w:pStyle w:val="{stil}"/>' if stil else "") + \
          (f'<w:spacing w:before="{once or 0}" w:after="{sonra if sonra is not None else 120}"/>' if once or sonra is not None else "") + \
          (f'<w:jc w:val="{hiza}"/>' if hiza else "")
    runs = "".join(x if x.startswith("<w:r>") else _run(x) for x in parcalar)
    return f"<w:p>{f'<w:pPr>{ppr}</w:pPr>' if ppr else ''}{runs}</w:p>"


def _tablo(bas, satirlar, genislik):
    kenar = "".join(f'<w:{k} w:val="single" w:sz="4" w:color="A9B5BE"/>' for k in ("top", "bottom", "insideH"))
    izgara = "".join(f'<w:gridCol w:w="{g}"/>' for g in genislik)

    def hucre(x, g, kalin=False, zemin=None):
        shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{zemin}"/>' if zemin else ""
        return (f'<w:tc><w:tcPr><w:tcW w:w="{g}" w:type="dxa"/>{shd}</w:tcPr>'
                f'<w:p><w:pPr><w:spacing w:after="0"/></w:pPr>{_run(x, kalin=kalin, boyut=18)}</w:p></w:tc>')
    xml = [f'<w:tbl><w:tblPr><w:tblW w:w="{sum(genislik)}" w:type="dxa"/><w:tblBorders>{kenar}</w:tblBorders>'
           f'<w:tblCellMar><w:left w:w="80" w:type="dxa"/><w:right w:w="80" w:type="dxa"/></w:tblCellMar></w:tblPr>'
           f'<w:tblGrid>{izgara}</w:tblGrid>']
    xml.append("<w:tr>" + "".join(hucre(b, g, True, "E9EDF0") for b, g in zip(bas, genislik)) + "</w:tr>")
    for r in satirlar:
        xml.append("<w:tr>" + "".join(hucre(x, g) for x, g in zip(r, genislik)) + "</w:tr>")
    xml.append("</w:tbl>")
    return "".join(xml) + _p("", sonra=0)


STILLER = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles {W}>
 <w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="22"/><w:lang w:val="tr-TR"/></w:rPr></w:rPrDefault>
  <w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
 <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
 <w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:after="60"/></w:pPr><w:rPr><w:b/><w:sz w:val="36"/><w:color w:val="17222C"/></w:rPr></w:style>
 <w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="360" w:after="120"/><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="17222C"/></w:pBdr><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="28"/><w:color w:val="17222C"/></w:rPr></w:style>
 <w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="280" w:after="80"/><w:outlineLvl w:val="1"/></w:pPr><w:rPr><w:b/><w:sz w:val="24"/><w:color w:val="17222C"/></w:rPr></w:style>
 <w:style w:type="paragraph" w:styleId="Alinti"><w:name w:val="Alıntı"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="360"/><w:pBdr><w:left w:val="single" w:sz="18" w:space="8" w:color="0B76A8"/></w:pBdr><w:jc w:val="both"/></w:pPr><w:rPr><w:rFonts w:ascii="Cambria" w:hAnsi="Cambria"/></w:rPr></w:style>
 <w:style w:type="paragraph" w:styleId="Metin"><w:name w:val="Karar metni"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="both"/></w:pPr><w:rPr><w:rFonts w:ascii="Cambria" w:hAnsi="Cambria"/><w:sz w:val="20"/></w:rPr></w:style>
</w:styles>"""

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="xml" ContentType="application/xml"/>
 <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
 <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
 <Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
</Types>"""
RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""
DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
 <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>
</Relationships>"""
FOOTER = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:ftr {W}><w:p><w:pPr><w:jc w:val="center"/></w:pPr>
<w:r><w:rPr><w:sz w:val="16"/><w:color w:val="55636F"/></w:rPr><w:t xml:space="preserve">Emsal karar dosyası · Hukuki görüş değildir · Sayfa </w:t></w:r>
<w:r><w:rPr><w:sz w:val="16"/><w:color w:val="55636F"/></w:rPr><w:fldChar w:fldCharType="begin"/></w:r>
<w:r><w:rPr><w:sz w:val="16"/><w:color w:val="55636F"/></w:rPr><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>
<w:r><w:rPr><w:sz w:val="16"/><w:color w:val="55636F"/></w:rPr><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>"""


def emsal_dosyasi(baslik, sorgu, filtre_metni, kararlar, notlar="", tam_metin=False):
    """kararlar: emsal.Emsal.karar() sözlükleri (metin dahil). → .docx baytları"""
    g = []
    g.append(_p(baslik or "Emsal karar dosyası", stil="Title"))
    g.append(_p(_run(f"Hazırlanma: {datetime.now():%d.%m.%Y %H:%M} · {len(kararlar)} karar", renk="55636F", boyut=18)))
    if notlar:
        g.append(_p(_run("Not: ", kalin=True), notlar))
    if sorgu:
        g.append(_p(_run("Araştırılan olay: ", kalin=True), sorgu[:1500] + ("…" if len(sorgu) > 1500 else "")))
    if filtre_metni:
        g.append(_p(_run("Filtreler: ", kalin=True), filtre_metni))
    o = sum(k["yon"] == "onama" for k in kararlar)
    b = sum(k["yon"] == "bozma" for k in kararlar)
    g.append(_p("Özet", stil="Heading1"))
    g.append(_p(f"Seçilen {len(kararlar)} kararın {ekli(b)} bozma, {ekli(o)} onama yönünde; {len(kararlar) - o - b} karar diğer sonuçlarla bitmiştir."))
    g.append(_tablo(["#", "Daire", "Esas / Karar", "Tarih", "Sonuç", "Dava türü"],
                    [[str(i), k["daire"], f"{k['esas']} E. / {k['karar']} K.", _tarih(k), k["sonuc"], (k["dava_turu"] or "–")[:60]]
                     for i, k in enumerate(kararlar, 1)], [400, 2000, 2300, 1100, 1300, 2500]))
    g.append(_p("Kararlar", stil="Heading1"))
    for i, k in enumerate(kararlar, 1):
        g.append(_p(f"{i}. Yargıtay {k['daire']}, {k['esas']} E., {k['karar']} K., {_tarih(k)}", stil="Heading2"))
        satir = [("Sonuç", k["sonuc"]), ("Dava türü", k["dava_turu"]), ("Yerel mahkeme", k["mahkeme"]),
                 ("Kanun maddeleri", ", ".join(k["maddeler"][:12])), ("Bozma gerekçesi", ", ".join(k["gerekce"]))]
        for ad, deger in satir:
            if deger:
                g.append(_p(_run(ad + ": ", kalin=True), deger, sonra=40))
        if k.get("belirleyici"):
            g.append(_p(_run("Belirleyici gerekçe", kalin=True), once=120, sonra=40))
            g.append(_p(k["belirleyici"], stil="Alinti"))
        if k.get("ozet") and not tam_metin:
            g.append(_p(_run("Olay özeti", kalin=True), once=120, sonra=40))
            g.append(_p(k["ozet"], stil="Metin"))
        if tam_metin and k.get("metin"):
            g.append(_p(_run("Karar metni", kalin=True), once=120, sonra=40))
            for par in re.split(r"\n+", k["metin"]):
                if par.strip():
                    g.append(_p(par.strip(), stil="Metin"))
    g.append(_p("Uyarı", stil="Heading1"))
    g.append(_p(_run("Bu dosya bir karar arama aracıyla otomatik hazırlanmıştır. Sonuç, gerekçe türü ve kanun maddesi bilgileri "
                     "kurallarla çıkarılmıştır ve hatalı olabilir; alıntı yapmadan önce kararın tam metnini kontrol edin. "
                     "Hukuki görüş yerine geçmez.", italik=True, boyut=18)))
    sect = ('<w:sectPr><w:footerReference w:type="default" r:id="rId2" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/>'
            '<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" '
            'w:header="567" w:footer="567" w:gutter="0"/></w:sectPr>')
    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document {W} '
           f'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body>{"".join(g)}{sect}</w:body></w:document>')
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr("word/_rels/document.xml.rels", DOC_RELS)
        z.writestr("word/document.xml", doc)
        z.writestr("word/styles.xml", STILLER)
        z.writestr("word/footer1.xml", FOOTER)
    return b.getvalue()


def ekli(n):
    """3 → "3'ü", 2 → "2'si": sayının okunuşuna göre iyelik eki."""
    B, O = ["ı", "i", "si", "ü", "ü", "i", "sı", "si", "i", "u"], ["", "u", "si", "u", "ı", "si", "ı", "i", "i", "ı"]
    ek = "ı" if n == 0 else B[n % 10] if n % 10 else O[n % 100 // 10] if n % 100 else "ü" if n % 1000 else "i"
    return f"{n}'{ek}"


def _tarih(k):
    t = k.get("tarih") or ""
    return f"{t[8:10]}.{t[5:7]}.{t[:4]}" if len(t) == 10 else str(k.get("yil") or "")
