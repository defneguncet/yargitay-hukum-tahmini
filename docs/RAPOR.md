# Türkçe Yargıtay Kararlarında Hüküm Tahmini ve XAI ile Gerekçe Açıklama

## Özet

Yargıtay'ın yerel mahkeme hükmünü **onayacağı mı bozacağı mı**, karardaki olay anlatımından tahmin edildi. İki kaynaktan alınan 103.647 ham karardan 13.138 etiketli örnek çıkarıldı. TF-IDF + Lojistik Regresyon, BERTurk ve BERTurk-Legal aynı kümelerde karşılaştırıldı. Modeller ayrıca eğitimde kullanılmayan 2025–2026 kararlarında sınandı.

- **Yalnızca olay anlatımıyla modeller arasında anlamlı fark bulunmadı:** Makro F1 TF-IDF'te **0,749**, BERTurk'te **0,750**, BERTurk-Legal'de **0,747**.
- **Gerekçe de verildiğinde BERTurk belirgin biçimde önde:** 0,977'ye karşı 0,936. Gerekçe sonucu büyük ölçüde ele verdiği için bu bir tahmin başarısı değil, üst sınırdır.
- **2025–2026 kararlarında başarı düşüyor.** Olay girdisinde bütün modeller 0,64–0,65 düzeyine iniyor. Gerekçeli girdide BERTurk çok daha dayanıklı: 0,958'e karşı TF-IDF'te 0,856.
- **Hukuk metinleriyle önceden eğitilmiş BERTurk-Legal ek fayda sağlamadı**, yeni kararlarda genel BERTurk'ün gerisinde kaldı.
- **Olaydan tahmin göründüğünden de zor.** Sonucu daireden belli olan kararlar çıkarılınca Makro F1 testte 0,69'a, yeni kararlarda 0,56–0,58'e iniyor.
- **Kelimeleri köke indirmek başarıyı artırmıyor.** Gerekçeli girdide biraz düşürüyor.
- **Büro sürümü (bölüm 8):** Hukuki öbekler, daire ve yerel mahkeme türünü birlikte kullanan, olasılıkları kalibre edilmiş ana model testte 0,746, 2025–2026'da 0,648 alıyor; TF-IDF'ten anlamlı farkı yok, ama dayanakları hukuki ifadelerle gösteriyor ve olasılıkları yorumlanabilir.
- **Emsal araştırma (bölüm 9):** 87.401 Yargıtay kararından oluşan bir havuzda olaya en çok benzeyen kararları bulur; sonuç, daire, yıl, bozma gerekçesi ve kanun maddelerine göre karşılaştırır, seçilen kararları Word dosyası olarak verir.
- **Söz öbekleriyle tahmin kelimelerle tahminden iyi değil.** Metni kalıp ifadelere bölen model olay girdisinde testte aynı düzeyde (0,747'ye karşı 0,749), 2025–2026'da ve gerekçeli girdide anlamlı biçimde geride. Bu yüzden tahmin modelleri değiştirilmedi, söz öbekleri açıklamada kullanıldı: katkı tek kelimeye değil "davanın kabulüne karar verilmiştir" gibi bütün bir ifadeye veriliyor.
- **Eski kararların olay anlatımındaki kalıplar yeni kararlarda yön göstermiyor.** Testte %97–99'u aynı yönde, 2025–2026'da %51–56'sı.
- Yalnızca metnin uzunluğuna ve daireye bakan kontrol modeli 0,683 alıyor. Başarının önemli bir kısmı hukuki içerikten değil, kararların yazılış biçiminden geliyor.

## 1. Problem

| | |
|---|---|
| **Girdi** | Kararın olay bölümü: taraf iddiaları, suç veya dava türü, yerel mahkeme kararı, temyiz eden |
| **Çıktı** | ONAMA veya BOZMA, olasılık ve tahmini etkileyen söz öbeklerinin renkli gösterimi |
| **Sınıflandırma türü** | İki sınıflı metin sınıflandırma |
| **Kapsam dışı** | Kısmi onama/bozma, düzeltilerek onama, karar düzeltme, kanun yararına bozma |

İki ayrı girdi denendi:

1. **Yalnızca olaylar:** Asıl görev. Yargıtay'ın değerlendirmesi başlamadan önceki metin.
2. **Olaylar ve gerekçe:** Hüküm fıkrası ve sonucu doğrudan söyleyen ifadeler silinmiş tam metin. Üst sınırı görmek için kullanıldı.

## 2. Veri

### Kaynaklar

| Kaynak | Ham karar | Yıllar | Kullanılan |
|---|---|---|---|
| Hugging Face arşivi (`altaidevorg/yargitay-karar-data-raw`) | 89.647 | 2015–2023 | 7.305 |
| Yargıtay Karar Arama sitesi | 14.000 | 2018–2026 | 5.833 |

Öneride LEXTREME'in Türkçe alt kümesi düşünülmüştü. Bu alt küme Yargıtay değil **Anayasa Mahkemesi** kararlarından oluşuyor ve etiketleri "ihlal / ihlal yok". Onama/bozma etiketi içermediği için kullanılmadı.

### Etiketleme

Etiket, hüküm fıkrasındaki "ONANMASINA" ve "BOZULMASINA" ifadelerinden kuralla çıkarıldı. İki yolla denetlendi:

- Siteden gelen kararların **resmi karar türü** de biliniyor. Kuralın etiket verdiği 10.329 site kararının 10.316'sında sonuç resmi türle aynı (%99,9). Çelişen 13 karar atıldı.
- Arşivden rastgele seçilen 40 etiket hüküm cümlesiyle karşılaştırıldı, 40'ı da tutuyordu. Bu kontrolü bir hukukçu yapmadı.

### Elenen kararlar

| Neden | Karar |
|---|---|
| Olay anlatımı yok, yalnızca usul kalıbı var | 43.985 |
| Onama/bozma hükmü yok | 25.975 |
| Kısmi onama/bozma | 9.542 |
| Karar düzeltme | 4.976 |
| Düzeltilerek onama | 2.829 |
| Yakın tekrar (seri dava) | 1.386 |
| Kanun yararına bozma | 1.046 |
| Olay metni çok kısa | 709 |
| İki kaynakta da bulunan karar | 48 |
| Etiketi resmi türle çelişen | 13 |
| **Kalan** | **13.138** |

### Kümeler

| Küme | Karar | Onama | Bozma | Ceza dairesi | Yıllar | Ortanca kelime |
|---|---|---|---|---|---|---|
| Eğitim | 7.514 | 2.858 | 4.656 | 2.071 | 2015–2024 | 192 |
| Doğrulama | 1.611 | 613 | 998 | 444 | 2015–2024 | 198 |
| Test | 1.611 | 613 | 998 | 444 | 2015–2024 | 198 |
| Gelecek | 2.402 | 923 | 1.479 | 1.425 | 2025–2026 | 225 |

Gelecek kümesi model eğitiminde ve ayar seçiminde kullanılmadı.

## 3. Sızıntıyı önleme

Karar metni sonucu da içerdiği için bu görevde en büyük tehlike, modelin cevabı metinden okumasıdır. Alınan önlemler:

- Olay bölümü, Yargıtay'ın değerlendirmesinin başladığı yerde kesildi.
- Gerekçeli girdide hüküm fıkrası ve "temyiz itirazlarının reddiyle" gibi ifadeler silindi.
- İlk denemede model "olay anlatımı var mı, yok mu" ayrımını öğrenmişti, çünkü onama kararlarının çoğu kısa bir kalıptı. Bu yüzden her iki sınıfta da gerçek olay anlatımı şart koşuldu.
- SHAP incelemesinde "Davacı İsteminin Özeti" gibi daireye özgü başlıkların belirleyici olduğu görüldü, bu başlıklar kaldırıldı.
- Tarih, dosya numarası, tutar ve kimlik numaraları genel simgelerle değiştirildi.
- TF-IDF kosinüs benzerliği 0,90'ı aşan kararlardan yalnızca biri tutuldu. İki kaynakta da bulunan kararlar daire, esas ve karar numarasıyla eşleştirilip teke indirildi.

**Kalan sızıntı:** Gerekçeli girdide bazı kanun yolu maddeleri (CMUK 321, HUMK 428, HMK 371) kalıyor. Testteki 998 bozma kararının 127'sinde, 613 onama kararının 1'inde geçiyorlar. Bu ifadeler ve metin sonundaki "SONUÇ" parçaları test metinlerinden silinip modeller yeniden denendi:

| Olaylar ve gerekçe, Makro F1 | Önce | İpuçları silinince |
|---|---|---|
| TF-IDF + LR | 0,936 | 0,927 |
| BERTurk | 0,979 | 0,968 |

Etki küçük ve sıralamayı değiştirmiyor.

Cümle açıklaması eklenince ikinci bir iz daha bulundu: gerekçeli metnin sonunda "Dosya içeriğine," gibi yarım kalmış kalıplar kalabiliyor. Genel testte 163 kararda var, 162'si onama. Yalnızca bu kalıplar test metinlerinden silinince Makro F1 TF-IDF'te 0,936'dan 0,916'ya, BERTurk'te 0,979'dan 0,974'e iniyor. Olay girdisinde kalıp 4 kararda var ve silinmesi sonucu değiştirmiyor. Modeller bu kalıplar temizlenerek yeniden eğitilmedi; gerekçeli sonuçlar bu yüzden biraz iyimserdir.

## 4. Modeller

| Model | Açıklama |
|---|---|
| Çoğunluk sınıfı | Her karara BOZMA der |
| Uzunluk ve daire | Metni okumaz; yalnızca uzunluğa ve daireye bakan lojistik regresyon |
| **TF-IDF + LR** | Bir ve iki kelimelik öbekler, sınıf ağırlıklı lojistik regresyon; C doğrulama kümesinde seçildi |
| **Hukuki öbek + daire** | Süzülmüş hukuki öbekler + daire + yerel mahkeme türü, kalibre olasılık; arayüzün ana modeli (bölüm 8) |
| **Söz öbeği + LR** | Metin PMI ile seçilmiş 2–5 kelimelik kalıp ifadelere bölünür; öbeğe girmeyen kelimeler tek kalır (bölüm 7) |
| **BERTurk** | `dbmdz/bert-base-turkish-cased` ince ayarı |
| **BERTurk-Legal** | `KocLab-Bilkent/BERTurk-Legal` ince ayarı; hukuk metinleriyle önceden eğitilmiş |

BERT modelleri Google Colab'da (T4 ekran kartı) eğitildi: en çok 512 parça (baştan 128, kalanı sondan), bütün katmanlar açık, yığın 16, öğrenme oranı 2e-5. Olay girdisinde 4, gerekçeli girdide 3 tur eğitildi; doğrulama Makro F1 değeri en yüksek olan tur seçildi. Her eğitim **üç farklı tohumla** tekrarlandı.

BERTurk-Legal yalnızca küçük harf bilen bir modeldir. Varsayılan tokenleştiricisi Türkçe harfleri bozuyor ("türü" → "turu"). Bu yüzden metin Türkçe kurallarla küçültüldü ve aksan silme kapatıldı. Modelin ön eğitiminde hangi ayarın kullanıldığı bilinmiyor.

## 5. Sonuçlar

Ana ölçüt Makro F1'dir, çünkü sınıflar dengesizdir (%62 bozma) ve iki sınıf eşit önemdedir.

### Ana sonuç

BERT satırlarında üç eğitimin ortalaması ± standart sapması vardır.

| Makro F1 | Genel test | 2025–2026 |
|---|---|---|
| **Yalnızca olaylar** | | |
| Çoğunluk sınıfı | 0,383 | 0,381 |
| Uzunluk ve daire | 0,683 | 0,598 |
| TF-IDF + LR | 0,749 | 0,653 |
| BERTurk | 0,750 ± 0,005 | 0,655 ± 0,016 |
| BERTurk-Legal | 0,747 ± 0,006 | 0,636 ± 0,011 |
| **Olaylar ve gerekçe** | | |
| Uzunluk ve daire | 0,744 | 0,723 |
| TF-IDF + LR | 0,936 | 0,856 |
| BERTurk | 0,977 ± 0,002 | **0,958** ± 0,005 |
| BERTurk-Legal | **0,978** ± 0,001 | 0,935 ± 0,006 |

### Farklar anlamlı mı?

Ortalama Makro F1 farkı ve %95 bootstrap güven aralığı. Aralık sıfırı içeriyorsa fark anlamlı sayılmadı.

| Fark | Genel test | 2025–2026 |
|---|---|---|
| **Yalnızca olaylar** | | |
| BERTurk − TF-IDF | +0,001 (−0,017; +0,019) | +0,001 (−0,015; +0,017) |
| BERTurk-Legal − BERTurk | −0,003 (−0,015; +0,009) | **−0,019** (−0,032; −0,006) |
| **Olaylar ve gerekçe** | | |
| BERTurk − TF-IDF | **+0,042** (+0,030; +0,054) | **+0,103** (+0,088; +0,118) |
| BERTurk-Legal − BERTurk | +0,001 (−0,004; +0,006) | **−0,023** (−0,031; −0,015) |

İlk tohumla yapılan McNemar testi genel testte aynı sonucu veriyor: BERTurk ile TF-IDF arasında olay girdisinde p = 0,649, gerekçeli girdide p < 0,001.

### Genel test ayrıntıları (ilk tohum)

| Yalnızca olaylar | Makro F1 | %95 güven aralığı | Doğruluk | AUC | Onama F1 | Bozma F1 | Hukuk | Ceza |
|---|---|---|---|---|---|---|---|---|
| Uzunluk ve daire | 0,683 | 0,658–0,704 | 0,683 | 0,774 | 0,677 | 0,689 | 0,733 | 0,476 |
| TF-IDF + LR | 0,749 | 0,727–0,770 | 0,756 | 0,841 | 0,707 | 0,791 | 0,756 | 0,707 |
| BERTurk | 0,748 | 0,725–0,769 | 0,751 | 0,844 | 0,719 | 0,776 | 0,761 | 0,687 |
| BERTurk-Legal | 0,746 | 0,725–0,766 | 0,749 | 0,846 | 0,718 | 0,774 | 0,764 | 0,682 |

| Olaylar ve gerekçe | Makro F1 | %95 güven aralığı | Doğruluk | AUC | Onama F1 | Bozma F1 | Hukuk | Ceza |
|---|---|---|---|---|---|---|---|---|
| Uzunluk ve daire | 0,744 | 0,723–0,763 | 0,746 | 0,842 | 0,719 | 0,768 | 0,818 | 0,508 |
| TF-IDF + LR | 0,936 | 0,921–0,949 | 0,939 | 0,985 | 0,920 | 0,951 | 0,937 | 0,928 |
| BERTurk | 0,979 | 0,972–0,986 | 0,980 | 0,995 | 0,974 | 0,984 | 0,984 | 0,966 |
| BERTurk-Legal | 0,980 | 0,973–0,986 | 0,981 | 0,996 | 0,975 | 0,985 | 0,981 | 0,975 |

Hukuk ve Ceza sütunları o alandaki test kararlarının Makro F1 değeridir.

### Sonucu daireden belli olan kararlar

Bazı hukuk dairelerinde kullanılan kararların %90'dan fazlası bozma. Bu dairelerin onamalarının çoğu olay anlatımı içermeyen kısa kalıplar olduğu için elendi, geriye bozmalar kaldı. Örneğin 5, 6, 7, 9 ve 10. Hukuk Dairelerinin 2025–2026 kararlarında ham veride 693 bozma ve 693 onama vardı; elemeden sonra 530 bozma ve yalnızca 4 onama kaldı. Böyle kararlarda daireyi tanımak doğru cevap için yetiyor. Testte 337, 2025–2026'da 534 karar bu durumda. Çıkarılınca sonuçlar düşüyor (yalnızca olaylar, Makro F1, ilk tohum):

| Model | Test, hepsi | Test, kalanlar | 2025–2026, hepsi | 2025–2026, kalanlar |
|---|---|---|---|---|
| Uzunluk ve daire | 0,683 | 0,578 | 0,598 | 0,496 |
| TF-IDF + LR | 0,749 | 0,695 | 0,653 | 0,580 |
| BERTurk | 0,748 | 0,686 | 0,645 | 0,556 |
| BERTurk-Legal | 0,746 | 0,685 | 0,644 | 0,582 |

Yani olaylardan tahminin gerçek gücü ana tablodakinden düşüktür: içeriğe bakmak gereken kararlarda testte 0,69, yeni kararlarda 0,56–0,58. Yazı tura yaklaşık 0,50 verir. Gerekçeli girdide BERTurk bu kararlar çıkınca da 0,976 ve 0,957'de kalıyor.

### Yorum

**Olay girdisinde neden fark yok?** İlk sürümde BERTurk küçük bir ekran kartında, yarısı donuk ve 384 parçayla eğitilmişti; geride kalmasının nedeni bu olabilirdi. Bu sürümde bütün katmanlar açık, girdi daha uzun ve veri daha çok, ama sonuç aynı. Daha olası açıklama, sonucu belirleyen hukuki tartışmanın olay bölümünde bulunmaması. Gerekçe eklenince BERTurk'ün öne geçmesi de bununla uyumlu.

**Yeni kararlarda neden düşüş var?** Gelecek kümesinde ceza kararı oranı daha yüksek (%59'a karşı %28), ancak düşüş yalnızca bundan değil: BERTurk'ün olay girdisindeki Makro F1 değeri hukukta 0,761'den 0,683'e, cezada 0,687'den 0,554'e iniyor (ilk tohum). Kalıp ifade incelemesi (bölüm 7) olası bir neden gösteriyor: eski kararlardan öğrenilen ifadeler yeni kararlarda yön bilgisini büyük ölçüde yitiriyor.

## 6. Açıklanabilirlik

Hukukçular tek kelimeye değil söz öbeğine bakar: "reddine" tek başına az şey söyler, "istinaf başvurusunun esastan reddine karar verilmiş" ise bir usul aşamasını anlatır. Bu yüzden açıklamanın birimi kelime değil **söz öbeğidir**.

### Metni söz öbeklerine bölme

Her kelime tam olarak bir öbeğe düşer (en çok 6 kelime). Sınırlar iki bilgiyle seçilir ve en yüksek puanlı bölme dinamik programlamayla bulunur (`src/soz_obegi.py`):

- **Kalıplaşma:** İki kelimenin eğitim kararlarında yan yana gelme gücü (NPMI) ve öbeğin bütün olarak en az 15 kez geçmesi. Onama/bozma etiketi kullanılmaz.
- **Türkçenin öbek düzeni:** İlgeç önündeki kelimeye bağlanır ("vekili tarafından"), tamlayan sonraki isimden kolay ayrılmaz, yüklem öbeği kapatır, madde numarası maddeden ayrılmaz. Noktalama her zaman sınırdır.

Test kararlarında ortanca 67 öbek var; öbekler ortalama 2,9 kelime, %8'i tek kelime ("Davacı", "Mahkemece"). Örnek: *istinaf başvurusunun esastan reddine karar verilmiş | ve iş bu karar | davalı vekili tarafından temyiz edilmiştir*. Bölücünün doğruluğu elle işaretlenmiş bir kümede ölçülmedi; bazı sınırlar hatalıdır ("dava konusu | taşınmazın Devletin hüküm").

### Yöntemler

- **SHAP:** TF-IDF için kesin doğrusal çözüm; öbeğin katkısı içindeki kelimelerin katkılarının toplamıdır. BERTurk için bölümleme (partition) yöntemi doğrudan öbekler üzerinde çalışır: bir öbek ya bütünüyle görünür ya da bütünüyle gizlenir.
- **LIME:** Öbekleri rastgele gizleyip tahminin değişimine bakar.
- **Ana modelde (bölüm 8):** Model metni kendi kalıplarına böler ve öbeğe girmeyen kelimeleri tek tek sayar. Olduğu gibi gösterilirse en etkili beş dayanağın %59'u tek kelime oluyordu (100 test kararı). Bu yüzden her kalıbın SHAP katkısı kelimelerine eşit paylaştırılıp söz öbeği içinde toplanır; tek kelime oranı %3'e iner, toplam katkı değişmez. Öbek sınırları modelin kendi kalıplarıyla birebir örtüşmez, yani dağıtım kısmen bir gösterim tercihidir. Daire ve yerel mahkemenin katkısı ayrıca yazılır.
- **Cümle çıkarma:** Cümleleri tek tek çıkarıp bozma olasılığının ne kadar değiştiğine bakar.

Arayüzde mavi yerler onamaya, kırmızı yerler bozmaya iter. Listedeki her öbeğin yanında, o öbek metinden çıkarılınca bozma olasılığının ne olacağı yazar.

**Söz öbeği açıklamalarının sadakat testi (yalnızca olaylar):** En etkili 5 öbek silinince modelin kendi tahminine verdiği olasılık ne kadar düşüyor? Karşılaştırmalarda en az aynı sayıda kelime (karar başına ortalama 17–20) silindi.

| Model, yöntem | En etkili 5 öbek | Rastgele öbekler | Aynı sayıda tek tek kelime | Karar sayısı |
|---|---|---|---|---|
| **Hukuki öbek + daire (ana model), SHAP** | 13,9 puan | 2,6 puan | 25,2 puan | 100 |
| **Hukuki öbek + daire (ana model), LIME** | 19,8 puan | 2,0 puan | 33,2 puan | 100 |
| TF-IDF, SHAP | 17,6 puan | 1,8 puan | 32,2 puan | 100 |
| TF-IDF, LIME | 17,8 puan | 1,7 puan | 31,6 puan | 100 |
| BERTurk, SHAP | 28,1 puan | 10,9 puan | ölçülmedi | 10 |

- İşaretlenen öbekler modeller tarafından gerçekten kullanılıyor: rastgele öbeklerden çok daha etkililer.
- **Öbeğe geçmenin bir bedeli var.** Aynı sayıda kelime metnin her yerinden tek tek seçilebildiğinde düşüş daha büyük, çünkü öbeğin içinde etkisiz kelimeler de bulunuyor. Öbek açıklaması okunabilirlik için bir miktar keskinlikten vazgeçer.
- BERTurk satırı 10 kararla sınırlı ve BERTurk için LIME öbek düzeyinde ölçülmedi. `analiz.py` ikisini de 20 kararla hesaplar.

Bu test açıklamanın **modele** sadık olduğunu gösterir, **hukuken doğru** olduğunu değil. TF-IDF'in genel olarak en çok baktığı öbekler arasında "davacı idare vekilince temyiz edilmiştir" ve "verilen karara karşı" (onama), "davanın reddini dilemiştir" ve "kıdem ve ihbar tazminatı ile" (bozma) var. Bunların çoğu hukuki gerekçe değil, dava türü ve yazım kalıbıdır.

### Cümle düzeyinde açıklama

Yargıtay metinlerinde her nokta cümle sonu değildir ("54/4. maddesi", "Av. A.B.", "...'ün"). Bu yüzden hukuk metnine özgü kurallarla çalışan bir cümle bölücü kullanıldı (proje ortağının yargitay-xai çalışmasından alındı). Olay metinlerinde ortanca cümle sayısı 6'dır.

Arayüz en etkili cümleleri "Çıkarılırsa bozma olasılığı %28 yerine %35 olur" biçiminde gösterir.

| Yalnızca olaylar, genel test | TF-IDF | BERTurk |
|---|---|---|
| En etkili cümle çıkarılınca modelin kendi tahminine verdiği olasılıktaki düşüş | 11,3 puan | 21,7 puan |
| Aynı karardaki cümlelerin ortalama etkisi | 1,8 puan | 3,9 puan |
| Tek cümle çıkarılınca tahmini dönen kararlar | %27 | %34 |
| En etkili cümlenin / ortalama cümlenin uzunluğu | 63 / 39 kelime | 54 / 37 kelime |
| Karar sayısı | 1.605 | 100 |

En etkili cümle aynı ölçümle seçildiği için ortalamadan yüksek çıkması beklenir; bu tablo bir sadakat kanıtı değildir. Asıl gösterdiği, tahminlerin kırılganlığıdır: kararların dörtte biri ile üçte birinde tek bir cümlenin çıkarılması sonucu değiştiriyor. En etkili cümleler ortalamadan uzun olduğu için etkinin bir kısmı uzunluktan gelebilir.

## 7. Dil incelemesi

### Kelimeleri köke indirmek işe yarıyor mu?

Türkçede bir kelime ek alarak çok sayıda biçime girer: "karar, kararın, kararına, kararından…" TF-IDF bunların her birini ayrı kelime sayar. Kökte birleştirmenin yardımcı olup olmadığı, aynı modeli metnin altı farklı yazılışıyla eğiterek ölçüldü. Kökler Zeyrek ile bulundu. Türkçede olumsuzluk ek olduğu için ("görülmüştür / görülmemiştir") düz kök onu siler; bu yüzden olumsuzluğu koruyan bir yazılış da denendi.

Makro F1; parantez içinde kelimenin kendisine göre farkın %95 güven aralığı:

| Yazılış | Örnek | Farklı birim | Genel test | 2025–2026 |
|---|---|---|---|---|
| **Yalnızca olaylar** | | | | |
| Kelimenin kendisi | görülmemiştir | 53.699 | 0,749 | 0,653 |
| İlk 5 harf | görül | 13.016 | 0,756 (−0,005; +0,019) | 0,655 (−0,012; +0,015) |
| Kök | görmek | 13.119 | 0,746 (−0,015; +0,009) | 0,649 (−0,017; +0,009) |
| Kök + olumsuzluk | görmek_DEĞİL | 13.647 | 0,745 (−0,018; +0,011) | 0,644 (−0,023; +0,005) |
| BERTurk parçaları | – | 20.284 | 0,749 (−0,011; +0,011) | 0,650 (−0,015; +0,009) |
| 3–5 harflik gruplar | – | – | 0,737 (−0,028; +0,004) | 0,620 (−0,050; −0,016) |
| **Olaylar ve gerekçe** | | | | |
| Kelimenin kendisi | görülmemiştir | 69.175 | 0,936 | 0,856 |
| İlk 5 harf | görül | 15.204 | 0,925 (−0,018; −0,003) | 0,846 (−0,019; −0,0002) |
| Kök | görmek | 16.052 | 0,926 (−0,018; −0,002) | 0,848 (−0,017; +0,002) |
| Kök + olumsuzluk | görmek_DEĞİL | 16.650 | 0,929 (−0,016; +0,001) | 0,840 (−0,026; −0,006) |
| BERTurk parçaları | – | 21.939 | 0,931 (−0,011; +0,001) | 0,867 (+0,003; +0,020) |
| 3–5 harflik gruplar | – | – | 0,912 (−0,034; −0,012) | 0,832 (−0,036; −0,012) |

- **Kök kullanmak başarıyı artırmıyor.** Farklı birim sayısı yaklaşık dörtte bire iniyor, ama olay girdisinde anlamlı fark yok. Gerekçeli girdide kök testte yaklaşık 0,01 geride.
- **Olumsuzluğu korumak farkı kapatmıyor.** Düz köke göre belirgin bir kazanç görülmedi.
- **BERTurk parçaları yeni kararlarda gerekçeli girdide biraz önde** (0,867'ye karşı 0,856). Testte böyle bir üstünlük yok.
- Olası neden: hukuk dili kalıplaşmıştır ve ekler bilgi taşır. "Karar verilmesi" bozma gerekçelerinde daha sık geçer ("... karar verilmesi gerekirken"); kökte "karar verilmiştir" ile aynı olur ve bu ayrım kaybolur. Bu açıklama ayrıca sınanmadı.

**Az veri olsaydı?** Kökün asıl yararı az veride beklenir. Rastgele seçilmiş daha küçük eğitim kümeleriyle beş denemenin test ortalaması:

| Girdi, eğitim boyutu | Kelime | İlk 5 harf | Kök | Kök + olumsuzluk |
|---|---|---|---|---|
| Olaylar, 250 karar | 0,676 | 0,677 | 0,679 | 0,680 |
| Olaylar, 500 karar | 0,707 | 0,708 | 0,709 | 0,705 |
| Olaylar, 1.000 karar | 0,721 | 0,722 | 0,724 | 0,723 |
| Olaylar, 2.000 karar | 0,734 | 0,734 | 0,735 | 0,729 |
| Olaylar, 4.000 karar | 0,747 | 0,747 | 0,748 | 0,739 |
| Olaylar ve gerekçe, 250 karar | 0,839 | 0,828 | 0,830 | 0,830 |
| Olaylar ve gerekçe, 500 karar | 0,866 | 0,856 | 0,858 | 0,859 |
| Olaylar ve gerekçe, 1.000 karar | 0,885 | 0,879 | 0,878 | 0,880 |
| Olaylar ve gerekçe, 2.000 karar | 0,907 | 0,900 | 0,897 | 0,899 |
| Olaylar ve gerekçe, 4.000 karar | 0,927 | 0,917 | 0,918 | 0,919 |

Olaylarda kökün kazancı en çok 0,003 ve deneme farklarının içinde kalıyor. Gerekçeli girdide kelimenin kendisi her boyutta önde. Bu sonuç, kelimeleri olduğu gibi kullanma kararını destekliyor.

### Kalıp ifadeler

Eğitim kararlarında, kelimeleri tesadüften çok daha sık yan yana gelen (PMI ≥ 3) iki–beş kelimelik öbekler çıkarıldı. Sonra her birinin bozma veya onamayla ilişkisi **aynı daire içinde** ölçüldü (Cochran–Mantel–Haenszel testi). Daire sabit tutulmazsa "iş sözleşmesi" gibi ifadeler yalnızca dava türünü gösterirdi. Binlerce ifade denendiği için eşik sıkı tutuldu (|z| > 4). "Beklenen", ifadenin geçtiği dairelerin genel bozma oranıdır.

| İfade | Geçtiği eğitim kararı | Bozulan | Beklenen | Testte bozulan | Testte beklenen |
|---|---|---|---|---|---|
| **Yalnızca olaylar, bozma yönünde** | | | | | |
| vekili temyiz dilekçesinde | 321 | %88 | %68 | %90 | %69 |
| vekili istinaf dilekçesinde özetle | 124 | %98 | %62 | %95 | %67 |
| kararı ile davanın kabulüne | 84 | %96 | %65 | %100 | %60 |
| hatalı olduğunu | 219 | %93 | %76 | %89 | %79 |
| **Yalnızca olaylar, onama yönünde** | | | | | |
| karara karşı | 477 | %34 | %56 | %37 | %60 |
| yapılan istinaf başvurusunun | 185 | %21 | %52 | %21 | %59 |
| esastan reddine karar verilmiş | 210 | %30 | %54 | %31 | %55 |
| idare vekilince temyiz edilmiştir | 141 | %27 | %51 | %24 | %57 |
| **Olaylar ve gerekçe, bozma yönünde** | | | | | |
| somut olayda | 1446 | %90 | %75 | %93 | %78 |
| hal böyle olunca | 395 | %98 | %72 | %99 | %72 |
| yazılı şekilde | 722 | %84 | %64 | %82 | %68 |
| olup olmadığı | 821 | %90 | %74 | %95 | %73 |
| verilmesi gerekirken | 783 | %88 | %70 | %86 | %72 |
| **Olaylar ve gerekçe, onama yönünde** | | | | | |
| ileri sürülen iddia ve savunmaların | 694 | %13 | %47 | %11 | %46 |
| yaptırımların doğru biçimde belirlendiği | 301 | %4 | %49 | %2 | %48 |
| eylemin sanık tarafından gerçekleştirildiğinin saptandığı | 351 | %14 | %47 | %13 | %46 |
| doğru olarak nitelendirildiği | 132 | %4 | %54 | %0 | %57 |

Gerekçede bozma, "somut olayda" ve "hal böyle olunca" gibi olaya özgü tartışma diliyle; onama ise "doğru olarak nitelendirildiği" gibi değişmeyen onay cümleleriyle geliyor. Bu ifadeler sonucun nedeni değil, yazılış biçimidir. Gerekçeli girdinin neden bu kadar kolay olduğunu da gösterirler.

**Kalıplar yeni kararlarda geçerli mi?** Eğitimde belirgin bulunan kalıpların kaçının başka kararlarda da aynı yönü gösterdiğine bakıldı (kümede en az 20 kez geçenler):

| Kalıplar | Test: aynı yönde | 2025–2026: aynı yönde |
|---|---|---|
| Yalnızca olaylar, bozma kalıpları | %97 (114 kalıp) | %56 (54 kalıp) |
| Yalnızca olaylar, onama kalıpları | %99 (169 kalıp) | %51 (75 kalıp) |
| Olaylar ve gerekçe, bozma kalıpları | %99 (758 kalıp) | %87 (460 kalıp) |
| Olaylar ve gerekçe, onama kalıpları | %99,7 (377 kalıp) | %85 (344 kalıp) |

Olay metnindeki kalıplar 2025–2026'da yazı turaya yakın (%50) bilgi taşıyor. Gerekçe kalıpları ise büyük ölçüde geçerli. Bu, olay girdisinde başarının neden düştüğüyle uyumludur. Kalıplar birbiriyle örtüştüğü için sayılar bağımsız gözlem sayılmamalıdır.

### Söz öbekleriyle tahmin

Yukarıdaki kalıplar yalnızca sayılıyordu. Bu deneyde modelin kendisi kelimeler yerine söz öbeklerini okur (`src/obek.py`, `src/egit_obek.py`):

1. **Öbek sözlüğü** yalnızca eğitim kümesinden öğrenilir: 2–5 kelimelik, en az belirli sayıda kararda geçen, kelimeleri tesadüften çok daha sık yan yana gelen (PMI eşiği) ve "ve, ile, için" gibi durak kelimeleriyle başlayıp bitmeyen ifadeler.
2. **Metin soldan sağa öbeklere bölünür.** Her konumda sözlükteki en uzun öbek alınır, öbeğe girmeyen kelime tek kalır. Noktalama, rakam, satır sonu ve TARİH/DOSYANO/TUTAR simgeleri öbeği keser. Örnek: "davalı vekili tarafından temyiz edilmiştir" tek birim olur.
3. **Aynı TF-IDF + LR** bu birimlerle eğitilir. Sözlüğün eşikleri (en az 10/20/50 karar, PMI ≥ 2/3/4) ve C doğrulama kümesinde seçildi; iki girdide de en az 20 karar seçildi. Kelimelerin yaklaşık yarısı bir öbeğin içinde kalıyor.

Makro F1; parantez içinde kelime modeline (bir ve iki kelimelik TF-IDF) göre farkın %95 eşli bootstrap güven aralığı:

| Yazılış | Öbek sayısı | Genel test | 2025–2026 |
|---|---|---|---|
| **Yalnızca olaylar** | | | |
| Kelimeler ve kelime ikilileri | – | 0,749 | 0,653 |
| Söz öbekleri + kalan kelimeler | 11.701 | 0,747 (−0,017; +0,014) | 0,629 (−0,042; −0,008) |
| Yalnızca söz öbekleri | 12.286 | 0,727 (−0,039; −0,004) | 0,612 (−0,060; −0,023) |
| **Olaylar ve gerekçe** | | | |
| Kelimeler ve kelime ikilileri | – | 0,936 | 0,856 |
| Söz öbekleri + kalan kelimeler | 25.006 | 0,922 (−0,022; −0,005) | 0,834 (−0,032; −0,011) |
| Yalnızca söz öbekleri | 24.509 | 0,923 (−0,023; −0,002) | 0,844 (−0,022; −0,002) |

- **Öbekler başarıyı artırmıyor.** Olay girdisinde testte fark yok; yeni kararlarda ve gerekçeli girdide öbek modeli 0,01–0,02 geride.
- **Olası neden:** kelime modeli her kelime ikilisini ayrıca görür, yani öbeklerin bilgisini zaten büyük ölçüde içerir. Öbeğe bölmek ise bir kelimeyi yalnızca o öbeğin içinde görünür kılar: "temyiz" kelimesi "davalı vekili tarafından temyiz edilmiştir" içinde geçince ayrıca sayılmaz. Bu da yeni kararlarda, kalıpların biraz farklı yazıldığı yerde bilgi kaybına yol açıyor.
- **Yalnızca öbekler bile olay girdisinde 0,727 alıyor.** Tahminin büyük bölümü kalıp ifadelerle taşınabiliyor.
- **Bu model arayüzde yer almaz.** Açıklamaları söz öbeği düzeyinde vermek için modelin öbeklerle eğitilmesi gerekmiyor (bölüm 6); bütün modellerin açıklaması zaten öbeklerle gösteriliyor. Bu bölümdeki öbekler modelin öznitelikleridir ve bölüm 6'daki açıklama öbeklerinden ayrı bir yöntemle bulunur. Öbek modelinin en çok baktığı ifadeler: olay girdisinde bozma yönünde "davanın reddini dilemiştir", "davanın kabulüne karar verilmiştir", "kıdem tazminatı"; onama yönünde "bölge adliye mahkemesi", "davacı idare vekilince temyiz edilmiştir". Gerekçeli girdide bozma yönünde "hal böyle olunca", "karar verilmesi gerekirken", onama yönünde "tebliğname ye uygun", "gerekçeli kararda gösterilip tartışıldığı". Bunların çoğu yine hukuki gerekçe değil, dava türü ve yazım kalıbıdır.

## 8. Temyizden önce tahmin modeli (büro sürümü)

Arayüzün ana modeli. Amaç, avukatın elindeki dava dosyasından, **Yargıtay karar vermeden önce** onama/bozma olasılığını
ve dayanaklarını göstermektir. Bu yüzden yalnızca olay girdisi kullanılır (`src/hukuki.py`, `src/egit_hukuki.py`).

### Öbek seçimi

1. **İstatistiksel kalıplar** (bölüm 7'deki yöntem): 2–5 kelimelik, en az 20 kararda geçen, PMI ≥ 4,0 ifadeler; 11.701 kalıp.
2. **Hukuki süzgeç:** kurum adları ("hukuk dairesi", "bölge adliye mahkemesi"), anonimleştirme ve adres kalıntıları ("ili ilçesi"), silinen rakam/tarih/dosya numarası artıkları ("üncü maddesi", "günlü kararın", "karar sayılı kararı") ve dairelerarası dosya devri ifadeleri ("tevdi edilmiştir") atıldı; 10.233 öbek kaldı.
3. **Daire içi sonuç ayrımı:** kalan öbeklerden, aynı daire içinde onama ve bozma kararlarında belirgin farklı sıklıkta geçenler tutuldu (Cochran-Mantel-Haenszel |z| ≥ 1,0); 3.680 öbek. Seçim yalnızca eğitim kümesiyle yapıldı.

Kurum adları metinden çıkarıldı ama bilgi kaybolmadı: **daire** ve **yerel mahkeme türü** (karar başlığından, ör. "İş mahkemesi", "Asliye ceza") ayrı alanlar olarak modele girer. Böylece arayüzde "Daire: 9. Hukuk Dairesi bozmaya iter" gibi açıkça görünürler.

Sözlük eşikleri, |z| eşiği, öbeğe girmeyen kelimelerin ve yapısal alanların katılıp katılmayacağı ve C, doğrulama kümesinde 144 birleşim denenerek seçildi. Seçilen: kelimeler de katılır, daire ve mahkeme türü katılır, C = 3.

### Kalibrasyon ve karar eşiği

Sınıf ağırlıklı lojistik regresyonun olasılıkları doğrudan yorumlanamaz. Olasılıklar doğrulama kümesinde Platt yöntemiyle kalibre edildi. Böylece arayüzdeki "%70 bozma olasılığı", geçmişte bu düzeyde tahmin edilen kararların yaklaşık %70'inin bozulduğu anlamına gelir. Makro F1'i en yükselten karar eşiği yine doğrulamada seçildi: **%58**. Eşiğe 10 puandan yakın olasılıklar arayüzde "belirsiz" olarak gösterilir.

| Bozma olasılığı | Test: karar | Test: gerçek bozma | 2025–2026: karar | 2025–2026: gerçek bozma |
|---|---|---|---|---|
| %0-20 | 124 | %21 | 37 | %14 |
| %20-40 | 326 | %29 | 389 | %38 |
| %40-60 | 352 | %51 | 618 | %52 |
| %60-80 | 242 | %63 | 578 | %60 |
| %80-100 | 567 | %96 | 780 | %84 |

Beklenen kalibrasyon hatası testte %2.8, 2025–2026'da %6.2. Yeni kararlarda yüksek olasılıklar biraz iyimser kalıyor.

### Sonuçlar (yalnızca olaylar, Makro F1)

| Model | Test | Test, kalanlar | 2025–2026 | 2025–2026, kalanlar |
|---|---|---|---|---|
| **Hukuki öbek + daire** | 0,746 | 0,685 | 0,648 | 0,569 |
| TF-IDF + LR | 0,749 | 0,695 | 0,653 | 0,580 |
| Söz öbeği + LR | 0,747 | 0,688 | 0,629 | 0,549 |
| BERTurk (ilk tohum) | 0,748 | 0,686 | 0,645 | 0,556 |

"Kalanlar": sonucu daireden belli olan kararlar (bölüm 5) çıkarılınca. TF-IDF'e göre farkın %95 güven aralığı testte (−0,020; +0,014), 2025–2026'da (−0,025; +0,013).

- **Doğruluk mevcut en iyi modellerle aynı düzeyde;** fark anlamlı değil. Önceki öbek modelinin 2025–2026'daki gerilemesi kapandı.
- **Kazanç açıklanabilirlik ve güvenilir olasılıkta.** En çok baktığı öbekler bozma yönünde "başvurunun kabulü", "davacı vekili avukat tarafından", "taraf vekillerince temyiz edilmiştir", "türk ceza kanunu nun", "hatalı olduğunu", "yapılan yargılama", "savcısının temyiz istemi", "icrai davranışla görevi kötüye kullanma"; onama yönünde "beraatine karar verilmiştir", "ek kararı", "bozma kararı üzerine", "bozulması gerektiğine ilişkindir", "yapılan istinaf başvurusunun", "bozulmasına karar verilmiştir", "reddine karar verilmiştir", "kararı verilmiştir".
- **Sınır:** Veri, olaydan tahminin tavanını belirliyor. İçeriğe bakmak gereken kararlarda başarı testte yaklaşık 0,68, yeni kararlarda 0,57'dir.
- **Daire uyarısı:** Bazı dairelerin onama kararları veri setine alınamadığı (bölüm 5) için bu dairelerde olasılık bozma yönünde şişkindir. Arayüz bu daireleri "veri sınırlı" diye işaretler ve uyarı gösterir.

### Arayüz

- **Dosya yükleme:** UYAP (.udf), Word (.docx), PDF ve metin dosyaları; sürükle-bırak da çalışır. Taranmış (resim) PDF'ler okunamaz.
- **Daire seçimi:** Dosyayı inceleyecek daire seçilir; seçilmezse tahmin daire bilgisi olmadan yapılır.
- **Güven düzeyi:** Kalibre olasılık, eşiğe uzaklığa göre yüksek / orta / belirsiz.
- **Benzer kararlar:** Olay anlatımı en çok benzeyen 5 karar (13.138 kararlık dizin, `src/benzer.py`); istenirse yalnızca seçilen dairenin kararları. Tam metin tek tıkla açılır.
- **Rapor:** Tahmin, dayanak öbekler, en etkili cümleler, benzer kararlar, işaretli metin ve sınırlar tek bir A4 raporda; tarayıcının yazdırma penceresinden PDF olarak kaydedilir.

## 9. Emsal araştırma

Avukatın bir dava için emsal ararken kararları tek tek bulup okuması yerine, ilgili Yargıtay kararlarını tek ekranda
toplayan ve karşılaştıran bir araç (`src/emsal_havuz.py`, `src/emsal_cikar.py`, `src/emsal.py`, arayüzde "Emsal araştırma").
Tahmin modelinden bağımsızdır; tahminin aksine, sonucu öngörmeye değil mevcut içtihadı düzenli göstermeye çalışır.

### Karar havuzu

Tahmin için kullanılan 13.138 karar, yalnızca olay anlatımı olan ve net onama/bozma ile biten kararlardı. Emsal
araştırması için bütün ham kararlar kullanıldı:

| | Karar |
|---|---|
| Ham kararlar (arşiv + site) | 103.647 |
| Dairelerarası gönderme, geri çevirme gibi ara kararlar | −14.915 |
| İki kaynakta da bulunan kararlar (daire + esas + karar numarasıyla eşleştirildi) | −513 |
| İçerik taşımayan çok kısa kararlar (yalnızca daire istatistiğine sayılır) | −818 |
| **Havuz** | **87.401** (2015–2026, 64 daire; 41.569 hukuk, 45.832 ceza) |

Sonuç dağılımı: 32.435 onama, 26.636 bozma, 8.564 kısmen bozma, 4.951 karar düzeltme, 2.813 düzeltilerek onama,
1.111 temyiz isteminin reddi, 1.035 kanun yararına bozma, 9.856 diğer.

### Her karardan çıkarılan bilgiler (kurallarla)

- **Sonuç türü:** hüküm fıkrasından.
- **Kanun maddeleri:** "5237 sayılı TCK'nın 142/1-b", "İş Kanunu'nun 25 II-(g) bendi", "TCK 53. madde" gibi yazımlar tek biçime
  ("TCK 142/1-b", ana madde "TCK 142") çevrilir; yaklaşık 100 kanun tanınır. Her kararda geçen hüküm formülü maddeleri
  (CMUK 321, HMK 370, CMK 302 gibi) konu bilgisi taşımadığı için atlanır. Kararların %51'inde en az bir madde bulundu.
- **Bozma gerekçe türü:** eksik inceleme / araştırma, delillerin değerlendirilmesi, hesaplama hatası, hukuki niteleme / yanlış
  uygulama, usul hatası, zamanaşımı, ceza tayini, vekalet ücreti / yargılama gideri, gerekçe eksikliği, kabul / red sonucu
  hatalı. Bozma kararlarının %58'inde en az bir tür belirlendi.
- **Belirleyici cümle:** bozmada "… gerekirken … bozmayı gerektirmiştir" türü gerekçe cümlesi (hüküm formülü değil); bozma
  kararlarının %98'inde bulundu. Onamada gerekçe taşıyan en uzun cümle.
- **Dava türü, yerel mahkeme, il:** site kararlarında resmi alanlardan, arşivde karar başlığından.

Bu bilgiler kural tabanlıdır ve bir hukukçu tarafından denetlenmedi; arayüz ve Word çıktısı bunu açıkça belirtir.

### Arama

1. **Filtreler** (daire, alan, yıl aralığı, sonuç, kanun maddesi, dava türü, metinde geçmesi gereken ifade) SQLite'ta uygulanır.
   İfade araması tam metin dizinindedir (FTS5); tırnak içindeki ifadeler aynen aranır.
2. **Konu benzerliği:** kararlar TF-IDF + LSA (gizli anlam analizi, 256 boyut) ile vektörleştirildi. LSA ortak kelime olmasa da
   aynı konudaki kararları yakın bulur ("işten çıkarma" / "fesih").
3. **Yeniden sıralama:** en iyi adayların tam metinleri sorguyla kelime düzeyinde karşılaştırılır; son puan iki benzerliğin
   ortalamasıdır. Karar metni yapıştırılırsa yalnızca olay anlatımı aranır.

4. **Hukuki terim eşleştirme:** Gündelik anlatımlar kararlarda kullanılan terimlere bağlanır ("çaldı" → hırsızlık, "işten
   çıkarıldı" → iş sözleşmesinin feshi, "esrar" → uyuşturucu veya uyarıcı madde; 31 kural). Eklenen terimler arayüzde
   gösterilir. Sorgu bir hukuk davası anlatıyorsa (davacı, tazminat) ceza terimleri eklenmez: "kazada yaralanan davacı"
   kasten yaralama değildir. Dava türü bu terimlerle örtüşen kararlara küçük bir öncelik verilir.

Altı deneme sorgusunda, ilk 20 sonuçtan kaçının doğru konuda (doğru suç / doğru uzman daire) olduğu:

| Sorgu | Yalnızca benzerlik | Terim eşleştirmeyle |
|---|---|---|
| Gece eve girip ziynet eşyası çalma | 1 | 19 |
| Devamsızlık nedeniyle fesih, kıdem ve ihbar tazminatı | 20 | 20 |
| Trafik kazası, maddi ve manevi tazminat | 19 | 19 |
| Satışa hazır paketlenmiş esrar | 9 | 20 |
| Muris muvazaası, tapu iptali ve tescil | 10 | 17 |
| "Fabrikadan sebepsiz kovuldu, tazminatı ödenmedi" | – | 20 |

Bu küçük bir kontroldür; sistemli bir değerlendirme için avukatların işaretlediği sorgu–karar çiftleri gerekir.

Arama 87 bin kararda 0,1–0,5 saniye sürer. BERT tabanlı anlamsal arama aşağıdaki deneyde ele alınır.

### Deney: klasik arama mı, BERT mi?

Emsal aramasının derin öğrenmeyle iyileşip iyileşmediği ayrı bir deneyle ölçülür (`src/emsal_degerlendir.py`,
`src/emsal_bert.py`, `colab/emsal_bert.ipynb`).

**Yöntemler.** Klasik: TF-IDF, LSA ve ikisinin karması (uygulamadaki mevcut yöntem). Derin öğrenme: iki cümle modeli
(bi-encoder); her karar ve sorgu tek bir vektöre çevrilir, benzerlik kosinüsle ölçülür:
- BERTurk cümle modeli (`emrecan/bert-base-turkish-cased-mean-nli-stsb-tr`): BERTurk'ün Türkçe NLI ve STS-B verisiyle
  cümle benzerliğine uyarlanmış hali, 768 boyut.
- Çok dilli E5 (`intfloat/multilingual-e5-base`): soru → belge araması için eğitilmiş çok dilli model.

Her derin model ayrıca "+ kelime" karmasıyla denenir: önce cümle modeliyle aday seçilir, sonra kelime benzerliğiyle
birleştirilir. Karma ağırlığı ayar sorgularında seçilir. Vektörler Colab'da (T4 ekran kartı) hesaplanır; uygulamada
yalnızca sorgunun vektörü işlemcide hesaplanır.

**Ölçütler.**
1. *Resmi dava türü (tarafsız, otomatik):* Yargıtay sitesinden gelen 13.941 kararın resmi dava türü alanı vardır. En az
   30 kararı olan 92 türden 460 kararın olay anlatımı sorgu yapıldı; dava türünü ele veren başlık satırları ve dava türü
   adı sorgudan silindi. Aynı dava türündeki diğer kararlar "ilgili" sayıldı. Sorguların yarısı ayar, yarısı ölçüm için
   kullanıldı. P@10, nDCG@10, MRR.
2. *Gündelik dil (elle, küçük):* "Fabrikadan sebepsiz kovuldu", "evine girip altınlarını çaldı" gibi 20 kısa anlatım; ilk
   20 sonucun doğru konuda (dava türü, ilgili madde ya da o konuya bakan uzman daire) olma oranı. Terim sözlüğü bu
   sorgulara bakılarak düzeltildiği için bu ölçütün sayıları iyimserdir.

**Nasıl çalıştırıldı.** Ekran kartı olmadığı için vektörler proje bilgisayarının işlemcisinde hesaplandı (`BERT_Vektorle.bat`).
Süreyi makul tutmak için BERTurk cümle modeli kendi eğitim uzunluğunda (128 alt kelime) ve 8 bitlik doğrusal
katmanlarla (dinamik nicemleme) çalıştırıldı; 87.401 karar yaklaşık 3 saat 15 dakika sürdü. Sorgu vektörü uygulamada aynı
ayarla hesaplanır. Bu nedenle model her kararın olay anlatımının yalnızca başını (yaklaşık ilk 600 karakter) görür;
çok dilli E5 modeli bu çalıştırmada denenmedi.

**Sonuçlar** (230 ölçüm sorgusu, 92 dava türü; gündelik dil: 20 sorgu):

| Yöntem | P@10 | nDCG@10 | MRR | Gündelik dil, isabet@20 |
|---|---|---|---|---|
| TF-IDF | 0,281 | 0,258 | 0,317 | %72 |
| LSA | 0,264 | 0,247 | 0,322 | %76 |
| Klasik karma (TF-IDF + LSA) | 0,286 | 0,261 | 0,315 | %84 |
| BERTurk cümle modeli | 0,241 | 0,220 | 0,272 | %64 |
| **BERTurk + kelime** (karma ağırlık 0,5) | **0,298** | **0,267** | 0,307 | %75 |

**Yorum.**
- *BERTurk tek başına klasik yöntemlerin gerisinde.* Model genel Türkçe cümle benzerliği (NLI, STS-B) için eğitildi, hukuk
  metinleri için değil; üstelik yalnızca ilk 128 alt kelimeyi görüyor. "Kasten yaralama" ile "hakaret" olaylarının ilk
  cümleleri genel dil açısından birbirine benzeyebilir.
- *Karma yöntem en iyisi, ama fark küçük.* BERTurk adayları kelime benzerliğiyle birleştirilince tarafsız ölçütte en yüksek
  sonucu veriyor (P@10 0,298'e karşı 0,286; nDCG@10 0,267'ye karşı 0,261). Fark 230 sorguda yaklaşık 1 puandır; bu ölçümle
  istatistiksel olarak anlamlı olup olmadığı söylenemez. İki yöntem kabaca eşdeğerdir.
- *Gündelik dil sorgularında klasik yöntem önde* (%84'e karşı %75). Ancak terim sözlüğü bu sorgulara bakılarak
  geliştirildiği için bu ölçüt klasik karma yöntemin lehine yanlıdır.
- *Vektörler anlamlı bir yapı taşıyor:* rastgele 300 kararın en yakın 10 komşusunun %38'i aynı resmi dava türünde.
- Uygulama, iki ölçütün toplamında klasik yöntemi önde bulduğu için **varsayılan olarak klasik aramayı** kullanır.
  "Anlamsal (BERTurk)" seçeneği Emsal araştırma → Filtreler → Arama yöntemi'nden seçilebilir.

**Ne iyileştirebilir.** (1) Ekran kartında tam uzunlukla (512 alt kelime) ve 8 bit olmadan çalıştırmak
(`colab/emsal_bert.ipynb`); (2) arama için eğitilmiş çok dilli E5 modelini denemek; (3) cümle modelini Yargıtay
kararlarıyla ince ayarlamak: aynı resmi dava türündeki kararlar "benzer", farklı türdekiler "farklı" çift olarak
kullanılabilir (karşılaştırmalı öğrenme). Değerlendirme sorguları eğitimden ayrı tutulmalıdır.

### Karşılaştırma özeti

Her aramada sonuçlar için: onama / bozma dağılımı, daireler, yıllara göre dağılım, en sık bozma gerekçeleri, en sık kanun
maddeleri ve dava türleri, en çok karar veren dairenin son üç yıldaki eğilimi, birbirine çok benzeyip ters sonuçlanan
kararlar ve listede genel kurul kararı varsa uyarı.

**Önemli bir yanlılık:** Onama kararları çoğu zaman kısa ve kalıp gerekçelidir ("Dosyadaki yazılara, kararın dayandığı
delillere göre …"); olay benzerliğinde öne çıkmazlar. Örneğin devamsızlık nedeniyle fesih sorgusunda ilk 50 kararın 47'si
bozmadır, oysa aynı dairelerin havuzdaki bütün kararlarında bozma oranı yaklaşık %40'tır. Bu yüzden özet her daire için
havuzdaki **genel** bozma oranını da gösterir ve fark büyükse "liste bu konuda Yargıtay çoğunlukla bozuyor diye okunmamalı"
uyarısı verir.

### Çıktılar

- **Yan yana karşılaştırma:** seçilen 2–4 kararın sonuç, dava türü, mahkeme, maddeler, gerekçe türü, belirleyici cümle ve olay özeti.
- **Word dosyası (.docx):** başlık, not, araştırılan olay, filtreler, özet tablo ve her karar için künye, belirleyici gerekçe,
  olay özeti; istenirse tam metin. Başlıklar Word stilleriyle yazıldığı için içindekiler tablosu eklenebilir.
- **Yazdır / PDF:** aynı içerik tarayıcıdan.
- **Araştırma dosyaları:** sorgu, filtreler, seçilen kararlar ve notlar `data/arastirmalar/` altında bilgisayarda saklanır;
  hiçbir veri dışarı gönderilmez.

## 10. Hata analizi

Hata oranları; genel test, yalnızca olaylar:

| Metin uzunluğu | TF-IDF | BERTurk | Karar |
|---|---|---|---|
| ≤100 kelime | %18,1 | %16,7 | 282 |
| 101–200 | %25,1 | %25,8 | 538 |
| 201–400 | %28,8 | %29,0 | 445 |
| >400 | %22,8 | %24,9 | 346 |

| Modelin güveni | TF-IDF hata (karar) | BERTurk hata (karar) |
|---|---|---|
| %50–60 | %46,2 (314) | %50,8 (132) |
| %60–70 | %34,8 (319) | %48,6 (173) |
| %70–80 | %26,4 (296) | %37,8 (270) |
| %80–90 | %15,2 (310) | %29,3 (341) |
| %90–100 | %3,2 (372) | %6,9 (695) |

### BERTurk kendine fazla güveniyor

Beklenen kalibrasyon hatası (ECE), modelin söylediği güven ile gerçek doğruluğu arasındaki ortalama farktır; küçük olması iyidir. Doğrulama kümesinde seçilen tek bir katsayı (sıcaklık ölçekleme) bu farkı azaltıyor, tahminleri değiştirmiyor:

| Yalnızca olaylar, ECE | Genel test: önce → sonra | 2025–2026: önce → sonra |
|---|---|---|
| TF-IDF + LR | 0,016 → 0,018 | 0,050 → 0,052 |
| BERTurk | 0,091 → 0,040 | 0,159 → 0,099 |
| BERTurk-Legal | 0,073 → 0,036 | 0,114 → 0,064 |

Arayüz BERTurk için düzeltilmiş olasılıkları gösterir. TF-IDF'e düzeltme uygulanmadı: olay girdisinde katsayı zaten 1'e yakın, gerekçeli girdide ise düzeltme 2025–2026 kararlarında hatayı büyütüyor. Bu rapordaki tablolar ve belirgin örnekler düzeltilmemiş olasılıklarla hazırlanmıştır.

### Belirgin örnekler

İki modelin de emin olduğu yanlışlardan dördü:

| Karar | Gerçek | Bozma olasılığı (TF-IDF / BERTurk) | Muhtemel neden |
|---|---|---|---|
| 4. HD 2021/16001 E., 2022/11819 K. | Onama | %86 / %98 | Trafik kazası tazminatı. "**İş** göremezlik" ifadesindeki "iş", işçilik davalarından öğrenilen bozma işaretiyle karışıyor |
| 14. HD 2018/4822 E., 2019/1457 K. | Onama | %88 / %100 | Önalım davası. Sonuç, fiilî taksimin kanıtlanmış olmasına bağlı; bu bilgi gerekçede |
| 5. HD 2018/1722 E., 2019/14447 K. | Bozma | %7 / %5 | Kamulaştırma bedeli. Bilirkişinin değer artış oranı fazla bulunmuş; olay anlatımında bundan söz edilmiyor |
| 8. HD 2022/1509 E., 2022/4386 K. | Bozma | %6 / %5 | Kadastro davası. Eksik inceleme nedeniyle bozulmuş; istinaf ifadeleri onamaya itiyor |

İki örüntü öne çıkıyor:

1. **İstinaf kalıbı:** İncelenen dört "bozmayı kaçırma" örneğinin üçü Bölge Adliye Mahkemesi'nden geçmiş. Model, bu kararların daha sık onandığını öğrenmiş ve istisnaları kaçırıyor.
2. **Bilgi eksikliği:** Bozma nedeni çoğu zaman eksik inceleme veya hatalı bilirkişi hesabıdır ve yalnızca gerekçede yazar. Bu hatalar model büyütülerek kolayca giderilemez.

## 11. Sınırlar

- Olay anlatımı içermeyen kısa kararlar elendi; veri Yargıtay'ın tüm kararlarını temsil etmez.
- Olay özeti karardan sonra Yargıtay tarafından yazılır. Hangi ayrıntının anlatıldığı sonuçtan etkilenmiş olabilir.
- Olay bölümünün sınırı kuralla bulunuyor. Bazı eski kararlarda sınır geç kesiliyor ve değerlendirmenin başı olay metnine karışabiliyor.
- Testteki 1.611 kararın 103'ünde (%6,4) olay metninde Yargıtay Cumhuriyet Başsavcılığı'nın onama veya bozma yönündeki ifadesi yakalandı. Arama kuralla yapıldı, sayı yaklaşıktır. Görüş yönü belli olan 94 kararda görüşle sonuç %52 oranında aynı. Bu cümleler silinince genel test sonucu değişmiyor (TF-IDF 0,749, BERTurk 0,748).
- Eğitime hangi yılların alınacağına karar verilirken TF-IDF ile 2025–2026 kararlarına da bakıldı. Model eğitimi ve ayarları bu kümeyi görmedi, ama küme bu karar bakımından tamamen bağımsız değil.
- Hata analizi ve sadakat testi yalnızca ilk tohumun modelleriyle yapıldı; BERTurk sadakat testi 10 kararla sınırlı.
- Bazı hukuk dairelerinde elemeden sonra neredeyse yalnızca bozma kararı kaldı (bölüm 5). Bu, ana tablodaki sonuçları yukarı çekiyor.
- Kök bulma aracı bazı kelimelerde yanılıyor ("alacaklı" → "alacak"); köklerin doğruluğu elle ölçülmedi.
- Etiketler hukukçu denetiminden geçmedi.
- Araç eğitim amaçlıdır, gerçek davalarda karar desteği olarak kullanılmamalıdır.

## 12. Veri izni ve kişisel veriler

- Arşivin lisansı kaynak sayfasında yalnızca "cc" olarak belirtilmiş, alt türü yazılmamış. Veri bu yüzden yalnızca ders kapsamında kullanıldı.
- Kararlar büyük ölçüde anonimleştirilmiş yayımlanmıştır, ancak bazı metinlerde isim, şirket veya yer adı kalabiliyor. 11 haneli numaralar ön işlemede gizlendi.
- `data/` klasörü, `colab/` içindeki zip paketleri ve karar metni içeren `results/analiz.json` herkese açık bir yerde paylaşılmamalıdır.

## 13. Kaynaklar

**Veri ve modeller**
- Yargıtay karar arşivi: https://huggingface.co/datasets/altaidevorg/yargitay-karar-data-raw
- Yargıtay Karar Arama: https://karararama.yargitay.gov.tr
- BERTurk, Stefan Schweter: https://huggingface.co/dbmdz/bert-base-turkish-cased
- BERTurk-Legal, Koç Lab: https://huggingface.co/KocLab-Bilkent/BERTurk-Legal

**Yayınlar**
- Mumcuoğlu ve diğerleri (2021), Türk yüksek mahkemelerinde karar tahmini, *Information Processing & Management*: https://doi.org/10.1016/j.ipm.2021.102684
- Niklaus ve diğerleri (2023), LEXTREME: https://arxiv.org/abs/2301.13126
- Lundberg ve Lee (2017), SHAP: https://arxiv.org/abs/1705.07874
- Ribeiro ve diğerleri (2016), LIME: https://arxiv.org/abs/1602.04938

**Yazılım:** Zeyrek (kök bulma), PyTorch, Hugging Face Transformers, scikit-learn, shap, lime, FastAPI.

Proje kodu yapay zekâ yardımıyla (Claude) hazırlanmıştır.
