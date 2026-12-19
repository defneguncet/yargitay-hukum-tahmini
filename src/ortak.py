"""Projede paylaşılan yollar ve sabitler."""
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
HAM_DOSYA = KOK / "data" / "raw" / "yargitay_orneklem.jsonl.gz"
SITE_DOSYALARI = [KOK / "data" / "raw" / f"site_{a}.jsonl.gz" for a in ("kararlar", "kararlar_istinaf")]
ILK_SURUM = KOK / "data" / "ilk_surum"  # birleştirmeden önceki kümeler
ISLENMIS = KOK / "data" / "processed"
MODELLER = KOK / "models"
SONUCLAR = KOK / "results"

SEED = 42
SINIFLAR = ["ONAMA", "BOZMA"]  # 0 = onama, 1 = bozma
BERT_AD = "dbmdz/bert-base-turkish-cased"

AZAMI_UZUNLUK = 384   # varsayılan girdi uzunluğu (parça); modelin kendi değeri config.json içindedir
BAS = 128             # uzun metinlerde baştan alınan parça sayısı; kalanı sondan alınır


def tr_kucult(s):
    """Türkçe'ye uygun küçük harf (I→ı, İ→i)."""
    return s.replace("I", "ı").replace("İ", "i").lower()


def bert_girdisi(tok, metin, uzunluk=AZAMI_UZUNLUK, kucuk=False):
    """Metni parçalara ayırır; uzunsa baş ve son bölümü birleştirir. (kimlikler, konumlar) döndürür."""
    if kucuk:  # yalnızca küçük harf bilen modeller; harf sayısı değişmez, konumlar korunur
        metin = tr_kucult(metin).replace("[mask]", "[MASK]")
    k = tok(metin, add_special_tokens=False, return_offsets_mapping=True, verbose=False)
    ids, konum = k["input_ids"], k["offset_mapping"]
    yer = uzunluk - 2
    if len(ids) > yer:
        son = yer - BAS
        ids, konum = ids[:BAS] + ids[-son:], konum[:BAS] + konum[-son:]
    return [tok.cls_token_id] + ids + [tok.sep_token_id], [(0, 0)] + konum + [(0, 0)]
