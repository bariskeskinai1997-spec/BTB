# RAM erişimi

Host, RAM'deki veriyi `(REGION, ALIAS, OFFSET, LENGTH)` dörtlüsüyle seçer. GET_RAM isteği (CMD `02`) ile veriyi okur, SET_RAM (CMD `01`) ile yazar. Telemetry descriptor'ları aynı alias'lardan generator'ın yayımladığı telemetry source base üzerinden veri okur. `OFFSET` ve `LENGTH` 8'in katı olan byte sayılarıdır; GET_RAM isteği, SET_RAM aktarımı ve başarılı GET_RAM yanıtı CRC içerir.

## Bağlantı, adresleme ve veri biçimleri

Bir alias bir block'tur. Region'lar, ortak alias şemasının birbirinden bağımsız veri kopyalarıdır. Physical region base ve Algorithm word adresi normal host paketine yazılmaz.

| Alan | Anlam ve biçim |
|---|---|
| REGION | Region'u seçen sabit printable ASCII byte. |
| ALIAS | Block'u seçen sabit printable ASCII byte. |
| OFFSET | Alias içindeki başlangıç byte konumu; big-endian 16 bit. İkinci word için 8, üçüncü word için 16. |
| LENGTH | Okunacak veya yazılacak byte sayısı; big-endian 16 bit. Tek word için 8. |

## Region ve alias katalogları

| Yayınlanacak katalog | Sütunlar | Kullanım |
|---|---|---|
| Region kimlikleri | Region adı, ASCII kod, hex kod | GET/SET |
| Ortak alias listesi | Alias adı, ASCII kod, hex kod, 64-bit word count, size bytes | GET/SET |
| Telemetry kaynakları | Region adı, Alias adı, telemetry source base hex | Descriptor kurulumu |

Production kodları açıkça verilen USER CONFIG girdileridir ve otomatik atanmaz. Her kod tek bir printable ASCII karakteridir ve kendi kümesi içinde benzersizdir.

| Region adı | ASCII kod | Hex kod |
|---|---|---|
| REGION_0 | X | 0x58 |
| REGION_1 | Y | 0x59 |
| REGION_2 | Z | 0x5A |

| Alias adı | ASCII kod | Hex kod | 64-bit word count | Size bytes |
|---|---|---|---|---|
| DATA_01 | '1' | 0x31 | 16 | 128 |
| DATA_02 | '2' | 0x32 | 3 | 24 |
| DATA_03 | '3' | 0x33 | 10 | 80 |
| BLK_A | A | 0x41 | 12 | 96 |
| BLK_B | B | 0x42 | 12 | 96 |
| BLK_C | C | 0x43 | 12 | 96 |
| BLK_D | D | 0x44 | 12 | 96 |
| FLAGS | F | 0x46 | 1 | 8 |

Word count değerleri varsayılan USER CONFIG ALIASES profilinin açıkça yazılan girdileridir ve düzenlenebilir. Kaynak: UK-11 — RAM region ve alias boyutları (varsayılan profil); karar veren: kullanıcı; tarih: 2026-09-25; kaynak dosya `memcfg(1).py`. Size bytes `word_count×8` türetilmiş değeridir. Bu profil için [yerleşim kuralının](../00_GENEL_MIMARI/adresleme_ve_namespace_mimarisi.md#ram-yapılandırması-ve-yerleşim) verdiği kontrol değerleri şunlardır: region boyu 0x0270 (624 byte), toplam 0x0750 (1872 byte), region base'leri X=0x0000, Y=0x0270, Z=0x04E0, 24 RAM block. Kontrol değerleri REGIONS ve ALIASES tanım sırasının bu tablolardaki sıra olmasına bağlıdır; eşit boylu BLK_A..BLK_D'nin region içi başlangıçlarını bu sıra belirler. Kontrol değerleri bağımsız adres girdisi değildir ve başka profiller için sabit değildir.

Bütün alias'ların 64-bit word count, size bytes, fiziksel yerleşim ve telemetry source base değerleri generator modelinden yayımlanır; yukarıdaki word count'lar modelin varsayılan girdisidir, yerleşim ve telemetry source base girdi değildir. Kod seçimi bu değerleri sabitlemez. DEMO X/A frame'leri test örneği olarak korunur.

## Geçerlilik kuralları

Bir RAM erişimi yalnız aşağıdaki koşulların tümü sağlandığında geçerlidir:

```text
LENGTH > 0
OFFSET mod 8 = 0
LENGTH mod 8 = 0
OFFSET + LENGTH <= ALIAS_SIZE
LENGTH <= ilgili GET_RAM veya SET_RAM servis maksimumu
```

Bu koşullar 64-bit mantıksal veri bütünlüğünden gelir; 8-bit UART veya COMM port genişliğine bağlı değildir. İç port byte taşısa da host yarım 64-bit word isteyemez. Bütün mapped alias'lar GET ve SET işlemlerini destekler; ayrıca bir runtime izin veya index tablosu yoktur.

## GET_RAM ve SET_RAM işlemleri

| İşlem | CMD | direction | Oluşturma |
|---|---|---|---|
| GET_RAM isteği | 02 | 50 | Alias tablosundan kimliği ve boyu seç; `OFFSET` ve `LENGTH` değerlerini doğrula; payload içermeyen 13 byte'lık isteği oluştur; CRC ekle. |
| SET_RAM | 01 | 50 | Aynı adres alanlarını, tam `LENGTH` byte'lık payload'ı ve CRC'yi gönder. |

| Yanıt | CMD | direction | İçerik |
|---|---|---|---|
| Başarılı GET_RAM | 02 | 41 | Aynı adres dörtlüsü, istenen byte'lar ve doğrulanabilir CRC; `LENGTH`=8 için toplam 21 byte. |

SET_RAM için ACK gönderilmez. Sonraki bir GET, SET uygulandıktan sonra yeni veriyi görebilir; hemen ardından gönderilen bir GET, yazmanın tamamlandığını kanıtlamaz. Geri okunan verinin yazılanla eşleşmesi yalnız iki koşul birlikte sağlandığında beklenir: (1) SET uygulanmıştır; (2) hedef byte aralığı GET ile okunana kadar algoritma veya başka bir SET tarafından yeniden yazılmamıştır. Haberleşme RAM erişimlerinin algoritmayla çakışmaması her işi tek başına güvenli kılar, ancak ayrı bir SET ile sonraki GET arasında içeriği dondurmaz; algoritma bu arada aynı RAM üzerinde yeniden çalışabilir. Timeout ve duplicate sınırlamaları geçerli kalır.

## Telemetry kaynak adresi

| Telemetry adresi | Hesaplama |
|---|---|
| SOURCE_INTERNAL_ADDR | `generated_telemetry_source_base + OFFSET` |

Buradaki `OFFSET`, kullanıcının alias içindeki offset'idir; alias'ın region içindeki yerleşimi değildir. Bir descriptor tek bir region ve alias aralığının içinde kalır. Birden çok descriptor aynı alias'tan farklı veya örtüşen aralıkları okuyabilir; örtüşme hata değildir.

## Veri sırası ve yorum

`0x1122334455667788` bit deseni wire'da `11 22 33 44 55 66 77 88` sırasıyla gönderilir. Birden çok word, alias içindeki byte offset'i artan sırada gönderilir. Telemetry payload'ında sırayı descriptor tablosundaki kayıtların sırası belirler; kaynağın fiziksel adres sırası belirlemez.

Bir word'ün içeriği yorumlanmayan word, double veya signed ya da fixed-point olarak okunacağını ürün sözlüğü belirler; aktarım sırası bir sayısal veri tipi tanımlamaz. Ürün tanımı olmadan ham 64 bit doğru taşınır, ancak fiziksel birim beklenemez.

## Hata, ret, timeout ve toparlanma

| Erişim örneği | Ret nedeni |
|---|---|
| OFFSET=4, LENGTH=8 | Alignment hatası |
| OFFSET=0, LENGTH=10 | Uzunluk alignment hatası |
| LENGTH=0 | Illegal |
| Alias'ın son 8 byte'ından 16 byte istemek | Range hatası |
| Alias 1024 byte, profile maksimumu 512 iken LENGTH=520 | Servis tavanı hatası |

Semantic hata örnekleri doğru CRC ile hazırlanır; CRC bozukluğu ayrı bir örnektir.

## Garanti sınırları ve içerik kaynakları

Telemetry source base değerleri değişebilir; bu nedenle birbiriyle eşleşen firmware ve map sürümü kullanılmalıdır.
