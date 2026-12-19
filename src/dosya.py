"""Yüklenen karar dosyasından düz metin: .txt, .udf (UYAP), .docx, .pdf, .html"""
import html
import io
import re
import zipfile
from xml.etree import ElementTree

AZAMI_BAYT = 15 * 1024 * 1024
DESTEKLENEN = (".txt", ".udf", ".docx", ".pdf", ".html", ".htm")


class DosyaHatasi(ValueError):
    pass


def _metin_coz(b):
    for kod in ("utf-8-sig", "cp1254", "iso-8859-9"):
        try:
            return b.decode(kod)
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", errors="replace")


def _udf(b):
    """UYAP doküman biçimi: içinde content.xml olan bir zip; metin <content> içinde CDATA olarak durur."""
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        ad = next((n for n in z.namelist() if n.lower().endswith("content.xml")), None)
        if not ad:
            raise DosyaHatasi("UDF dosyasında içerik bulunamadı.")
        x = z.read(ad).decode("utf-8", errors="replace")
    m = re.search(r"<content>\s*<!\[CDATA\[(.*?)\]\]>\s*</content>", x, re.S)
    if m:
        return m.group(1)
    return re.sub(r"<[^>]+>", " ", x)


def _docx(b):
    """Word: word/document.xml içindeki paragraflar (ek kütüphane gerekmez)."""
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        kok = ElementTree.fromstring(z.read("word/document.xml"))
    satirlar = []
    for p in kok.iter(w + "p"):
        parca = []
        for e in p.iter():
            if e.tag == w + "t" and e.text:
                parca.append(e.text)
            elif e.tag in (w + "tab",):
                parca.append(" ")
            elif e.tag in (w + "br", w + "cr"):
                parca.append("\n")
        satirlar.append("".join(parca))
    return "\n".join(satirlar)


def _pdf(b):
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise DosyaHatasi("PDF okumak için pypdf paketi gerekli: .venv\\Scripts\\python.exe -m pip install pypdf") from e
    r = PdfReader(io.BytesIO(b))
    metin = "\n".join((s.extract_text() or "") for s in r.pages)
    if len(metin.split()) < 15:
        raise DosyaHatasi("PDF'ten metin çıkarılamadı. Taranmış (resim) bir PDF olabilir; metni kopyalayıp yapıştırın.")
    # PDF satır sonlarında bölünen kelimeleri birleştir ("tazmi-\nnat" → "tazminat")
    return re.sub(r"(\w)-\n(\w)", r"\1\2", metin)


def metne_cevir(ad, b):
    if len(b) > AZAMI_BAYT:
        raise DosyaHatasi("Dosya çok büyük (en fazla 15 MB).")
    uz = "." + ad.lower().rsplit(".", 1)[-1] if "." in ad else ""
    try:
        if uz == ".udf":
            t = _udf(b)
        elif uz == ".docx":
            t = _docx(b)
        elif uz == ".pdf":
            t = _pdf(b)
        elif uz in (".html", ".htm"):
            t = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<br\s*/?>|</p>", "\n", _metin_coz(b), flags=re.I)))
        elif uz == ".txt":
            t = _metin_coz(b)
        elif uz == ".doc":
            raise DosyaHatasi("Eski Word (.doc) biçimi desteklenmiyor. Dosyayı Word'de .docx olarak kaydedip yükleyin.")
        else:
            raise DosyaHatasi(f"Desteklenen biçimler: {', '.join(DESTEKLENEN)}")
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as e:
        raise DosyaHatasi("Dosya açılamadı; bozuk ya da uzantısıyla uyuşmayan bir dosya olabilir.") from e
    t = re.sub(r"[ \t\xa0]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t).strip()
    if not t:
        raise DosyaHatasi("Dosyada metin bulunamadı.")
    return t
