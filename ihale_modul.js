/* BayerX · İhale Kontrol modülü (Sağlıkbank, otomatik beslenen)
   ----------------------------------------------------------------
   Veri elle girilmez. GitHub Actions taraması ihale_veri.js / ihale_log.js dosyalarını
   günceller; bu modül onları okuyup listeler.

   Sayfaya ekleme:
     <div id="ihale-kontrol"></div>
     <script src="ihale_config.js"></script>
     <script src="ihale_veri.js"></script>
     <script src="ihale_log.js"></script>
     <script src="ihale_modul.js"></script>

   İsteğe bağlı ayar (ihale_modul.js'ten önce):
     window.IHALE_MODUL_AYAR = { repo: "bayerx/BAYERX", hedef: "#ihale-kontrol" };
*/
(function () {
  const AYAR = Object.assign({ repo: "bayerx/BAYERX", hedef: "#ihale-kontrol", bayatGun: 4 },
                             window.IHALE_MODUL_AYAR || {});
  const LS = "bayerx_ihale_goruldu";
  const $ = (s, r = document) => r.querySelector(s);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /* ---------- veri ---------- */
  function jsGovde(metin, ad) {                      // window.X = [...]; → nesne
    const i = metin.indexOf(`window.${ad}`); if (i < 0) return null;
    const j = metin.indexOf("=", i); const s = metin.slice(j + 1).trim().replace(/;\s*$/, "");
    try { return JSON.parse(s); } catch { return null; }
  }
  async function tazeOku(dosya, ad) {                // Pages önbelleğini aşmak için yeniden çek
    try {
      const t = await fetch(`${dosya}?t=${Date.now()}`, { cache: "no-store" }).then(r => r.ok ? r.text() : "");
      return jsGovde(t, ad) ?? window[ad];
    } catch { return window[ad]; }
  }
  const goruldu = () => { try { return JSON.parse(localStorage.getItem(LS) || "{}"); } catch { return {}; } };
  const gorulduYaz = o => { try { localStorage.setItem(LS, JSON.stringify(o)); } catch {} };
  const anahtar = x => x.sbId || `${x.ihaleNo}|${x.idare}`;

  function tarih(s) {                                // "21.12.2026 11:00" → Date
    const m = /(\d{2})\.(\d{2})\.(\d{4})(?:\s+(\d{2}):(\d{2}))?/.exec(s || ""); if (!m) return null;
    return new Date(+m[3], +m[2] - 1, +m[1], +(m[4] || 23), +(m[5] || 59));
  }
  function kalan(s) {
    const t = tarih(s); if (!t) return { gun: null, metin: "—", sinif: "" };
    const ms = t - new Date(); const gun = Math.ceil(ms / 864e5);
    if (ms < 0) return { gun, metin: "Kapandı", sinif: "ik-kapali" };
    if (gun <= 1) return { gun, metin: ms < 864e5 ? `${Math.max(1, Math.round(ms / 36e5))} saat` : "1 gün", sinif: "ik-acil" };
    return { gun, metin: `${gun} gün`, sinif: gun <= 5 ? "ik-yakin" : "" };
  }

  /* ---------- görünüm ---------- */
  const CSS = `
  .ik{font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#1d2433}
  .ik-ust{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between;margin-bottom:10px}
  .ik-durum{font-size:13px;color:#5b6475}.ik-durum b{color:#1d2433}
  .ik-uyari{background:#fff4e5;border:1px solid #f5c27a;color:#8a4b00;padding:8px 10px;border-radius:8px;margin-bottom:10px;font-size:13px}
  .ik-filtre{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}
  .ik select,.ik button,.ik a.ik-btn{font:inherit;font-size:13px;border:1px solid #cfd5e0;background:#fff;border-radius:8px;padding:6px 10px;color:#1d2433;text-decoration:none;cursor:pointer}
  .ik button.ik-ana,.ik a.ik-ana{background:#0b6bcb;border-color:#0b6bcb;color:#fff}
  .ik-kart{border:1px solid #e2e6ee;border-radius:10px;padding:10px 12px;margin-bottom:8px;background:#fff}
  .ik-kart.ik-yeni{border-left:4px solid #0b6bcb}.ik-kart.ik-dis{opacity:.55}
  .ik-satir{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}
  .ik-idare{font-weight:600}.ik-alt{font-size:12.5px;color:#5b6475;margin-top:2px}
  .ik-rozet{display:inline-block;font-size:11.5px;padding:1px 7px;border-radius:99px;margin-right:4px;background:#eef1f6;color:#3a4356}
  .ik-rozet.ik-urun{background:#e3f4e8;color:#16723a}.ik-rozet.ik-teyit{background:#fff4e5;color:#8a4b00}.ik-rozet.ik-yuksek{background:#fde8e8;color:#b42318}
  .ik-gun{font-weight:600;white-space:nowrap;font-size:13px}.ik-acil{color:#b42318}.ik-yakin{color:#b45309}.ik-kapali{color:#8a93a6}
  .ik-kalem{margin:6px 0 0;padding:0;list-style:none;font-size:12.5px;color:#2c3445}.ik-kalem li{padding:2px 0;border-top:1px dashed #edf0f5}
  .ik-log{font-size:12.5px;color:#5b6475}.ik-log div{padding:4px 0;border-top:1px solid #f0f2f6}
  .ik-bos{padding:24px;text-align:center;color:#8a93a6}`;

  async function baslat() {
    const kok = $(AYAR.hedef) || document.body.appendChild(Object.assign(document.createElement("div"), { id: "ihale-kontrol" }));
    if (!$("#ik-stil")) document.head.appendChild(Object.assign(document.createElement("style"), { id: "ik-stil", textContent: CSS }));

    const [veri, log] = await Promise.all([tazeOku("ihale_veri.js", "IHALE_DATA"), tazeOku("ihale_log.js", "IHALE_LOG")]);
    const cfg = window.IHALE_CONFIG || {};
    const kayit = Array.isArray(veri) ? veri : [];
    const gunluk = Array.isArray(log) ? log : [];
    const durum = { il: "", tur: "", gizleKapali: true };

    const son = gunluk[gunluk.length - 1];
    const sonTarih = son ? new Date(son.tarih) : null;
    const bayat = !sonTarih || (Date.now() - sonTarih) / 864e5 > AYAR.bayatGun;
    const actions = `https://github.com/${AYAR.repo}/actions/workflows/ihale-tarama.yml`;

    function liste() {
      const g = goruldu();
      return kayit.filter(x => {
        const k = kalan(x.ihaleTarihi);
        if (durum.gizleKapali && k.gun !== null && k.metin === "Kapandı") return false;
        if (durum.il && x.il !== durum.il) return false;
        if (durum.tur === "urun" && x.urunUyumlu !== true) return false;
        if (durum.tur === "teyit" && x.urunUyumlu !== null) return false;
        if (durum.tur === "yeni" && g[anahtar(x)]) return false;
        return true;
      });
    }

    function ciz() {
      const g = goruldu(), L = liste();
      const iller = [...new Set(kayit.map(x => x.il).filter(Boolean))].sort((a, b) => a.localeCompare(b, "tr"));
      kok.innerHTML = `<div class="ik">
        ${bayat ? `<div class="ik-uyari">Son otomatik tarama ${son ? esc(son.tarih) : "yok"} — ${AYAR.bayatGun} günden eski. Tarama durmuş olabilir; <a href="${actions}" target="_blank" rel="noopener">tarama kayıtlarını kontrol edin</a>.</div>` : ""}
        <div class="ik-ust">
          <div class="ik-durum">Kaynak: <b>${esc(cfg.kaynak || "Sağlıkbank")}</b> · Son tarama: <b>${son ? esc(son.calisma) : "—"}</b> · ${esc((cfg.tarama_gunleri || []).join(" & "))} otomatik</div>
          <div><a class="ik-btn ik-ana" href="${actions}" target="_blank" rel="noopener" title="GitHub'da 'Run workflow' ile taramayı şimdi başlatın">Taramayı şimdi çalıştır</a>
          <button data-a="excel">Excel</button> <button data-a="hepsi">Tümünü görüldü</button></div>
        </div>
        <div class="ik-filtre">
          <select data-f="il"><option value="">Tüm iller</option>${iller.map(i => `<option ${durum.il === i ? "selected" : ""}>${esc(i)}</option>`).join("")}</select>
          <select data-f="tur">
            <option value="">Tümü (${kayit.length})</option>
            <option value="urun" ${durum.tur === "urun" ? "selected" : ""}>Ürünümüz (${kayit.filter(x => x.urunUyumlu === true).length})</option>
            <option value="teyit" ${durum.tur === "teyit" ? "selected" : ""}>Teyit gerekli (${kayit.filter(x => x.urunUyumlu === null).length})</option>
            <option value="yeni" ${durum.tur === "yeni" ? "selected" : ""}>Görülmemiş (${kayit.filter(x => !g[anahtar(x)]).length})</option>
          </select>
          <label style="font-size:13px;display:flex;gap:4px;align-items:center"><input type="checkbox" data-f="kapali" ${durum.gizleKapali ? "checked" : ""}> Süresi geçenleri gizle</label>
        </div>
        ${L.length ? L.map(x => kart(x, g)).join("") : `<div class="ik-bos">Bu filtreye uyan ihale yok.</div>`}
        <details style="margin-top:14px"><summary style="cursor:pointer;font-weight:600">Arama günlüğü (${gunluk.length})</summary>
          <div class="ik-log">${gunluk.slice().reverse().map(l => `<div><b>${esc(l.calisma)}</b> — ${l.bulunan} bulunan, ${l.yeni} yeni. ${esc(l.not)}</div>`).join("")}</div>
        </details></div>`;
    }

    function kart(x, g) {
      const k = kalan(x.ihaleTarihi), yeni = !g[anahtar(x)];
      const rozet = x.urunUyumlu === true ? `<span class="ik-rozet ik-urun">Ürünümüz</span>`
                  : x.urunUyumlu === null ? `<span class="ik-rozet ik-teyit">Teyit gerekli</span>`
                  : `<span class="ik-rozet">Ürün dışı</span>`;
      const kalemler = (x.kalemler || []).slice(0, 8);
      return `<div class="ik-kart ${yeni ? "ik-yeni" : ""} ${x.urunUyumlu === false ? "ik-dis" : ""}" data-k="${esc(anahtar(x))}">
        <div class="ik-satir"><div>
          <div class="ik-idare">${x.oncelik === "YÜKSEK" ? "⭐ " : ""}${esc(x.idare)}</div>
          <div>${esc(x.baslik)}</div>
          <div class="ik-alt">${rozet}${x.oncelik ? `<span class="ik-rozet ik-yuksek">${esc(x.oncelik)}</span>` : ""}${esc(x.il)} · ${esc(x.tur)} ${x.ihaleNo ? "· " + esc(x.ihaleNo) : ""} · ihale: ${esc(x.ihaleTarihi)} · kelime: ${esc(x.kelime)}</div>
        </div><div class="ik-gun ${k.sinif}">${k.metin}</div></div>
        ${kalemler.length ? `<ul class="ik-kalem">${kalemler.map(c => `<li>${esc(c.sno)}) ${esc(c.cinsi)} — <b>${esc(c.miktar)} ${esc(c.birim)}</b></li>`).join("")}</ul>`
                          : x.detay ? `<div class="ik-alt">${esc(x.detay)}</div>` : ""}
        <div style="margin-top:6px"><a class="ik-btn" href="${esc(x.link)}" target="_blank" rel="noopener">Sağlıkbank'ta aç</a>
        ${yeni ? `<button data-a="gor">Görüldü</button>` : ""}</div></div>`;
    }

    function excel() {
      const s = ["İdare;İl;Tür;İhale No;İhale Tarihi;Kalan;Durum;Öncelik;Başlık;Kalemler;Kelime"];
      liste().forEach(x => s.push([x.idare, x.il, x.tur, x.ihaleNo, x.ihaleTarihi, kalan(x.ihaleTarihi).metin,
        x.urunUyumlu === true ? "Ürünümüz" : x.urunUyumlu === null ? "Teyit gerekli" : "Ürün dışı", x.oncelik, x.baslik,
        (x.kalemler || []).map(c => `${c.cinsi} (${c.miktar} ${c.birim})`).join(" | "), x.kelime]
        .map(v => `"${String(v ?? "").replace(/"/g, '""')}"`).join(";")));
      const a = Object.assign(document.createElement("a"), {
        href: URL.createObjectURL(new Blob(["﻿" + s.join("\r\n")], { type: "text/csv;charset=utf-8" })),
        download: `ihaleler_${new Date().toISOString().slice(0, 10)}.csv` });
      a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }

    kok.addEventListener("change", e => {
      const f = e.target.dataset.f; if (!f) return;
      if (f === "kapali") durum.gizleKapali = e.target.checked; else durum[f] = e.target.value;
      ciz();
    });
    kok.addEventListener("click", e => {
      const a = e.target.dataset.a; if (!a) return;
      const g = goruldu();
      if (a === "gor") g[e.target.closest(".ik-kart").dataset.k] = Date.now();
      if (a === "hepsi") kayit.forEach(x => g[anahtar(x)] = Date.now());
      if (a === "excel") return excel();
      gorulduYaz(g); ciz();
    });
    ciz();
  }

  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", baslat) : baslat();
})();
