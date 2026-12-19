"use strict";
/* ---------- Emsal araştırma: arama, karşılaştırma özeti, seçim, Word / PDF, kayıtlı araştırmalar ----------
   uygulama.js'teki yardımcıları kullanır: $, oge, iste, yuzde, sayi, buyuk, ondalik. */

const E = {
  bilgi: null, sonuc: null, sorgu: "", filtre: {},
  secili: new Map(),      // no → karar özeti (sıra korunur)
  kayitKimlik: null,      // açık araştırma dosyası
  istekNo: 0,
};
const YON_AD = { onama: "Onama", bozma: "Bozma", diger: "Diğer" };

function emsalHata(e) {
  const h = $("#e-hata");
  h.hidden = !e;
  if (e) h.textContent = e instanceof TypeError ? "Sunucuya ulaşılamıyor." : e.message;
}

async function emsalAc() {
  if (E.bilgi) return;
  try {
    E.bilgi = await iste("/api/emsal/bilgi");
    const sec = $("#e-daire");
    const grup = (ad) => oge("optgroup", { label: ad });
    const g = { h: grup("Hukuk daireleri"), c: grup("Ceza daireleri"), k: grup("Kapatılan daireler"), d: grup("Kurullar ve diğer") };
    const sira = (a) => [a.startsWith("(Kapatılan)"), parseInt(a.replace(/\D+/g, " ").trim().split(" ")[0] || "99", 10), a];
    for (const d of [...E.bilgi.daireler].sort((a, b) => { const x = sira(a.daire), y = sira(b.daire); return x[0] - y[0] || x[1] - y[1] || x[2].localeCompare(y[2], "tr"); })) {
      const k = d.daire.startsWith("(Kapatılan)") ? "k" : /Hukuk Dairesi/.test(d.daire) ? "h" : /Ceza Dairesi/.test(d.daire) ? "c" : "d";
      g[k].append(oge("option", { value: d.daire }, `${d.daire} (${sayi(d.n)})`));
    }
    sec.append(...Object.values(g).filter((x) => x.children.length));
    for (let y = E.bilgi.yil_en_cok; y >= E.bilgi.yil_en_az; y--)
      for (const id of ["#e-yil1", "#e-yil2"]) $(id).append(oge("option", { value: y }, String(y)));
    acilirKur($("#e-madde"), E.bilgi.maddeler, "Bu madde listede yok; tam yazılışıyla aranır.");
    acilirKur($("#e-dava"), (E.bilgi.dava_turleri ?? []).map(([d, n]) => [guzelYaz(d), n]), "Listede yok; adında bu ifade geçen dava türleri aranır.");
    if (E.bilgi.anlamsal) {
      $("#e-yontem-kutu").hidden = false;
      $("#e-yontem").value = E.bilgi.anlamsal.varsayilan ? "anlamsal" : "klasik";
      $("#e-yontem").options[0].textContent = `Anlamsal (${E.bilgi.anlamsal.ad})`;
    }
    $("#e-sorgu").placeholder += `\n\nHavuzda ${sayi(+E.bilgi.karar_sayisi)} Yargıtay kararı var (${E.bilgi.yil_en_az}–${E.bilgi.yil_en_cok}).`;
  } catch (e) { E.bilgi = null; emsalHata(e); }
  kayitlariYukle();
}

/* ---------- Açılır liste: tıklayınca seçenekleri gösterir, yazdıkça süzer ---------- */
const trKucuk = (s) => (s ?? "").replace(/I/g, "ı").replace(/İ/g, "i").toLocaleLowerCase("tr").replace(/\s+/g, " ").trim();
// "ALACAK" → "Alacak" (tamamı büyük harfle kaydedilmiş dava türleri)
const guzelYaz = (s) => s === s.toLocaleUpperCase("tr") && /\p{Lu}{3}/u.test(s) ? s.charAt(0) + s.slice(1).toLocaleLowerCase("tr") : s;

function acilirKur(girdi, secenekler, yokMetni) {
  const kutu = girdi.parentElement;
  const liste = oge("ul", { class: "acilir-liste", role: "listbox", id: girdi.id + "-liste", hidden: "" });
  const ok = oge("button", { type: "button", class: "acilir-ok", tabindex: "-1", "aria-label": "Seçenekleri göster" }, "▾");
  const sil = oge("button", { type: "button", class: "acilir-sil", tabindex: "-1", "aria-label": "Temizle", hidden: "" }, "×");
  kutu.append(sil, ok, liste);
  girdi.setAttribute("aria-controls", liste.id);
  // Liste <label> içinde: tıklama etiketi tetikleyip kutuyu yeniden açmasın
  for (const x of [liste, ok, sil]) x.addEventListener("click", (e) => e.preventDefault());
  let etkin = -1, gorunen = [];

  const isaretle = (i) => {
    etkin = i;
    [...liste.children].forEach((li, j) => li.classList.toggle("etkin", j === i));
    liste.children[i]?.scrollIntoView({ block: "nearest" });
  };
  const kapat = () => { liste.hidden = true; girdi.setAttribute("aria-expanded", "false"); etkin = -1; };
  const sec = (d) => {
    girdi.value = d; kapat(); sil.hidden = !d;
    girdi.dispatchEvent(new Event("change", { bubbles: true }));
  };
  const ac = (hepsi) => {
    const q = hepsi ? "" : trKucuk(girdi.value);
    const bas = [], ic = [];
    for (const s of secenekler) { const k = trKucuk(s[0]); if (!q || k.startsWith(q)) bas.push(s); else if (k.includes(q)) ic.push(s); }
    gorunen = [...bas, ...ic].slice(0, 80);
    liste.replaceChildren(...(gorunen.length
      ? gorunen.map(([d, n], i) => oge("li", { role: "option", onmousedown: (e) => { e.preventDefault(); sec(d); }, onmousemove: () => etkin !== i && isaretle(i) },
          oge("span", {}, d), oge("small", {}, `${sayi(n)} karar`)))
      : [oge("li", { class: "acilir-yok" }, yokMetni)]));
    liste.hidden = false; girdi.setAttribute("aria-expanded", "true"); etkin = -1;
    // Sağ kenardaki kutuda liste karttan taşmasın: sağa hizala
    liste.classList.remove("sola");
    const sinir = girdi.closest(".kagit")?.getBoundingClientRect().right ?? innerWidth;
    if (liste.getBoundingClientRect().right > sinir - 8) liste.classList.add("sola");
  };

  girdi.addEventListener("focus", () => ac(true));
  girdi.addEventListener("click", () => liste.hidden && ac(true));
  girdi.addEventListener("input", () => { sil.hidden = !girdi.value; ac(false); });
  girdi.addEventListener("blur", () => setTimeout(kapat, 120));
  girdi.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (liste.hidden) return ac(!girdi.value);
      const n = gorunen.length;
      if (n) isaretle(e.key === "ArrowDown" ? (etkin + 1) % n : etkin <= 0 ? n - 1 : etkin - 1);
    } else if (e.key === "Enter" && !liste.hidden && etkin >= 0) { e.preventDefault(); sec(gorunen[etkin][0]); }
    else if (e.key === "Escape" && !liste.hidden) { e.preventDefault(); kapat(); }
  });
  ok.addEventListener("mousedown", (e) => { e.preventDefault(); if (liste.hidden) { girdi.focus(); ac(true); } else kapat(); });
  sil.addEventListener("mousedown", (e) => { e.preventDefault(); sec(""); girdi.focus(); });
  // Değer koddan değişince (kayıtlı araştırma, "filtreleri temizle") × düğmesini güncelle
  girdi.yenile = () => { sil.hidden = !girdi.value; };
}

/* ---------- Arama ---------- */
function filtreTopla() {
  const f = {
    daire: $("#e-daire").value || null, alan: $("#e-alan").value || null,
    yil_en_az: +$("#e-yil1").value || null, yil_en_cok: +$("#e-yil2").value || null,
    madde: $("#e-madde").value.trim() || null, dava_turu: $("#e-dava").value.trim() || null,
    ifade: $("#e-ifade").value.trim() || null, sonuclar: [],
  };
  if (f.yil_en_az && f.yil_en_cok && f.yil_en_az > f.yil_en_cok) [f.yil_en_az, f.yil_en_cok] = [f.yil_en_cok, f.yil_en_az];
  for (const c of document.querySelectorAll(".e-sonuclar input:checked"))
    f.sonuclar.push(...(c.value === "Diğer" ? ["Diğer", "Temyiz isteminin reddi", "Düşme", "Karar düzeltme", "Kanun yararına bozma"] : [c.value]));
  return f;
}
function filtreMetni(f) {
  const p = [];
  if (f.daire) p.push(f.daire);
  if (f.alan) p.push(buyuk(f.alan) + " daireleri");
  if (f.yil_en_az || f.yil_en_cok) p.push(`${f.yil_en_az ?? "…"}–${f.yil_en_cok ?? "…"}`);
  if (f.sonuclar?.length) p.push("Sonuç: " + [...new Set(f.sonuclar)].join(", "));
  if (f.madde) p.push(f.madde);
  if (f.dava_turu) p.push(`Dava türü: ${f.dava_turu}`);
  if (f.ifade) p.push(`Metinde: ${f.ifade}`);
  return p.join(" · ");
}
function filtreYaz(f = {}) {
  $("#e-daire").value = f.daire ?? ""; $("#e-alan").value = f.alan ?? "";
  $("#e-yil1").value = f.yil_en_az ?? ""; $("#e-yil2").value = f.yil_en_cok ?? "";
  $("#e-madde").value = f.madde ?? ""; $("#e-dava").value = f.dava_turu ?? ""; $("#e-ifade").value = f.ifade ?? "";
  for (const g of [$("#e-madde"), $("#e-dava")]) g.yenile?.();
  for (const c of document.querySelectorAll(".e-sonuclar input")) c.checked = (f.sonuclar ?? []).includes(c.value);
  const dolu = filtreMetni({ ...f, ifade: null });
  $("#e-filtreler").hidden = !dolu; $("#e-filtre-ac").setAttribute("aria-expanded", String(!!dolu));
  filtreDugmesi();
}
function filtreDugmesi() {
  const n = filtreMetni({ ...filtreTopla(), ifade: null }) ? filtreMetni({ ...filtreTopla(), ifade: null }).split(" · ").length : 0;
  $("#e-filtre-ac").textContent = n ? `Filtreler (${n})` : "Filtreler";
}
$("#e-filtre-ac").onclick = () => {
  const f = $("#e-filtreler"); f.hidden = !f.hidden;
  $("#e-filtre-ac").setAttribute("aria-expanded", String(!f.hidden));
};
$("#e-filtreler").addEventListener("change", filtreDugmesi);
$("#e-temizle").onclick = () => { filtreYaz({ ifade: $("#e-ifade").value }); $("#e-filtreler").hidden = false; };

async function emsalAra(o) {
  o?.preventDefault();
  emsalHata();
  const no = ++E.istekNo, dugme = $("#e-ara");
  E.sorgu = $("#e-sorgu").value.trim(); E.filtre = filtreTopla();
  dugme.disabled = true; dugme.textContent = "Aranıyor…";
  $("#e-sonuc").classList.add("bekliyor");
  try {
    const v = await iste("/api/emsal/ara", { sorgu: E.sorgu, filtre: E.filtre, kac: +$("#e-kac").value,
      yontem: E.bilgi?.anlamsal ? $("#e-yontem").value : null });
    E.yontemAd = v.yontem_ad;
    if (no !== E.istekNo) return;
    E.sonuc = v;
    sonucCiz(v);
  } catch (e) { if (no === E.istekNo) emsalHata(e); }
  finally { dugme.disabled = false; dugme.textContent = "Emsal ara"; $("#e-sonuc").classList.remove("bekliyor"); }
}
$("#e-form").onsubmit = emsalAra;
$("#e-sorgu").addEventListener("keydown", (o) => { if (o.key === "Enter" && (o.ctrlKey || o.metaKey)) emsalAra(o); });

/* ---------- Karşılaştırma özeti ---------- */
const bar = (parcalar, toplam) => oge("div", { class: "e-bar" }, parcalar.filter(([, n]) => n).map(([s, n, ipucu]) =>
  oge("i", { class: s, style: `flex:${n}`, "data-ipucu": ipucu ?? `${YON_AD[s] ?? s}: ${sayi(n)} (${yuzde(n / toplam)})` })));

function sonucCiz(v) {
  const o = v.ozet, k = v.kararlar, kutu = $("#e-sonuc");
  if (!k.length) { kutu.replaceChildren(oge("div", { class: "kagit e-bos" }, oge("p", {}, "Bu ölçütlere uyan karar bulunamadı. Filtreleri gevşetmeyi deneyin."))); return; }
  const y = o.yon, on = y.onama ?? 0, bo = y.bozma ?? 0, di = y.diger ?? 0;
  const enCokYil = Math.max(1, ...o.yillar.map((x) => x.onama + x.bozma + x.diger));
  const enCokGer = Math.max(1, ...o.gerekce.map((x) => x[1]));
  const kararAdi = (no) => { const x = k.find((z) => z.no === no); return x ? `${x.daire} ${x.esas} E. (${x.sonuc})` : ""; };
  const egilim = o.egilim && o.egilim.eski_n >= 3 && o.egilim.yeni_n >= 3 ? oge("p", { class: "e-egilim" },
    `${o.egilim.daire}: bu konudaki kararlarında bozma oranı ${o.egilim.sinir} öncesinde ${yuzde(o.egilim.eski_bozma)} (${o.egilim.eski_n} karar), `
    + `${o.egilim.sinir} ve sonrasında ${yuzde(o.egilim.yeni_bozma)} (${o.egilim.yeni_n} karar).`) : null;

  kutu.replaceChildren(
    oge("section", { class: "kagit e-ozet", "aria-label": "Karşılaştırma özeti" },
      oge("div", { class: "e-ozet-ust" },
        oge("div", {}, oge("p", { class: "e-buyuk" }, `${sayi(o.n)} emsal karar`),
          oge("p", { class: "not" }, (E.sorgu ? "Olaya en çok benzeyen kararlar" : "Filtrelere uyan en yeni kararlar")
            + ` · ${sayi(v.toplam_aday)} aday içinden · ${v.yontem_ad} · ${ondalik(v.sn, 2)} sn`)),
        oge("div", { class: "e-sayilar" },
          oge("span", { class: "b" }, oge("strong", {}, sayi(bo)), " bozma"),
          oge("span", { class: "o" }, oge("strong", {}, sayi(on)), " onama"),
          di ? oge("span", {}, oge("strong", {}, sayi(di)), " diğer") : null)),
      v.eklenen_terimler?.length ? oge("p", { class: "not e-terim" }, "Aramaya eklenen hukuki terimler: ",
        ...v.eklenen_terimler.map((t) => oge("span", { class: "e-etiket" }, t)),
        oge("span", { "data-ipucu": "Gündelik anlatımlar (\"çaldı\", \"işten çıkarıldı\") kararlarda kullanılan terimlere (\"hırsızlık\", \"fesih\") bağlanır." }, " ⓘ")) : null,
      bar([["bozma", bo], ["onama", on], ["diger", di]], o.n),
      (() => {
        const g = o.daireler.reduce((a, d) => [a[0] + d.genel_onama, a[1] + d.genel_bozma], [0, 0]);
        const genel = g[1] / Math.max(1, g[0] + g[1]), liste = bo / Math.max(1, bo + on);
        return E.sorgu && g[0] + g[1] > 50 && liste - genel > 0.25 ? oge("p", { class: "e-uyari-oran" },
          oge("strong", {}, "Dikkat: "), `Bu listede kararların ${ekli(Math.round(100 * liste), yuzde(liste))} bozma; ancak aynı dairelerin bütün kararlarında bozma oranı ${yuzde(genel)}. `
          + "Onama kararları çoğu zaman kısa ve kalıp gerekçeli olduğu için olay benzerliğinde öne çıkmaz. Liste, \"bu konuda Yargıtay çoğunlukla bozuyor\" diye okunmamalı.") : null;
      })(),
      oge("div", { class: "e-izgara" },
        oge("div", {}, oge("h3", {}, "Daireler"),
          oge("table", { class: "e-tablo" }, oge("thead", {}, oge("tr", {}, ["Daire", "Bu listede", "Genel bozma oranı"].map((b) => oge("th", {}, b)))),
            oge("tbody", {}, o.daireler.map((d) => oge("tr", {},
              oge("td", {}, oge("button", { class: "baglanti", onclick: () => { $("#e-daire").value = d.daire; filtreDugmesi(); emsalAra(); } , "data-ipucu": "Yalnızca bu dairede ara" }, d.daire)),
              oge("td", {}, `${d.bozma} bozma · ${d.onama} onama`),
              oge("td", {}, d.genel_onama + d.genel_bozma ? `${yuzde(d.genel_bozma / (d.genel_onama + d.genel_bozma))} (${sayi(d.genel_onama + d.genel_bozma)} karar)` : "–"))))),
          oge("p", { class: "not" }, "Genel bozma oranı: dairenin havuzdaki bütün kararlarında.")),
        oge("div", {}, oge("h3", {}, "Yıllara göre"),
          oge("div", { class: "e-yillar" }, o.yillar.map((x) => oge("div", { class: "e-yil-sutun", "data-ipucu": `${x.yil}: ${x.bozma} bozma, ${x.onama} onama${x.diger ? `, ${x.diger} diğer` : ""}` },
            oge("div", { class: "e-yil-cubuk", style: `height:${(100 * (x.onama + x.bozma + x.diger)) / enCokYil}%` },
              x.diger ? oge("i", { class: "diger", style: `flex:${x.diger}` }) : null, x.onama ? oge("i", { class: "onama", style: `flex:${x.onama}` }) : null,
              x.bozma ? oge("i", { class: "bozma", style: `flex:${x.bozma}` }) : null),
            oge("span", {}, String(x.yil).slice(2))))),
          egilim)),
      oge("div", { class: "e-izgara" },
        oge("div", {}, oge("h3", {}, `Bozma gerekçeleri (${o.bozma_n} bozma kararında)`),
          o.gerekce.length ? oge("div", {}, o.gerekce.map(([g, n]) => oge("div", { class: "e-yatay" },
            oge("span", {}, g), oge("i", { style: `width:${(100 * n) / enCokGer}%` }), oge("b", {}, sayi(n))))) : oge("p", { class: "not" }, "Listede bozma kararı yok.")),
        oge("div", {}, oge("h3", {}, "Kanun maddeleri"),
          o.maddeler.length ? oge("div", { class: "e-cipler" }, o.maddeler.map(([m, n]) => oge("button", { class: "e-cip", onclick: () => { $("#e-madde").value = m; $("#e-madde").yenile?.(); filtreDugmesi(); emsalAra(); },
            "data-ipucu": `${n} kararda geçiyor; tıklayınca yalnızca bu maddeyi içerenler aranır` }, `${m} `, oge("span", {}, sayi(n))))) : oge("p", { class: "not" }, "Madde bulunamadı."),
          o.dava_turleri.length ? [oge("h3", {}, "Dava türleri"), oge("ul", { class: "e-liste" }, o.dava_turleri.map(([d, n]) => oge("li", {}, `${d} (${n})`)))] : null)),
      o.celiski.length || o.genel_kurul.length ? oge("div", { class: "e-dikkat" },
        o.genel_kurul.length ? oge("p", {}, oge("strong", {}, "Genel kurul kararı: "), `Listede ${o.genel_kurul.length} genel kurul kararı var; bunlar daire kararlarından önce değerlendirilmelidir.`) : null,
        o.celiski.length ? oge("div", {}, oge("strong", {}, "Birbirine çok benzeyip ters sonuçlanan kararlar"),
          oge("ul", { class: "e-liste" }, o.celiski.map((c) => oge("li", {}, oge("button", { class: "baglanti", onclick: () => karsilastir([c.a, c.b]) },
            `${kararAdi(c.a)} ↔ ${kararAdi(c.b)}`))))) : null) : null),
    oge("div", { class: "e-liste-ust" },
      oge("h2", {}, "Kararlar"),
      oge("button", { class: "baglanti", onclick: () => { for (const x of k.slice(0, 10)) E.secili.set(x.no, x); seciliCiz(); listeIsaretle(); } }, "İlk 10'u seç")),
    oge("div", { class: "e-kartlar" }, k.map(kartCiz)));
}

function kartCiz(x) {
  const kutu = oge("input", { type: "checkbox", "aria-label": "Kararı seç", checked: E.secili.has(x.no) || null,
    onchange: (o) => { o.target.checked ? E.secili.set(x.no, x) : E.secili.delete(x.no); seciliCiz(); kart.classList.toggle("secili", o.target.checked); } });
  const kart = oge("article", { class: "kagit e-kart " + x.yon + (E.secili.has(x.no) ? " secili" : ""), "data-no": x.no },
    oge("div", { class: "e-kart-ust" }, kutu,
      oge("span", { class: "rozet " + (x.yon === "bozma" ? "b" : x.yon === "onama" ? "o" : "") }, x.sonuc),
      oge("strong", {}, x.daire), oge("span", { class: "soluk" }, `${x.esas} E. · ${x.karar} K. · ${tarihYaz(x)}`),
      x.benzerlik != null ? oge("span", { class: "benzerlik", "data-ipucu": "Konu ve kelime benzerliğinin ortalaması" }, `%${Math.round(100 * x.benzerlik)} benzer`) : null),
    x.dava_turu ? oge("p", { class: "e-dava" }, x.dava_turu) : null,
    x.belirleyici ? oge("blockquote", { class: "e-belirleyici" }, x.belirleyici) : oge("p", { class: "e-ozet-metin" }, x.ozet),
    oge("div", { class: "e-kart-alt" },
      ...x.gerekce.map((g) => oge("span", { class: "e-etiket-b" }, g)),
      ...x.madde_ana.slice(0, 5).map((m) => oge("span", { class: "e-etiket" }, m)),
      oge("button", { class: "baglanti e-ac", onclick: () => kararGoster(x.no) }, "Tam metin")));
  return kart;
}
const tarihYaz = (x) => (x.tarih?.length === 10 ? `${x.tarih.slice(8)}.${x.tarih.slice(5, 7)}.${x.tarih.slice(0, 4)}` : x.yil || "");

function listeIsaretle() {
  for (const k of document.querySelectorAll(".e-kart")) {
    const s = E.secili.has(+k.dataset.no);
    k.classList.toggle("secili", s);
    k.querySelector("input").checked = s;
  }
}

/* ---------- Seçilen kararlar ---------- */
function seciliCiz() {
  const n = E.secili.size;
  $("#e-secili-n").textContent = n;
  for (const d of ["#e-word", "#e-yazdir"]) $(d).disabled = !n;
  $("#e-karsilastir").disabled = n < 2;
  $("#e-secili").replaceChildren(...(n ? [...E.secili.values()].map((x) => oge("div", { class: "e-secili-satir" },
    oge("span", { class: "rozet " + (x.yon === "bozma" ? "b" : x.yon === "onama" ? "o" : "") }, x.sonuc),
    oge("button", { class: "baglanti", onclick: () => kararGoster(x.no) }, `${x.daire.replace(" Dairesi", " D.")} ${x.esas}`),
    oge("button", { class: "e-cikar", "aria-label": "Listeden çıkar", onclick: () => { E.secili.delete(x.no); seciliCiz(); listeIsaretle(); } }, "×")))
    : [oge("p", { class: "not" }, "Sonuçlardaki kutucuklarla karar seçin. Seçtiklerinizi karşılaştırabilir ve Word dosyası olarak alabilirsiniz.")]));
}

/* ---------- Pencere: tam metin ve yan yana karşılaştırma ---------- */
const pencere = $("#e-pencere");
$("#e-pencere-kapat").onclick = () => pencere.close();
pencere.addEventListener("click", (o) => { if (o.target === pencere) pencere.close(); });

async function kararGoster(no) {
  $("#e-pencere-baslik").textContent = "Yükleniyor…";
  $("#e-pencere-icerik").replaceChildren();
  pencere.classList.remove("genis");
  pencere.showModal();
  try {
    const x = await iste(`/api/emsal/karar/${no}`);
    $("#e-pencere-baslik").textContent = `Yargıtay ${x.daire}, ${x.esas} E., ${x.karar} K.`;
    const secili = E.secili.has(x.no);
    $("#e-pencere-icerik").replaceChildren(...[
      oge("div", { class: "e-kunye" },
        oge("span", { class: "rozet " + (x.yon === "bozma" ? "b" : x.yon === "onama" ? "o" : "") }, x.sonuc),
        oge("span", {}, tarihYaz(x)), x.dava_turu ? oge("span", {}, x.dava_turu) : null, x.mahkeme ? oge("span", {}, x.mahkeme) : null,
        oge("button", { class: "ikincil", onclick: (o) => { E.secili.has(x.no) ? E.secili.delete(x.no) : E.secili.set(x.no, x); seciliCiz(); listeIsaretle();
          o.target.textContent = E.secili.has(x.no) ? "Seçimden çıkar" : "Seçilenlere ekle"; } }, secili ? "Seçimden çıkar" : "Seçilenlere ekle")),
      x.maddeler.length ? oge("p", { class: "not" }, "Maddeler: " + x.maddeler.join(", ")) : null,
      x.belirleyici ? oge("blockquote", { class: "e-belirleyici" }, x.belirleyici) : null,
      oge("div", { class: "e-tam-metin" }, ...metniIsaretle(x.metin, x.belirleyici))].filter(Boolean));
  } catch (e) { $("#e-pencere-baslik").textContent = e.message; }
}
/** Tam metinde belirleyici cümleyi ve aranan ifadeleri işaretler. */
function metniIsaretle(metin, belirleyici) {
  const parca = [];
  const terim = [];
  const ifade = (E.filtre.ifade ?? "").match(/"[^"]+"|\S+/g) ?? [];
  for (const t of ifade) { const u = t.replace(/"/g, "").trim(); if (u.length > 2) terim.push(u); }
  const kac = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const desen = [];
  const bel = belirleyici?.replace(/…$/, "").slice(0, 160);
  if (bel && metin.includes(bel)) desen.push(kac(bel));
  desen.push(...terim.map(kac));
  if (!desen.length) return [metin];
  const r = new RegExp(`(${desen.join("|")})`, "gi");
  let son = 0;
  for (const m of metin.matchAll(r)) {
    parca.push(metin.slice(son, m.index), oge("mark", { class: m[0].length > 60 ? "bel" : "" }, m[0]));
    son = m.index + m[0].length;
  }
  parca.push(metin.slice(son));
  return parca;
}

async function karsilastir(nolar) {
  nolar = nolar ?? [...E.secili.keys()].slice(0, 4);
  $("#e-pencere-baslik").textContent = "Yan yana karşılaştırma";
  $("#e-pencere-icerik").replaceChildren(oge("p", { class: "not" }, "Yükleniyor…"));
  pencere.classList.add("genis");
  pencere.showModal();
  const k = await Promise.all(nolar.map((n) => iste(`/api/emsal/karar/${n}`)));
  const satir = (ad, f) => oge("tr", {}, oge("th", { scope: "row" }, ad), k.map((x) => oge("td", {}, f(x) || "–")));
  $("#e-pencere-icerik").replaceChildren(...[
    E.secili.size > 4 && !arguments[0] ? oge("p", { class: "not" }, "İlk 4 seçili karar gösteriliyor.") : null,
    oge("div", { class: "e-karsilastirma" }, oge("table", {},
      oge("thead", {}, oge("tr", {}, oge("th", {}), k.map((x) => oge("th", { scope: "col" }, `${x.daire}`, oge("br"), oge("span", { class: "soluk" }, `${x.esas} E. · ${tarihYaz(x)}`))))),
      oge("tbody", {},
        satir("Sonuç", (x) => oge("span", { class: "rozet " + (x.yon === "bozma" ? "b" : x.yon === "onama" ? "o" : "") }, x.sonuc)),
        satir("Dava türü", (x) => x.dava_turu), satir("Yerel mahkeme", (x) => x.mahkeme),
        satir("Kanun maddeleri", (x) => x.maddeler.slice(0, 10).join(", ")),
        satir("Bozma gerekçesi", (x) => x.gerekce.join(", ")),
        satir("Belirleyici gerekçe", (x) => x.belirleyici ? oge("p", { class: "e-alinti" }, x.belirleyici) : ""),
        satir("Olay özeti", (x) => oge("p", { class: "e-alinti" }, x.ozet)),
        satir("", (x) => oge("button", { class: "baglanti", onclick: () => kararGoster(x.no) }, "Tam metni aç")))))].filter(Boolean));
}
$("#e-karsilastir").onclick = () => karsilastir();

/* ---------- Word ve PDF ---------- */
$("#e-word").onclick = async () => {
  const d = $("#e-word");
  d.disabled = true; d.textContent = "Hazırlanıyor…";
  try {
    const r = await fetch("/api/emsal/word", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
      baslik: $("#e-ad").value.trim() || "Emsal karar dosyası", sorgu: E.sorgu,
      filtre_metni: [filtreMetni(E.filtre), E.yontemAd ? `Arama yöntemi: ${E.yontemAd}` : ""].filter(Boolean).join(" · "),
      notlar: $("#e-not").value.trim(), nolar: [...E.secili.keys()], tam_metin: $("#e-tam").checked }) });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? "Word dosyası oluşturulamadı.");
    const a = oge("a", { href: URL.createObjectURL(await r.blob()), download: `${($("#e-ad").value.trim() || "Emsal karar dosyası").replace(/[\\/:*?"<>|]/g, "")}.docx` });
    document.body.append(a); a.click(); a.remove();
  } catch (e) { emsalHata(e); }
  finally { d.disabled = !E.secili.size; d.textContent = "Word dosyası indir"; }
};

$("#e-yazdir").onclick = async () => {
  const tam = $("#e-tam").checked;
  const k = await Promise.all([...E.secili.keys()].map((n) => iste(`/api/emsal/karar/${n}`)));
  const bo = k.filter((x) => x.yon === "bozma").length, on = k.filter((x) => x.yon === "onama").length;
  $("#rapor").replaceChildren(
    oge("div", { class: "r-ust" }, oge("span", {}, "Yargıtay Hüküm Tahmini · Emsal karar dosyası"), oge("span", {}, new Date().toLocaleString("tr-TR", { dateStyle: "long", timeStyle: "short" }))),
    oge("h1", {}, $("#e-ad").value.trim() || "Emsal karar dosyası"),
    $("#e-not").value.trim() ? oge("p", {}, oge("strong", {}, "Not: "), $("#e-not").value.trim()) : null,
    E.sorgu ? oge("p", { class: "r-not" }, oge("strong", {}, "Araştırılan olay: "), E.sorgu.slice(0, 900) + (E.sorgu.length > 900 ? "…" : "")) : null,
    filtreMetni(E.filtre) ? oge("p", { class: "r-not" }, oge("strong", {}, "Filtreler: "), filtreMetni(E.filtre)) : null,
    oge("h2", {}, "Özet"),
    oge("p", {}, `Seçilen ${k.length} kararın ${ekli(bo)} bozma, ${ekli(on)} onama yönünde.`),
    oge("table", {}, oge("thead", {}, oge("tr", {}, ["#", "Daire", "Esas / Karar", "Tarih", "Sonuç", "Dava türü"].map((b) => oge("th", {}, b)))),
      oge("tbody", {}, k.map((x, i) => oge("tr", {}, [i + 1, x.daire, `${x.esas} E. / ${x.karar} K.`, tarihYaz(x), x.sonuc, x.dava_turu || "–"].map((h) => oge("td", {}, String(h))))))),
    oge("h2", {}, "Kararlar"),
    ...k.map((x, i) => oge("section", { class: "r-karar" },
      oge("h3", {}, `${i + 1}. Yargıtay ${x.daire}, ${x.esas} E., ${x.karar} K., ${tarihYaz(x)}`),
      oge("p", {}, oge("strong", {}, "Sonuç: "), x.sonuc, x.dava_turu ? ` · ${x.dava_turu}` : "", x.maddeler.length ? ` · ${x.maddeler.slice(0, 8).join(", ")}` : ""),
      x.gerekce.length ? oge("p", {}, oge("strong", {}, "Bozma gerekçesi: "), x.gerekce.join(", ")) : null,
      x.belirleyici ? oge("div", { class: "r-cumle " + (x.yon === "bozma" ? "b" : "o") }, x.belirleyici) : null,
      oge("p", { class: "r-metin" }, tam ? x.metin : x.ozet))),
    oge("p", { class: "r-not" }, "Sonuç, gerekçe türü ve madde bilgileri kurallarla otomatik çıkarılmıştır; alıntıdan önce tam metni kontrol edin. Hukuki görüş değildir."));
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  print();
};

/* ---------- Kayıtlı araştırmalar ---------- */
async function kayitlariYukle() {
  try {
    const v = await iste("/api/arastirmalar");
    $("#e-kayitlar").replaceChildren(...(v.arastirmalar.length ? v.arastirmalar.map((a) => oge("div", { class: "e-kayit" + (a.kimlik === E.kayitKimlik ? " acik" : "") },
      oge("button", { class: "baglanti", onclick: () => kayitAc(a.kimlik) }, a.ad),
      oge("span", { class: "soluk" }, `${a.tarih} · ${a.secili} karar`),
      oge("button", { class: "e-cikar", "aria-label": `${a.ad} kaydını sil`, onclick: () => kayitSil(a) }, "×")))
      : [oge("p", { class: "not" }, "Henüz kayıt yok.")]));
  } catch { /* sunucu yoksa sessiz */ }
}
$("#e-kaydet").onclick = async () => {
  const ad = $("#e-ad").value.trim(), n = $("#e-kayit-not");
  if (!ad) { $("#e-ad").focus(); n.hidden = false; n.textContent = "Kaydetmek için bir ad yazın."; return; }
  try {
    const v = await iste("/api/arastirmalar", { ad, sorgu: $("#e-sorgu").value, filtre: filtreTopla(), secili: [...E.secili.keys()],
      notlar: $("#e-not").value, kimlik: E.kayitKimlik });
    E.kayitKimlik = v.kimlik;
    n.hidden = false; n.textContent = `Kaydedildi (${v.tarih}).`;
    kayitlariYukle();
  } catch (e) { n.hidden = false; n.textContent = e.message; }
};
async function kayitAc(kimlik) {
  try {
    const a = await iste(`/api/arastirmalar/${kimlik}`);
    E.kayitKimlik = kimlik;
    $("#e-ad").value = a.ad; $("#e-not").value = a.notlar ?? ""; $("#e-sorgu").value = a.sorgu ?? "";
    filtreYaz(a.filtre);
    E.secili.clear();
    const k = await Promise.all((a.secili ?? []).map((n) => iste(`/api/emsal/karar/${n}`).catch(() => null)));
    for (const x of k) if (x) E.secili.set(x.no, x);
    seciliCiz(); kayitlariYukle();
    $("#e-kayit-not").hidden = false; $("#e-kayit-not").textContent = `"${a.ad}" açıldı.`;
    if (a.sorgu || filtreMetni(a.filtre ?? {})) emsalAra();
  } catch (e) { emsalHata(e); }
}
async function kayitSil(a) {
  if (!confirm(`"${a.ad}" araştırması silinsin mi? Bu işlem geri alınamaz.`)) return;
  try {
    await fetch(`/api/arastirmalar/${a.kimlik}`, { method: "DELETE" });
    if (E.kayitKimlik === a.kimlik) E.kayitKimlik = null;
    kayitlariYukle();
  } catch (e) { emsalHata(e); }
}
for (const id of ["#e-ad", "#e-not"]) $(id).addEventListener("input", () => { $("#e-kayit-not").hidden = true; });

/* ---------- Karar incele sekmesinden geçiş ---------- */
$("#emsale-git").onclick = () => {
  $("#e-sorgu").value = metin.value;
  E.kayitKimlik = null;
  sayfaAc("emsal");
  emsalAc().then(() => emsalAra());
};

if (location.hash === "#emsal") emsalAc();
