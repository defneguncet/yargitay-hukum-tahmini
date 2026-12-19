"""Gerekçe girdisinde kalan sonuç ipuçları test başarısını ne kadar etkiliyor? → results/sizinti_deneyi.json

Temizlikten kaçan kanun yolu maddeleri (CMUK 321, HUMK 428, HMK 370/371) ve metin sonunda kalan
SONUÇ parçası yalnızca test metinlerinden silinir; modeller yeniden eğitilmez.
"""
import json
import re

import numpy as np
from sklearn.metrics import f1_score

from aciklama import Modeller
from degerlendir import yukle
from ortak import SONUCLAR

RE_MADDE = re.compile(r"\b(?:321|428|370|371)\b")
RE_SONUC = re.compile(r"\b(?:SONUÇ|S O N U Ç)\b\s*:?.*$", re.S)
RE_YAN = re.compile(r"(?<=[,;:])|(?<=[a-zçğıöşü)]\.)\s+")


def temizle(olgu, gerekce):
    ek = gerekce[len(olgu):] if gerekce.startswith(olgu) else gerekce
    bas = gerekce[:len(gerekce) - len(ek)]
    ek = RE_SONUC.sub("", ek)
    return bas + "".join(p for p in RE_YAN.split(ek) if p and not RE_MADDE.search(p))


def main():
    te, M = yukle()["test"], Modeller()
    y, eski = te.label.to_numpy(), te.gerekce.tolist()
    yeni = [temizle(o, g) for o, g in zip(te.olgu, eski)]
    madde = np.array([bool(RE_MADDE.search(g[len(o):])) for o, g in zip(te.olgu, eski)])
    degisen = np.array([a != b for a, b in zip(eski, yeni)])
    s = {"madde_kalan": {"onama": int((madde & (y == 0)).sum()), "bozma": int((madde & (y == 1)).sum())},
         "degisen": int(degisen.sum())}
    for m in ("tfidf", "berturk"):
        model, p = M.al(m, "gerekce"), []
        for t in (eski, yeni):
            p.append(np.concatenate([model.olasilik(t[i:i + 32])[:, 1] for i in range(0, len(t), 32)]) >= .5)
        s[m] = {"once": f1_score(y, p[0], average="macro"), "sonra": f1_score(y, p[1], average="macro"),
                "maddesiz_kararlar": f1_score(y[~madde], p[0][~madde], average="macro"), "maddesiz_n": int((~madde).sum())}
        print(m, s[m], flush=True)
    print(s)
    (SONUCLAR / "sizinti_deneyi.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
