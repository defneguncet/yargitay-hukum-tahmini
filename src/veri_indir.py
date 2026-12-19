"""Yargıtay karar arşivinden rastgele bir örneklem indirir.

Kaynak: https://huggingface.co/datasets/altaidevorg/yargitay-karar-data-raw (CC)
Arşiv yaklaşık 14 GB olduğu için tamamı indirilmez; her yılın dosyasından rastgele
konumlarda sabit boyutlu parçalar HTTP Range isteğiyle okunur.
"""
import argparse
import gzip
import json
import random
from concurrent.futures import ThreadPoolExecutor

import requests

from ortak import HAM_DOSYA, SEED

KOK = "https://huggingface.co/datasets/altaidevorg/yargitay-karar-data-raw/resolve/main/"
YILLAR = range(2015, 2024)


def parca_oku(url, bas, boyut):
    for deneme in range(4):
        try:
            r = requests.get(url, headers={"Range": f"bytes={bas}-{bas + boyut - 1}"}, timeout=120)
            if r.status_code == 206:
                return r.content
        except requests.RequestException:
            if deneme == 3:
                raise
    raise RuntimeError(f"Parça okunamadı (HTTP {r.status_code}): {url}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parca", type=int, default=24, help="yıl başına parça sayısı")
    ap.add_argument("--mb", type=float, default=1.25, help="parça boyutu (MB)")
    a = ap.parse_args()
    rng, boyut = random.Random(SEED), int(a.mb * 1e6)
    isler = []
    for yil in YILLAR:
        url = f"{KOK}yargitay_data_{yil}.jsonl"
        r = requests.get(url, headers={"Range": "bytes=0-0"}, timeout=60)
        toplam = int(r.headers["Content-Range"].split("/")[1])
        # Dosyayı eşit dilimlere bölüp her dilimden bir parça al: yıl içine yayılmış örneklem
        dilim = toplam // a.parca
        for i in range(a.parca):
            isler.append((yil, i, url, i * dilim + rng.randrange(max(1, dilim - boyut))))
    HAM_DOSYA.parent.mkdir(parents=True, exist_ok=True)
    gorulen, n = set(), 0
    with ThreadPoolExecutor(6) as ex, gzip.open(HAM_DOSYA, "wt", encoding="utf-8") as f:
        for (yil, i, *_), ham in zip(isler, ex.map(lambda x: parca_oku(x[2], x[3], boyut), isler)):
            for satir in ham.split(b"\n")[1:-1]:  # baştaki ve sondaki yarım kayıtları at
                try:
                    k = json.loads(satir)
                except ValueError:
                    continue
                if k["id"] in gorulen:
                    continue
                gorulen.add(k["id"])
                k["parca"] = f"{yil}-{i}"
                f.write(json.dumps(k, ensure_ascii=False) + "\n")
                n += 1
            print(f"{yil} parça {i + 1}/{a.parca}: toplam {n} karar", flush=True)


if __name__ == "__main__":
    main()
