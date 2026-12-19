"""Ortak değerlendirme: tahminleri kaydeder, ölçütleri hesaplar."""
import json

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support, roc_auc_score

from ortak import ISLENMIS, SONUCLAR

KUMELER = ("egitim", "dogrulama", "test", "gelecek")
TAHMIN_KUMELERI = KUMELER[1:]


def yukle():
    return {a: pd.read_csv(ISLENMIS / f"{a}.csv.gz", dtype={"id": str}) for a in KUMELER}


def olcutler(y, p, esik=0.5):
    t = (p >= esik).astype(int)
    kes, duy, f1, _ = precision_recall_fscore_support(y, t, labels=[0, 1], zero_division=0)
    r = np.random.default_rng(42)
    y = np.asarray(y)
    on = [f1_score(y[i], t[i], average="macro") for i in (r.integers(0, len(y), len(y)) for _ in range(500))]
    return {"makro_f1": f1_score(y, t, average="macro"), "makro_f1_ga": [float(x) for x in np.percentile(on, [2.5, 97.5])],
            "dogruluk": accuracy_score(y, t), "auc": roc_auc_score(y, p),
            "onama": {"kesinlik": kes[0], "duyarlilik": duy[0], "f1": f1[0]},
            "bozma": {"kesinlik": kes[1], "duyarlilik": duy[1], "f1": f1[1]},
            "karisiklik": confusion_matrix(y, t, labels=[0, 1]).tolist(), "n": int(len(y))}


def kaydet(model, girdi, olasiliklar, esik=0.5):
    """Test olasılıklarını ve ölçütleri results/ altına yazar. esik: bozma kararı için olasılık eşiği."""
    SONUCLAR.mkdir(exist_ok=True)
    k = yukle()
    yol = SONUCLAR / "olcutler.json"
    tum = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}
    for kume in TAHMIN_KUMELERI:
        m = olcutler(k[kume].label, olasiliklar[kume], esik)
        m["esik"] = esik
        for alan in ("hukuk", "ceza"):
            i = (k[kume].alan == alan).to_numpy()
            m[f"makro_f1_{alan}"] = f1_score(k[kume].label[i], olasiliklar[kume][i] >= esik, average="macro")
        for kaynak in k[kume].kaynak.unique():
            i = (k[kume].kaynak == kaynak).to_numpy()
            m[f"makro_f1_{kaynak}"] = f1_score(k[kume].label[i], olasiliklar[kume][i] >= esik, average="macro")
        tum.setdefault(girdi, {}).setdefault(model, {})[kume] = m
        pd.DataFrame({"id": k[kume].id, "label": k[kume].label, "p_bozma": olasiliklar[kume]}).to_csv(
            SONUCLAR / f"tahmin_{model}_{girdi}_{kume}.csv", index=False)
        print(f"{model:9s} {girdi:8s} {kume:9s} Makro F1 {m['makro_f1']:.3f}  doğruluk {m['dogruluk']:.3f}  AUC {m['auc']:.3f}  hukuk {m['makro_f1_hukuk']:.3f}  ceza {m['makro_f1_ceza']:.3f}")
    yol.write_text(json.dumps(tum, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
