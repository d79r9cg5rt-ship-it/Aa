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

## Kurulum (Windows)

MetaTrader 5'in Python bağlantısı sadece Windows'ta çalışır.

1. **MetaTrader 5'i kur.** SPK lisanslı bir aracı kurumun sitesinden indir ve bir **demo hesap** aç.
2. MT5'te demo hesabına giriş yap. `Araçlar → Seçenekler → Uzman Danışmanlar` menüsünden **"Algoritmik işlemlere izin ver"** seçeneğini işaretle. Üst menüdeki **Algo Trading** düğmesi de yeşil olmalı.
3. [Python 3.11+](https://www.python.org/downloads/) kur. Kurarken "Add to PATH" kutusunu işaretle.
4. Bu klasörde bir komut satırı aç ve şunu çalıştır:
   ```
   pip install -r requirements.txt
   ```

## Kullanım

Komutların hepsi MT5 açıkken ve demo hesaba giriş yapılmışken çalışmalı.

```bash
# 1) Geçmiş veriyi indir (yaklaşık 3 yıllık 1 saatlik mum)
python -m forexbot veri-indir --adet 20000

# 2) Stratejiyi geçmiş veriyle test et
python -m forexbot backtest veri.csv

# 3) Botu demo hesapta çalıştır
python -m forexbot calistir
```

Bot çalıştığı sürece her 30 saniyede bir yeni mum olup olmadığını kontrol eder. Yaptığı her şeyi ekrana ve `bot.log` dosyasına yazar.

### Durdurma
- Komut penceresinde **Ctrl+C**'ye bas, ya da
- Bu klasörde **`STOP`** adında boş bir dosya oluştur. Bot bunu görünce kendini kapatır.

Açık pozisyon varsa SL/TP seviyeleri broker'ın sunucusunda tanımlı olduğu için bot kapansa bile pozisyon korunmaya devam eder. Pozisyonu kapatmak istersen MT5'ten elle kapat.

### Ayarları değiştirme
`ayarlar.ornek.json` dosyasını `ayarlar.json` adıyla kopyala ve değerleri düzenle. Güvenlik için risk en fazla %2, günlük limit en fazla %10 olabilir.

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
