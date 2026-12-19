"""Web arayüzünü ve tahmin/açıklama API'sini sunar: python src/sunucu.py"""
import base64
import binascii
import json
import re
import socket
import sys
import threading
import time
import webbrowser
from typing import Literal
from urllib.parse import quote

import pandas as pd
import uvicorn
from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from aciklama import Modeller, acikla, one_cikanlar
from benzer import YOL as BENZER_DIZIN, Benzer
from dosya import DosyaHatasi, metne_cevir
from hukuki import daire_duzelt, mahkeme_turu
from onisleme import etiket, girdiler, temizle
from ortak import ISLENMIS, KOK, SINIFLAR, SONUCLAR

app = FastAPI(title="Yargıtay Hüküm Tahmini")
# Ekran kartı çalışırken sistemden düşerse CUDA çağrısı hiç dönmüyor ve arayüz sonsuza dek bekliyor;
# bu yüzden arayüz işlemciyi kullanır. Kartı kullanmak için: --ekran-karti
modeller = Modeller(ekran_karti="--ekran-karti" in sys.argv, kalibre=True)
# Söz öbeği modeli (obek_*.joblib) yeni kararlarda TF-IDF'in gerisinde kaldığı için yalnızca raporda karşılaştırılır
MODEL_SIRASI = ("hukuki", "tfidf", "berturk")
kilitler = {ad: threading.Lock() for ad in MODEL_SIRASI}  # model başına aynı anda tek işlem
_benzer = None
_test = None


class Durduruldu(Exception):
    pass


# BERTurk açıklaması dakikalar sürebilir. Yeni bir tahmin, yeni bir BERTurk açıklaması veya "Durdur" düğmesi bu
# sayacı artırır; eski hesap bunu bir sonraki adımda görüp bırakır, böylece yeni istek kilidi beklemez.
_is_no, _is_kilit = 0, threading.Lock()


def yeni_is():
    global _is_no
    with _is_kilit:
        _is_no += 1
        return _is_no


def is_denetimi(no):
    def denetle():
        if no != _is_no:
            raise Durduruldu
    return denetle


Girdi = Literal["olgu", "gerekce"]


class Istek(BaseModel):
    metin: str = Field(min_length=1, max_length=200_000)
    girdi: Girdi = "olgu"
    hazir: bool = False  # metin zaten ön işlenmiş (test kümesi örneği)
    daire: str | None = Field(default=None, max_length=80)  # kararı inceleyecek Yargıtay dairesi (biliniyorsa)
    ornek_id: str | None = Field(default=None, max_length=40)  # test kararıysa kimliği (benzerlerden çıkarılır)


class AciklamaIstegi(Istek):
    model: Literal["hukuki", "tfidf", "berturk"] = "hukuki"
    yontem: Literal["shap", "lime", "cumle"] = "shap"


def hazirla(i: Istek):
    g = {i.girdi: i.metin, "bolundu": True} if i.hazir else girdiler(i.metin)
    if len(g[i.girdi].split()) < 15:
        raise HTTPException(422, "Metinden yeterli içerik çıkarılamadı. En az birkaç cümlelik bir dava özeti yapıştırın.")
    return g


def onyukle():
    """BERTurk'ü açılışta hazırlar; yoksa ilk tahmin kitaplıkların yüklenmesini bekler."""
    if modeller.var("berturk", "olgu"):
        with kilitler["berturk"]:
            modeller.al("berturk", "olgu")
        print("Modeller hazır.", flush=True)


@app.post("/api/tahmin")
def tahmin(i: Istek):
    g, sonuc = hazirla(i), {}
    yeni_is()
    for ad in MODEL_SIRASI:
        if modeller.var(ad, i.girdi):
            with kilitler[ad]:
                m = modeller.al(ad, i.girdi)
                if ad == "hukuki":
                    m.daire = i.daire
                bas = time.perf_counter()
                p = float(m.olasilik([g[i.girdi]])[0][1])
            esik = m.esik
            sonuc[ad] = {"bozma": p, "esik": esik, "karar": SINIFLAR[p >= esik], "ms": round((time.perf_counter() - bas) * 1000)}
            if ad == "hukuki":
                d = m.m.daireler.get(daire_duzelt(i.daire)) if i.daire else None
                sonuc[ad].update({"kalibre": True, "mahkeme": mahkeme_turu(g[i.girdi]), "daire": daire_duzelt(i.daire) if i.daire else None,
                                  "daire_bilgi": d, "belirsiz": abs(p - esik) < 0.1})
    y = None if i.hazir else etiket(temizle(i.metin))[0]
    return {"modeller": sonuc, "bolundu": g["bolundu"], "gercek": None if y is None else SINIFLAR[y],
            "kelime": len(g[i.girdi].split()), "ham_kelime": len(temizle(i.metin).split())}


@app.post("/api/acikla")
def aciklama(i: AciklamaIstegi):
    g = hazirla(i)
    if not modeller.var(i.model, i.girdi):
        raise HTTPException(404, "Bu model henüz eğitilmemiş.")
    no = yeni_is() if i.model == "berturk" else 0
    with kilitler[i.model]:
        bas = time.perf_counter()
        m = modeller.al(i.model, i.girdi)
        m.kontrol = is_denetimi(no) if no else None
        if i.model == "hukuki":
            m.daire, m.yapisal = i.daire, []
        try:
            metin, katki = acikla(m, g[i.girdi], i.yontem)
            bozma = float(m.olasilik([metin])[0][1])
            yapisal = getattr(m, "yapisal", []) if i.yontem == "shap" else []
            obekler = [] if i.yontem == "cumle" else one_cikanlar(m, metin, katki)
        except Durduruldu:
            raise HTTPException(409, "Açıklama durduruldu.")
        finally:
            m.kontrol = None
    parcalar, yer = [], 0   # [metin, katkı] veya açıklama birimiyse [metin, katkı, birimin sırası]
    for n, (b, s, d) in enumerate(katki):
        if b > yer:
            parcalar.append([metin[yer:b], 0])
        parcalar.append([metin[b:s], round(d, 5), n])
        yer = s
    if yer < len(metin):
        parcalar.append([metin[yer:], 0])
    return {"parcalar": parcalar, "obekler": obekler, "bozma": bozma, "esik": m.esik, "yapisal": yapisal, "kisaltildi": metin != g[i.girdi],
            "sn": round(time.perf_counter() - bas, 1)}


@app.post("/api/durdur")
def durdur():
    """Süren BERTurk açıklamasını bırakır."""
    yeni_is()
    return {"durduruldu": True}


@app.post("/api/benzer")
def benzer(i: Istek):
    """Olay anlatımı en çok benzeyen 5 karar; daire verilmişse yalnızca o dairenin kararları."""
    global _benzer
    if not BENZER_DIZIN.exists():
        raise HTTPException(404, "Benzer karar dizini yok. Terminalde python src/benzer.py komutunu çalıştırın.")
    g = hazirla(i)
    if _benzer is None:
        _benzer = Benzer()
    k = _benzer.ara(g.get("olgu") or g[i.girdi], 6, i.daire, i.ornek_id)
    if i.hazir:  # kimliği bilinmeden açılan kayıtlı karar (hata analizi örneği) kendisine benzer sayılmasın
        k = [x for x in k if x["benzerlik"] < 0.999]
    return {"kararlar": k[:5]}


class Dosya(BaseModel):
    ad: str = Field(min_length=1, max_length=255)
    icerik: str = Field(min_length=1, max_length=21_000_000)  # base64


@app.post("/api/dosya")
def dosya(d: Dosya):
    """Yüklenen karar dosyasını (UDF, Word, PDF, metin) düz metne çevirir."""
    try:
        return {"metin": metne_cevir(d.ad, base64.b64decode(d.icerik, validate=True))}
    except binascii.Error:
        raise HTTPException(422, "Dosya okunamadı.")
    except DosyaHatasi as e:
        raise HTTPException(422, str(e))


@app.get("/api/daireler")
def daireler():
    """Seçim listesi için daireler: eğitim verisinde en az 10 kararı olanlar, kapatılanlar sonda."""
    if not modeller.var("hukuki", "olgu"):
        return {"daireler": []}
    with kilitler["hukuki"]:
        d = modeller.al("hukuki", "olgu").m.daireler
    sira = lambda a: (a.startswith("(Kapatılan)"), "Ceza" in a, int("".join(c for c in a.split(".")[0] if c.isdigit()) or 99), a)
    return {"daireler": [{"ad": a, **d[a]} for a in sorted(d, key=sira) if d[a]["n"] >= 10]}


@app.get("/api/ornek")
def ornek(sinif: Literal["ONAMA", "BOZMA"] | None = None, alan: Literal["hukuk", "ceza"] | None = None):
    """Test kümesinden (modellerin eğitimde görmediği) rastgele bir karar getirir."""
    global _test
    if _test is None:
        _test = pd.read_csv(ISLENMIS / "test.csv.gz", dtype={"id": str})
    d = _test
    if sinif:
        d = d[d.label == SINIFLAR.index(sinif)]
    if alan:
        d = d[d.alan == alan]
    d = d[d.olgu.str.len().between(600, 4000)]
    r = d.sample(1).iloc[0]
    return {"id": r.id, "daire": daire_duzelt(r.daire), "esas": r.esas, "karar": r.karar, "gercek": SINIFLAR[r.label],
            "olgu": r.olgu, "gerekce": r.gerekce}


_tum = None
KUME_ADI = {"egitim": "eğitim kümesinden", "dogrulama": "doğrulama kümesinden", "test": "test kümesinden", "gelecek": "2025-2026 kararlarından"}


@app.get("/api/karar/{kimlik}")
def karar(kimlik: str):
    """Benzer kararlar listesinden açılan kararın tam metni."""
    global _tum
    if _tum is None:
        from degerlendir import KUMELER
        _tum = pd.concat([pd.read_csv(ISLENMIS / f"{a}.csv.gz", dtype={"id": str}).assign(kume=a) for a in KUMELER]).set_index("id")
    if kimlik not in _tum.index:
        raise HTTPException(404, "Karar bulunamadı.")
    r = _tum.loc[[kimlik]].iloc[0]
    return {"id": kimlik, "daire": daire_duzelt(r.daire), "esas": r.esas, "karar": r.karar, "gercek": SINIFLAR[r.label],
            "olgu": r.olgu, "gerekce": r.gerekce, "kume": KUME_ADI[r.kume]}


# ------------------------------------------------------------------ Emsal araştırma
_emsal, _emsal_kilit = None, threading.Lock()
ARASTIRMALAR = KOK / "data" / "arastirmalar"


def emsal_motoru():
    global _emsal
    with _emsal_kilit:
        if _emsal is None:
            from emsal import Emsal
            from emsal_havuz import DB, LSA
            if not (DB.exists() and LSA.exists()):
                raise HTTPException(404, "Emsal karar havuzu kurulmamış. Terminalde python src/emsal_havuz.py komutunu çalıştırın.")
            _emsal = Emsal()
        return _emsal


class EmsalFiltre(BaseModel):
    daire: str | None = Field(default=None, max_length=80)
    alan: Literal["hukuk", "ceza"] | None = None
    sonuclar: list[str] = Field(default_factory=list, max_length=12)
    yil_en_az: int | None = Field(default=None, ge=1900, le=2100)
    yil_en_cok: int | None = Field(default=None, ge=1900, le=2100)
    madde: str | None = Field(default=None, max_length=40)
    dava_turu: str | None = Field(default=None, max_length=80)
    ifade: str | None = Field(default=None, max_length=200)


class EmsalIstek(BaseModel):
    sorgu: str = Field(default="", max_length=200_000)
    filtre: EmsalFiltre = Field(default_factory=EmsalFiltre)
    kac: int = Field(default=50, ge=5, le=200)
    haric_id: str | None = Field(default=None, max_length=60)
    yontem: Literal["anlamsal", "klasik"] | None = None


@app.get("/api/emsal/bilgi")
def emsal_bilgi():
    return emsal_motoru().bilgi()


@app.post("/api/emsal/ara")
def emsal_ara(i: EmsalIstek):
    sorgu = i.sorgu.strip()
    if len(sorgu) > 400:  # karar metni yapıştırıldıysa yalnızca olay anlatımı aranır (Yargıtay'ın gerekçesi değil)
        g = girdiler(sorgu)
        sorgu = g["olgu"] if g["bolundu"] else sorgu
    bas = time.perf_counter()
    try:
        s = emsal_motoru().ara(sorgu, i.filtre.model_dump(), i.kac, i.haric_id, i.yontem)
    except ValueError as e:
        raise HTTPException(422, str(e))
    s["sn"] = round(time.perf_counter() - bas, 2)
    return s


@app.get("/api/emsal/karar/{no}")
def emsal_karar(no: int):
    k = emsal_motoru().karar(no)
    if k is None:
        raise HTTPException(404, "Karar bulunamadı.")
    return k


class WordIstek(BaseModel):
    baslik: str = Field(default="Emsal karar dosyası", max_length=200)
    sorgu: str = Field(default="", max_length=200_000)
    filtre_metni: str = Field(default="", max_length=1000)
    notlar: str = Field(default="", max_length=5000)
    nolar: list[int] = Field(min_length=1, max_length=200)
    tam_metin: bool = False


@app.post("/api/emsal/word")
def emsal_word(i: WordIstek):
    from word import emsal_dosyasi
    e = emsal_motoru()
    kararlar = [k for k in (e.karar(n) for n in i.nolar) if k]
    b = emsal_dosyasi(i.baslik, i.sorgu.strip(), i.filtre_metni, kararlar, i.notlar, i.tam_metin)
    ad = re.sub(r"[^\w\s-]", "", i.baslik).strip().replace(" ", "_")[:60] or "emsal_dosyasi"
    return Response(b, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(ad)}.docx"})


class Arastirma(BaseModel):
    ad: str = Field(min_length=1, max_length=120)
    sorgu: str = Field(default="", max_length=200_000)
    filtre: EmsalFiltre = Field(default_factory=EmsalFiltre)
    secili: list[int] = Field(default_factory=list, max_length=500)
    notlar: str = Field(default="", max_length=10_000)
    kimlik: str | None = Field(default=None, pattern=r"^[a-z0-9]{8,40}$")


@app.get("/api/arastirmalar")
def arastirmalar():
    if not ARASTIRMALAR.exists():
        return {"arastirmalar": []}
    liste = []
    for y in ARASTIRMALAR.glob("*.json"):
        try:
            d = json.loads(y.read_text(encoding="utf-8"))
            liste.append({"kimlik": y.stem, "ad": d["ad"], "tarih": d.get("tarih", ""), "secili": len(d.get("secili", []))})
        except (json.JSONDecodeError, KeyError):
            continue
    return {"arastirmalar": sorted(liste, key=lambda x: x["tarih"], reverse=True)}


@app.post("/api/arastirmalar")
def arastirma_kaydet(a: Arastirma):
    import secrets
    ARASTIRMALAR.mkdir(parents=True, exist_ok=True)
    kimlik = a.kimlik or secrets.token_hex(8)
    veri = {**a.model_dump(exclude={"kimlik"}), "tarih": time.strftime("%Y-%m-%d %H:%M")}
    (ARASTIRMALAR / f"{kimlik}.json").write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"kimlik": kimlik, "tarih": veri["tarih"]}


@app.get("/api/arastirmalar/{kimlik}")
def arastirma_ac(kimlik: str):
    y = ARASTIRMALAR / f"{kimlik}.json"
    if not re.fullmatch(r"[a-z0-9]{8,40}", kimlik) or not y.exists():
        raise HTTPException(404, "Araştırma bulunamadı.")
    return {"kimlik": kimlik, **json.loads(y.read_text(encoding="utf-8"))}


@app.delete("/api/arastirmalar/{kimlik}")
def arastirma_sil(kimlik: str):
    y = ARASTIRMALAR / f"{kimlik}.json"
    if not re.fullmatch(r"[a-z0-9]{8,40}", kimlik) or not y.exists():
        raise HTTPException(404, "Araştırma bulunamadı.")
    y.unlink()
    return {"silindi": kimlik}


@app.middleware("http")
async def onbellek_yok(istek, sonraki):
    """Tarayıcı eski sonuçları veya eski arayüzü göstermesin."""
    yanit = await sonraki(istek)
    yanit.headers["Cache-Control"] = "no-cache"
    return yanit


@app.get("/api/sonuclar")
def sonuclar():
    oku = lambda ad: json.loads((SONUCLAR / ad).read_text(encoding="utf-8")) if (SONUCLAR / ad).exists() else None
    return {"olcutler": oku("olcutler.json"), "veri": oku("veri_ozeti.json"), "karsilastirma": oku("karsilastirma.json"),
            "analiz": oku("analiz.json"), "bicimbilim": oku("bicimbilim.json"), "kaliplar": oku("kalip_ifadeler.json"),
            "daire_etkisi": oku("daire_etkisi.json"), "obek": oku("obek.json"), "hukuki": oku("hukuki.json"),
            "emsal_degerlendirme": oku("emsal_degerlendirme.json")}


app.mount("/", StaticFiles(directory=KOK / "web", html=True))

if __name__ == "__main__":
    adres = "http://127.0.0.1:8000"
    sessiz = "--sessiz" in sys.argv  # tarayıcıyı açma
    with socket.socket() as s:
        acik = s.connect_ex(("127.0.0.1", 8000)) == 0
    if acik:
        print(f"Arayüz zaten çalışıyor: {adres}")
        if not sessiz:
            webbrowser.open(adres)
        sys.exit()
    print(f"Arayüz açılıyor: {adres}\nBu pencere açık kaldığı sürece çalışır. Kapatmak için Ctrl+C.", flush=True)
    if not sessiz:
        threading.Timer(1.5, webbrowser.open, [adres]).start()
    threading.Thread(target=onyukle, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
