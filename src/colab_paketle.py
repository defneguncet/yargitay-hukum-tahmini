"""Colab'a yüklenecek paketi üretir: colab/colab_paket.zip"""
import zipfile

from ortak import ISLENMIS, KOK, SONUCLAR

with zipfile.ZipFile(KOK / "colab" / "colab_paket.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for p in [*(KOK / "src").glob("*.py"), *ISLENMIS.glob("*.csv.gz"), *SONUCLAR.glob("*.json"), *SONUCLAR.glob("*.csv")]:
        z.write(p, p.relative_to(KOK).as_posix())
print("Hazır:", KOK / "colab" / "colab_paket.zip")
