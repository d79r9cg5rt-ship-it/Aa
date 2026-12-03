# Yedisu Eğitim Kurumları – Aksu Kampüsü (yeni site)

https://yedisumtal.yedisuokullari.k12.tr içeriğinden hazırlanmış, kurumsal tasarımlı, mobil uyumlu statik site.
Kurulum gerekmez: `index.html` dosyasını tarayıcıda açın.

## Sayfalar (adres sonundaki #...)
Ana sayfa, `#kurumsal`, `#elektronik-haberlesme`, `#hemsire-yardimciligi`, `#avrupa`, `#haberler`
(her haber `#haber-...`), `#rehberlik`, `#mtok`, `#iletisim` / `#on-kayit`.

## Dosyalar
- `index.html` – sayfaların içeriği
- `styles.css` – tasarım (lacivert, beyaz, logodaki Yedisu kırmızısı; Source Serif / Source Sans)
- `script.js` – sayfa geçişleri, menü, haber verileri (`NEWS` dizisi), ön kayıt formu
- `img/` – okulun kendi fotoğrafları (küçültülmüş)

## Yeni haber eklemek
`script.js` içindeki `NEWS` dizisinin başına bir kayıt ekleyin, görseli `img/` klasörüne koyun.

## Yayına almadan önce
- Ön kayıt formu başvuruyu hazırlar; okula ulaşması için veli "E-posta ile gönder"e basar.
  Doğrudan gelmesi için bir form servisi bağlanmalı.
- KVKK aydınlatma metni eklenmeli.
- Haber tarihleri görsellerin yüklendiği aydan alındı; kontrol edin.
- Haber metinlerinde öğrenci adları bilerek kullanılmadı.

## Mevcut sitede fark edilen sorunlar
- Üst bardaki telefon bağlantısı `tel:(800) 123-4567` (şablondan kalma).
- Elektronik Haberleşme "İncele" butonu bozuk adrese gidiyor (`/hbaerlesme-sistemleri/`).
- Adres tutarsız: İletişim sayfasında "No:145/1", haber sayfalarının üst kısmında "No:285".
- C.I.T.Y. haberinde doldurulmamış yer tutucu: "[Buraya TwinSpace linkinizi ekleyin]".
- Okul adı farklı yerlerde farklı: "Mesleki ve Teknik Anadolu Lisesi" / "Teknoloji ve Sağlık Lisesi".
- Sayfa başlığında "Yedisu Eğitim Kurumlar", Haberleşme sayfasında "oalrak" yazım hataları.
