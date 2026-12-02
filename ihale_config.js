window.IHALE_CONFIG = {
  /* Kaynak: ihalebul.com → Sağlıkbank (2026-12-02 itibarıyla). Giriş bilgisi: ihale_kimlik.js (şifreli) */
  "kaynak": "Sağlıkbank",
  "kaynak_url": "https://saglikbank.com/home.aspx",
  "onceki_kaynak": "ihalebul.com",
  "tarama_gunleri": ["Pazartesi", "Çarşamba"],

  "keywords": ["şırınga", "otomatik enjektör", "kontrast enjektör", "enjektör şırınga", "bt uyumlu",
               "mr şırınga", "anjiyografi enjektör", "dsa şırınga", "pet enjektör", "yüksek basınçlı",
               "bağlantı hattı", "medrad", "stellant", "centargo", "mrxperion", "spectris",
               "mark 7", "arterion", "intego"],

  /* Bu kelimelerden biri geçiyorsa sonuç "ürün dışı" sayılır */
  "haric_terimler": ["diş", "dental", "veteriner", "yapım işi", "şebeke", "infüzyon",
                     "insülin", "atölye", "laringoskop"],

  /* Kısa terimler tam kelime olarak eşleştirilir (PET şişe, petrol vb. takılmasın) */
  "tam_kelime": ["dsa", "pet", "bt", "mr"],

  "cities": ["Mersin", "Adana", "Niğde", "Osmaniye", "Kahramanmaraş", "Gaziantep", "Şanlıurfa"],
  /* Tarsus, Mersin'in ilçesi — Mersin süzgeci kapsıyor */

  "oncelik_terimleri": ["dsa", "bt uyumlu", "bt", "mr", "pet", "kontrast", "enjektör", "şırınga", "medrad"]
};
