"""Colab paketi: emsal havuzundaki kararların arama metinlerini ve gereken kodu tek zip dosyasına koyar.

    python src/emsal_bert_hazirla.py   →  colab/emsal_colab_paket.zip

Paketteki metinler.jsonl.gz, havuzla aynı sırada (no) her karar için arama metnini (olay anlatımı ya da kararın başı,
en çok 2.000 karakter) ve değerlendirme için gereken alanları (kaynak, resmi dava türü, daire, maddeler) içerir.
"""
import gzip
import json
import sqlite3
import zipfile
import zlib

from emsal_cikar import bolumler
from emsal_degerlendir import belge_metni
from emsal_havuz import DB
from ortak import KOK

PAKET = KOK / "colab" / "emsal_colab_paket.zip"
KOD = ["emsal_bert.py", "emsal_degerlendir.py", "emsal_terim.py", "ortak.py"]


def main():
    con = sqlite3.connect(DB)
    gecici = KOK / "colab" / "metinler.jsonl.gz"
    n = 0
    with gzip.open(gecici, "wt", encoding="utf-8", compresslevel=6) as f:
        for no, kaynak, dava, daire, alan, madde, metin in con.execute(
                "SELECT no, kaynak, dava_turu, daire, alan, madde_ana, metin FROM kararlar ORDER BY no"):
            assert no == n, "havuz numaraları sıralı olmalı"
            t = zlib.decompress(metin).decode("utf-8")
            f.write(json.dumps({"no": no, "kaynak": kaynak, "dava_turu": dava, "daire": daire, "alan": alan,
                                "madde_ana": json.loads(madde), "metin": belge_metni(t, bolumler(t)[0])}, ensure_ascii=False) + "\n")
            n += 1
    with zipfile.ZipFile(PAKET, "w", zipfile.ZIP_STORED) as z:
        z.write(gecici, "metinler.jsonl.gz")
        for k in KOD:
            z.write(KOK / "src" / k, k)
    gecici.unlink()
    print(f"{n} karar → {PAKET} ({PAKET.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
