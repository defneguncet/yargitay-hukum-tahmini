"""Emsal araştırma: bilgi çıkarma kuralları, Word çıktısı ve arama motoru: pytest testler"""
import io
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from emsal_cikar import gerekce_ve_belirleyici, maddeler, sonuc_turu  # noqa: E402

OLAY = ("Taraflar arasındaki davada verilen karar temyiz edilmekle dosya incelendi, gereği düşünüldü:\n"
        "Davacı, iş sözleşmesinin haksız feshedildiğini ileri sürerek kıdem ve ihbar tazminatı istemiştir. "
        "Davalı, davacının devamsızlık yaptığını savunmuştur. Mahkemece davanın kabulüne karar verilmiştir. "
        "Hüküm davalı vekilince temyiz edilmiştir.\n")
BOZMA = OLAY + ("4857 sayılı İş Kanunu'nun 25/II-g maddesi gereğince ardı ardına iki gün işe gelmeyen işçinin sözleşmesi feshedilebilir. "
                "Tanık beyanları değerlendirilmeden ve devamsızlık tutanakları getirtilmeden eksik inceleme ile davanın kabulüne "
                "karar verilmesi gerekirken yazılı şekilde hüküm kurulması hatalı olup bozmayı gerektirmiştir.\n"
                "SONUÇ: Hükmün BOZULMASINA, 01.02.2018 gününde oybirliğiyle karar verildi.")
ONAMA = OLAY + ("Dosyadaki yazılara, kararın dayandığı delillerle gerekçelere göre yerinde görülmeyen temyiz itirazlarının reddiyle "
                "usul ve yasaya uygun hükmün ONANMASINA, 01.02.2018 gününde oybirliğiyle karar verildi.")
GONDERME = OLAY + "İşbölümü kararı gereğince dava dosyasının görevli Yargıtay 2. Hukuk Dairesine GÖNDERİLMESİNE karar verildi."


def test_sonuc_turleri():
    assert sonuc_turu(BOZMA) == "Bozma"
    assert sonuc_turu(ONAMA) == "Onama"
    assert sonuc_turu(GONDERME) == "Ara karar"
    assert sonuc_turu(BOZMA.replace("Hükmün BOZULMASINA", "Davacı yönünden hükmün BOZULMASINA, davalı yönünden ONANMASINA")) == "Kısmen bozma"


def test_gerekce_ve_belirleyici():
    turler, bel = gerekce_ve_belirleyici(BOZMA, "Bozma")
    assert "Eksik inceleme / araştırma" in turler and "Delillerin değerlendirilmesi" in turler
    assert "gerekirken" in bel and "BOZULMASINA" not in bel   # hüküm formülü değil, gerekçe cümlesi


@pytest.mark.parametrize("metin,beklenen", [
    ("4857 sayılı İş Kanunu'nun 25/II-g maddesi", ("İş K. 25/II-g", "İş K. 25")),
    ("4857 sayılı İş Kanunu'nun 25 II- (g) bendinde", ("İş K. 25/II-g", "İş K. 25")),
    ("5237 sayılı TCK'nın 142/1-b maddesi", ("TCK 142/1-b", "TCK 142")),
    ("Türk Ceza Kanunu'nun 53. maddesi", ("TCK 53", "TCK 53")),
])
def test_maddeler(metin, beklenen):
    assert beklenen in maddeler(metin)


def test_maddeler_yanlis_eslesme_ve_formul():
    assert maddeler("4857 sayılı İş Kanunu'nun 2012 yılında yürürlükte") == []
    assert maddeler("1412 sayılı CMUK'nun 321. maddesi uyarınca BOZULMASINA") == []   # hüküm formülü, konu maddesi değil
    assert maddeler("6100 sayılı HMK'nın 353/1-b-2 maddesi uyarınca") == []


def test_word_dosyasi_gecerli():
    from word import emsal_dosyasi
    k = {"no": 1, "daire": "9. Hukuk Dairesi", "esas": "2018/1", "karar": "2019/2", "tarih": "2019-03-04", "yil": 2019, "sonuc": "Bozma",
         "yon": "bozma", "dava_turu": "Alacak <ve> & tazminat", "mahkeme": "İş mahkemesi", "maddeler": ["İş K. 25/II-g"],
         "gerekce": ["Eksik inceleme / araştırma"], "belirleyici": "… gerekirken hatalıdır.", "ozet": "Davacı …", "metin": "Tam\nmetin \x0b"}
    b = emsal_dosyasi("Müvekkil A – fesih", "devamsızlık", "9. Hukuk Dairesi", [k, {**k, "no": 2}], "not", tam_metin=True)
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        assert {"word/document.xml", "word/styles.xml", "[Content_Types].xml"} <= set(z.namelist())
        doc = z.read("word/document.xml").decode()
        ElementTree.fromstring(doc)   # geçerli XML (özel karakterler kaçırılmış)
    assert "Müvekkil A – fesih" in doc and "Alacak &lt;ve&gt; &amp; tazminat" in doc


def test_arama_motoru():
    from emsal_havuz import DB, LSA
    if not (DB.exists() and LSA.exists()):
        pytest.skip("emsal havuzu kurulmamış")
    from emsal import Emsal
    e = Emsal()
    q = "İşçinin iş sözleşmesi devamsızlık gerekçesiyle feshedilmiş, işçi kıdem ve ihbar tazminatı istemiştir."
    r = e.ara(q, {}, 20)
    assert len(r["kararlar"]) == 20 and r["ozet"]["n"] == 20
    assert sum("Hukuk" in x["daire"] for x in r["kararlar"]) >= 15        # iş hukuku sorusu → hukuk daireleri
    s = [x["benzerlik"] for x in r["kararlar"]]
    assert s == sorted(s, reverse=True)
    f = e.ara(q, {"daire": "9. Hukuk Dairesi", "yil_en_az": 2018, "sonuclar": ["Bozma"]}, 10)
    assert all(x["daire"] == "9. Hukuk Dairesi" and x["yil"] >= 2018 and x["sonuc"] == "Bozma" for x in f["kararlar"])
    i = e.ara("", {"ifade": '"haklı neden"', "alan": "hukuk"}, 5)
    assert i["kararlar"] and all("haklı neden" in e.metin(x["no"]).lower() for x in i["kararlar"])
    with pytest.raises(ValueError):
        e.ara("", {}, 5)
    k = e.karar(r["kararlar"][0]["no"])
    assert len(k["metin"]) > 400


def test_terim_genisletme():
    from emsal_terim import genislet
    assert "hırsızlık" in genislet("Sanık evine girip altınlarını çaldı.")
    assert "iş sözleşmesinin feshi" in genislet("Müvekkilim fabrikadan kovuldu.")
    assert "kasten öldürme" not in genislet("Sanık eşini öldürmekle tehdit etti.")   # "öldürmekle tehdit" öldürme değildir
    assert "kasten yaralama" not in genislet("Kazada yaralanan davacı tazminat istedi.")   # hukuk davasına ceza terimi eklenmez
    assert "itirazın iptali" in genislet("Borçlu borcunu ödemedi.")                  # ç→c yumuşaması


def test_degerlendirme_olcutleri():
    from emsal_degerlendir import belge_metni, ilgili_mi, p_ndcg_mrr
    p, nd, mrr = p_ndcg_mrr([5, 1, 7, 2], {1, 2}, k=4)
    assert p == 0.5 and mrr == 0.5 and 0 < nd < 1
    assert p_ndcg_mrr([1, 2], {1, 2}, k=2)[1] == pytest.approx(1.0)
    b = {"dava_turu": "Hırsızlık", "madde_ana": [], "daire": "6. Ceza Dairesi"}
    assert ilgili_mi(b, {"dava": ["hırsızlık"]}) and not ilgili_mi(b, {"dava": ["hakaret"]})
    assert ilgili_mi({"dava_turu": "", "madde_ana": [], "daire": "(Kapatılan) 17. Hukuk Dairesi"}, {"daire": ["17. Hukuk"]})
    assert not ilgili_mi({"dava_turu": "", "madde_ana": [], "daire": "7. Hukuk Dairesi"}, {"daire": ["17. Hukuk"]})
    m = belge_metni("SUÇ : Hırsızlık\nSanık gece eve girdi " + "x " * 2000)
    assert "Hırsızlık" not in m and len(m) <= 2000
