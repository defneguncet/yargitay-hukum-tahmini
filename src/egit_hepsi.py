"""Colab'da bütün BERT eğitimlerini sırayla yapar; yarıda kesilirse kaldığı yerden devam eder.

Her eğitimden sonra sonuçlar (ve ilk tohumun modelleri) yedek klasöre, yani Google Drive'a kopyalanır.
Aynı komut yeniden çalıştırılınca biten eğitimler atlanır.

    python -u src/egit_hepsi.py --yedek /content/drive/MyDrive/Yargitay
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from ortak import BERT_AD, KOK, MODELLER, SONUCLAR

LEGAL_AD = "KocLab-Bilkent/BERTurk-Legal"
TUR = {"olgu": 4, "gerekce": 3}
TOHUMLAR = (42, 1, 2)


def isler():
    """(ad, girdi, komut seçenekleri): önemli olanlar önce, tohum tekrarları sonda."""
    for tohum in TOHUMLAR:
        for ad, ek in (("berturk", ["--model", BERT_AD]), ("berturk_legal", ["--model", LEGAL_AD, "--kucuk"])):
            for girdi in TUR:
                yield ad + ("" if tohum == TOHUMLAR[0] else f"_t{tohum}"), girdi, [*ek, "--tohum", str(tohum)]


def ozet():
    o = json.loads((SONUCLAR / "olcutler.json").read_text(encoding="utf-8"))
    print(f"\n{'Makro F1 (tohumların ortalaması ± sapma)':44s}{'doğrulama':>16s}{'test':>16s}{'2025-2026':>16s}")
    for girdi in TUR:
        for m in ("tfidf", "berturk", "berturk_legal"):
            adlar = [x for x in [m, *(f"{m}_t{t}" for t in TOHUMLAR[1:])] if x in o[girdi]]
            if adlar:
                h = []
                for kume in ("dogrulama", "test", "gelecek"):
                    f = [o[girdi][x][kume]["makro_f1"] for x in adlar]
                    h.append(f"{np.mean(f):.3f}" + (f" ± {np.std(f, ddof=1):.3f}" if len(f) > 1 else ""))
                print(f"{girdi + ' / ' + m + f' ({len(adlar)} eğitim)':44s}" + "".join(f"{x:>16s}" for x in h))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yedek", type=Path, required=True)
    ap.add_argument("--uzunluk", type=int, default=512)
    ap.add_argument("--yigin", type=int, default=16)
    ap.add_argument("--yalniz", type=int, default=0, help="yalnızca ilk N eğitimi yap (0 = hepsi)")
    a = ap.parse_args()
    bitti = a.yedek / "bitti"
    bitti.mkdir(parents=True, exist_ok=True)
    if (a.yedek / "results").exists():
        shutil.copytree(a.yedek / "results", SONUCLAR, dirs_exist_ok=True)
    liste = list(isler())[:a.yalniz or None]
    for n, (ad, girdi, secenek) in enumerate(liste, 1):
        isaret = bitti / f"{ad}_{girdi}"
        if isaret.exists():
            print(f"[{n}/{len(liste)}] {ad} {girdi}: daha önce bitmiş, atlandı", flush=True)
            continue
        print(f"\n[{n}/{len(liste)}] {ad} {girdi} eğitiliyor", flush=True)
        bas, yol = time.time(), MODELLER / f"{ad}_{girdi}"
        subprocess.run([sys.executable, "-u", str(KOK / "src" / "egit_bert.py"), "--girdi", girdi, "--ad", ad,
                        "--tur", str(TUR[girdi]), "--donuk", "0", "--uzunluk", str(a.uzunluk), "--yigin", str(a.yigin),
                        "--biriktir", "1", "--lr", "2e-5", *secenek], check=True)
        shutil.copytree(SONUCLAR, a.yedek / "results", dirs_exist_ok=True)
        if "_t" not in ad:
            shutil.copytree(yol, a.yedek / "models" / yol.name, dirs_exist_ok=True)
        shutil.rmtree(yol)  # Colab diski dolmasın; gerekli modeller yedekte
        isaret.touch()
        print(f"{ad} {girdi} bitti: {(time.time() - bas) / 60:.0f} dk", flush=True)
    ozet()


if __name__ == "__main__":
    main()
