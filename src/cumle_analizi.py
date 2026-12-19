"""Tek bir cümle tahmini ne kadar etkiliyor? → results/cumle_analizi.json (genel test, yalnızca olaylar)

En etkili cümlenin etkisi, aynı karardaki cümlelerin ortalama etkisiyle karşılaştırılır. En etkili cümle
aynı ölçümle seçildiği için farkın çıkması beklenir: bu, sadakat kanıtı değil, etkinin ne kadar tek cümlede
toplandığının ölçüsüdür. Uzun cümleler daha etkili olabileceği için cümle uzunlukları da yazılır.
"""
import json

import numpy as np

from aciklama import Modeller, acikla
from degerlendir import yukle
from ortak import SEED, SONUCLAR


def main():
    te, M, sonuc = yukle()["test"], Modeller(), {}
    for ad, n in (("tfidf", len(te)), ("berturk", 100)):
        model, enb, ort, doner, uz_enb, uz_ort, adet = M.al(ad, "olgu"), [], [], [], [], [], []
        for t in te.olgu.sample(n, random_state=SEED):
            g, kat = acikla(model, t, "cumle")
            if len(kat) < 2:
                continue
            p = float(model.olasilik([g])[0][1])
            yon = 1 if p >= 0.5 else -1
            d = np.array([yon * x[2] for x in kat])     # modelin kendi tahminine verdiği olasılıktaki düşüş
            uz = np.array([len(g[b:s].split()) for b, s, _ in kat])
            enb.append(d.max()); ort.append(d.mean()); uz_enb.append(uz[d.argmax()]); uz_ort.append(uz.mean())
            doner.append(max(p, 1 - p) - d.max() < 0.5); adet.append(len(kat))
        sonuc[ad] = {"n": len(enb), "ortanca_cumle": float(np.median(adet)), "en_etkili": float(np.mean(enb)),
                     "ortalama": float(np.mean(ort)), "tahmin_donen": float(np.mean(doner)),
                     "kelime_en_etkili": float(np.mean(uz_enb)), "kelime_ortalama": float(np.mean(uz_ort))}
        print(ad, sonuc[ad], flush=True)
    (SONUCLAR / "cumle_analizi.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
