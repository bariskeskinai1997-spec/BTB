# RX_PARSER — Paket kabulü ve normalize üretim

RX_PARSER, child RX_CONTROLLER'ın `i_UART_RX` hattından çözdüğü byte akışından host frame'lerini alır. Header'ı (`ABC`) arar, direction ve CMD alanlarını, CRC'yi ve RAM ile REG isteklerinin statik adres ve erişim kurallarını doğrular. Geçerli istek için RX PSB'ye `o_STAGING_WR_VALID`, `o_STAGING_WR_DATA` ve `o_STAGING_WR_LAST` üzerinden 7 byte'lık normalize metadata ile yalnız SET isteklerinin payload'ını yazar. Reddedilen veya zaman aşımına uğrayan istekte parser'a ait yazmayı `o_STAGING_WR_DROP_P` ile iptal eder ve ret sebebini bir-clock'luk `o_*_ERROR_P` pulse'larıyla bildirir.

## Amaç ve sistem konumu

Parser aynı anda tek candidate frame işler; candidate frame, header bulunduktan sonra işlenmekte olan aday frame'dir. Final byte, CRC ve yapısal kabul tamamlanmadan commit edilmez. Commit, paketin `LAST` ile ve taşma olmadan bitip okunmak üzere PSB'ye alınmasıdır.

REG istekleri yalnız `REGION`=00, `ALIAS`=00 ve native `OFFSET` kullanır. Native adres, REG kaynağının kendi 1 KiB penceresindeki adrestir. İki aşamalı symbolic REG map taraması yapılmaz. Host hat alanları downstream'e ek context olarak, yani işle birlikte taşınan ek durum bilgisi olarak aktarılmaz.

## Yapılandırma ve entity arayüzü

Region ve alias ASCII kodları USER CONFIG RAM tanımından gelir ve parser'a generated RAM adres tablosu ([RAM_ADDRESS_MAP_PKG](../01_GENERATOR/communication_artifact_generator.md#ram_address_map_pkg)) üzerinden ulaşır; header, direction ve CMD kodları PROTOCOL_SPEC'ten generated COMM_ADDRESS_CONFIG_PKG'ye serialize edilir ve [COMM_PKG sözleşmesiyle](ortak_rtl_package_sozlesmesi.md#comm_pkg-ortak-tipleri-ve-sabitleri) generated temel sabitlere bağlanır. Diğer sabitler COMM_PKG ve COMM_CONFIG_PKG adapter'larından ve generated package'lardan alınır. Parser CMD, map veya sınır değerlerinin yerel kopyasını tutmaz.

Production bağlama [communication](communication.md), [canonical binding adları](communication.md#canonical-binding-adları) ve [bağlantı referansı](communication.md#tam-bağlantı-referansı-ve-child-entity-sınırları) kurallarına uyar. Entity ile `u_rx_controller` generic ve port map'i [Parser sınırları ve nested instance bağlantılarına](communication.md#nested-child-bağlantıları) uyar.

| Generic | Binding ve kural |
|---|---|
| G_INTERBYTE_TIMEOUT_CYCLES | C_RX_INTERBYTE_TIMEOUT_CYCLES. Byte'lar arası watchdog eşiğidir ve yalnız seçilebilir çevrimleri sayar (bkz. [Timeout ve iptal](#timeout-ve-iptal)); default değeri yoktur. [COMM_CONFIG_PKG production seçimi](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) 1000000 seçilebilir clock'tur; bu 100 MHz'de nominal 10 ms'dir. [Ürün entegrasyon koşuluna](communication.md#ürün-entegrasyon-girdileri) göre ölçülen azami paket içi host boşluğu (aynı tanımla ardışık iki byte'ın start başlangıç kenarları arası süre) 10 ms'nin altında olmalıdır; değilse sabit ölçüme göre büyütülür. Ölçüm, değerlendirme ve kullanılan değer entegrasyon raporuna yazılır; sayısal boşluk ICD'ye konmaz. Seçilebilir çevrim sayımı ne gerçek zamanlı boşluk ölçüsü ne de host yanıt SLA'sıdır. |
| G_CLK_FREQUENCY_HZ | C_CLK_FREQUENCY_HZ |
| G_UART_BAUD_RATE | C_UART_RX_BAUD_RATE |
| G_UART_PARITY_MODE | C_UART_RX_PARITY_MODE |
| G_UART_STOP_BITS | C_UART_RX_STOP_BITS |
| G_RX_FIFO_DEPTH_BYTES | C_RX_FIFO_DEPTH_BYTES; [ortak adapter'daki seçilmiş production FIFO profilinden](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) gelir. |
| G_FIFO_RAM_STYLE | C_RX_FIFO_RAM_STYLE; [COMM_CONFIG_PKG production tanımından](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) gelir. Entity'nin yeniden kullanım için verilmiş default'u production binding'in yerine geçmez. |

G_INTERBYTE_TIMEOUT_CYCLES dışındaki altı generic, child [RX_CONTROLLER](rx_controller.md)'a değiştirilmeden geçirilir.

```vhdl
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

use work.COMM_PKG.all;

entity RX_PARSER is
    generic (
        G_INTERBYTE_TIMEOUT_CYCLES   : positive;
        G_CLK_FREQUENCY_HZ           : positive;
        G_UART_BAUD_RATE             : positive;
        G_UART_PARITY_MODE           : t_uart_parity_mode := PARITY_NONE;
        G_UART_STOP_BITS             : t_uart_stop_bits := STOP_BITS_1;
        G_RX_FIFO_DEPTH_BYTES        : positive;
        G_FIFO_RAM_STYLE             : string := "auto"
    );
    port (
        i_CLK                             : in  std_logic;
        i_RST_N                           : in  std_logic;
        o_STAGING_WR_VALID                : out std_logic;
        i_STAGING_WR_READY                : in  std_logic;
        o_STAGING_WR_DATA                 : out std_logic_vector(7 downto 0);
        o_STAGING_WR_LAST                 : out std_logic;
        o_STAGING_WR_DROP_P               : out std_logic;
        o_DIRECTION_ERROR_P               : out std_logic;
        o_CMD_ERROR_P                     : out std_logic;
        o_REGION_ERROR_P                  : out std_logic;
        o_ALIAS_ERROR_P                   : out std_logic;
        o_REG_ACCESS_ERROR_P              : out std_logic;
        o_OFFSET_ERROR_P                  : out std_logic;
        o_LENGTH_ERROR_P                  : out std_logic;
        o_CRC_ERROR_P                     : out std_logic;
        o_TIMEOUT_ERROR_P                 : out std_logic;
        i_UART_RX                         : in  std_logic;
        o_UART_PARITY_ERROR_P             : out std_logic;
        o_UART_FRAMING_ERROR_P            : out std_logic;
        o_RX_FIFO_OVERFLOW_P              : out std_logic
    );
end entity RX_PARSER;
```

| Portlar | Kural |
|---|---|
| o_UART_PARITY_ERROR_P, o_UART_FRAMING_ERROR_P, o_RX_FIFO_OVERFLOW_P | Child'ın pulse'ları ek register olmadan dışarı aktarılır; parser'ın registered pulse ve ilk ret sebebi kurallarına tabi değildir. |

Aşağıdaki portlar RX_PARSER'ın dış entity'sinde bulunmaz. Her birinin yerine RX_PARSER architecture'ında yerel bir sinyal tanımlanır, ve parser çekirdeğinin VALID/READY kabul mantığı bu sinyallerle aynı kalır:

| Dış entity'de bulunmayan port | Yerine tanımlanan yerel sinyal |
|---|---|
| `i_RX_VALID` | `s_RX_VALID` |
| `o_RX_READY` | `s_RX_READY` |
| `i_RX_DATA` | `s_RX_DATA` |

Yerel sinyaller ve child instance, yukarıdaki entity tanımına ve [child bağlantıları](communication.md#nested-child-bağlantıları) tanımlarına ek register olmadan uyar.

```vhdl
-- RX_PARSER architecture declarations:
-- signal s_RX_VALID : std_logic;
-- signal s_RX_READY : std_logic;
-- signal s_RX_DATA  : std_logic_vector(7 downto 0);

    u_rx_controller : entity work.RX_CONTROLLER
        generic map (
            G_CLK_FREQUENCY_HZ            => G_CLK_FREQUENCY_HZ,
            G_UART_BAUD_RATE              => G_UART_BAUD_RATE,
            G_UART_PARITY_MODE            => G_UART_PARITY_MODE,
            G_UART_STOP_BITS              => G_UART_STOP_BITS,
            G_RX_FIFO_DEPTH_BYTES         => G_RX_FIFO_DEPTH_BYTES,
            G_FIFO_RAM_STYLE              => G_FIFO_RAM_STYLE
        )
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_UART_RX                          => i_UART_RX,
            o_RX_VALID                         => s_RX_VALID,
            i_RX_READY                         => s_RX_READY,
            o_RX_DATA                          => s_RX_DATA,
            o_UART_PARITY_ERROR_P              => o_UART_PARITY_ERROR_P,
            o_UART_FRAMING_ERROR_P             => o_UART_FRAMING_ERROR_P,
            o_RX_FIFO_OVERFLOW_P               => o_RX_FIFO_OVERFLOW_P
        );
```

## Frame alımı ve CRC

Parser child'dan gelen byte'ı RX_FIRE olayında alır: RX_FIRE = `s_RX_VALID AND r_RX_READY`. `s_RX_VALID` child RX_CONTROLLER'dan gelir; `s_RX_READY`, `r_RX_READY` register'ından sürülür.

Header araması kayan 3 byte'lık pencereyle `ABC` (41, 42, 43) dizisini bulur. Header'dan sonraki alanlar:

| Alan | Kural |
|---|---|
| direction | 50 olmalıdır. |
| CMD | Desteklenen host komutları CMD01..04'tür; CMD05 host isteği değildir. |
| GET `LENGTH` | Servis boyudur; gelen payload yoktur. `OFFSET` ve `LENGTH` alanlarından sonra iki CRC byte'ı gelir. |
| SET `LENGTH` | Payload byte sayısıdır; payload'dan sonra iki CRC byte'ı gelir. |

| CRC özelliği | Değer veya kural |
|---|---|
| Profil | init FFFF, poly 1021, Ref false, XOR 0 |
| Güncelleme | DIRECTION'dan `LENGTH`'e kadar olan alanların ve SET payload'ının kabulünde |
| Güncelleme dışı | Header ve CRC byte'ları |
| Karşılaştırma | CRC_LSB kabulünde, alınan iki byte'tan birleştirilen değer hesaplanan sonuçla karşılaştırılır. |

UART hattında bitlerin LSB önce gelmesi CRC profilini değiştirmez.

## Normalize çıkış ve PSB yazma

Parser PSB'ye şu normalize düzeni yazar:

| Normalize byte | Alan |
|---:|---|
| 0 | TYPE: SET_RAM01, GET_RAM02, GET_REG03, SET_REG04 |
| 1..2 | DUPLICATE_KEY, big-endian |
| 3..4 | INTERNAL_ADDR, big-endian |
| 5..6 | SERVICE_SIZE, big-endian |
| 7+ | Yalnız SET payload'ı |

GET isteğinin PSB'deki fiziksel uzunluğu 7, SET isteğininki 7+SERVICE_SIZE byte'tır. Yanıt için context taşınmaz. [PSB](packet_staging_buffer.md) byte'ları içeriğini yorumlamadan saklar; header boyunu kendisi çıkarmaz.

`o_STAGING_WR_VALID`, `o_STAGING_WR_DATA` ve `o_STAGING_WR_LAST` register'dan sürülür ve stall sırasında değişmez. Holding, çıkıştaki registered byte katmanıdır; final byte'ı CRC sonucu gelene kadar tutar:

| İşlem | Final holding'de tutulan byte |
|---|---|
| GET | Son header byte'ı (normalize offset 6) |
| SET | Son payload byte'ı |

Final byte'tan önceki normalize header ve payload byte'ları `LAST`=0 ile PSB'ye akabilir. CRC doğruysa final byte `LAST`=1 ile sunulur; bu terminal byte, yani paketi bitiren byte, normal holding yolundan ikinci kez gönderilmez. Parser reset, GET, SET, CRC ve CRC güncelleme dallarında veya timeout'ta sahte `LAST` üretmez.

Parser upstream'den payload byte'ını yalnız holding boşsa veya o çevrimin kabul kuralları uygunsa alır. Combinational ready zinciri kurulmaz.

| Olay | Sahiplik ve tamamlanma |
|---|---|
| İlk STAGING_FIRE | Mevcut bank'ın sahipliği parser'a geçer. |
| Final LAST_FIRE | Commit tamamlanır. |

## İç register'lar ve türetilen alanlar

Paket boyutunda yerel buffer kullanılmaz; küçük alan register'ları ve registered çıkış holding'i kullanılır.

| Register grubu | İçerik |
|---|---|
| Alan | Direction eşitlik predicate'i (1 bit), CMD, region, alias, offset_msb/lsb, length_msb/lsb |
| Adres | RAM lookup base ve size; hesaplanan internal_addr |
| Aktarım | Normalize index; kalan payload sayısı; CRC16; final_byte holding |

Alan yakalama yalnız RX_FIRE'da yapılır. İki byte'lık bir alanın ikinci byte'ı yakalanırken tam değer yardımcı sinyali, kenar öncesi MSB ile o anki giriş byte'ından oluşturulur; aynı kenarda (clock kenarı) yeni atanan register'ın eski değeri kullanılmaz.

FSM durumunun tek sahibi clocked process'tir. Saklama veya CRC sayacı ayrı bir process'teyse durum sahipliği bu process'ler arasında ayrılır.

### DUPLICATE_KEY türetimi

`DUPLICATE_KEY` ayrı bir register'da tutulmaz. GET_RAM için mevcut candidate'ın CMD'sinden ve yakalanmış RAM lookup base'inden türetilir; SET_RAM, GET_REG ve SET_REG için sıfırdır. Bu türetme yalnız ayrı key saklamayı kaldırır; diğer ham alanlar veya adres register'ları için yeni paylaşım ya da yeniden kullanım getirmez.

Türetilen `DUPLICATE_KEY` 16-bit unsigned `0..65535` alanıdır; normalize offset 1 en anlamlı byte'ı, offset 2 en az anlamlı byte'ı taşır:

| Normalize offset | GET_RAM | SET_RAM, GET_REG, SET_REG |
|---:|---|---|
| 1 | Yakalanmış RAM_BLOCK_BASE'in üst byte'ı | 0 |
| 2 | Aynı base'in alt byte'ı | 0 |

Her byte, ilgili offset'in mevcut çıkış yükleme olayında yüklenir.

- Mevcut candidate'ın CMD'si ve RAM isteğinin yakalanmış lookup base'i, iki key byte'ının yüklemesi tamamlanana kadar geçerli ve aynı candidate'a ait kalır.
- Önceki çıkış byte'ının kabulü ile sonraki byte'ın yeniden yüklenmesi aynı kenardaysa seçim o kenarın mevcut CMD ve base değerlerinden yapılır. Base'in erken üzerine yazılması veya yeniden kullanılması, yeni atanmış register'ın eski değerine bağımlılık ve sonraki candidate'ın değerlerinin kullanılması yasaktır.
- Reset veya iptal sonrasında geçersiz candidate context'i key yüklemesinde kullanılmaz; önceki candidate'ın CMD ve base değeri sonraki candidate'ın sonucunu etkileyemez.
- Byte seçimi registered çıkış holding'inin girişini besler ve yalnız mevcut yükleme ve tutma kontrolleriyle yüklenir. Stall'daki `o_STAGING_WR_VALID`, `o_STAGING_WR_DATA`, `o_STAGING_WR_LAST` teklifinin, yani READY ile henüz kabul edilmemiş sunumun, üzerine yazılmaz.
- Eşdeğerlik koşulunun dayanağı bu bölümdeki değişmezlerdir. İki key offset'inde stall ve aynı kenarda kabul ile yeniden yükleme dahil, normalize index ilerlemesi, çıkış yükleme kenarları ve çevrim sayısı bu bölümdeki mevcut yükleme ve tutma kurallarına göre değerlendirilir; ek çevrim veya erken sıra ilerlemesi yoktur.

### Direction predicate'i

Direction byte'ının ham değeri saklanmaz. Onun yerine, kabul edilen byte'ın generated veya adapter sabitinden alınan gerekli direction değerine (50) eşit olup olmadığını tutan 1 bitlik registered predicate kullanılır: false=0, true=1.

- Predicate yalnız direction byte'ının RX_FIRE'ında yakalanır. Direction doğrulaması etkin olduğunda predicate, ilgili candidate'ın kabul edilen direction byte'ına uygulanan ham eşitlik karşılaştırmasıyla aynı sonucu vermelidir.
- Doğrulama kenarı değişmez. Önceden yakalanmış byte için saklanan predicate kullanılır; yakalama ve doğrulama aynı kenardaysa o anki giriş byte'ının karşılaştırması kullanılır, o kenarda yeni atanan predicate register'ının eski değeri kullanılmaz.
- Predicate yereldir; normalize downstream biçimine alan eklemez.
- Candidate başlangıç ve doğrulama koşulları, önceki candidate'ın predicate'inin yeni candidate'ın sonucunu etkilemesini engeller.

CRC, direction dahil her güncelleme olayında gerçekten kabul edilen giriş byte'ını mevcut koşul ve sırayla işler. Predicate veya sabit 50, gerçek direction byte'ının yerine CRC'ye verilmez; predicate yakalaması ek CRC güncellemesi üretmez.

Bu iki türetmede alan ve adres register'ları, doğrulama, CRC güncelleme olayları, diagnostic zamanlaması ve önceliği, ready davranışı, timeout, reset ve iptal kontrolü ile CRC'ye bağlı final byte commit davranışı değişmez.

## RAM ve REG istek kabulü

RAM ve REG kontrolleri hat sırasındaki REGION ve ALIAS alanlarıyla başlar. İstek, aşağıdaki sıralarda başarısız olan ilk kontrolde reddedilir.

### RAM kabulü

RAM CMD'si için `find_ram_by_wire(region,alias)` final block base ve size değerlerini verir. Açılmış (unrolled), durumsuz lookup veya pure yardımcı fonksiyon combinational olabilir; sonuç registered doğrulamada yakalanır. ROM veya tablodaki fiziksel sıranın anlamı yoktur. Lookup aynı tablodan region'ın ve alias'ın var olup olmadığını ayrı ayrı verebilir.

| Sıra | Kabul koşulu |
|---:|---|
| 1 | Region var |
| 2 | Alias var |
| 3 | `LENGTH`>0 ve servis tavanını aşmıyor |
| 4 | `OFFSET` 8'e hizalı |
| 5 | `LENGTH` 8'e hizalı |
| 6 | `widened(OFFSET)+LENGTH <= alias_size` |
| 7 | `widened(base)+OFFSET` 16 bite sığar |

Generator, map'in tamamının 0xFC00 altında ve çakışmasız olmasını garanti eder; parser her istekte bütün map geometrisini doğrulamaz. 3–6. kontrolleri geçen istekte 7. kontrol savunma amaçlıdır ve geçerli generated map'te ihlal edilemez. Garanti ihlal edilirse adres kırpılmaz veya sarmalanmaz (wrap); istek reddedilir.

```text
INTERNAL_ADDR = RAM_BLOCK_BASE + OFFSET
SERVICE_SIZE  = LENGTH
GET_RAM: DUPLICATE_KEY = RAM_BLOCK_BASE
SET_RAM: DUPLICATE_KEY = 0
```

Çalışma zamanında RAM enable, erişim indeksi veya izin denetimi yoktur; map'teki bütün alias'lar GET ve SET destekler.

### REG kabulü

| Alan | REG değeri |
|---|---|
| INTERNAL_ADDR | OFFSET |
| SERVICE_SIZE | LENGTH |
| DUPLICATE_KEY | 0 |

| Sıra | Kabul koşulu |
|---:|---|
| 1 | REGION=00 |
| 2 | ALIAS=00 |
| 3 | `LENGTH`>0 ve servis tavanını aşmıyor |
| 4 | Native pencere: `widened(OFFSET)+LENGTH <= 1024` |
| 5 | Cell taraması: boşluk (hole), erişim, şekil ve uygulama sınıfı kontrolü |

Cell taraması REG_ADDRESS_MAP_PKG'nin somut cell metadata'sını kullanır. İstek cell parçalarına bölünür ve adrese göre sıralı tarama işaretçisi ilerler. Dokunulan ilk ve son cell tam kapsanmalıdır ve aralıkta boşluk olmamalıdır.

| Cell veya işlem özelliği | Kural |
|---|---|
| GET erişimi | RO veya RW cell |
| SET erişimi | RW veya WO cell |
| V1 cell şekli | Bütün cell'ler FULL_CELL_ONLY |
| SET uygulama sınıfı | Tek sınıf; MODE ve DESC aynı istekte olamaz. |
| Okumada temizleyen (read-clear) veya COMMAND/W1C üreten işlem | Tek cell |

Statik kontrol başarısızsa RX PSB'ye commit edilmiş işlem çıkmaz. Parser descriptor payload'ındaki SOURCE, LENGTH ve ENABLE anlamlarını çözmez; candidate kabulünü ve MODE değerinin {0,1} içerik kontrolünü [REG_MAP](reg_map.md) yapar. Reserved yazma bitleri parser'ın genel istek kabul kontrollerinde ret sebebi değildir.

## FSM akışı

```text
SEARCH_HEADER -> READ_DIRECTION -> READ_CMD -> READ_REGION -> READ_ALIAS
 -> READ_OFFSET_H/L -> READ_LENGTH_H/L
 -> CAPTURE_MAP/VALIDATE_RAM veya REG_CELL_SCAN
 -> WRITE_NORMALIZED_HEADER
 -> SET: STREAM_PAYLOAD/HOLD_FINAL -> READ_CRC_H/L
 -> GET: HOLD_HEADER_FINAL -> READ_CRC_H/L
 -> COMMIT_FINAL -> SEARCH_HEADER
error -> ABORT_CURRENT_IF_OWNED -> SEARCH_HEADER
```

Registered alan ve ready işlemleri için ara durumlar eklenebilir; anlamsal aktarım sırası değişmez. Yeni generated clock veya global kilit kullanılmaz.

Desteklenmeyen bir alan görüldüğünde parser, hatayı bilinebilen en erken noktada verip yeniden eşlenmeye (resync) geçebilir; frame sonuna kadar byte tüketmek zorunlu değildir. İstek reddi, frame CRC'sinin kesin olarak geçerli olduğunu göstermez.

## Ret sınıfları ve diagnostic

Parser diagnostic çıkışları registered bir-clock pulse'tur. Her candidate için yalnız ilk ret sebebi, yani candidate'ı bitiren ilk başarısız kontrol, bir kez kaydedilir ve yalnız ilgili sayaç artar. Erken resync bu sınıflamayı değiştirmez. Slot, diagnostic olay vektöründeki sayaç konumudur.

| Koşul | Sınıf |
|---|---|
| Direction yanlış | DIRECTION |
| Desteklenmeyen CMD | CMD |
| RAM region yok veya REG region sıfır değil | REGION, slot 5 |
| Alias yok veya REG alias sıfır değil | ALIAS, slot 6 |
| REG boşluk, erişim, şekil veya uygulama ihlali (genişletilmiş bitiş ihlali hariç) | REG_ACCESS |
| RAM `OFFSET` hizası | OFFSET |
| Sıfır veya tavan üstü `LENGTH`, `LENGTH` hizası, aralık uzunluğu; RAM alias_size, REG genişletilmiş bitiş >1024 ve `widened(base)+OFFSET` 16-bit taşması dahil | LENGTH, slot 10 |
| CRC uyuşmazlığı | CRC |
| Seçilebilir çevrim bekleme süresinin dolması | TIMEOUT |

Direction ve CMD'den sonra öncelik, [RAM kabulü](#ram-kabulü) ve [REG kabulü](#reg-kabulü) sıralarını izler.

Erken anlamsal retten sonra frame'in kalan fiziksel byte'ları header aramasına alınabilir; aynı frame için ayrıca CRC ret pulse'u üretilmez. Payload içinde `ABC` dizisine yanlış kilitlenme olasılığı resync'in bilinen sınırıdır. REG_MAP aynı statik retleri yeniden saymaz.

## Timeout ve iptal

Watchdog, candidate'ın byte'lar arası bekleme süresini seçilebilir çevrimlerle sayar:

| Watchdog koşulu | Davranış |
|---|---|
| Header araması | Watchdog pasiftir. |
| Header araması dışında dış byte beklenirken RX_READY=1 ve VALID=0 | Çevrim seçilebilirdir ve sayılır; kaynak akışındaki duraklamalar ve child'ın bekleyen okumasından doğan görünür boşluklar muaf değildir. |
| Seçilebilir olmayan çevrimler | Sayaç değerini korur; lookup, cell taraması, staging header yazması, PSB backpressure'ı ve terminal commit beklemesi bu çevrimlerdendir. |
| İlk byte beklemesi | Frame başlangıcında başlar. |
| Sonraki byte beklemeleri | Son RX_FIRE ile başlar. |
| G_INTERBYTE_TIMEOUT_CYCLES eşiğine ulaşılması | Candidate tek registered TIMEOUT pulse'u üretir; parser'a ait mevcut staging yazması iptal edilir ve parser header aramasına döner. |

Drop (`WR_DROP`), yazılmakta olan paketin iptalidir:

| Çıkış veya olay | İptal kuralı |
|---|---|
| o_STAGING_WR_DROP_P (`WR_DROP`) | Yalnız parser'a ait, henüz commit edilmemiş paket için üretilir; aynı çevrimde normal `WR_VALID` ile birlikte verilmez. |
| Timeout iptali | Parser'a ait commit edilmemiş bir yazma varken bir clock boyunca `WR_DROP`=1, `WR_VALID`=0 ve `WR_LAST`=0 uygulanır. |
| `WR_DROP` sınırları | İlk STAGING_FIRE'dan önce ve final LAST_FIRE'dan sonra üretilmez; başka bank düşürülmez. |

## Modül geneli reset ve fallback

Reset, kenar öncesi hazırlanmış veri yazmasını keser ve aktif işlemi hatta başarılı olmuş gibi raporlamaz.

Geçersiz FSM durumu bir assertion ve reset eşdeğeri yerel temizlik (fallback) gerektirir; ortak reset sınırıyla birlikte değerlendirilir. Fallback, dış PSB sahipliğinin temizlendiğini veya reset öncesi akışın toparlandığını garanti etmez; garantili çıkış yolu ortak resettir.

## Zamanlama ve fiziksel kısıtlar

| Kapasite | Kural |
|---|---|
| RX bank derinliği | >= 7+max(SET_RAM_MAX,SET_REG_MAX) |
| GET derinliği | >= 7 |
| Sayım | Metadata ve payload'ı kapsar; `LENGTH` yalnız servis byte sayısıdır. |
| Ara durum indeksi ve toplamlar | En büyük değeri taşıyacak genişliktedir. |

## Doğrulama

| Modül içi kontrol | Kapsam ve kabul ölçütü |
|---|---|
| Çıkış stall kararlılığı | Çıkış stall sırasında değişmez. |
| Türetilen duplicate key ve handshake | Bütün desteklenen istek sınıflarında normalize byte'lar ve handshake izleri, [DUPLICATE_KEY türetimi](#duplicate_key-türetimi) değişmezlerine ve [FSM akışı](#fsm-akışı) anlamsal aktarım sırasına göre doğrulanmalıdır: GET_RAM için yakalanmış RAM_BLOCK_BASE, SET_RAM, GET_REG ve SET_REG için sıfır; offset 1 üst byte, offset 2 alt byte. Her iki key offset'inde stall, aynı kenarda kabul ve yeniden yükleme, ardışık candidate, reset, iptal, timeout ve yarışan terminal olaylar uygulanır. CMD ve base ömrü iki yüklemeyi de kapsamalıdır; eski candidate değerinin kullanılması, stall'daki teklifin üzerine yazılması, ek çevrim veya normalize index kayması olmamalıdır. |
| Türetilen key'in uygulama etkisi | Gerçek kaynak ataması incelenir; byte seçicisinin çıkış yükleme zamanlaması ve gerekli timing closure değerlendirilir. CMD ve base ömrünün uzaması seçim mantığıyla birlikte değerlendirilir. FF, LUT, güç veya timing kazancı dış implementation sonuçları olmadan ileri sürülmez; ayrı key saklamanın kaldırılması fiziksel tasarruf ölçümü değildir. |
| Direction predicate eşdeğerliği | Geçerli ve geçersiz direction byte'larında predicate sonucu ham byte eşitlik karşılaştırmasıyla aynı olmalıdır. Uygulanan ara durum düzenine göre aynı kenarda ve ertelenmiş doğrulama, kaynak stall'ı, yarışan terminal olaylar, timeout, reset, iptal ve ardışık candidate senaryolarında handshake ve registered diagnostic izleri değişmemelidir. Önceki candidate'ın predicate'i yeni candidate'ın sonucunu etkilememelidir. |
| Direction CRC byte yolu | Direction dahil her öngörülen CRC güncellemesinin gerçekten kabul edilen byte'ı aynı koşul ve sırayla işlediği doğrulanır. Predicate veya sabit direction değeri ham byte'ın yerine geçmemeli; predicate yakalaması ek güncelleme üretmemelidir. |
| Map lookup | Doğru hizalanmış RAM isteğinde lookup, region ve alias için doğru block base ve size değerlerini verir. |
| Cell taraması | Birden çok tam cell'e yayılan istekte ilk ve son cell'in tam kapsanması ve aralıkta boşluk olmaması denetlenir. |
| Kod doğrulama | Geçersiz kod reddedilir ve [ret sınıfları tablosundaki](#ret-sınıfları-ve-diagnostic) ilgili ret sınıfı üretilir. |
| RAM çoklu ihlal | Hizasız `OFFSET` ile birlikte `LENGTH`=0 veya tavan üstü durumlarında yalnız LENGTH sayacı artar. |
| REG native pencere ihlali | `widened(OFFSET)+LENGTH > 1024` için LENGTH sayacı artar; REG_ACCESS artmaz. |
| REG çoklu ihlal | `LENGTH`=0 veya tavan üstü ile bitiş>1024, ve bitiş>1024 ile boşluk veya erişim ihlali durumlarında yalnız başarısız olan ilk kontrolün sayacı artar. |
| RAM REGION ve ALIAS çoklu ihlal | Geçersiz region ile birlikte `LENGTH`=0, tavan üstü, `OFFSET` veya `LENGTH` hiza ihlalinde yalnız REGION artar. Geçerli region ve geçersiz alias ile aynı ihlallerde yalnız ALIAS artar. Region ve alias birlikte geçersizse yalnız REGION artar. OFFSET ve LENGTH artmaz. |
| REG REGION ve ALIAS çoklu ihlal | REGION≠00 ile birlikte `LENGTH`=0, tavan üstü, bitiş>1024, boşluk veya erişim ihlalinde yalnız REGION artar. REGION=00, ALIAS≠00 ve aynı ihlallerde yalnız ALIAS artar. İkisi birlikte sıfır değilse yalnız REGION artar. LENGTH ve REG_ACCESS artmaz. |
| RAM `widened(base)+OFFSET` taşması | RAM kabulünün ilk altı kontrolü geçildiği hâlde `widened(base)+OFFSET` 16 bite sığmıyorsa yalnız LENGTH sayacı (slot 10) bir kez artar; OFFSET, REGION ve ALIAS sayaçları artmaz. İstek reddedilir; kırpılmış veya sarmalanmış adresle kabul ve commit oluşmaz. Bu yol geçerli generated map'te erişilemez; kontrol için geçerli generated map kapsamı dışında bir modül içi test girdisi gerekir. |
| CRC reddinde commit edilmemiş yazmanın iptali | Normalize header veya SET payload byte'ları PSB'ye yazıldıktan sonra CRC uyuşmazlığı saptandığında, parser'a ait commit edilmemiş yazma [üretici sınırı](packet_staging_buffer.md#üretici-sınırı-ve-başlangıç-kabulü) ve [yazma tarafında paket iptali](packet_staging_buffer.md#yazma-tarafında-paket-iptali) kurallarıyla bir clock boyunca `WR_DROP`=1, `WR_VALID`=0 ve `WR_LAST`=0 ile iptal edilir. Paket commit edilmez ve okuma tarafına görünmez; başka bank düşürülmez ve oradaki geçerli okuma handshake'i bozulmaz. Sahiplik oluşmadan saptanan retlerde `WR_DROP` üretilmez. Senaryo self-checking testte SET (son payload byte'ı `LAST`=0 akışında tutulurken) ve GET (offset 6 final header byte'ı tutulurken) için ayrı ayrı sınanır. |

Watchdog senaryoları kendi kendini denetleyen (self-checking) testlerle doğrulanır:

| Senaryo | Kabul ölçütü |
|---|---|
| Header araması | SEARCH_HEADER sırasında uzun VALID=0 boşluğunda timeout oluşmaz. |
| Dış byte beklemesi | Header'dan sonraki kaynak boşlukları ve child'ın bekleyen okumasından doğan görünür boşluklar seçilebilir çevrim kuralına göre sayılır. |
| Seçilebilir olmayan çevrimler | Lookup, cell taraması, staging header yazması, PSB backpressure'ı ve terminal commit bekleme çevrimleri eklendiğinde sonuç seçilebilir çevrim izine uyar. |
| Eşik ve terminal pulse | Ayarlanan eşikte tek registered TIMEOUT pulse'u üretilir ve parser header aramasına döner. |
| Commit edilmemiş yazmanın iptali | Sahiplik öncesinde ve parser'a ait yazmada `WR_DROP` kurallarına uyulur. İptal edilen paket commit edilmez ve okuma tarafına görünmez. Başka bank'taki geçerli okuma handshake'i bozulmaz. |
| Commit sonrası koruma | Commit edilmiş paket korunur; sahipliği olmayan sonraki candidate'ın timeout'u başka bank'ı düşürmez. |
| CRC ve final byte | GET'in final header byte'ı ve SET'in final payload byte'ı için CRC sonucundan önce `LAST`=1 üretilmez; timeout'ta sahte `LAST` oluşmaz. |
| Yeni frame ile toparlanma | Timeout'tan sonra gelen yeni geçerli header ve frame doğru commit edilir. Scoreboard iptal edilen paketi içermez ve sonraki paketin bozulmadığını doğrular. |
