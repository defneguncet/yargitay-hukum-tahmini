"""BERTurk ince ayarı.

Varsayılan ayarlar 2 GB'lık ekran kartına göredir (alt katmanlar donuk, kısa girdi).
Colab'daki tam eğitim egit_hepsi.py ile yapılır.

Kullanım: python src/egit_bert.py --girdi olgu
"""
import argparse
import time

import numpy as np
import torch
from sklearn.metrics import f1_score
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

from degerlendir import TAHMIN_KUMELERI, kaydet, yukle
from ortak import AZAMI_UZUNLUK, BERT_AD, MODELLER, SEED, SINIFLAR, bert_girdisi

CIHAZ = "cuda" if torch.cuda.is_available() else "cpu"


def yigin(tok, diziler):
    n = max(map(len, diziler))
    ids = torch.full((len(diziler), n), tok.pad_token_id)
    for i, d in enumerate(diziler):
        ids[i, :len(d)] = torch.tensor(d)
    return {"input_ids": ids.to(CIHAZ), "attention_mask": (ids != tok.pad_token_id).long().to(CIHAZ)}


@torch.no_grad()
def tahmin(model, tok, X, b=16):
    model.eval()
    sira, p = np.argsort([len(x) for x in X]), np.zeros(len(X))
    for i in range(0, len(X), b):
        j = sira[i:i + b]
        with torch.autocast(CIHAZ, dtype=torch.float16, enabled=CIHAZ == "cuda"):
            z = model(**yigin(tok, [X[k] for k in j])).logits
        p[j] = z.float().softmax(-1)[:, 1].cpu().numpy()
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--girdi", default="olgu", choices=["olgu", "gerekce"])
    ap.add_argument("--model", default=BERT_AD)
    ap.add_argument("--ad", default="berturk", help="model ve sonuç dosyalarının adı")
    ap.add_argument("--uzunluk", type=int, default=AZAMI_UZUNLUK, help="girdi uzunluğu (parça, en çok 512)")
    ap.add_argument("--kucuk", action="store_true", help="metni Türkçe kurallarla küçült (küçük harfli modeller)")
    ap.add_argument("--tohum", type=int, default=SEED)
    ap.add_argument("--donuk", type=int, default=6, help="dondurulacak alt katman sayısı")
    ap.add_argument("--tur", type=int, default=4)
    ap.add_argument("--yigin", type=int, default=4)
    ap.add_argument("--biriktir", type=int, default=4)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--deneme", type=int, default=0, help="yalnızca bu kadar adım çalıştır (hız ölçümü)")
    a = ap.parse_args()
    torch.manual_seed(a.tohum)
    rng = np.random.default_rng(a.tohum)

    tok = AutoTokenizer.from_pretrained(a.model, **({"do_lower_case": False, "strip_accents": False} if a.kucuk else {}))
    tok.model_max_length = 512
    model = AutoModelForSequenceClassification.from_pretrained(
        a.model, num_labels=2, id2label=dict(enumerate(SINIFLAR)), label2id={s: i for i, s in enumerate(SINIFLAR)}).to(CIHAZ)
    model.config.azami_uzunluk, model.config.kucuk_harf = a.uzunluk, a.kucuk  # tahmin sırasında aynı girdi hazırlansın
    if a.donuk:
        for modul in [model.bert.embeddings, *model.bert.encoder.layer[:a.donuk]]:
            modul.requires_grad_(False)

    k = yukle()
    X = {ad: [bert_girdisi(tok, t, a.uzunluk, a.kucuk)[0] for t in d[a.girdi]] for ad, d in k.items()}
    y = k["egitim"].label.to_numpy()
    agirlik = torch.tensor(len(y) / (2 * np.bincount(y)), dtype=torch.float32, device=CIHAZ)
    kayip_f = torch.nn.CrossEntropyLoss(weight=agirlik)
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=a.lr, weight_decay=0.01)
    yigin_s = len(y) // a.yigin
    adim_s = yigin_s // a.biriktir * a.tur
    plan = get_linear_schedule_with_warmup(opt, int(0.1 * adim_s), adim_s)
    olcek = torch.amp.GradScaler(CIHAZ, enabled=CIHAZ == "cuda")
    yol, en_iyi = MODELLER / f"{a.ad}_{a.girdi}", 0

    for tur in range(a.tur):
        model.train()
        # Benzer uzunluktakileri aynı yığına koy: daha az dolgu, daha hızlı eğitim
        sira = rng.permutation(len(y))
        sira = np.concatenate([sorted(b, key=lambda i: len(X["egitim"][i])) for b in np.array_split(sira, len(y) // (a.yigin * 25))])
        yiginlar = [sira[i:i + a.yigin] for i in range(0, len(y) - a.yigin + 1, a.yigin)]
        rng.shuffle(yiginlar)
        bas, toplam = time.time(), 0.0
        for n, b in enumerate(yiginlar, 1):
            with torch.autocast(CIHAZ, dtype=torch.float16, enabled=CIHAZ == "cuda"):
                kayip = kayip_f(model(**yigin(tok, [X["egitim"][i] for i in b])).logits.float(),
                                torch.tensor(y[b], device=CIHAZ))
            olcek.scale(kayip / a.biriktir).backward()
            toplam += kayip.item()
            if n % a.biriktir == 0:
                olcek.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                olcek.step(opt)
                olcek.update()
                opt.zero_grad(set_to_none=True)
                plan.step()
            if a.deneme and n == a.deneme:
                s = time.time() - bas
                print(f"{n / s:.2f} yığın/sn, tur başı {len(yiginlar) / n * s / 60:.1f} dk, "
                      f"bellek {torch.cuda.max_memory_allocated() / 1e6:.0f} MB")
                return
            if n % 100 == 0:
                print(f"tur {tur + 1} {n}/{len(yiginlar)} kayıp {toplam / n:.3f} {time.time() - bas:.0f} sn", flush=True)
        f1 = f1_score(k["dogrulama"].label, tahmin(model, tok, X["dogrulama"]) >= 0.5, average="macro")
        print(f"tur {tur + 1} bitti: kayıp {toplam / len(yiginlar):.3f}, doğrulama Makro F1 {f1:.4f}", flush=True)
        if f1 > en_iyi:
            en_iyi = f1
            model.save_pretrained(yol)
            tok.save_pretrained(yol)

    model = AutoModelForSequenceClassification.from_pretrained(yol).to(CIHAZ)
    kaydet(a.ad, a.girdi, {ad: tahmin(model, tok, X[ad]) for ad in TAHMIN_KUMELERI})


if __name__ == "__main__":
    main()
