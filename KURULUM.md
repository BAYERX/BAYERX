# BayerX · İhale Kontrol — Sağlıkbank otomatik kurulum

## Akış
GitHub Actions (Pzt/Çar 07:12) → `tarayici/saglikbank_tara.py` Sağlıkbank'a girer, kelimeleri arar,
Akdeniz illerini süzer, kalemleri çeker → `ihale_veri.js` + `ihale_log.js` repoya yazılır →
GitHub Pages yayınlar → `ihale_modul.js` uygulamada listeler. Elle veri girişi yok.

## Kurulum (bir kez)
1. Bu dosyaları BAYERX reposunun köküne kopyalayın (`.github/workflows/` ve `tarayici/` klasörleriyle).
2. Repo → Settings → Secrets and variables → Actions → New repository secret:
   - `SB_KULLANICI` = Sağlıkbank kullanıcı adı
   - `SB_SIFRE`     = Sağlıkbank şifresi
3. Repo → Settings → Actions → General → Workflow permissions: **Read and write**.
4. Uygulamanın İhale Kontrol bölümüne:
   ```html
   <div id="ihale-kontrol"></div>
   <script src="ihale_config.js"></script>
   <script src="ihale_veri.js"></script>
   <script src="ihale_log.js"></script>
   <script src="ihale_modul.js"></script>
   ```
5. Actions sekmesi → "Ihale Tarama (Saglikbank)" → **Run workflow** ile ilk taramayı başlatın.

## Ayar değiştirmek
Kelime, il, hariç terim: `ihale_config.js` → commit. Sonraki tarama yeni ayarla çalışır.

## Yerel çalıştırma (isteğe bağlı)
`SB_ANAHTAR=<ana anahtar> python tarayici/saglikbank_tara.py` — şifreli `ihale_kimlik.js`'i kullanır
(bu dosya .gitignore'da, repoya gitmez). Önizleme: `--kuru`.
