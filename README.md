# Türkçe Yargıtay Kararlarında Hüküm Tahmini ve XAI ile Gerekçe Açıklama

Yargıtay kararının yönünü (**onama / bozma**) olay anlatımından tahmin eder, tahmine etki eden söz öbeklerini
SHAP ve LIME ile metin üzerinde renklendirir, en etkili cümleleri gösterir. TF-IDF + Lojistik Regresyon, söz öbeği + Lojistik Regresyon, BERTurk ve BERTurk-Legal karşılaştırılır.

Bu klasör iki projenin **birleşik** sürümüdür: ilk projenin 7.305 kararına, Yargıtay Karar Arama sitesinden
toplanan 5.833 yeni karar eklendi (toplam 13.138).

| Küme | Karar | Yıllar | Kullanım |
|---|---|---|---|
| Eğitim | 7.514 | 2015–2024 | Modeli eğitmek |
| Doğrulama | 1.611 | 2015–2024 | Ayar seçmek |
| Test | 1.611 | 2015–2024 | Genel başarı |
| Gelecek | 2.402 | 2025–2026 | Yeni kararlarda başarı; eğitimde ve ayar seçiminde kullanılmaz |

Bulgular, yöntem ve sınırlar: [docs/RAPOR.md](docs/RAPOR.md)

Proje sonuç raporu (Word): [docs/Proje_Sonuc_Raporu.docx](docs/Proje_Sonuc_Raporu.docx)

## Proje ekibi

Afyon Kocatepe Üniversitesi, Mühendislik Fakültesi, Bilgisayar Mühendisliği Bölümü · Doğal Dil İşleme dersi · Eylül–Aralık 2026  
Danışman: Dr. Öğr. Üyesi Özkan Aslan

İş, projenin üç ana bileşenine göre üç iş paketine bölündü. Her üye kendi paketinin kodundan, testlerinden ve rapordaki ilgili bölümden sorumludur.

| İş paketi | Sorumlu | Rapordaki bölümler |
|---|---|---|
| İP1. Veri, ön işleme ve Türkçe dil işleme | Defne Günce Taşdemir | 3.1–3.4, 3.6, 4.1, 4.5, 4.7, 5.1, 5.3 |
| İP2. Modeller, BERT ve açıklanabilirlik (XAI) | Asya İrem Karademir | 3.5, 3.7, 3.8, 3.9.5, 3.9.7, 4.2–4.4, 5.2, 5.4 |
| İP3. Emsal arama, sunucu ve web arayüzü | İrem Erguvan | 3.9.1–3.9.4, 3.9.6, 3.10, 4.6 |
| Ortak | Tüm ekip | 1, 2, 6, Ekler |

**İP1. Veri, ön işleme ve Türkçe dil işleme** (Defne Günce Taşdemir)
- Metin temizleme, hüküm etiketinin çıkarılması, olgu/gerekçe ayrımı ve sızıntı temizliği
- Arşiv verisinin etiketlenmesi ve tabakalı bölme; site kararlarının eklenmesi ve 2025–2026 gelecek kümesinin üretilmesi; HTTP Range ile örneklem indirme
- Hukuk metinleri için cümle bölücü; Zeyrek ile kök bulma
- NPMI + dinamik programlama ile söz öbeği bölücü; PMI + Cochran–Mantel–Haenszel ile kalıp ifade analizi
- Model karşılaştırma ve hata analizi (bootstrap, McNemar, sadakat testi); veri testleri
- Dosyalar: `onisleme.py`, `veri_hazirla.py`, `veri_birlestir.py`, `veri_indir.py`, `cumle.py`, `kok_bul.py`, `soz_obegi.py`, `kalip_ifadeler.py`, `karsilastir.py`, `analiz.py`, `ortak.py`

**İP2. Modeller, BERT ve açıklanabilirlik (XAI)** (Asya İrem Karademir)
- TF-IDF + LR ve başlangıç modelleri; söz öbeği modeli
- Ana model (hukuki öbekler + daire + yerel mahkeme) ve Platt kalibrasyonu
- BERTurk / BERTurk-Legal ince ayarı (Colab, 3 tohum)
- SHAP/LIME açıklamaları ve cümle düzeyi etki
- Kök kullanmanın başarıya etkisi, sızıntı ve daire etkisi deneyleri
- BERT cümle vektörleriyle anlamsal emsal araması ve değerlendirmesi; ortak değerlendirme ölçütleri ve model testleri
- Dosyalar: `egit_tfidf.py`, `obek.py`, `egit_obek.py`, `hukuki.py`, `egit_hukuki.py`, `egit_bert.py`, `egit_hepsi.py`, `aciklama.py`, `bicimbilim.py`, `sizinti_deneyi.py`, `daire_etkisi.py`, `emsal_bert.py`, `emsal_degerlendir.py`, `degerlendir.py`, `cumle_analizi.py`, `colab_paketle.py`

**İP3. Emsal arama, sunucu ve web arayüzü** (İrem Erguvan)
- 87 bin kararlık emsal havuzu (SQLite); karardan kurallarla bilgi çıkarma (sonuç, kanun maddesi, gerekçe türü)
- Sorgu genişletme sözlüğü; LSA + TF-IDF ile iki aşamalı emsal araması, filtreler ve karşılaştırma özeti; BERT paketinin hazırlanması
- Web sunucusu ve tahmin/açıklama API'si
- "Karar incele" ve "Emsal araştırma" arayüzleri; .udf/.docx/.pdf dosya okuma; kütüphanesiz Word çıktısı
- Sayfa tasarımı, kurulum ve başlatma betikleri
- Dosyalar: `emsal.py`, `emsal_cikar.py`, `emsal_havuz.py`, `emsal_terim.py`, `emsal_bert_hazirla.py`, `sunucu.py`, `dosya.py`, `word.py`, `web/uygulama.js`, `web/emsal.js`, `index.html`, `stil.css`, `Baslat.bat`, `BERT_Vektorle.bat`, `README.md`

**Ortak** (Tüm ekip): Literatür taraması, rapor bölümlerinin birleştirilmesi, entegrasyon testleri, sunum hazırlığı

> Not: Karar metinleri (`data/`) ve eğitilmiş modeller (`models/`) boyut ve paylaşım nedeniyle depoya eklenmemiştir.

## Ekran görüntüleri

**Karar incele:** Olay anlatımından bozma olasılığı; tahmini etkileyen söz öbekleri metin üzerinde renklendirilir (kırmızı bozmaya, mavi onamaya iter).

![Karar incele](docs/ekran/karar_incele.png)

**Kararın dayanağı ve benzer kararlar:** Her öbek çıkarılırsa bozma olasılığının nasıl değiştiği (SHAP) ve olaya en çok benzeyen kararlar.

<img src="docs/ekran/karar_dayanagi.png" width="560" alt="Kararın dayanağı ve benzer kararlar">

**Emsal araştırma:** Gündelik dille anlatılan olay için 87.401 karar arasından emsaller ve karşılaştırma özeti.

![Emsal araştırma](docs/ekran/emsal_arastirma.png)

<img src="docs/ekran/emsal_kararlar.png" width="700" alt="Emsal karar kartları">

**Model sonuçları:** Modellerin test ve 2025–2026 kümelerindeki başarısı ve kalibrasyon tablosu.

<img src="docs/ekran/model_sonuclari.png" width="700" alt="Model sonuçları">

## Arayüzde neler var

**Emsal araştırma** sekmesi:
- Davayı anlatın ya da karar metnini yapıştırın; 87.401 Yargıtay kararı (2015–2026) içinde olaya en çok benzeyen kararlar bulunur.
- Filtreler: daire, hukuk/ceza, yıl aralığı, sonuç, kanun maddesi, dava türü, metinde geçmesi gereken ifade ("haklı neden").
- Karşılaştırma özeti: onama/bozma dağılımı, daireler ve genel bozma oranları, yıllar, bozma gerekçeleri, kanun maddeleri,
  dairenin eğilimi, birbirine benzeyip ters sonuçlanan kararlar.
- Seçilen kararları yan yana karşılaştırma, **Word dosyası** ya da PDF olarak alma; araştırmayı adıyla kaydedip sonra açma.
- Arama yöntemi: klasik (TF-IDF + LSA) ya da, Colab adımı yapıldıysa, anlamsal (BERTurk cümle modeli).

**Karar incele** sekmesi:
- **Dosya yükleme:** UYAP (.udf), Word (.docx), PDF veya metin dosyası; dosyayı metin alanına sürükleyip bırakmak da olur.
- **Daire seçimi:** Dosyayı inceleyecek Yargıtay dairesi; verisi sınırlı daireler işaretlidir.
- **Tahmin:** Kalibre bozma olasılığı ve güven düzeyi (yüksek / orta / belirsiz), karşılaştırma modelleriyle.
- **Dayanaklar:** Söz öbeklerinin, dairenin ve yerel mahkemenin tahmine etkisi (SHAP, LIME veya cümle). Her öbek için "çıkarılırsa bozma olasılığı ne olur" yazar; listedeki öbeğe tıklayınca metindeki yeri gösterilir.
- **Metin alanı:** Temizle, Geri al, kelime sayacı; Ctrl + Enter tahmini başlatır.
- **Benzer kararlar:** Olayı en çok benzeyen 5 karar ve sonuçları.
- **Rapor:** "Raporu yazdır / PDF kaydet" ile tek sayfalık ön değerlendirme raporu.

## Arayüzü açma

`Baslat.bat` dosyasına çift tıklayın; tarayıcı kendiliğinden açılır. Açılan siyah pencere sunucudur,
arayüzü kullanırken kapatmayın. Aynı işi terminalden yapmak için:

```powershell
.\.venv\Scripts\python.exe -X utf8 src\sunucu.py
```

Bu klasörde `.venv` yoksa `Baslat.bat` yandaki `Yargitay*` klasörlerinde bütün paketleri içeren bir sanal ortam arar. Bulamazsa
gerekli paketleri (`requirements-arayuz.txt`, işlemci sürümü) ilk açılışta kendisi kurar; Python 3.11–3.14 yüklü olmalıdır.

Adres: http://127.0.0.1:8000. Terminalde Ctrl+C kopyalamaz, sunucuyu kapatır.

Arayüz BERTurk'ü işlemcide çalıştırır. Sorunsuz bir NVIDIA kartınız varsa komutun sonuna `--ekran-karti` ekleyin.

## Başka bir bilgisayarda kurulum

Python 3.11–3.13 gerekir (yalnızca arayüz için 3.14 de olur). `models/` (büyük), `data/`, `colab/*.zip` ve `results/analiz.json`
(karar metni içerir) git'e dahil edilmez; ya klasörleri kopyalayın ya da aşağıdaki adımlarla yeniden üretin.

```powershell
python -m venv .venv
```
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Deneyleri baştan çalıştırma

`src` altındaki betikler sırayla çalıştırılır (`.\.venv\Scripts\python.exe -X utf8 src\...`):

| Sıra | Betik | İş |
|---|---|---|
| 1 | `veri_indir.py` | Arşivden yaklaşık 270 MB'lık rastgele örneklem indirir |
| 2 | `veri_hazirla.py` | Arşiv kararlarını etiketler, temizler, böler (`data/ilk_surum`) |
| 2b | `veri_birlestir.py` | Site kararlarını ekler, son kümeleri üretir (`data/processed`) |
| 3 | `egit_tfidf.py` | Kontrol modelleri ve TF-IDF + LR |
| 4 | Colab eğitimi (aşağıda) | BERTurk ve BERTurk-Legal, iki girdi, 3'er tohum |
| 5 | `karsilastir.py` | Tohum ortalamaları, farkların güven aralıkları, kalibrasyon |
| 5b | `soz_obegi.py` | Açıklamalarda kullanılan söz öbeği sözlüğünü üretir (yalnızca veri değişirse) |
| 6 | `analiz.py` | Hata analizi, McNemar testi, açıklamaların sadakat testi |
| 7 | `cumle_analizi.py` | Tek bir cümlenin tahmine etkisi |
| 8 | `kok_bul.py`, `bicimbilim.py` | Kelimelerin kökü (`kok_bul.py` yalnızca veri değişirse gerekir, `zeyrek` paketini ister); kök kullanmanın başarıya etkisi |
| 9 | `kalip_ifadeler.py` | Bozma ve onama kararlarında sık geçen kalıplar |
| 9b | `egit_obek.py` | Söz öbeği modeli (karşılaştırma için, arayüzde yok): metni kalıp ifadelere bölüp onlarla tahmin eder (`models/obek_*.joblib`, `results/obek.json`) |
| 9c | `egit_hukuki.py` | Ana model (bitince `analiz.py` yeniden çalıştırılır): hukuki öbekler + daire + yerel mahkeme, kalibre olasılık (`models/hukuki_olgu.joblib`) |
| 9d | `benzer.py` | Benzer kararlar dizini (`models/benzer_olgu.joblib`) |
| 9e | `emsal_havuz.py` | Emsal karar havuzu: bütün ham kararlar, çıkarılan bilgiler, arama dizini (`data/emsal/emsal.sqlite`, `models/emsal_lsa.joblib`; yaklaşık 2 dakika) |
| 9f | `emsal_bert_hazirla.py` → Colab `colab/emsal_bert.ipynb` | Anlamsal arama: kararları BERTurk cümle modeliyle vektörleştirir, klasik aramayla karşılaştırır. Çıkan `emsal_bert_sonuc.zip` proje klasörüne açılır |
| 10 | `daire_etkisi.py` | Sonucu daireden belli olan kararların etkisi |
| 11 | `sizinti_deneyi.py` | Gerekçede kalan sonuç ipuçlarının etkisini ölçer |

### Colab'da BERTurk eğitimi

1. [Google Colab](https://colab.research.google.com)'da **Dosya → Not defteri yükle** ile `colab/yargitay_bert_egitimi.ipynb` dosyasını açın.
2. **Çalışma zamanı → Çalışma zamanı türünü değiştir → T4 GPU** seçin.
3. Hücreleri sırayla çalıştırın; istendiğinde `colab/colab_paket.zip` dosyasını seçin.
4. Bitince Drive'daki `Yargitay/yargitay_sonuc.zip` dosyasını indirip içindeki `models` ve `results` klasörlerini bu klasörün üzerine kopyalayın.

Bağlantı koparsa hücreleri baştan çalıştırmak yeterlidir, biten eğitimler atlanır. Veri veya kod değişirse paketi
`src/colab_paketle.py` ile yenileyin ve Drive'daki `Yargitay` klasörünü silin.

Testler: `.\.venv\Scripts\python.exe -m pytest testler`

## Klasörler

- `src/`: veri, eğitim, açıklama ve sunucu kodu
- `web/`: arayüz (kütüphanesiz HTML, CSS, JavaScript)
- `data/raw/`: ham kararlar (arşiv ve `site_*`)
- `data/processed/`: eğitim, doğrulama, test ve gelecek kümeleri
- `results/`: ölçütler, test tahminleri, eğitim günlükleri
- `testler/`: etiketleme, sızıntı, SHAP, söz öbeği, kalibrasyon, emsal ve cümle bölme testleri

Araç eğitim amaçlıdır, hukuki görüş yerine geçmez.
