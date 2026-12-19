"use strict";
const $ = (s, k = document) => k.querySelector(s);
const AD = { cogunluk: "Çoğunluk sınıfı", bicim: "Uzunluk ve daire", tfidf: "TF-IDF + LR", obek: "Söz öbeği + LR", hukuki: "Hukuki öbek + daire", berturk: "BERTurk", berturk_legal: "BERTurk-Legal" };
const yuzde = (x, b = 0) => "%" + (100 * x).toFixed(b).replace(".", ",");
const ondalik = (x, b = 3) => x.toFixed(b).replace(".", ",");
const sayi = (x) => x.toLocaleString("tr-TR");
const buyuk = (c) => c[0] + c.slice(1).toLocaleLowerCase("tr");
/** Sayıya iyelik eki: 3 → "3'ü", 2 → "2'si", "%40" → "%40'ı" (sayının okunuşuna göre). */
function ekli(x, metin = String(x)) {
  const n = Math.round(Math.abs(+String(x).replace(/[^\d.,-]/g, "").replace(",", ".")) || 0);
  const B = ["ı", "i", "si", "ü", "ü", "i", "sı", "si", "i", "u"], O = ["", "u", "si", "u", "ı", "si", "ı", "i", "i", "ı"];
  const ek = n === 0 ? "ı" : n % 10 ? B[n % 10] : n % 100 ? O[(n % 100) / 10] : n % 1000 ? "ü" : "i";
  return `${metin}'${ek}`;
}

/** Öğe üretici: metinler her zaman düz metin olarak eklenir. */
function oge(etiket, oz = {}, ...cocuk) {
  const e = document.createElement(etiket);
  for (const [a, d] of Object.entries(oz)) {
    if (a === "style") e.style.cssText = d;
    else if (a.startsWith("on")) e.addEventListener(a.slice(2), d);
    else if (d !== false && d != null) e.setAttribute(a, d === true ? "" : d);
  }
  e.append(...cocuk.flat().filter((c) => c != null));
  return e;
}

/* ---------- İpucu ---------- */
const ipucu = $("#ipucu");
document.addEventListener("pointermove", (o) => {
  const h = o.target.closest?.("[data-ipucu]");
  ipucu.hidden = !h;
  if (!h) return;
  ipucu.textContent = h.dataset.ipucu;
  const g = ipucu.getBoundingClientRect();
  ipucu.style.left = Math.min(o.clientX + 14, innerWidth - g.width - 8) + "px";
  ipucu.style.top = (o.clientY + 22 + g.height > innerHeight ? o.clientY - g.height - 10 : o.clientY + 18) + "px";
});

/* ---------- Sayfalar ---------- */
const SAYFA = { incele: "#incele", emsal: "#emsal", sonuc: "#sonuc", hata: "#hata-s", dil: "#dil", yontem: "#yontem" };
function sayfaAc(ad) {
  if (!SAYFA[ad]) ad = "incele";
  for (const b of document.querySelectorAll("[role=tab]")) b.setAttribute("aria-selected", b.dataset.sayfa === ad);
  for (const [a, s] of Object.entries(SAYFA)) $(s).hidden = a !== ad;
  if (ad === "emsal") window.emsalAc?.();
  else if (ad !== "incele") sonuclariCiz();
  if (location.hash.slice(1) !== ad) history.replaceState(null, "", "#" + ad);
  scrollTo(0, 0);
}
for (const b of document.querySelectorAll("[role=tab]")) b.onclick = () => sayfaAc(b.dataset.sayfa);
addEventListener("hashchange", () => sayfaAc(location.hash.slice(1)));

/* ---------- Karar incele ---------- */
const metin = $("#metin"), isaretli = $("#isaretli");
let ornek = null;     // açık test kararı; kullanıcı metni değiştirirse null olur
let istekNo = 0;      // geç gelen eski yanıtları ayıklamak için
const secili = (ad) => $(`input[name=${ad}]:checked`).value;

async function iste(yol, govde) {
  const r = await fetch(yol, govde && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde) });
  const v = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof v?.detail === "string" ? v.detail : "İstek tamamlanamadı. Sunucunun çalıştığını kontrol edin.");
  return v;
}
function hataGoster(e) {
  $("#hata").hidden = !e;
  if (e) $("#hata").textContent = e instanceof TypeError ? "Sunucuya ulaşılamıyor. Terminalde python src/sunucu.py komutunun çalıştığını kontrol edin." : e.message;
}
function girdiNotu() {
  $("#girdi-not").textContent = secili("girdi") === "olgu"
    ? "Yargıtay'ın değerlendirmesi başlamadan önceki kısım okunur. Gerçek tahmin görevi budur."
    : "Yargıtay'ın gerekçesi de okunur, hüküm fıkrası silinir. Sonuç çoğu zaman gerekçenin dilinden bellidir.";
}
function duzenlemeyeDon() {
  istekNo++;
  isaretli.classList.remove("bekliyor");
  isaretli.hidden = $("#gosterge").hidden = $("#duzenle").hidden = $("#sonuc-kutu").hidden = true;
  metin.hidden = false;
}
$("#duzenle").onclick = () => { duzenlemeyeDon(); metin.focus(); };
/* Silme ve geri alma: silinen metin, yeni bir metin yazılana kadar geri getirilebilir */
const BOS_KUNYE = $("#kunye").textContent;
let silinen = null;
function araclariGuncelle() {
  const n = metin.value.trim() ? metin.value.trim().split(/\s+/).length : 0;
  $("#sayac").textContent = n ? `${sayi(n)} kelime` : "";
  $("#temizle").hidden = !metin.value;
  $("#geri").hidden = !silinen;
}
function metniKoy(deger, kunye, karar = null) {
  if (metin.value.trim() && metin.value !== deger) silinen = { metin: metin.value, kunye: $("#kunye").textContent, ornek, daire: $("#daire").value };
  duzenlemeyeDon(); hataGoster();
  // Test kararının dairesi, kullanıcının kendi metnine taşınmasın; elle seçilen daire ise korunur
  if (karar) daireSec(daireAdi(karar.daire)); else if (ornek || !deger) daireSec("");
  ornek = karar; sonTahmin = sonBenzer = null; benzerNo++; $("#benzerler").replaceChildren();
  metin.value = deger; metin.scrollTop = 0;
  $("#kunye").textContent = kunye;
  araclariGuncelle();
}
$("#temizle").onclick = () => { metniKoy("", BOS_KUNYE); metin.focus(); };
$("#geri").onclick = () => {
  const g = silinen;
  metniKoy(g.metin, g.kunye, g.ornek);
  if (g.ornek) metin.value = g.ornek[secili("girdi")];
  daireSec(g.daire);
  silinen = null; araclariGuncelle(); metin.focus();
};
metin.oninput = () => {
  silinen = null;
  if (ornek) { ornek = null; $("#kunye").textContent = "Düzenlenmiş metin"; }
  if (!metin.value) $("#kunye").textContent = BOS_KUNYE;
  araclariGuncelle();
};
document.addEventListener("keydown", (o) => {
  if (o.key === "Enter" && (o.ctrlKey || o.metaKey) && !$("#incele").hidden && !$("#tahmin").disabled) { o.preventDefault(); tahminEt(); }
});

$("#ornek").onclick = async () => {
  hataGoster();
  try {
    const alan = $("#alan").value;
    const k = await iste("/api/ornek" + (alan ? "?alan=" + alan : ""));
    metniKoy(k[secili("girdi")], `${k.daire}, ${k.esas} E., ${k.karar} K. (test kümesinden)`, k);
  } catch (e) { hataGoster(e); }
};

for (const g of document.querySelectorAll("input[name=girdi]")) g.onchange = () => {
  girdiNotu();
  const acik = !$("#sonuc-kutu").hidden;
  if (ornek) { metin.value = ornek[g.value]; araclariGuncelle(); }
  if (acik) tahminEt();
};

const istekGovdesi = () => ({ metin: metin.value, girdi: secili("girdi"), hazir: !!ornek, daire: $("#daire").value || null, ornek_id: ornek?.id ?? null });
let sonTahmin = null, sonBenzer = null, benzerNo = 0;

/* ---------- Daire seçimi ---------- */
let DAIRELER = {};
async function daireleriYukle() {
  try {
    const v = await iste("/api/daireler");
    const sec = $("#daire"), grup = { hukuk: oge("optgroup", { label: "Hukuk daireleri" }), ceza: oge("optgroup", { label: "Ceza daireleri" }),
      eski: oge("optgroup", { label: "Kapatılan daireler" }), diger: oge("optgroup", { label: "Diğer" }) };
    for (const d of v.daireler) {
      DAIRELER[d.ad] = d;
      const g = d.ad.startsWith("(Kapatılan)") ? "eski" : d.ad.includes("Hukuk") ? "hukuk" : d.ad.includes("Ceza Dairesi") ? "ceza" : "diger";
      grup[g].append(oge("option", { value: d.ad }, d.ad + (d.tek_sonuclu ? " (veri sınırlı)" : "")));
    }
    sec.append(...Object.values(grup).filter((g) => g.children.length));
  } catch { /* liste yüklenemezse "Bilinmiyor" ile çalışır */ }
}
/** Ham kayıttaki yazılışı seçim listesindekine çevirir: "(Kapatılan)13. Hukuk" → "(Kapatılan) 13. Hukuk" */
const daireAdi = (d) => (d ?? "").replace(/\s+/g, " ").trim().replace(/\(Kapatılan\)\s*/, "(Kapatılan) ");
function daireSec(ad) {
  const sec = $("#daire");
  if (ad && ![...sec.options].some((o) => o.value === ad)) sec.append(oge("option", { value: ad }, ad));
  sec.value = ad || "";
  daireNotu();
}
function daireNotu() {
  const d = DAIRELER[$("#daire").value], n = $("#daire-not");
  n.hidden = !d;
  if (d) n.textContent = d.tek_sonuclu
    ? `Veride bu dairenin ${sayi(d.n)} kararının ${ekli(Math.round(100 * d.bozma), yuzde(d.bozma))} bozma. Onamaların çoğu olay anlatımı içermediği için veri setine alınamadı; bu dairede olasılık bozma yönünde şişkin olabilir.`
    : `Veride bu dairenin ${sayi(d.n)} kararı var; ${ekli(Math.round(100 * d.bozma), yuzde(d.bozma))} bozma.`;
}
$("#daire").onchange = () => { daireNotu(); if (!$("#sonuc-kutu").hidden) tahminEt(); };
daireleriYukle();

/* ---------- Dosya yükleme ---------- */
async function dosyaOku(f) {
  hataGoster();
  if (!f) return;
  const kunye = $("#kunye"), onceki = kunye.textContent;
  kunye.textContent = `${f.name} okunuyor…`;
  try {
    const b64 = await new Promise((tamam, hata) => {
      const o = new FileReader();
      o.onload = () => tamam(String(o.result).split(",")[1] ?? "");
      o.onerror = () => hata(new Error("Dosya okunamadı."));
      o.readAsDataURL(f);
    });
    const v = await iste("/api/dosya", { ad: f.name, icerik: b64 });
    metniKoy(v.metin, `Yüklenen dosya: ${f.name}`);
  } catch (e) { kunye.textContent = onceki; hataGoster(e); }
}
$("#yukle").onclick = () => $("#dosya").click();
$("#dosya").onchange = (o) => { dosyaOku(o.target.files[0]); o.target.value = ""; };
{
  const kagit = $(".kagit"), birak = $("#birak");
  let say = 0;
  kagit.addEventListener("dragenter", (o) => { if ([...o.dataTransfer.types].includes("Files")) { say++; birak.hidden = false; } });
  kagit.addEventListener("dragleave", () => { if (--say <= 0) { say = 0; birak.hidden = true; } });
  kagit.addEventListener("dragover", (o) => o.preventDefault());
  kagit.addEventListener("drop", (o) => { o.preventDefault(); say = 0; birak.hidden = true; dosyaOku(o.dataTransfer.files[0]); });
}

async function tahminEt() {
  hataGoster();
  if (!metin.value.trim()) { hataGoster(new Error("Önce bir karar metni yapıştırın veya test kararı açın.")); return; }
  const no = ++istekNo, dugme = $("#tahmin");
  dugme.disabled = true; dugme.textContent = "Tahmin ediliyor…";
  try {
    const v = await iste("/api/tahmin", istekGovdesi());
    if (no !== istekNo) return;
    sonTahmin = v;
    teraziCiz(v);
    benzerleriGetir();
    $("#sonuc-kutu").hidden = false;
    for (const m of document.querySelectorAll("input[name=model]")) m.disabled = !v.modeller[m.value];
    if ($("input[name=model]:checked").disabled) (document.querySelector("input[name=model]:not(:disabled)") ?? {}).checked = true;
    acikla();
  } catch (e) { hataGoster(e); $("#sonuc-kutu").hidden = true; }
  finally { dugme.disabled = false; dugme.textContent = "Hükmü tahmin et"; }
}
$("#tahmin").onclick = tahminEt;

/** Güven düzeyi: olasılığın karar eşiğine uzaklığı. */
function guvenDuzeyi(x) {
  const u = Math.abs(x.bozma - (x.esik ?? 0.5));
  return u < 0.1 ? ["belirsiz", "Belirsiz"] : u < 0.25 ? ["orta", "Orta güven"] : ["yuksek", "Yüksek güven"];
}

function teraziCiz(v) {
  const m = v.modeller, anaAd = ["hukuki", "berturk", "tfidf", "obek"].find((x) => m[x]), ana = m[anaAd];
  const digerleri = Object.entries(m).filter(([ad]) => ad !== anaAd);
  const ayni = digerleri.filter(([, x]) => x.karar === ana.karar).length;
  const [gd, gy] = guvenDuzeyi(ana);
  const cizelge = oge("div", { class: "cizelge" },
    oge("div", { class: "yol" }, oge("i"), oge("i")),
    oge("div", { class: "uclar" }, oge("span", {}, "Onama"), oge("span", {}, "Bozma")));
  const yer = (x) => Math.min(97, Math.max(3, 100 * x.bozma));
  const e = 100 * (ana.esik ?? 0.5);
  cizelge.append(oge("i", { class: "esik-cizgi", style: `left:${e}%`, "data-ipucu": `Karar eşiği: bozma olasılığı ${yuzde(ana.esik ?? 0.5)} ve üstü BOZMA sayılır` }));
  for (const [ad, x] of digerleri)
    cizelge.append(oge("div", { class: "igne kucuk", style: `left:${yer(x)}%`, "data-ipucu": `${AD[ad]}: bozma olasılığı ${yuzde(x.bozma, 1)}` }));
  const s = yer(ana);
  cizelge.append(oge("div", { class: "igne ana " + anaAd, style: `left:${s}%`, "data-ipucu": `${AD[anaAd]}: bozma olasılığı ${yuzde(ana.bozma, 1)}` }),
    oge("span", { class: "igne-ad ust-ad", style: s > 50 ? `right:${100 - s}%;transform:translateX(9px)` : `left:${s}%;transform:translateX(-9px)` },
      `Bozma olasılığı ${yuzde(ana.bozma)}`));
  const baslik = gd === "belirsiz" ? "Sonuç belirsiz" : buyuk(ana.karar) + " bekleniyor";
  $("#terazi").replaceChildren(
    oge("p", { class: "hukum " + gd }, baslik, oge("span", { class: "rozet " + gd }, gd === "belirsiz" ? `Hafifçe ${buyuk(ana.karar).toLocaleLowerCase("tr")} yönünde` : gy)),
    oge("p", { class: "hukum-alt" }, ana.kalibre
      ? `Model bu düzeyde emin olduğunda geçmiş kararların yaklaşık ${ekli(Math.round(100 * ana.bozma), yuzde(ana.bozma))} bozma ile sonuçlanmış.`
      : `${AD[anaAd]} modelinin bozma olasılığı.`,
      gd === "belirsiz" ? " Olasılık karar eşiğine çok yakın; iki sonuç da makul." : ""),
    cizelge,
    oge("p", { class: "not" }, digerleri.length ? `Karşılaştırma modelleri (gri noktalar): ${ayni}/${digerleri.length} aynı yönde — `
      + digerleri.map(([ad, x]) => `${AD[ad].split(" ")[0]} ${yuzde(x.bozma)}`).join(", ") + "." : ""),
    ...(anaAd === "hukuki" ? [oge("p", { class: "not" }, `Yerel mahkeme: ${ana.mahkeme}. Daire: ${ana.daire ?? "seçilmedi (daire bilgisi kullanılmadı)"}.`)] : []),
    ...(ana.daire_bilgi?.tek_sonuclu ? [oge("p", { class: "uyari" }, "Bu dairede veri sınırlı: onama kararlarının çoğu veri setine alınamadığı için olasılık bozma yönünde şişkin olabilir.")] : []));
  const g = ornek?.gercek ?? v.gercek;
  $("#gercek").replaceChildren(...(g ? [
    ornek ? "Yargıtay'ın gerçek kararı: " : "Metindeki hüküm fıkrası (modele verilmedi): ", oge("strong", {}, buyuk(g)),
    g === ana.karar ? ". Tahmin doğru." : ". Tahmin yanlış."] : []));
  if (!v.bolundu) $("#gercek").append(oge("span", { class: "not" }, " Metinde Yargıtay karar düzeni bulunamadı, tamamı okundu."));
}

/* ---------- Benzer kararlar ---------- */
async function benzerleriGetir() {
  const kutu = $("#benzerler"), no = ++benzerNo;
  kutu.replaceChildren(oge("p", { class: "not" }, "Benzer kararlar aranıyor…"));
  try {
    const govde = istekGovdesi();
    if (!$("#ayni-daire").checked) govde.daire = null;
    const v = await iste("/api/benzer", govde);
    if (no !== benzerNo) return;
    sonBenzer = v.kararlar;
    benzerCiz(v.kararlar);
  } catch (e) { if (no === benzerNo) { kutu.replaceChildren(oge("p", { class: "not" }, e.message)); sonBenzer = null; } }
}
$("#ayni-daire").onchange = () => { if (!$("#sonuc-kutu").hidden) benzerleriGetir(); };
function benzerCiz(k) {
  const b = k.filter((x) => x.label === 1).length;
  $("#benzerler").replaceChildren(
    k.length ? oge("p", { class: "not" }, `Olay anlatımı en çok benzeyen ${k.length} kararın ${ekli(b)} bozma, ${ekli(k.length - b)} onama ile sonuçlanmış.`)
      : oge("p", {}, "Benzer karar bulunamadı."),
    ...k.map((x) => oge("div", { class: "benzer" },
      oge("div", { class: "benzer-ust" },
        oge("span", { class: "rozet " + (x.label ? "b" : "o") }, x.label ? "Bozma" : "Onama"),
        oge("strong", {}, x.daire), oge("span", { class: "soluk" }, ` ${x.esas} E., ${x.karar} K.`),
        oge("span", { class: "benzerlik", "data-ipucu": "Olay metinlerinin kosinüs benzerliği" }, `%${Math.round(100 * x.benzerlik)} benzer`)),
      oge("p", { class: "benzer-ozet" }, x.ozet),
      oge("button", { class: "baglanti", onclick: () => karariAc(x.id) }, "Bu kararı aç"))));
}
async function karariAc(id) {
  hataGoster();
  try {
    const k = await iste("/api/karar/" + encodeURIComponent(id));
    metniKoy(k[secili("girdi")], `${k.daire}, ${k.esas} E., ${k.karar} K. (${k.kume})`, k);
    scrollTo(0, 0);
    tahminEt();
  } catch (e) { hataGoster(e); }
}

async function acikla() {
  const no = ++istekNo, kutu = $("#katki"), model = secili("model"), cumle = secili("birim") === "cumle";
  const yontem = cumle ? "cumle" : secili("yontem");
  $("#yontem-sec").hidden = cumle;
  isaretli.classList.add("bekliyor");
  if (isaretli.hidden) isaretli.textContent = metin.value;
  metin.hidden = true; isaretli.hidden = false; $("#duzenle").hidden = false;
  const durdur = oge("button", { class: "baglanti", onclick: () => {
    istekNo++; isaretli.classList.remove("bekliyor");
    iste("/api/durdur", {}).catch(() => {});
    kutu.replaceChildren(oge("p", { class: "not" }, "Açıklama durduruldu. Yeniden başlatmak için bir model veya yöntem seçin. ",
      oge("button", { class: "baglanti", onclick: acikla }, "Yeniden dene")));
  } }, "Durdur");
  kutu.replaceChildren(oge("p", { class: "not" }, cumle ? "Cümleler tek tek çıkarılıp model yeniden çalıştırılıyor… " : model === "berturk"
    ? "Söz öbekleri gizlenip BERTurk yeniden çalıştırılıyor. Uzun metinlerde birkaç dakika sürebilir. " : "Katkılar hesaplanıyor… ",
    model === "berturk" ? durdur : null));
  try {
    const v = await iste("/api/acikla", { ...istekGovdesi(), model, yontem });
    if (no !== istekNo) return;
    isaretle(v, cumle);
    (cumle ? cumleCiz : obekCiz)(v, model, yontem);
  } catch (e) {
    if (no === istekNo) kutu.replaceChildren(oge("p", { class: "uyari" }, e instanceof TypeError ? "Sunucuya ulaşılamıyor." : e.message));
  } finally { if (no === istekNo) isaretli.classList.remove("bekliyor"); }
}
for (const x of document.querySelectorAll("input[name=model], input[name=yontem], input[name=birim]")) x.onchange = acikla;

/** v.obekler[i].yer, açıklama birimlerinin sırasını gösterir; metindeki işaretle listedeki satır bu yolla eşleşir. */
function isaretle(v, cumle) {
  const enb = Math.max(cumle ? 0.05 : 1e-9, ...v.parcalar.map((p) => Math.abs(p[1])));
  const satir = new Map(v.obekler.flatMap((o, i) => o.yer.map((y) => [y, i])));
  isaretli.replaceChildren(...v.parcalar.map(([m, d, sira]) => {
    const g = Math.abs(d) / enb, i = satir.get(sira);
    if (i === undefined && (g < 0.15 || (cumle && Math.abs(d) < 0.01))) return m;
    const yon = d > 0 ? "bozma" : "onama";
    return oge("mark", { class: g > 0.55 ? "guclu" : null, "data-satir": i,
      style: `background:rgba(var(--${yon}-r),${(0.08 + 0.42 * g).toFixed(2)})`,
      onclick: i === undefined ? () => {} : () => parlat(i, true),
      "data-ipucu": `${d > 0 ? "Bozma" : "Onama"} yönünde. ` + (cumle ? `Etkisi ${ondalik(100 * Math.abs(d), 1)} puan.`
        : i !== undefined ? `Çıkarılırsa bozma olasılığı ${yuzde(v.bozma, 1)} yerine ${yuzde(v.obekler[i].sonra, 1)} olur.` : "Etkisi küçük.") }, m);
  }));
  $("#gosterge").hidden = false;
}

/** Listedeki öbeği metinde, metindeki öbeği listede gösterir. */
function parlat(i, listede) {
  for (const x of document.querySelectorAll(".secildi")) x.classList.remove("secildi");
  const metinde = [...isaretli.querySelectorAll(`[data-satir="${i}"]`)], satir = $(`#katki [data-satir="${i}"]`);
  for (const x of [...metinde, satir]) x?.classList.add("secildi");
  const behavior = matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", m = metinde[0];
  if (listede) satir?.scrollIntoView({ block: "center", behavior });
  else if (m && isaretli.scrollHeight > isaretli.clientHeight + 1)   // geniş ekranda metin kendi içinde kayar, liste yerinde kalır
    isaretli.scrollTo({ top: isaretli.scrollTop + m.getBoundingClientRect().top - isaretli.getBoundingClientRect().top - isaretli.clientHeight / 2, behavior });
  else m?.scrollIntoView({ block: "nearest", behavior });
}

function obekCiz(v, model, yontem) {
  const enb = Math.max(1e-9, ...v.obekler.map((o) => Math.abs(o.katki)));
  const liste = (yon, baslik, c) => {
    const x = v.obekler.map((o, i) => [o, i]).filter(([o]) => o.katki * yon > 0);
    return [oge("h3", { class: "yon " + c }, baslik), x.length ? oge("ul", { class: "obekler " + c }, x.map(([o, i]) =>
      oge("li", {}, oge("button", { "data-satir": i, onclick: () => parlat(i) },
        oge("span", { class: "oz" }, `“${o.obek}”`, o.yer.length > 1 ? oge("span", { class: "soluk" }, ` ${o.yer.length} kez`) : null),
        oge("span", { class: "olcek" }, oge("i", { style: `width:${Math.max(2, 100 * Math.abs(o.katki) / enb)}%` })),
        oge("span", { class: "soluk" }, Math.abs(v.bozma - o.sonra) < 0.005 ? "Tek başına çıkarılması tahmini değiştirmiyor"
          : `Çıkarılırsa bozma olasılığı ${yuzde(v.bozma)} → ${yuzde(o.sonra)}`,
          (v.bozma >= v.esik) !== (o.sonra >= v.esik) ? oge("strong", {}, ". Tahmin döner") : null)))))
      : oge("p", { class: "not" }, "Belirgin bir öbek yok.")];
  };
  const b = liste(1, "Bozmaya iten söz öbekleri", "b"), o = liste(-1, "Onamaya iten söz öbekleri", "o");
  const yapisal = (v.yapisal ?? []).filter((x) => Math.abs(x[1]) > 1e-6);
  $("#katki").replaceChildren(
    ...(yapisal.length ? [oge("div", { class: "yapisal" }, oge("p", { class: "not" }, "Metin dışı bilgilerin etkisi (ortalama bir karara göre):"),
      ...yapisal.map(([ad, d]) => oge("div", { class: "yapisal-satir " + (d > 0 ? "b" : "o"), "data-ipucu": `Katkı ${ondalik(d, 3)} (logit)` },
        oge("span", {}, ad), oge("strong", {}, `${d > 0 ? "Bozmaya" : "Onamaya"} iter`))))] : []),
    ...(v.bozma >= v.esik ? [...b, ...o] : [...o, ...b]),
    oge("p", { class: "not", style: "margin-top:12px" },
      `${AD[model]}, ${yontem.toUpperCase()}, ${ondalik(v.sn, 1)} sn. `,
      v.kisaltildi ? "Metin uzun olduğu için BERTurk yalnızca baş ve son bölümünü okudu. " : "",
      "Çubuk, öbeğin modeldeki ağırlığıdır. Modelin neye baktığını gösterir; hukuki gerekçe yerine geçmez."));
}

/** Tahmini en çok değiştiren cümleler: cümle çıkarılınca bozma olasılığı nereden nereye gidiyor? */
function cumleCiz(v, model) {
  const etkili = v.parcalar.filter((x) => Math.abs(x[1]) >= 0.01).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, 5);
  $("#katki").replaceChildren(
    etkili.length ? oge("p", { class: "not" }, "Tahmini en çok etkileyen cümleler, etkisi büyükten küçüğe:")
      : oge("p", {}, "Hiçbir cümle tek başına olasılığı 1 puandan fazla değiştirmiyor."),
    ...etkili.map(([m, d]) => {
      const sonra = v.bozma - d, doner = (v.bozma >= v.esik) !== (sonra >= v.esik);
      return oge("div", { class: "cumle " + (d > 0 ? "b" : "o") },
        oge("strong", {}, `${d > 0 ? "Bozmaya" : "Onamaya"} itiyor`),
        oge("span", { class: "soluk" }, ` Çıkarılırsa bozma olasılığı ${yuzde(v.bozma)} yerine ${yuzde(sonra)} olur.${doner ? " Tahmin tersine döner." : ""}`),
        oge("p", { tabindex: "0" }, m));
    }),
    oge("p", { class: "not", style: "margin-top:12px" }, `${AD[model]}, ${ondalik(v.sn, 1)} sn. `,
      v.kisaltildi ? "Metin uzun olduğu için BERTurk yalnızca baş ve son bölümünü okudu. " : "",
      "Modelin dayandığı cümleleri gösterir; hukuki gerekçe yerine geçmez."));
}

/* ---------- Sonuç, hata ve yöntem sayfaları ---------- */
let cizildi = false;
async function sonuclariCiz() {
  if (cizildi) return;
  cizildi = true;
  try {
    const s = await iste("/api/sonuclar");
    sonucSayfasi(s); hataSayfasi(s); dilSayfasi(s); yontemSayfasi(s);
  } catch (e) {
    cizildi = false;
    for (const x of ["#sonuc", "#hata-s", "#dil", "#yontem"]) $(x).replaceChildren(oge("p", { class: "uyari" }, "Sonuçlar yüklenemedi. Sunucuyu ve results klasörünü kontrol edip sayfayı yenileyin."));
  }
}
const p = (...c) => oge("p", {}, ...c), h2 = (t) => oge("h2", {}, t), h3 = (t) => oge("h3", {}, t);
const tablo = (bas, satirlar) => oge("div", { class: "tablo" }, oge("table", {},
  oge("thead", {}, oge("tr", {}, bas.map((b) => oge("th", { scope: "col" }, b)))),
  oge("tbody", {}, satirlar.map((r) => r.length === 1 ? oge("tr", { class: "ayrac" }, oge("td", { colspan: bas.length }, r[0]))
    : oge("tr", {}, r.map((h) => oge("td", {}, h)))))));

const SIRA = ["cogunluk", "bicim", "tfidf", "obek", "hukuki", "berturk", "berturk_legal"];
function noktaGrafik(olcut) {
  const x = (d) => (100 * (d - 0.3)) / 0.7;   // eksen 0,3 – 1,0
  return oge("div", {}, SIRA.filter((m) => olcut[m]).map((m) => {
    const o = olcut[m].test, [a, b] = o.makro_f1_ga;
    return oge("div", { class: "nokta" + (m === "tfidf" || m === "berturk" ? " ana" : ""), "data-ipucu": `${AD[m]}: Makro F1 ${ondalik(o.makro_f1)} (%95 güven aralığı ${ondalik(a)} – ${ondalik(b)})` },
      oge("span", { class: "ad" }, AD[m]),
      oge("div", { class: "alan" }, oge("i", { class: "ga", style: `left:${x(a)}%;width:${x(b) - x(a)}%` }), oge("i", { class: "n", style: `left:${x(o.makro_f1)}%` })),
      oge("span", { class: "d" }, ondalik(o.makro_f1, 2)));
  }), oge("div", { class: "eksen" }, oge("span", {}, "0,3"), oge("span", {}, "1,0")));
}

function sonucSayfasi({ olcutler: o, analiz: a, karsilastirma: kr, daire_etkisi: de, hukuki: hk, emsal_degerlendirme: ed }) {
  const T = o.olgu.tfidf.test, B = o.olgu.berturk?.test, G = o.gerekce.tfidf.test, F = o.olgu.bicim.test, T2 = o.olgu.tfidf.gelecek;
  const s = $("#sonuc");
  const mc = a?.mcnemar?.olgu;
  const fark = B ? B.makro_f1 - T.makro_f1 : 0, anlamli = mc && mc.p < 0.05;
  s.replaceChildren(
    h2(!B ? "TF-IDF sonuçları (BERTurk henüz eğitilmedi)"
      : !anlamli ? "Olay anlatımından tahminde BERTurk ile TF-IDF arasında anlamlı bir fark yok"
      : fark > 0 ? "Olay anlatımından tahminde BERTurk, TF-IDF modelini geçiyor" : "Olay anlatımından tahminde TF-IDF, BERTurk modelini geçiyor"),
    p(B ? `Test kümesindeki ${sayi(T.n)} kararda Makro F1 BERTurk için ${ondalik(B.makro_f1)}, TF-IDF için ${ondalik(T.makro_f1)}. ` : "",
      mc ? `McNemar testi p = ${mc.p < 0.001 ? "0,001'den küçük" : ondalik(mc.p)}. ` : "",
      `Yalnızca metnin uzunluğuna ve daireye bakan kontrol modeli bile ${ondalik(F.makro_f1)} alıyor; başarının önemli bir kısmı kararların yazılış biçiminden geliyor.`),
    ...(hk ? hukukiBolumu(hk) : []),
    ...(ed ? emsalAramaBolumu(ed) : []),
    h3("Makro F1, test kümesi"),
    oge("div", { class: "anahtar" }, oge("span", {}, "Nokta: Makro F1"), oge("span", {}, oge("i", { style: "background:#a9b5be;height:4px;vertical-align:3px" }), "%95 güven aralığı")),
    oge("div", { class: "ikili" },
      oge("div", {}, oge("h4", {}, "Yalnızca olaylar (gerçek tahmin görevi)"), noktaGrafik(o.olgu)),
      oge("div", {}, oge("h4", {}, "Olaylar ve gerekçe (üst sınır)"), noktaGrafik(o.gerekce))),
    h3("Tüm ölçütler"),
    tablo(["Model", "Makro F1", "Doğruluk", "AUC", "Onama F1", "Bozma F1", "Hukuk", "Ceza"],
      ["olgu", "gerekce"].flatMap((g) => [[g === "olgu" ? "Yalnızca olaylar" : "Olaylar ve gerekçe"],
        ...SIRA.filter((m) => o[g][m]).map((m) => { const t = o[g][m].test; return [AD[m], t.makro_f1, t.dogruluk, t.auc, t.onama.f1, t.bozma.f1, t.makro_f1_hukuk, t.makro_f1_ceza].map((x) => typeof x === "number" ? ondalik(x) : x); })])),
    oge("p", { class: "not", style: "margin-top:8px" }, "Hukuk ve Ceza sütunları, o alandaki test kararlarının Makro F1 değeridir."),
    h3("Karışıklık matrisleri, yalnızca olaylar"),
    oge("div", { class: "ikili" }, ["tfidf", "obek", "berturk"].filter((m) => o.olgu[m]).map((m) => {
      const k = o.olgu[m].test.karisiklik;
      return oge("div", {}, oge("h4", {}, AD[m]), tablo(["Gerçek karar", "Onama tahmini", "Bozma tahmini"], [["Onama", sayi(k[0][0]), sayi(k[0][1])], ["Bozma", sayi(k[1][0]), sayi(k[1][1])]]));
    })),
    ...(a ? [
      h3("TF-IDF modelinin genel olarak baktığı söz öbekleri"),
      p("Eğitim kararlarının en az %1'inde geçen öbekler arasında, geçtiği kararlarda ortalama SHAP katkısı en büyük olanlar."),
      oge("div", { class: "ikili" },
        ...[["ONAMA", "o", "Onamaya iten"], ["BOZMA", "b", "Bozmaya iten"]].map(([k, c, t]) => oge("div", {}, oge("h4", {}, t),
          oge("div", { class: "kelimeler " + c }, a.kuresel[k].map(([m, w, n]) => oge("span", { "data-ipucu": `${sayi(n)} eğitim kararında geçiyor, ortalama katkı ${ondalik(w, 2)}` }, m)))))),
      h3("Açıklamalar modele ne kadar sadık?"),
      p("Açıklamanın en etkili bulduğu 5 söz öbeği metinden silindiğinde modelin kendi tahminine verdiği olasılık ne kadar düşüyor? En az aynı sayıda kelime içeren rastgele öbekleri silmekten çok daha fazla düşmesi, işaretlenen öbeklerin gerçekten kullanıldığını gösterir."),
      oge("div", { class: "anahtar" }, oge("span", {}, oge("i", { style: "background:var(--murekkep)" }), "En etkili 5 öbek silinince"), oge("span", {}, oge("i", { style: "background:#a9b5be" }), "Rastgele öbekler silinince")),
      ...sadakat(a.sadakat)] : []),
    ...(T2 ? [h3("Yeni yıllara aktarım"),
      p(`2025 ve sonrasına ait ${sayi(T2.n)} karar eğitimde ve ayar seçiminde hiç kullanılmadı. Tabloda BERTurk modellerinin üç ayrı eğitiminin ortalaması ve sapması var.`),
      ...(kr ? [tablo(["Model", "Genel test", "2025 ve sonrası"], ["olgu", "gerekce"].flatMap((g) => [[g === "olgu" ? "Yalnızca olaylar" : "Olaylar ve gerekçe"],
        ...Object.entries(kr[g].makro_f1).map(([m, x]) => [AD[m], ...["test", "gelecek"].map((k) => ondalik(x[k].ortalama) + (x[k].sapma === null ? "" : ` ± ${ondalik(x[k].sapma)}`))])]))] : [])] : []),
    ...(de ? [h3("Sonucu daireden belli olan kararlar"),
      p(`Bazı hukuk dairelerinde kullanılan kararların neredeyse tamamı bozma, çünkü onamaları olay anlatımı içermediği için elendi. Testte ${sayi(de.test.cikan)}, 2025 ve sonrasında ${sayi(de.gelecek.cikan)} karar böyle. Onlar çıkarılınca Makro F1 düşüyor:`),
      tablo(["Yalnızca olaylar", "Test, hepsi", "Test, kalanlar", "2025+, hepsi", "2025+, kalanlar"],
        Object.keys(de.test.olgu).map((m) => [AD[m], ...["test", "gelecek"].flatMap((k) => de[k].olgu[m].map((x) => ondalik(x)))]))] : []));
}

function sadakat(s) {
  const enb = Math.max(...Object.values(s).map((x) => x.en_etkili), 0.01);
  return Object.entries(s).map(([k, x]) => {
    const [m, y] = k.split("_");
    const cubuk = (d, c) => oge("div", { class: "d" }, oge("i", { class: c, style: `width:${Math.max(0, 85 * d / enb)}%` }), oge("span", {}, ondalik(100 * d, 1) + " puan"));
    return oge("div", { class: "cubuklu", "data-ipucu": `${x.n} test kararı üzerinde ortalama; karar başına ortalama ${ondalik(x.silinen_kelime, 0)} kelime silindi` }, oge("span", {}, `${AD[m].split(" ")[0]}, ${y.toUpperCase()}`),
      oge("div", {}, cubuk(x.en_etkili, ""), cubuk(x.rastgele, "acik")));
  });
}

/** Ham olasılığı, "Karar incele" sayfasındaki gibi düzeltir (sıcaklık ölçekleme). */
const duzelt = (p, T) => { const q = Math.min(1 - 1e-6, Math.max(1e-6, p)); return 1 / (1 + Math.exp(-Math.log(q / (1 - q)) / T)); };

function hataSayfasi({ analiz: a, karsilastirma: kr }) {
  const T = { berturk: kr?.olgu.kalibrasyon.berturk?.sicaklik ?? 1 };
  const s = $("#hata-s");
  if (!a) { s.replaceChildren(h2("Hata analizi henüz üretilmedi"), p("Terminalde ", oge("code", {}, "python src/analiz.py"), " komutunu çalıştırın.")); return; }
  const mc = a.mcnemar.olgu, modeller = Object.keys(a.kirilim), bozukluk = (x) => (x[1] ? `${yuzde(x[0])} (${sayi(x[1])} karar)` : "–");
  const kir = (alan) => tablo([alan === "guven" ? "Modelin güveni" : "Metin uzunluğu", ...modeller.map((m) => AD[m])],
    Object.keys(a.kirilim[modeller[0]][alan]).map((g) => [g.replace(/^(.*)%$/, "%$1"), ...modeller.map((m) => bozukluk(a.kirilim[m][alan][g]))]));
  s.replaceChildren(
    h2("Modeller nerede yanılıyor?"),
    ...(mc ? [p(`İki model ${sayi(mc.ikisi_de_dogru)} kararı birlikte doğru, ${sayi(mc.ikisi_de_yanlis)} kararı birlikte yanlış biliyor. ${sayi(mc.yalniz_tfidf_dogru)} kararda yalnızca TF-IDF, ${sayi(mc.yalniz_bert_dogru)} kararda yalnızca BERTurk doğru.`)] : []),
    h3("Hata oranı, modelin güvenine göre"), kir("guven"),
    h3("Hata oranı, metin uzunluğuna göre"), kir("uzunluk"),
    oge("p", { class: "not", style: "margin-top:8px" }, "Güven tablosu modellerin düzeltilmemiş güvenini kullanır. BERTurk kendine fazla güvendiği için “Karar incele” sayfasında ve aşağıdaki örneklerde olasılığı düzeltilmiş gösterilir; tahmin edilen sonuç değişmez."),
    h3("Belirgin hata örnekleri"),
    p("Modellerin en emin olduğu yanlış tahminler. İşaretli söz öbekleri, TF-IDF modelini yanlış sınıfa en çok itenlerdir."),
    ...a.hatalar.map((v) => vaka(v, T)));
}
function vaka(v, T) {
  const g = v.gercek ? "Bozma" : "Onama", t = v.gercek ? "o" : "b";
  const q = oge("blockquote", { class: "kisa" }, v.olgu);
  return oge("article", { class: "vaka" },
    oge("header", {}, oge("strong", {}, `${v.daire}, ${v.esas} E., ${v.karar} K.`),
      oge("span", {}, `Gerçek: ${g}. `, oge("span", { class: "soluk" }, "Bozma olasılığı: " + Object.entries(v.p).map(([m, x]) => `${AD[m]} ${yuzde(T[m] ? duzelt(x, T[m]) : x)}`).join(", ")))),
    q, oge("div", { class: "kelimeler " + t }, v.yaniltan.map((k) => oge("span", {}, k))),
    oge("div", { class: "eylem" },
      oge("button", { class: "baglanti", onclick: (o) => { o.target.textContent = q.classList.toggle("kisa") ? "Tamamını göster" : "Kısalt"; } }, "Tamamını göster"),
      oge("button", { class: "baglanti", onclick: () => {
        sayfaAc("incele");
        metniKoy(v[secili("girdi")], `${v.daire}, ${v.esas} E., ${v.karar} K. (test kümesinden)`, { ...v, gercek: g.toLocaleUpperCase("tr") });
        tahminEt();
      } }, "Bu kararı incele")));
}

const YAZILIS = { kelime: ["Kelimenin kendisi", "görülmemiştir"], ilk5: ["İlk 5 harf", "görül"], kok: ["Kök", "görmek"], kok_olumsuz: ["Kök + olumsuzluk", "görmek_DEĞİL"],
  parca: ["BERTurk parçaları", "kelimeden kısa parçalar"], harf: ["Harf grupları", "3-5 harflik parçalar"] };
function dilSayfasi({ bicimbilim: d, kaliplar: kl, obek: ob }) {
  const s = $("#dil"), G = { olgu: "Yalnızca olaylar", gerekce: "Olaylar ve gerekçe" };
  const isaret = (x) => (x >= 0.0005 ? "+" : x <= -0.0005 ? "−" : "") + ondalik(Math.abs(x));
  s.replaceChildren(
    h2("Türkçenin ekleri ve hukuk dilinin kalıpları"),
    ...(d ? [h3("Kelimeleri köke indirmek işe yarıyor mu?"),
      p("Türkçede bir kelime ek alarak onlarca biçime girer. Aynı TF-IDF modeli, kelimelerin altı farklı yazılışıyla eğitildi. Fark sütunu kelimenin kendisine göre değişimi ve %95 güven aralığını gösterir; aralık sıfırı içeriyorsa fark anlamlı değildir."),
      tablo(["Yazılış", "Örnek", "Farklı birim", "Test", "Fark", "2025 ve sonrası"], Object.keys(G).flatMap((g) => [[G[g]],
        ...Object.entries(d[g].yazilislar).map(([y, x]) => [YAZILIS[y][0], YAZILIS[y][1], x.sozluk ? sayi(x.sozluk) : "–", ondalik(x.test.makro_f1),
          y === "kelime" ? "–" : `${isaret(x.test.makro_f1 - d[g].yazilislar.kelime.test.makro_f1)} (${x.test.kelimeden_fark_ga.map(isaret).join("; ")})`, ondalik(x.gelecek.makro_f1)])])),
      h3("Az veri olsaydı?"),
      p("Aynı karşılaştırma, rastgele seçilmiş daha az eğitim kararıyla. Her sayı beş denemenin test Makro F1 ortalamasıdır."),
      tablo(["Eğitim kararı", ...["kelime", "ilk5", "kok", "kok_olumsuz"].map((y) => YAZILIS[y][0])], Object.keys(G).flatMap((g) => [[G[g]],
        ...Object.entries(d[g].az_veri).map(([n, x]) => [sayi(+n), ...["kelime", "ilk5", "kok", "kok_olumsuz"].map((y) => ondalik(x[y].ortalama))])]))] : []),
    ...(ob ? obekBolumu(ob, G, isaret) : []),
    ...(kl ? [h3("Kararlarla birlikte görülen kalıp ifadeler"),
      p("Eğitim kararlarından seçildi. “Beklenen”, aynı dairelerin genel bozma oranıdır: ifade bundan ne kadar ayrışıyorsa o kadar bilgi taşır. Birlikte görülmek, sonucun nedeni olmak demek değildir."),
      ...Object.keys(G).flatMap((g) => [oge("h4", {}, G[g]), tablo(["İfade", "Geçtiği karar", "Bozulan", "Beklenen", "Testte bozulan", "Testte beklenen"],
        [["BOZMA", "Bozma kararlarında daha sık"], ["ONAMA", "Onama kararlarında daha sık"]].flatMap(([y, t]) => [[t],
          ...kl[g][y].map((k) => [k.ifade, sayi(k.egitim.n), yuzde(k.egitim.bozma), yuzde(k.egitim.beklenen), k.test.n ? `${yuzde(k.test.bozma)} (${sayi(k.test.n)})` : "–", k.test.n ? yuzde(k.test.beklenen) : "–"])]))]),
      h3("Kalıplar yeni kararlarda da geçerli mi?"),
      p("Eğitimde belirgin bulunan kalıpların yüzde kaçı başka kararlarda da aynı yönü gösteriyor? %50, yazı tura atmak kadar bilgi demektir."),
      tablo(["Girdi", "Kalıbın yönü", "Test", "2025 ve sonrası"], Object.keys(G).flatMap((g) => ["BOZMA", "ONAMA"].map((y) => [G[g], buyuk(y),
        ...["test", "gelecek"].map((k) => { const x = kl[g].suren[`${y}_${k}`]; return `${yuzde(x.ayni_yon)} (${sayi(x.n)} kalıp)`; })])))] : []),
    ...(d || kl ? [] : [p("Henüz üretilmedi. Terminalde ", oge("code", {}, "python src/bicimbilim.py"), " ve ", oge("code", {}, "python src/kalip_ifadeler.py"), " komutlarını çalıştırın.")]));
}

/** Emsal araması: klasik yöntem ile BERT tabanlı cümle modellerinin karşılaştırması (src/emsal_degerlendir.py). */
function emsalAramaBolumu(ed) {
  const AD2 = { tfidf: "TF-IDF", lsa: "LSA", klasik_karma: "Klasik karma (TF-IDF + LSA, mevcut)" };
  const ad = (k) => {
    if (AD2[k]) return AD2[k];
    const [m, kel] = k.split("+");
    return (ed.modeller?.[m]?.ad ?? m) + (kel ? " + kelime" : "");
  };
  const satir = Object.entries(ed.yontemler).map(([k, x]) => [oge(k === ed.en_iyi ? "strong" : "span", {}, ad(k)),
    ondalik(x.p10), ondalik(x.ndcg10), ondalik(x.mrr), yuzde(x.gunluk_ortalama)]);
  const bert = Object.keys(ed.yontemler).some((k) => !AD2[k]);
  return [h3("Emsal araması: klasik yöntem mi, BERT mi?"),
    p(`Aynı ${sayi(ed.belge)} kararlık havuzda arama yöntemleri iki ölçütle karşılaştırıldı. `
      + `Resmi dava türü ölçütü: ${ed.olcut1_sinif} dava türünden ${ed.olcut1_sorgu.olcum} kararın olay anlatımı sorgu yapıldı; aynı resmi dava türündeki kararlar ilgili sayıldı. `
      + `Gündelik dil ölçütü: ${ed.gunluk_sorgular.length} kısa, gündelik anlatım; ilk 20 sonucun doğru konuda olma oranı.`),
    tablo(["Yöntem", "P@10", "nDCG@10", "MRR", "Gündelik dil, isabet@20"], satir),
    oge("p", { class: "not", style: "margin-top:8px" }, "P@10: ilk 10 sonucun ilgili olanlarının oranı. nDCG@10: ilgili sonuçların üst sıralarda olmasını da ödüllendirir. "
      + "MRR: ilk ilgili sonucun sırasının tersi. Kalın satır en iyi yöntem. Gündelik dil ölçütünün sorguları, terim sözlüğünü geliştirirken de kullanıldığı için bu sütundaki sayılar iyimserdir; "
      + "tarafsız ölçüt resmi dava türüdür."
      + (bert ? "" : " BERT sonuçları için Colab'da colab/emsal_bert.ipynb çalıştırılmalıdır."))];
}

/** Temyizden önce tahmin modeli (src/egit_hukuki.py): karşılaştırma ve kalibrasyon. */
function hukukiBolumu(hk) {
  const K = hk.kumeler, M = ["hukuki", "tfidf", "obek", "berturk"].filter((m) => K.test.modeller[m]);
  const isaret = (x) => (x >= 0.0005 ? "+" : x <= -0.0005 ? "−" : "") + ondalik(Math.abs(x));
  const ga = (x) => x ? ` (${x.map(isaret).join("; ")})` : "";
  return [h3("Temyizden önce tahmin modeli"),
    p(`Arayüzün ana modeli. Olay anlatımındaki hukuki söz öbekleri (${sayi(hk.sozluk.secili)} öbek), dosyayı inceleyecek daire ve yerel mahkeme türü birlikte kullanılır. `
      + `Öbekler istatistiksel kalıplardan seçildi; kurum adları, anonimleştirme kalıntıları ve tarih/numara artıkları ayıklandı, kalanlardan aynı daire içinde onama ile bozmayı ayıranlar tutuldu. `
      + `Olasılıklar kalibre edildi; bozma kararı için eşik ${yuzde(hk.esik)}.`),
    tablo(["Makro F1", "Test", "Test, kalanlar", "2025 ve sonrası", "2025+, kalanlar"], M.map((m) => {
      const t = K.test.modeller[m], g = K.gelecek.modeller[m];
      return [AD[m], ondalik(t.makro_f1), ondalik(t.makro_f1_kalan), ondalik(g.makro_f1), ondalik(g.makro_f1_kalan)];
    })),
    oge("p", { class: "not", style: "margin-top:8px" }, "“Kalanlar”: sonucu daireden belli olan kararlar (bir dairenin kararlarının %90'ından fazlası aynı sonuç) çıkarılınca. "
      + `TF-IDF'e göre fark ve %95 güven aralığı: test ${isaret(K.test.modeller.hukuki.makro_f1 - K.test.modeller.tfidf.makro_f1)}${ga(K.test.modeller.hukuki.tfidf_fark_ga)}, `
      + `2025+ ${isaret(K.gelecek.modeller.hukuki.makro_f1 - K.gelecek.modeller.tfidf.makro_f1)}${ga(K.gelecek.modeller.hukuki.tfidf_fark_ga)}. Aralık sıfırı içeriyorsa fark anlamlı değildir.`),
    oge("h4", {}, "Olasılıklar ne kadar güvenilir?"),
    p("Model bir karara %70 bozma olasılığı verdiğinde, gerçekten de bu tür kararların yaklaşık %70'i bozulmuş olmalı. Tablo, olasılık aralıklarına düşen kararların gerçek bozma oranını gösteriyor."),
    tablo(["Bozma olasılığı", "Test: karar", "Test: gerçek bozma", "2025+: karar", "2025+: gerçek bozma"],
      K.test.kalibrasyon.map((x, i) => { const y = K.gelecek.kalibrasyon[i];
        return [x.aralik, sayi(x.n), x.gercek_bozma == null ? "–" : yuzde(x.gercek_bozma), sayi(y.n), y.gercek_bozma == null ? "–" : yuzde(y.gercek_bozma)]; })),
    oge("p", { class: "not", style: "margin-top:8px" }, `Beklenen kalibrasyon hatası: test ${yuzde(K.test.modeller.hukuki.ece, 1)}, 2025+ ${yuzde(K.gelecek.modeller.hukuki.ece, 1)}.`),
    oge("h4", {}, "Modelin en çok baktığı hukuki öbekler"),
    oge("div", { class: "ikili" }, ...[["ONAMA", "o", "Onamaya iten"], ["BOZMA", "b", "Bozmaya iten"]].map(([k, c, t]) => oge("div", {}, oge("h4", {}, t),
      oge("div", { class: "kelimeler " + c }, hk.en_etkili[k].map(([m, w, z]) => oge("span", { "data-ipucu": `Katsayı ${ondalik(w, 2)}; daire içi ayrım z = ${ondalik(z, 1)}` }, m))))))];
}

/** Söz öbekleriyle tahmin: kelime yerine kalıp ifadeleri okuyan model (src/egit_obek.py). */
function obekBolumu(ob, G, isaret) {
  const Y = { kelime: "Kelime ve kelime ikilileri", obek: "Söz öbekleri + kalan kelimeler", yalniz_obek: "Yalnızca söz öbekleri" };
  const fark = (x, k, g) => (x[k].kelimeden_fark_ga ? `${isaret(x[k].makro_f1 - ob[g].kelime[k].makro_f1)} (${x[k].kelimeden_fark_ga.map(isaret).join("; ")})` : "–");
  return [h3("Söz öbekleriyle tahmin"),
    p("Metin, eğitim kararlarında sık geçen ve kelimeleri tesadüften çok daha sık yan yana gelen kalıplara bölündü: “davalı vekili tarafından temyiz edilmiştir”, “hal böyle olunca” gibi. Her öbek modelde tek bir öznitelik olur. Yeni kararlarda kelime modelinin gerisinde kaldığı için bu model “Karar incele” sayfasında yer almaz. Fark sütunu kelime modeline göre değişimi ve %95 güven aralığını gösterir."),
    tablo(["Yazılış", "Öbek sayısı", "Test", "Fark", "2025 ve sonrası", "Fark"], Object.keys(G).flatMap((g) => [[G[g]],
      ...Object.keys(Y).filter((y) => ob[g][y]).map((y) => { const x = ob[g][y];
        return [Y[y], x.obek_sayisi ? sayi(x.obek_sayisi) : "–", ondalik(x.test.makro_f1), fark(x, "test", g), ondalik(x.gelecek.makro_f1), fark(x, "gelecek", g)]; })])),
    oge("p", { class: "not", style: "margin-top:8px" }, `Kelimelerin yaklaşık ${yuzde(ob.olgu.obek.kelime_kapsami)}'ı bir öbeğin içinde kalıyor. Öbek sözlüğünün eşikleri (en az kaç kararda geçtiği ve PMI) ve C, doğrulama kümesinde seçildi.`),
    ...Object.keys(G).flatMap((g) => ob[g].en_etkili ? [oge("h4", {}, `Modelin en çok baktığı öbekler: ${G[g].toLocaleLowerCase("tr")}`),
      oge("div", { class: "ikili" }, ...[["ONAMA", "o", "Onamaya iten"], ["BOZMA", "b", "Bozmaya iten"]].map(([k, c, t]) => oge("div", {}, oge("h4", {}, t),
        oge("div", { class: "kelimeler " + c }, ob[g].en_etkili[k].map(([m, w]) => oge("span", { "data-ipucu": `Katsayı ${ondalik(w, 2)}` }, m))))))] : [])];
}

function yontemSayfasi({ veri: d }) {
  const bag = (u, t) => oge("a", { href: u, target: "_blank", rel: "noreferrer" }, t);
  const li = (...c) => oge("li", {}, ...c);
  const K = { egitim: "Eğitim", dogrulama: "Doğrulama", test: "Test", gelecek: "Gelecek (2025 ve sonrası)" };
  $("#yontem").replaceChildren(
    h2(`${sayi(d.ham)} Yargıtay kararından ${sayi(d.kalan)} etiketli olay anlatımı`),
    p("Bir karar verilmeden önce bilinenlere, yani taraf iddialarına ve yerel mahkeme kararına bakarak Yargıtay'ın hükmü onayacağını mı bozacağını mı tahmin ediyoruz."),
    h3("Neden LEXTREME değil?"),
    p("LEXTREME'in Türkçe alt kümesi Yargıtay değil Anayasa Mahkemesi kararlarından oluşuyor ve etiketleri “ihlal / ihlal yok”. Onama/bozma etiketi içermediği için Yargıtay karar arşivinden rastgele bir örneklem alındı ve Yargıtay'ın karar arama sitesinden toplanan daha yeni kararlarla birleştirildi."),
    h3("Adımlar"),
    oge("ol", {}, li("Etiket, kararın hüküm fıkrasından (ONANMASINA / BOZULMASINA) kurallarla çıkarıldı. Kısmi ve düzeltilerek onama kararları elendi."),
      li("Metin, Yargıtay'ın değerlendirmesinin başladığı yerden ikiye bölündü. Ana deneyde yalnızca ilk kısım kullanıldı."),
      li("Gerekçeli deneyde hüküm fıkrası ve “temyiz itirazlarının reddiyle” gibi sonucu doğrudan söyleyen ifadeler silindi."),
      li("Tarih, dosya numarası ve tutarlar genel simgelerle değiştirildi; usul kalıpları ve tebliğname görüşü çıkarıldı."),
      li("Birbirinin neredeyse aynısı olan seri dava kararlarından yalnızca biri tutuldu, böylece test kararlarının benzeri eğitimde yer almadı.")),
    h3("Kümeler"),
    tablo(["Küme", "Karar", "Onama", "Bozma", "Ceza dairesi", "Ortanca kelime"], Object.entries(d.kumeler).map(([k, x]) => [K[k], x.toplam, x.onama, x.bozma, x.ceza, x.olgu_medyan_kelime].map((y) => typeof y === "number" ? sayi(y) : y))),
    h3("Elenen kararlar"),
    tablo(["Neden", "Karar"], Object.entries(d.elenen).map(([k, x]) => [k[0].toLocaleUpperCase("tr") + k.slice(1), sayi(x)])),
    h3("Modeller"),
    oge("ul", {}, li("TF-IDF + Lojistik Regresyon: bir ve iki kelimelik öbekler, sınıf ağırlıklı. SHAP değerleri doğrusal model için kesin hesaplanır."),
      li("Hukuki öbek + daire (ana model): hukuki söz öbekleri, Yargıtay dairesi ve yerel mahkeme türü; olasılıklar kalibre edilir. Yalnızca olay anlatımını okur."),
      li("Söz öbeği + Lojistik Regresyon: metin, eğitim kararlarından PMI ile öğrenilen 2-5 kelimelik kalıp ifadelere bölünür; öbeğe girmeyen kelimeler tek başına kalır. Yalnızca karşılaştırma için eğitildi."),
      li("BERTurk (dbmdz/bert-base-turkish-cased) ve hukuk metinleriyle eğitilmiş BERTurk-Legal (KocLab-Bilkent/BERTurk-Legal): bütün katmanlar ince ayarlandı, her eğitim üç kez tekrarlandı. Arayüzde BERTurk olasılıkları düzeltilmiş (kalibre) gösterilir. 512 parçayı aşan metinlerde baş ve son bölüm okunur."),
      li("Kontrol modelleri: çoğunluk sınıfı ve yalnızca metin uzunluğu ile daireye bakan lojistik regresyon.")),
    h3("Açıklamalar"),
    p("Hukukçular tek kelimeye değil söz öbeğine baktığı için SHAP ve LIME bütün modellerde söz öbeği düzeyinde gösterilir. Öbekler, eğitim kararlarında kelimelerin yan yana gelme gücü ve Türkçenin öbek düzeniyle bulunur; onama/bozma etiketi kullanılmaz."),
    h3("Sınırlar"),
    oge("ul", {}, li("Olay anlatımı içermeyen kısa kararlar elendiği için veri, Yargıtay'ın tüm kararlarını temsil etmez."),
      li("Olay özeti karardan sonra Yargıtay tarafından yazılır; hangi ayrıntının anlatıldığı sonuçtan etkilenmiş olabilir."),
      li("Gerekçeli girdide bazı bozma kararlarında kanun yolu maddeleri (ör. CMUK 321) kaldı."),
      li("Etiketler kurallarla üretildi, hukukçu denetiminden geçmedi."),
      li("Araç eğitim amaçlıdır ve hukuki görüş yerine geçmez.")),
    h3("Kaynaklar"),
    oge("ul", {}, li(bag("https://huggingface.co/datasets/altaidevorg/yargitay-karar-data-raw", "altaidevorg/yargitay-karar-data-raw"), " (CC), Yargıtay karar arşivi"),
      li(bag("https://karararama.yargitay.gov.tr", "Yargıtay Karar Arama"), ", resmi karar türleriyle birlikte"),
      li(bag("https://huggingface.co/dbmdz/bert-base-turkish-cased", "BERTurk"), ", Stefan Schweter"),
      li(bag("https://huggingface.co/KocLab-Bilkent/BERTurk-Legal", "BERTurk-Legal"), ", Koç Lab, Bilkent"),
      li(bag("https://arxiv.org/abs/2301.13126", "LEXTREME"), ", Niklaus ve diğerleri, 2023"),
      li(bag("https://doi.org/10.1016/j.ipm.2021.102684", "Mumcuoğlu ve diğerleri, 2021"), ", Türk yüksek mahkemelerinde karar tahmini"),
      li(bag("https://arxiv.org/abs/1705.07874", "SHAP"), " ve ", bag("https://arxiv.org/abs/1602.04938", "LIME"))));
}

girdiNotu();
sayfaAc(location.hash.slice(1) || "incele");

/* ---------- Yazdırılabilir rapor ---------- */
async function raporYazdir() {
  const dugme = $("#rapor-dugme");
  if (!sonTahmin) { hataGoster(new Error("Önce hükmü tahmin edin.")); return; }
  dugme.disabled = true; dugme.textContent = "Rapor hazırlanıyor…";
  try {
    const m = sonTahmin.modeller, anaAd = ["hukuki", "berturk", "tfidf", "obek"].find((x) => m[x]), ana = m[anaAd];
    const aciklamaModeli = ["hukuki", "tfidf", "obek"].find((x) => m[x]) ?? anaAd;
    const govde = { ...istekGovdesi(), model: aciklamaModeli };
    const [sh, cu] = await Promise.all([iste("/api/acikla", { ...govde, yontem: "shap" }), iste("/api/acikla", { ...govde, yontem: "cumle" })]);
    const [gd, gy] = guvenDuzeyi(ana);
    const tarih = new Date().toLocaleString("tr-TR", { dateStyle: "long", timeStyle: "short" });
    const bozmaya = sh.obekler.filter((o) => o.katki > 0), onamaya = sh.obekler.filter((o) => o.katki < 0);
    const enb = Math.max(1e-9, ...sh.parcalar.map((x) => Math.abs(x[1])));
    const cumleler = cu.parcalar.filter((x) => Math.abs(x[1]) >= 0.01).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, 4);
    const tb = (bas, satirlar) => oge("table", {}, oge("thead", {}, oge("tr", {}, bas.map((b) => oge("th", {}, b)))),
      oge("tbody", {}, satirlar.map((r) => oge("tr", {}, r.map((h) => oge("td", {}, h))))));
    const liste = (x, bos) => x.length ? oge("ul", {}, x.map((o) => oge("li", {}, `“${o.obek}” `, oge("span", { class: "r-not" }, `(çıkarılırsa ${yuzde(sh.bozma)} → ${yuzde(o.sonra)})`)))) : oge("p", { class: "r-not" }, bos);
    const g = ornek?.gercek ?? sonTahmin.gercek;
    $("#rapor").replaceChildren(
      oge("div", { class: "r-ust" }, oge("span", {}, "Yargıtay Hüküm Tahmini · Ön değerlendirme raporu"), oge("span", {}, tarih)),
      oge("h1", {}, $("#kunye").textContent === BOS_KUNYE ? "Dava dosyası ön değerlendirmesi" : $("#kunye").textContent),
      oge("p", {}, `Daire: ${$("#daire").value || "belirtilmedi"} · Yerel mahkeme: ${ana.mahkeme ?? "–"} · Okunan bölüm: ${secili("girdi") === "olgu" ? "olay anlatımı (Yargıtay incelemesinden önceki kısım)" : "olaylar ve gerekçe"}`),

      oge("h2", {}, "1. Tahmin"),
      oge("div", { class: "r-hukum" }, oge("strong", {}, gd === "belirsiz" ? "Sonuç belirsiz" : buyuk(ana.karar) + " bekleniyor"),
        oge("span", {}, `Bozma olasılığı ${yuzde(ana.bozma)} · ${gy} · karar eşiği ${yuzde(ana.esik ?? 0.5)}`)),
      oge("p", {}, ana.kalibre ? `Model bu düzeyde emin olduğunda, geçmiş Yargıtay kararlarının yaklaşık ${ekli(Math.round(100 * ana.bozma), yuzde(ana.bozma))} bozma ile sonuçlanmıştır.` : "",
        gd === "belirsiz" ? " Olasılık karar eşiğine çok yakın olduğu için sonuç hakkında güçlü bir yargıya varılamaz." : ""),
      ...(ana.daire_bilgi?.tek_sonuclu ? [oge("p", {}, oge("strong", {}, "Uyarı: "), "Bu dairenin onama kararlarının çoğu veri setine alınamadığından olasılık bozma yönünde şişkin olabilir.")] : []),
      ...(g ? [oge("p", { class: "r-not" }, `Kayıttaki gerçek sonuç: ${buyuk(g)} (modele verilmedi).`)] : []),
      tb(["Model", "Bozma olasılığı", "Sonuç"], Object.entries(m).map(([ad, x]) => [AD[ad] + (ad === anaAd ? " (ana model)" : ""), yuzde(x.bozma, 1), buyuk(x.karar)])),

      oge("h2", {}, "2. Tahminin dayanakları"),
      ...((sh.yapisal ?? []).length ? [oge("p", {}, "Metin dışı bilgiler: ", sh.yapisal.map(([a, d]) => `${a} (${d > 0 ? "bozmaya" : "onamaya"} iter)`).join("; "), ".")] : []),
      oge("div", { class: "r-iki" },
        oge("div", {}, oge("strong", {}, "Bozmaya iten söz öbekleri"), liste(bozmaya, "Belirgin bir ifade yok.")),
        oge("div", {}, oge("strong", {}, "Onamaya iten söz öbekleri"), liste(onamaya, "Belirgin bir ifade yok."))),
      oge("p", { class: "r-not" }, `${AD[aciklamaModeli]}, SHAP. Parantezde, öbek metinden çıkarılınca bozma olasılığının ne olacağı yazar.`),
      ...(cumleler.length ? [oge("strong", {}, "Tahmini en çok etkileyen cümleler"), ...cumleler.map(([t, d]) => oge("div", { class: "r-cumle " + (d > 0 ? "b" : "o") },
        oge("div", { class: "r-not" }, `${d > 0 ? "Bozmaya" : "Onamaya"} itiyor; çıkarılırsa bozma olasılığı ${yuzde(cu.bozma)} yerine ${yuzde(cu.bozma - d)} olur.`), t))] : []),

      oge("h2", {}, "3. Benzer kararlar"),
      sonBenzer?.length ? (() => { const t = tb(["Sonuç", "Daire", "Esas / Karar", "Benzerlik", "Özet"],
        sonBenzer.map((x) => [x.label ? "Bozma" : "Onama", x.daire, `${x.esas} E. ${x.karar} K.`, `%${Math.round(100 * x.benzerlik)}`, x.ozet.slice(0, 170) + "…"]));
        t.classList.add("r-benzer"); t.prepend(oge("colgroup", {}, ["c1", "c2", "c3", "c4", "c5"].map((c) => oge("col", { class: c })))); return t; })()
        : oge("p", { class: "r-not" }, "Benzer karar listelenmedi."),

      oge("h2", {}, "4. İncelenen metin"),
      oge("div", { class: "r-metin" }, ...sh.parcalar.map(([t, d]) => {
        const k = Math.abs(d) / enb;
        return k < 0.15 ? t : oge("mark", { style: `background:rgba(var(--${d > 0 ? "bozma" : "onama"}-r),${(0.1 + 0.4 * k).toFixed(2)})` }, t);
      })),
      oge("p", { class: "r-not" }, "Kırmızı işaretli ifadeler bozmaya, mavi işaretliler onamaya itiyor; renk koyulaştıkça etki artar."),

      oge("h2", {}, "5. Yöntem ve sınırlar"),
      oge("ul", { class: "r-not" },
        oge("li", {}, "Model, 2015-2024 yıllarına ait 7.514 Yargıtay kararının olay anlatımlarıyla eğitildi. Bağımsız test kümesinde Makro F1 yaklaşık 0,75; 2025-2026 kararlarında yaklaşık 0,65'tir."),
        oge("li", {}, "Olasılıklar doğrulama kümesinde kalibre edildi; yeni kararlarda kalibrasyon sapması daha yüksektir."),
        oge("li", {}, "Tahmin, metnin dil kalıplarına ve dairenin geçmiş kararlarına dayanır; hukuki uyuşmazlığın esasını değerlendirmez."),
        oge("li", {}, "Kısmi onama/bozma ve düzeltilerek onama kararları kapsam dışıdır."),
        oge("li", {}, oge("strong", {}, "Bu rapor hukuki görüş değildir; avukatın mesleki değerlendirmesinin yerine geçmez."))));
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    print();
  } catch (e) { hataGoster(e); }
  finally { dugme.disabled = false; dugme.textContent = "Raporu yazdır / PDF kaydet"; }
}
$("#rapor-dugme").onclick = raporYazdir;
