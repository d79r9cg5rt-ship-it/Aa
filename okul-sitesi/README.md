# Yedisu Eğitim Kurumları – Aksu Kampüsü (yeni site taslağı)

https://yedisumtal.yedisuokullari.k12.tr içeriğinden hazırlanmış, tek sayfalık, hızlı ve mobil uyumlu statik site.

## Dosyalar
- `index.html` – tüm bölümler (Kurumsal, Bölümler, Avrupa Vizyonu, Mezunlar, 7su Günlüğü, Rehberlik, Ön Kayıt/İletişim)
- `styles.css` – tasarım (logo renkleri: lacivert + Yedisu kırmızısı)
- `script.js` – mobil menü, aktif menü, kaydırma animasyonları, ön kayıt formu
- `img/` – mevcut siteden alınıp küçültülmüş görseller (toplam ~1 MB)

## Önizleme
`index.html` dosyasını tarayıcıda açmanız yeterli. Kurulum gerekmez.

## Yayına almadan önce
- **Ön kayıt formu** şimdilik başvuruyu e-posta uygulamasıyla `99955396@meb.k12.tr` adresine hazırlar.
  Doğrudan gönderim için bir form servisi (ör. WordPress Contact Form 7, Formspree) bağlanmalı.
- KVKK aydınlatma metni bağlantısı eklenmeli.
- Haber kartları ve rehberlik bağlantıları şu an mevcut sitedeki sayfalara gidiyor.
- Haber tarihleri görsel yükleme tarihlerinden alınmıştır; kontrol edin.

## Mevcut sitede fark edilen sorunlar
- Üst bardaki telefon bağlantısı `tel:(800) 123-4567` (şablondan kalma) – arama yanlış numaraya gidiyor.
- Elektronik Haberleşme "İncele" butonu bozuk adrese gidiyor (`/hbaerlesme-sistemleri/`).
- Sayfa başlığında yazım hatası: "Yedisu Eğitim Kurumlar".
- "oalrak" yazım hatası (Haberleşme Sistemleri sayfası); sosyal paylaşım açıklaması boş.
