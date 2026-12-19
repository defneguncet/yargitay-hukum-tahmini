"""Colab'da çalışır: emsal havuzunu BERT tabanlı cümle modelleriyle vektörleştirir, klasik aramayla karşılaştırır.

    python emsal_bert.py --paket . --cikti /content/drive/MyDrive/Yargitay/emsal_bert

1. Her model için bütün kararların arama metinleri vektöre çevrilir (ekran kartında, 16 bitlik sayılarla).
   10.000 kararlık parçalar halinde Drive'a yazılır; bağlantı koparsa yeniden çalıştırınca kaldığı yerden sürer.
2. emsal_degerlendir.py'deki iki ölçütle (resmi dava türü, gündelik dil) klasik yöntemlerle karşılaştırılır.
3. En iyi model, vektörleri ve ayarlarıyla uygulamaya konacak biçimde paketlenir: emsal_bert_sonuc.zip
   (içindekiler proje klasörüne açılır: models/emsal_bert/..., results/emsal_degerlendirme.json)
"""
import argparse
import builtins
import json
import shutil
import time
import zipfile
from pathlib import Path

import numpy as np

from emsal_degerlendir import Klasik, degerlendir, metinleri_oku
from emsal_terim import genislet

MODELLER = {
    # BERTurk tabanlı, Türkçe NLI ve STS-B ile cümle benzerliği için eğitilmiş (Emrecan Çelik)
    "berturk": {"hf": "emrecan/bert-base-turkish-cased-mean-nli-stsb-tr", "ad": "BERTurk cümle modeli",
                "sorgu": "", "belge": "", "uzunluk": 512},
    # Çok dilli, arama (soru → belge) için eğitilmiş (Microsoft)
    "e5": {"hf": "intfloat/multilingual-e5-base", "ad": "Çok dilli E5 (base)",
           "sorgu": "query: ", "belge": "passage: ", "uzunluk": 512},
}
PARCA = 2_500


def model_yukle(m, hizli=False):
    """hizli (işlemci için): modelin kendi eğitim uzunluğu (128 parça) ve 8 bitlik doğrusal katmanlar (yaklaşık 6-8 kat hızlı)."""
    import torch
    from sentence_transformers import SentenceTransformer
    cihaz = "cuda" if torch.cuda.is_available() else "cpu"
    s = SentenceTransformer(m["hf"], device=cihaz)
    s.max_seq_length = m["uzunluk"]
    if cihaz == "cuda":
        s.half()
    elif hizli:
        s[0].auto_model = torch.quantization.quantize_dynamic(s[0].auto_model, {torch.nn.Linear}, dtype=torch.qint8)
    return s


def vektorle(ad, m, belgeler, cikti, toplu, hizli=False):
    yol = cikti / f"vektor_{ad}.npy"
    if yol.exists():
        D = np.load(yol)
        if D.shape[0] == len(belgeler):
            print(f"{ad}: vektörler hazır, atlandı", flush=True)
            return D
    s = model_yukle(m, hizli)
    parcalar = []
    bas_zaman, bas_parca = time.time(), None
    for bas in range(0, len(belgeler), PARCA):
        p = cikti / f"parca_{ad}_{bas // PARCA:03d}.npy"
        son = min(bas + PARCA, len(belgeler))
        if p.exists() and np.load(p).shape[0] == son - bas:
            parcalar.append(np.load(p))
            continue
        if bas_parca is None:   # bu çalıştırmada hesaplanan ilk parça (kalan süre tahmini için)
            bas_parca, bas_zaman = bas, time.time()
        t = time.time()
        # Uzun metinler önce: aynı yığındaki metinler benzer uzunlukta olur, ekran kartı daha az boşa çalışır
        metin = [m["belge"] + b["metin"] for b in belgeler[bas:son]]
        V = s.encode(metin, batch_size=toplu, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
        np.save(p, V.astype(np.float16))
        parcalar.append(V.astype(np.float16))
        gecen = time.time() - bas_zaman
        kalan = gecen / max(son - bas_parca, 1) * (len(belgeler) - son)
        print(f"{ad}: {son}/{len(belgeler)} karar ({time.time() - t:.0f} sn; tahmini kalan {kalan / 60:.0f} dk)", flush=True)
    D = np.concatenate(parcalar)
    np.save(yol, D)
    for p in cikti.glob(f"parca_{ad}_*.npy"):
        p.unlink()
    return D


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paket", type=Path, default=Path("."))
    ap.add_argument("--cikti", type=Path, required=True)
    ap.add_argument("--modeller", default=",".join(MODELLER))
    ap.add_argument("--toplu", type=int, default=64)
    ap.add_argument("--deneme", type=int, default=0, help="yalnızca ilk N karar (kod denemesi için)")
    ap.add_argument("--proje", type=Path, default=None,
                    help="bilgisayarda çalıştırırken: sonuçları zip yerine doğrudan bu proje klasörüne kur")
    ap.add_argument("--gunluk", type=Path, default=None, help="ekrana yazılanları bu dosyaya da yaz")
    ap.add_argument("--hizli", action="store_true", help="işlemcide: 128 parça ve 8 bit (ekran kartı yoksa)")
    a = ap.parse_args()
    if a.gunluk:
        a.gunluk.parent.mkdir(parents=True, exist_ok=True)
        dosya, asil = open(a.gunluk, "a", encoding="utf-8"), builtins.print

        def print(*x, **k):  # noqa: A001 - ekrana ve günlüğe birlikte
            k.pop("file", None)
            asil(*x, **k)
            asil(time.strftime("%H:%M:%S"), *x, file=dosya, flush=True)
        globals()["print"] = print
    if a.modeller == "otomatik":   # ekran kartı varsa iki model, yoksa yalnızca BERTurk (işlemcide iki model çok uzun sürer)
        import torch
        a.modeller = ",".join(MODELLER) if torch.cuda.is_available() else "berturk"
        print(f"Ekran kartı: {'var' if torch.cuda.is_available() else 'yok, işlemci kullanılacak'}; modeller: {a.modeller}")
        if not torch.cuda.is_available():
            a.toplu = min(a.toplu, 16)
    if a.hizli:
        import torch
        if torch.cuda.is_available():
            a.hizli = False
        else:
            for m in MODELLER.values():
                m["uzunluk"] = min(m["uzunluk"], 128)
            print("Hızlı işlemci ayarı: 128 parça, 8 bit", flush=True)
    a.cikti.mkdir(parents=True, exist_ok=True)
    belgeler = metinleri_oku(a.paket / "metinler.jsonl.gz")
    if a.deneme:
        belgeler = belgeler[:a.deneme]
    print(f"{len(belgeler)} karar okundu", flush=True)

    yogun, kodlayici = {}, {}
    for ad in a.modeller.split(","):
        m = MODELLER[ad]
        D = vektorle(ad, m, belgeler, a.cikti, a.toplu, a.hizli)
        s = model_yukle(m, a.hizli)
        yogun[ad] = (D, lambda q, s=s, m=m: s.encode([m["sorgu"] + x for x in q], batch_size=a.toplu,
                                                         normalize_embeddings=True, convert_to_numpy=True).astype(np.float32))
        kodlayici[ad] = s

    print("\nKarşılaştırma (ölçüm sorguları):", flush=True)
    kl = Klasik(belgeler)
    sonuc = degerlendir(belgeler, kl, yogun, genislet)
    sonuc["modeller"] = {ad: {"hf": MODELLER[ad]["hf"], "ad": MODELLER[ad]["ad"]} for ad in yogun}
    sonuc["tarih"] = time.strftime("%Y-%m-%d")
    # Uygulamaya konacak yoğun model: ölçütlerde en iyi olan (karma sürümüyle)
    puan = lambda k: sonuc["yontemler"][k]["ndcg10"] + sonuc["yontemler"][k]["gunluk_ortalama"]
    secilen = max(yogun, key=lambda ad: max(puan(ad), puan(ad + "+kelime")))
    karma = puan(secilen + "+kelime") >= puan(secilen)
    sonuc["uygulama"] = {"model": secilen, "karma": karma,
                         "karma_agirlik": sonuc["yontemler"][secilen + "+kelime"]["karma_agirlik"] if karma else 1.0,
                         # Uygulama, anlamsal aramayı yalnızca klasik aramadan iyiyse varsayılan yapar
                         "klasikten_iyi": max(puan(secilen), puan(secilen + "+kelime")) > puan("klasik_karma")}
    (a.cikti / "emsal_degerlendirme.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nEn iyi yöntem: {sonuc['en_iyi']}. Uygulamaya konan: {secilen}{' + kelime' if karma else ''}", flush=True)

    if a.deneme:
        return
    if a.proje:   # bilgisayarda: doğrudan uygulamaya kur
        hedef = a.proje / "models" / "emsal_bert"
        if hedef.exists():
            shutil.rmtree(hedef)
    # Paket: model (16 bit), vektörler, ayarlar
    m = MODELLER[secilen]
    mdir = a.cikti / "paket" / "models" / "emsal_bert"
    mdir.mkdir(parents=True, exist_ok=True)
    (model_yukle(m) if a.hizli else kodlayici[secilen]).save(str(mdir / "model"))
    np.save(mdir / "vektor.npy", yogun[secilen][0].astype(np.float16))
    (mdir / "bilgi.json").write_text(json.dumps({
        "anahtar": secilen, "hf": m["hf"], "ad": m["ad"], "sorgu_oneki": m["sorgu"], "uzunluk": m["uzunluk"],
        "karma_agirlik": sonuc["uygulama"]["karma_agirlik"], "klasikten_iyi": sonuc["uygulama"]["klasikten_iyi"],
        "int8": bool(a.hizli),
        "karar_sayisi": len(belgeler),
        "boyut": int(yogun[secilen][0].shape[1]), "tarih": sonuc["tarih"]}, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.proje:
        shutil.copytree(mdir, a.proje / "models" / "emsal_bert")
        shutil.copy(a.cikti / "emsal_degerlendirme.json", a.proje / "results" / "emsal_degerlendirme.json")
        shutil.rmtree(a.cikti / "paket")
        print(f"Kuruldu: {a.proje / 'models' / 'emsal_bert'}. Uygulamayı yeniden başlatın (Baslat.bat).", flush=True)
        return
    zyol = a.cikti / "emsal_bert_sonuc.zip"
    with zipfile.ZipFile(zyol, "w", zipfile.ZIP_STORED) as z:
        for f in (a.cikti / "paket").rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(a.cikti / "paket"))
        z.write(a.cikti / "emsal_degerlendirme.json", "results/emsal_degerlendirme.json")
    print(f"İndirilecek dosya: {zyol} ({zyol.stat().st_size / 1e6:.0f} MB)", flush=True)


if __name__ == "__main__":
    main()
