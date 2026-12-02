#!/usr/bin/env python3
"""
BayerX · İhale Kontrol — Sağlıkbank otomatik tarayıcı
------------------------------------------------------
Ne yapar:
  1. ihale_config.js'i okur (kelimeler, iller, hariç terimler, öncelikler)
  2. Sağlıkbank'a giriş yapar (bilgiler ortam değişkeninden ya da şifreli dosyadan)
  3. Her kelimeyi "Güncel İhalelerde" arar, tüm sayfaları gezer
  4. Her ihalenin eşleşen kalem satırlarını çeker
  5. İl / hariç terim / tarih süzgecinden geçirir, önceliklendirir
  6. ihale_veri.js ve ihale_log.js dosyalarını uygulamanın okuduğu biçimde yazar

Giriş bilgisi (öncelik sırası):
  a) SB_KULLANICI + SB_SIFRE ortam değişkenleri  (GitHub Secrets ile önerilen yol)
  b) SB_ANAHTAR ortam değişkeni + ihale_kimlik.js (şifreli dosya; yerel çalıştırma için)

Kullanım:
  python tarayici/saglikbank_tara.py              # repo kökünde çalıştırın
  python tarayici/saglikbank_tara.py --kuru       # dosya yazmadan sonuçları göster
"""
import argparse, base64, datetime as dt, html, json, os, re, sys, time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

KOK = Path(__file__).resolve().parent.parent
TABAN = "https://saglikbank.com"
GIRIS_URL = f"{TABAN}/home.aspx"
UYE_URL = f"{TABAN}/UyeYonetim/Home.aspx"
SAYFA_KODLAMA = "windows-1254"        # Sağlıkbank sayfaları; kalem servisi UTF-8 döner
BEKLEME = 1.5                         # istekler arası saniye (siteyi yormamak için)
TZ = dt.timezone(dt.timedelta(hours=3))

# ------------------------------------------------------------------ yardımcılar
def js_oku(yol: Path, degisken: str):
    """window.X = {...}; biçimindeki dosyayı Python nesnesine çevirir."""
    if not yol.exists():
        return None
    s = yol.read_text(encoding="utf-8")
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"(?m)(^|[^:\"'])//.*$", r"\1", s)            # // yorumları (URL'lere dokunmadan)
    m = re.search(rf"window\.{degisken}\s*=\s*(.*?);?\s*$", s, flags=re.S)
    if not m:
        return None
    govde = m.group(1).strip().rstrip(";")
    govde = re.sub(r"([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:", r'\1"\2":', govde)  # tırnaksız anahtarlar
    govde = re.sub(r",\s*([}\]])", r"\1", govde)                                   # sondaki virgüller
    return json.loads(govde)


def js_yaz(yol: Path, degisken: str, veri, baslik: str):
    yol.write_text(f"/* {baslik} */\nwindow.{degisken} = "
                   + json.dumps(veri, ensure_ascii=False, indent=2) + ";\n", encoding="utf-8")


def kucuk(s: str) -> str:
    return (s or "").replace("I", "ı").replace("İ", "i").lower()


def kelime_var(metin: str, terim: str, tam: bool) -> bool:
    m, t = kucuk(metin), kucuk(terim)
    if tam:
        return re.search(rf"(?<![a-zçğıöşü0-9]){re.escape(t)}(?![a-zçğıöşü0-9])", m) is not None
    return t in m


# ------------------------------------------------------------------ kimlik
def kimlik_al():
    k, p = os.environ.get("SB_KULLANICI"), os.environ.get("SB_SIFRE")
    if k and p:
        return k, p
    anahtar = os.environ.get("SB_ANAHTAR")
    K = js_oku(KOK / "ihale_kimlik.js", "IHALE_KIMLIK")
    if anahtar and K:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
        kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32,
                         salt=base64.b64decode(K["salt"]), iterations=K["iterasyon"])
        key = kdf.derive(anahtar.encode())
        d = json.loads(AESGCM(key).decrypt(base64.b64decode(K["iv"]), base64.b64decode(K["veri"]), None))
        return d["kullanici"], d["sifre"]
    sys.exit("HATA: Giriş bilgisi yok. SB_KULLANICI/SB_SIFRE ya da SB_ANAHTAR tanımlayın.")


# ------------------------------------------------------------------ oturum
class Saglikbank:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36")
        self.son_sayfa = None

    def _get(self, url, **kw):
        time.sleep(BEKLEME)
        r = self.s.get(url, timeout=60, **kw); r.raise_for_status(); r.encoding = SAYFA_KODLAMA
        return r

    def _post(self, url, data, **kw):
        # Site windows-1254 bekliyor: Türkçe kelimeler (şırınga vb.) bu kodlamayla gönderilmeli
        time.sleep(BEKLEME)
        govde = requests.compat.urlencode(data, encoding=SAYFA_KODLAMA, errors="replace")
        r = self.s.post(url, data=govde, timeout=60,
                        headers={"Content-Type": "application/x-www-form-urlencoded"}, **kw)
        r.raise_for_status(); r.encoding = SAYFA_KODLAMA
        return r

    @staticmethod
    def _gizli_alanlar(soup):
        return {i["name"]: i.get("value", "") for i in soup.select("input[type=hidden][name]")}

    def giris(self, kullanici, sifre):
        soup = BeautifulSoup(self._get(GIRIS_URL).text, "html.parser")
        data = self._gizli_alanlar(soup)
        data.update({"ctl00$KullaniciAdiTB": kullanici, "ctl00$SifreTB": sifre,
                     "ctl00$BeniHatirlaCB": "on", "ctl00$btnLogin": "GİRİŞ"})
        r = self._post(GIRIS_URL, data)
        if "Çıkış" not in r.text and "UyeYonetim" not in r.url:
            r = self._get(UYE_URL)
        if "Çıkış" not in r.text:
            raise RuntimeError("Sağlıkbank girişi başarısız (kullanıcı adı/şifre ya da site yapısı değişmiş).")
        self.son_sayfa = r

    def ara(self, kelime, max_sayfa=10):
        """Bir kelimeyi Güncel İhalelerde arar; tüm sayfaların HTML'ini döndürür."""
        soup = BeautifulSoup(self._get(UYE_URL).text, "html.parser")
        data = self._gizli_alanlar(soup)
        data.update({"ctl00$AnaArama$ArananKelimeTB": kelime,
                     "ctl00$AnaArama$AramaKategoriDDL": soup.select_one(
                         "#ctl00_AnaArama_AramaKategoriDDL option")["value"],
                     "ctl00$AnaArama$btnAra": "Ara"})
        r = self._post(UYE_URL, data)
        sayfalar = [r.text]
        for _ in range(max_sayfa - 1):
            sonraki = BeautifulSoup(r.text, "html.parser").find("a", string=re.compile(r"^\s*Sonraki\s*$"))
            if not sonraki or not sonraki.get("href") or sonraki["href"].startswith("javascript"):
                break
            r = self._get(requests.compat.urljoin(UYE_URL, html.unescape(sonraki["href"])))
            if r.text == sayfalar[-1]:
                break
            sayfalar.append(r.text)
        return sayfalar

    def kalemler(self, ashx_yolu):
        """Bir ihalenin aramayla eşleşen kalem satırları (S.No, Cinsi, Miktar, Birim)."""
        time.sleep(BEKLEME)
        r = self.s.post(requests.compat.urljoin(UYE_URL, html.unescape(ashx_yolu)), timeout=60)
        r.encoding = "utf-8"
        return kalem_ayristir(r.text)


# ------------------------------------------------------------------ ayrıştırma
def kalem_ayristir(h):
    out = []
    for tr in BeautifulSoup(h, "html.parser").find_all("tr"):
        td = [c.get_text(" ", strip=True) for c in tr.find_all("td")]
        if len(td) == 4 and td[0].isdigit():
            out.append({"sno": td[0], "cinsi": td[1], "miktar": td[2], "birim": td[3]})
    return out


def sonuc_ayristir(sayfa_html):
    """Arama sonuç sayfasındaki ihale bloklarını çıkarır."""
    soup = BeautifulSoup(sayfa_html, "html.parser")
    out = []
    for kurum in soup.select("span[id$=_KurumAdiLBL]"):
        on = kurum["id"][: -len("KurumAdiLBL")]
        blok = kurum.find_parent("table", id="aramaSonucu") or kurum.find_parent("table")
        konu = soup.find(id=on + "KonuLBL")
        kayit = soup.find(id=on + "KayitNoLBL")
        ekleme = soup.find(id=on + "EklemeTarihiLBL")
        strong = [s.get_text(" ", strip=True) for s in blok.find_all("strong")] if blok else []
        tarih = next((x for x in strong if re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", x)), "")
        saat = next((x for x in strong if re.fullmatch(r"\d{2}:\d{2}", x)), "")
        tur_il = next((x for x in strong if "-" in x and not re.match(r"\d", x)), "")
        tur, _, il = tur_il.rpartition("-")
        ashx = ""
        if blok:
            sc = blok.find("script", string=re.compile("IhaleListesi.ashx"))
            if sc:
                m = re.search(r'url:\s*"([^"]+)"', sc.string)
                ashx = m.group(1) if m else ""
        ihale_id = re.search(r"IhaleId=(\d+)", ashx)
        out.append({
            "sbId": ihale_id.group(1) if ihale_id else "",
            "idare": kurum.get("title") or kurum.get_text(strip=True),
            "baslik": (konu.get("title") or konu.get_text(strip=True)) if konu else "",
            "ihaleNo": (kayit.get("title") or "").strip() if kayit else "",
            "ihaleTarihi": (tarih + " " + saat).strip(),
            "tur": tur.strip(),
            "il": il.strip(),
            "yayin": ekleme.get_text(strip=True) if ekleme else "",
            "_ashx": ashx,
            "_hazirKalem": kalem_ayristir(str(blok)) if blok else [],
        })
    return out


def gun_once_tarih(ifade, bugun):
    """'3 gün önce' / '2 saat önce' → yyyy-mm-dd"""
    m = re.match(r"(\d+)\s*(gün|hafta|ay)", ifade or "")
    if not m:
        return bugun.isoformat()
    n, b = int(m.group(1)), m.group(2)
    gun = n * {"gün": 1, "hafta": 7, "ay": 30}[b]
    return (bugun - dt.timedelta(days=gun)).isoformat()


def tarih_coz(s):
    try:
        return dt.datetime.strptime(s.strip()[:10], "%d.%m.%Y").date()
    except Exception:
        return None


# ------------------------------------------------------------------ değerlendirme
def degerlendir(kayit, cfg):
    metin = " ".join([kayit["baslik"]] + [k["cinsi"] for k in kayit["kalemler"]])
    tam = set(map(kucuk, cfg.get("tam_kelime", [])))
    haric = [h for h in cfg.get("haric_terimler", []) if kelime_var(metin, h, kucuk(h) in tam)]
    # hariç terim sadece başlıkta değil, eşleşen kalemlerin hepsinde varsa ürün dışı say
    kalem_metin = [k["cinsi"] for k in kayit["kalemler"]] or [kayit["baslik"]]
    tum_haric = all(any(kelime_var(km, h, False) for h in cfg.get("haric_terimler", [])) for km in kalem_metin)
    oncelikler = [o for o in cfg.get("oncelik_terimleri", []) if kelime_var(metin, o, kucuk(o) in tam)]
    if tum_haric:
        return "", False, "Ürün dışı (hariç terim: " + ", ".join(haric) + ")"
    guclu = {"dsa", "bt uyumlu", "mr", "pet", "kontrast", "medrad"}
    if any(kucuk(o) in guclu for o in oncelikler) or re.search(r"pompa enjekt|otomatik enjekt|şırınga seti|dolum seti", kucuk(metin)):
        return "YÜKSEK", True, ""
    if oncelikler:
        return "", None, "Teyit gerekli"
    return "", None, "Teyit gerekli"


# ------------------------------------------------------------------ ana akış
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kuru", action="store_true", help="dosya yazmadan çıktıyı göster")
    ap.add_argument("--max-sayfa", type=int, default=None)
    a = ap.parse_args()

    cfg = js_oku(KOK / "ihale_config.js", "IHALE_CONFIG") or {}
    eski = js_oku(KOK / "ihale_veri.js", "IHALE_DATA") or []
    log = js_oku(KOK / "ihale_log.js", "IHALE_LOG") or []
    iller = [kucuk(i) for i in cfg.get("cities", [])]
    max_sayfa = a.max_sayfa or cfg.get("max_sayfa", 10)
    simdi = dt.datetime.now(TZ); bugun = simdi.date()

    sb = Saglikbank()
    sb.giris(*kimlik_al())
    print("Giriş başarılı.")

    bulunan = {}      # anahtar: sbId (yoksa ihaleNo|idare)
    hatalar = []
    for kelime in cfg.get("keywords", []):
        try:
            sayfalar = sb.ara(kelime, max_sayfa)
        except Exception as e:
            hatalar.append(f"{kelime}: {e}"); continue
        n = 0
        for sh in sayfalar:
            for k in sonuc_ayristir(sh):
                if iller and kucuk(k["il"]) not in iller:
                    continue
                t = tarih_coz(k["ihaleTarihi"])
                if t and t < bugun:
                    continue
                anahtar = k["sbId"] or f'{k["ihaleNo"]}|{k["idare"]}'
                if anahtar in bulunan:
                    bulunan[anahtar]["kelimeler"].add(kelime); continue
                k["kelimeler"] = {kelime}
                bulunan[anahtar] = k; n += 1
        print(f"  {kelime!r}: {len(sayfalar)} sayfa, bölgede {n} yeni ihale")

    # kalem satırlarını çek ve değerlendir
    for k in bulunan.values():
        k["kalemler"] = k.pop("_hazirKalem") or []
        if not k["kalemler"] and k["_ashx"]:
            try:
                k["kalemler"] = sb.kalemler(k["_ashx"])
            except Exception as e:
                hatalar.append(f'kalem {k["sbId"]}: {e}')
        k["oncelik"], k["urunUyumlu"], k["not"] = degerlendir(k, cfg)

    eski_idx = {(e.get("sbId") or f'{e.get("ihaleNo")}|{e.get("idare")}'): e for e in eski}
    yeni_say = 0
    kayitlar = []
    for anahtar, k in bulunan.items():
        onceki = eski_idx.get(anahtar)
        if not onceki:
            yeni_say += 1
        kalem_ozet = "; ".join(f'{x["sno"]}) {x["cinsi"]} — {x["miktar"]} {x["birim"]}' for x in k["kalemler"][:6])
        kayitlar.append({
            "sbId": k["sbId"], "ihaleNo": k["ihaleNo"], "kaynak": "Sağlıkbank",
            "kelime": ", ".join(sorted(k["kelimeler"])),
            "baslik": k["baslik"], "idare": k["idare"], "il": k["il"], "ilce": "",
            "tur": k["tur"], "ihaleTarihi": k["ihaleTarihi"],
            "yayinTarihi": onceki.get("yayinTarihi") if onceki else gun_once_tarih(k["yayin"], bugun),
            "oncelik": k["oncelik"], "urunUyumlu": k["urunUyumlu"],
            "link": "https://saglikbank.com/UyeYonetim/Home.aspx",
            "kalemler": k["kalemler"],
            "detay": ((k["not"] + " · ") if k["not"] else "") + kalem_ozet,
            "eklenme": onceki.get("eklenme") if onceki else bugun.isoformat(),
            "yeni": not onceki,
        })
    # ürün dışılar en sona, öncelikliler başa, sonra ihale tarihine göre
    kayitlar.sort(key=lambda x: (x["urunUyumlu"] is False, x["oncelik"] != "YÜKSEK",
                                 tarih_coz(x["ihaleTarihi"]) or dt.date.max))

    uyumlu = sum(1 for x in kayitlar if x["urunUyumlu"])
    log.append({
        "calisma": f"{simdi:%Y-%m-%d %H:%M} · Sağlıkbank (otomatik)", "tarih": bugun.isoformat(),
        "kelimeler": cfg.get("keywords", []), "bulunan": len(kayitlar), "yeni": yeni_say,
        "not": f"{uyumlu} ürün-uyumlu, {sum(1 for x in kayitlar if x['urunUyumlu'] is None)} teyit gerekli."
               + (" Hatalar: " + " | ".join(hatalar) if hatalar else ""),
    })
    log = log[-100:]

    if a.kuru:
        print(json.dumps(kayitlar, ensure_ascii=False, indent=2)); return
    js_yaz(KOK / "ihale_veri.js", "IHALE_DATA", kayitlar,
           f"BayerX İhale Kontrol verisi — Sağlıkbank otomatik tarama {simdi:%Y-%m-%d %H:%M}. Elle düzenlemeyin.")
    js_yaz(KOK / "ihale_log.js", "IHALE_LOG", log, "BayerX İhale Kontrol — tarama günlüğü (otomatik)")
    print(f"Bitti: {len(kayitlar)} ihale, {yeni_say} yeni, {uyumlu} ürün-uyumlu.")
    if hatalar:
        print("Uyarılar:", *hatalar, sep="\n  ")


if __name__ == "__main__":
    main()
