# Forex Demo Botu (MetaTrader 5)

EUR/USD üzerinde otomatik işlem yapan basit bir bot. **Sadece demo hesapta çalışır.** Gerçek (canlı) bir hesaba bağlanırsa kendini durdurur.

> ⚠️ Bu bot para kazandıracağı garanti edilmiş bir sistem değildir. Bir stratejiyi gerçek para riske atmadan denemek için yazıldı. Bireysel forex yatırımcılarının çoğu para kaybediyor.

## Strateji

| Kural | Değer |
|---|---|
| Parite / zaman dilimi | EURUSD, 1 saatlik mumlar (H1) |
| Alış | EMA 20, EMA 50'yi yukarı keserse |
| Satış | EMA 20, EMA 50'yi aşağı keserse |
| Stop-loss | 2 × ATR(14) |
| Take-profit | 3 × ATR(14) |
| İşlem başına risk | Bakiyenin %1'i (lot otomatik hesaplanır) |
| Günlük zarar limiti | %3. Aşılırsa pozisyon kapanır ve bot o gün işlem açmaz |
| Aynı anda | En fazla 1 pozisyon. Ters sinyal gelirse pozisyon çevrilir |

Bot sadece **kapanmış mumlara** bakar ve her mumda en fazla bir kez karar verir.

## Kurulum: Windows sunucu (VPS) + iPad

Bilgisayar gerekmez. Bot kiralık bir Windows sunucuda 7/24 çalışır, sen iPad'den bağlanıp kontrol edersin.

### 1. Demo hesap aç
SPK lisanslı bir aracı kurumda **MetaTrader 5 demo hesabı** aç. Kurumun listede olduğunu SPK'nın sitesindeki yetkili kuruluşlar sayfasından kontrol et. Giriş numarasını, şifreyi ve sunucu adını not al.

> Aracı kuruma **ücretsiz VPS** verip vermediğini sor. Bazı kurumlar MT5 kullanıcılarına ücretsiz sunucu veriyor.

### 2. Windows sunucu (VPS) kirala
- Sunucuda **Windows** olmalı (Windows Server 2019/2022 olur). Linux olmaz.
- 2 GB RAM ve 1–2 çekirdek yeterli.
- Lokasyon olarak aracı kurumun sunucusuna yakın bir yer seç, genelde Londra, Amsterdam ya da Frankfurt.
- Kiraladıktan sonra sana bir **IP adresi, kullanıcı adı ve şifre** verilir.

### 3. iPad'den sunucuya bağlan
App Store'dan **Windows App** uygulamasını indir (Microsoft'un, eski adı "Remote Desktop"). `+ → PC Ekle` menüsünden IP adresini, kullanıcı adını ve şifreyi gir. Sunucunun masaüstü iPad'inde açılır.

### 4. Sunucuya kurulum (uzak masaüstünde)
1. **MetaTrader 5:** Aracı kurumun sitesinden indirip kur. Demo hesabınla giriş yaparken **"Şifreyi kaydet"** kutusunu işaretle.
2. MT5'te `Araçlar → Seçenekler → Uzman Danışmanlar` menüsünden **"Algoritmik işlemlere izin ver"** seçeneğini işaretle. Üstteki **Algo Trading** düğmesi yeşil olmalı.
3. **Python:** [python.org/downloads](https://www.python.org/downloads/) adresinden indir. Kurarken **"Add python.exe to PATH"** kutusunu mutlaka işaretle.
4. **Bot dosyaları:** Sunucudaki tarayıcıda GitHub'a giriş yap. Bu depoda `Code → Download ZIP` ile dosyaları indir ve Masaüstüne çıkart.
5. Klasördeki **`kurulum.bat`** dosyasına çift tıkla. Gerekli paketleri kurar, testleri çalıştırır ve botu Windows açılışına ekler.
6. MT5'in de açılışta başlaması için: `Win+R` → `shell:startup` yaz → açılan klasöre MT5'in masaüstü kısayolunu kopyala.

### 5. Önce backtest yap
Klasörün adres çubuğuna `cmd` yazıp Enter'a bas, sonra şunları çalıştır:
```
python -m forexbot veri-indir --adet 20000
python -m forexbot backtest veri.csv
```
`Kar faktoru` 1'in altındaysa strateji geçmişte zarar ettirmiş demektir. Botu başlatmadan önce sonucu değerlendir (aşağıya bak).

### 5b. Hangi zaman dilimi? (önerilir)
Bot varsayılan olarak 1 saatlik (H1) mumlarla karar verir. Daha sık karar vermesini istiyorsan önce karşılaştırma yap:
```
python -m forexbot karsilastir
```
Bu komut son 1 yılın verisini M5, M15, M30, H1 ve H4 için indirir, aynı stratejiyi her birinde test eder ve sonuçları bir tabloda gösterir. Spread olarak broker'ın o anki spread'i kullanılır. Hafta sonu ya da gece spread geniş olabilir, bu yüzden karşılaştırmayı piyasa açıkken çalıştır.

Kârlı çıkan bir zaman dilimi olursa `ayarlar.json` dosyasındaki `"timeframe"` değerini değiştir, örneğin `"M15"`. Hiçbiri 1'in üzerinde bir kar faktörü vermiyorsa bu strateji o paritede işe yaramıyor demektir.

### 6. Botu başlat
**`baslat.bat`** dosyasına çift tıkla. Bot çökerse ya da MT5 bağlantısı koparsa kendini yeniden başlatır.

> ⚠️ İşin bitince iPad'deki uzak masaüstü penceresini **kapat** ama Windows'ta **"Oturumu kapat / Sign out" yapma.** Oturumu kapatırsan MT5 ve bot da kapanır.

## Strateji araştırması

Bot üç stratejiden birini kullanır. Hangisinin kullanılacağı `ayarlar.json` dosyasındaki `"strategy"` alanıyla seçilir:

| Ad | Tür | Kural |
|---|---|---|
| `ema_cross` | Trend takibi | EMA 20/50 kesişimi. SL 2×ATR, TP 3×ATR |
| `donchian` | Trend takibi | Son 55 mumun zirvesi kırılınca al, dibi kırılınca sat. SL 2×ATR, TP 4×ATR |
| `rsi2` | Ortalamaya dönüş | RSI(2) 10'un altına düşerse ve fiyat EMA200'ün üstündeyse al (satışta tersi). SL 2×ATR, TP 1,5×ATR |

Parametreler sonuçlara bakılmadan önce sabitlendi.

```
python -m forexbot arastir
```
Bu komut 3 stratejiyi EURUSD, GBPUSD, USDJPY, AUDUSD ve XAUUSD'de, H1 ve H4 zaman dilimlerinde 3 yıllık veriyle test eder. Her kombinasyonu iki dönemde ayrı ayrı değerlendirir: verinin **ilk 2/3'ünde** ve stratejinin hiç görmediği **son 1/3'ünde**. Bir kombinasyon ancak **iki dönemde de** en az 20 işlem yapar ve kar faktörü en az 1,15 olursa "GECTI" sayılır.

Rastgele veride bile tek bir dönemde iyi görünen sonuçlar çıkabiliyor. "GECTI" diyen bir kombinasyon bile önce demo hesapta haftalarca izlenmeli.

### Testi geçenleri otomatik uygulama (portföy)
```
python -m forexbot arastir --uygula
```
Araştırmayı çalıştırır ve testi geçen kombinasyonları `ayarlar.json` dosyasına **portföy** olarak yazar. Her enstrüman için en sağlam olan kombinasyon seçilir. Bot bundan sonra bu enstrümanların hepsinde aynı anda işlem yapar. Her enstrüman ayrı bir pozisyon taşır ve her işlem ayrı ayrı %1 risk alır. Günlük %3 zarar limiti hesabın tamamı için geçerlidir.

Hiçbir kombinasyon geçmezse ayarlar **değiştirilmez**.

Elle de yazılabilir:
```json
"portfolio": [
  {"symbol": "XAUUSD", "strategy": "donchian", "timeframe": "H4"},
  {"symbol": "GBPUSD", "strategy": "ema_cross", "timeframe": "H1"}
]
```

## Yüksek riskli komutlar (sadece demo)
- `python -m forexbot islem-ac --risk 0.30` → Stratejinin son sinyali yönünde **hemen** tek bir işlem açar. Bu örnekte işlem başına risk bakiyenin %30'u.
- `python -m forexbot hizli-test` → En küçük lotla 10 işlem açar, her birini kâra geçtiği an kapatır. `--adet 0` verilirse durmadan devam eder. Başlangıca göre %5 kayıpta (`--max-kayip`) kendini durdurur. Emir akışını test etmek için var, kazanç stratejisi değildir.
- `python -m forexbot scalp --backtest` → Altın 1 dakikalık momentum kırılımı stratejisini son 30 günün verisiyle ölçer.
- `python -m forexbot scalp` → Aynı stratejiyi canlıda çalıştırır. Trend yönünde 15 dakikalık kırılımda işlem açar, SL 1,5×ATR, TP 2×ATR, en geç 5 dakikada kapatır. İşlem başına %5 risk alır (`--risk`), %20 toplam kayıpta (`--max-kayip`) kendini durdurur.
- Normal botun %2'den yüksek riskle çalışması için `ayarlar.json` dosyasına `"yuksek_risk": true` ekleyin.

⚠️ İşlem başına %30 riskle üst üste 3 kayıp hesabın yaklaşık %65'ini götürür. Gerçek hesapta kullanmayın. Bot zaten gerçek hesapta çalışmayı reddediyor.

## Haber botu (Bitcoin, Altın, EUR/USD)
Kripto için CoinDesk, Cointelegraph ve Decrypt'in; altın ve EUR/USD için BBC, CNBC, FXStreet ve ForexLive'ın RSS akışlarını 30 saniyede bir okur. Başlıkları anahtar kelimelerle puanlar: "ETF onayı" +3, "hack" −3 gibi. Sadece Bitcoin, Ethereum ya da kripto geçen başlıklara puan verir.
- `haber_gozlem.bat` → **İşlem açmaz.** Her haberden sonra BTCUSD fiyatının 5, 15 ve 60 dakikada ne yaptığını `haber_kayit.csv` dosyasına yazar.
- `haber_rapor.bat` → "Haber yönünde işlem açsaydık ortalama ne kazanırdık?" sorusunu cevaplar.
- `haber_islem.bat` → Üç enstrümanda birden çalışır. Güçlü haberde (kriptoda ±3, altın ve EUR/USD'de ±2 puan) haber yönünde işlem açar. Altın için savaş, kriz ve faiz indirimi yükseliş, faiz artırımı, güçlü dolar ve ateşkes düşüş yönünde puanlanır. EUR/USD için ECB'nin faiz artırımı ve Fed'in faiz indirimi yükseliş, tersi düşüş yönünde puanlanır. %1 risk, SL 2×ATR(M5), TP 3×ATR, en geç 60 dakikada kapatır. Sadece demo.

Önce **gözlem modunu birkaç gün** çalıştırın. Rapor, spread'i geçen pozitif bir getiri göstermiyorsa işlem modu da para kaybettirir.

## Kripto piyasa tarayıcısı
`piyasa_tara.bat` → 14 kripto borsasındaki (Binance, Coinbase, Kraken, OKX, Bybit, BtcTurk, Paribu ve diğerleri) herkese açık Bitcoin fiyatlarını dakikada bir okur. Borsalar arası farkları gösterir ve `piyasa_tarama.csv` dosyasına kaydeder. Türk lirası fiyatları aynı borsanın USDT/TRY kuruyla dolara çevrilir. **İşlem yapmaz**, hesap ya da anahtar gerektirmez.

## Rapor
`rapor.bat` dosyasına çift tıklayın: Son 7 günün işlemlerini bot bot gösterir (işlem sayısı, kazanma oranı, ortalama kazanç/kayıp, kar faktörü, toplam). Her botun günlük %3 zarar limiti **sadece kendi** işlemlerine bakar, başka botun kayıpları onu durdurmaz.

## Güncelleme
Yeni bir sürüm yayınlandığında:
1. `durdur.bat` dosyasına çift tıkla (bot çalışıyorsa).
2. `guncelle.bat` dosyasına çift tıkla. Yeni kodu indirir ve testleri çalıştırır. `ayarlar.json` ve kayıt dosyalarına dokunmaz.
3. `STOP` dosyasını sil ve `baslat.bat` dosyasına çift tıkla.

## Günlük kullanım (iPad)

| Ne yapmak istiyorsun | Nasıl |
|---|---|
| İşlemleri ve bakiyeyi görmek | iPad'e **MetaTrader 5** uygulamasını kur ve aynı demo hesaba giriş yap. Botun açtığı işlemleri anında görürsün. |
| Botun ne yaptığını görmek | Uzak masaüstünden bağlan, bot penceresine ya da `bot.log` dosyasına bak. |
| Botu durdurmak | Uzak masaüstünden **`durdur.bat`** dosyasına çift tıkla. |
| Tekrar başlatmak | `STOP` dosyasını sil ve `baslat.bat` dosyasını çalıştır. |

Açık pozisyonun SL/TP seviyeleri broker'ın sunucusunda tanımlı. Bot kapansa bile pozisyon korunur. Pozisyonu hemen kapatmak istersen iPad'deki MT5 uygulamasından elle kapatabilirsin.

## Güvenlik önlemleri

- Hesap **demo değilse** bot hiç başlamaz. Çalışırken gerçek hesaba geçilirse kendini durdurur ve yeniden başlamaz.
- İşlem başına risk en fazla %2, günlük zarar limiti en fazla %10 olabilir. Ayar dosyasında daha yüksek bir değer girilirse bot çalışmaz.
- Günlük zarar limiti ve son işlem yapılan mum `durum.json` dosyasında saklanır. Bot yeniden başlasa da limit sıfırlanmaz ve aynı mumda ikinci kez işlem açılmaz.
- MT5'te Algo Trading kapalıysa bot emir göndermez, sadece uyarı yazar.

## Ayarları değiştirme
Kurulum, `ayarlar.ornek.json` dosyasını `ayarlar.json` adıyla kopyalar. Değişiklikleri `ayarlar.json` üzerinde yap, sonra botu yeniden başlat. Güvenlik için risk en fazla %2, günlük limit en fazla %10 olabilir.

## Nasıl değerlendirilir?

1. **Backtest:** `Kar faktoru` 1'in altındaysa strateji geçmişte zarar ettirmiş demektir. 1,2'nin üzeri ve makul bir düşüş oranı makul bir başlangıç sayılır. Bu sonuç geleceği garanti etmez.
2. **Demo:** Botu en az **1–3 ay** demo hesapta çalıştır ve sonuçları backtest ile karşılaştır.
3. Ayarlarla oynayıp backtest'te "en iyi" sonucu arama. Bu yöntem geçmişe uyan ama gelecekte çöken bir strateji üretir (aşırı uyum).

## Geliştirici notları

```bash
pip install pandas numpy pytest
python -m pytest        # MT5 olmadan, sahte broker'la testler
```

- `forexbot/strategy.py`: göstergeler ve sinyal
- `forexbot/risk.py`: lot hesabı ve günlük zarar koruması
- `forexbot/bot.py`: ana döngü
- `forexbot/mt5_broker.py`: MetaTrader 5 bağlantısı ve demo hesap kontrolü
- `forexbot/backtest.py`: geçmiş veriyle test
