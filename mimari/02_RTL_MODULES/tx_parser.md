# TX_PARSER — Commit edilmiş paketten wire frame

TX_PARSER, TX PSB'den commit edilmiş bir paketi `i_PSB_RD_VALID`/`o_PSB_RD_READY` handshake'iyle okur. Commit edilmiş paket, `LAST` ile ve taşma olmadan bitip okunmak üzere kuyruğa alınmış pakettir. TX_PARSER önce paketin 5 byte'lık iç başlığını alır ve type, `LENGTH` ve context kontrollerini yapar. Kontroller geçerse ortak wire başlığını, payload'ı ve akış sırasında hesaplanan CRC'yi child `UART_TX_DRIVER` üzerinden `o_UART_TX` hattına byte byte verir. Final CRC_LSB fiziksel olarak tamamlandığında tek `o_PACKET_TERMINAL_P` üretir. Hata durumunda okunan paketin kalanını `o_PSB_RD_DROP_P` ile attırır ve hata pulse'larından birini üretir.

## Amaç ve sistem konumu

Reverse scan (wire adres alanlarının RAM haritasından geri çözülmesi) yalnız GET_RAM yanıtları için yapılır. TX_PARSER içinde instance edilen tek child [UART_TX_DRIVER](tx_driver.md)'dır; paket, CRC ve `LAST` kavramlarını bilmez. Yazıcının (yazma tarafı) commit öncesinde temizlediği kaynak backend hatası, parser'a commit edilmiş mesaj olarak ulaşmaz.

## Yapılandırma ve entity arayüzü

Entity tanımı, `u_uart_tx_driver` generic ve port map'i ve `o_TX_WIRE_BYTE_DONE_P` ataması için [Parser sınırları ve nested instance bağlantıları](communication.md#tam-bağlantı-referansı-ve-child-entity-sınırları) geçerlidir. Bu belgeyle çelişki olursa oradaki tanımlar uygulanır.

```vhdl
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

use work.COMM_PKG.all;
use work.COMM_ADDRESS_CONFIG_PKG.all;
use work.RAM_ADDRESS_MAP_PKG.all;
-- Generated sabitlere work.<PKG>.<sabit> seçili adıyla da erişilebilir.

entity TX_PARSER is
    generic (
        G_CLK_FREQUENCY_HZ           : positive;
        G_UART_BAUD_RATE             : positive;
        G_PARITY_MODE                : t_uart_parity_mode := PARITY_NONE;
        G_STOP_BITS                  : t_uart_stop_bits := STOP_BITS_1
    );
    port (
        i_CLK                             : in  std_logic;
        i_RST_N                           : in  std_logic;
        i_PSB_RD_VALID                    : in  std_logic;
        o_PSB_RD_READY                    : out std_logic;
        i_PSB_RD_DATA                     : in  std_logic_vector(7 downto 0);
        i_PSB_RD_LAST                     : in  std_logic;
        o_PSB_RD_DROP_P                   : out std_logic;
        o_PACKET_TERMINAL_P               : out std_logic;
        o_MESSAGE_TYPE_ERROR_P            : out std_logic;
        o_REVERSE_MAP_ERROR_P             : out std_logic;
        o_LENGTH_ERROR_P                  : out std_logic;
        o_INTERNAL_PACKET_ERROR_P         : out std_logic;
        o_UART_TX                         : out std_logic;
        o_TX_WIRE_BYTE_DONE_P             : out std_logic
    );
end entity TX_PARSER;
```

Modülün yerel UART byte sinyalleri ve hat çıkış algoritması değişmez. Dış entity'den şu portlar kaldırılır:

| Dış entity'den kaldırılan port |
|---|
| `o_UART_BYTE_VALID` |
| `i_UART_BYTE_READY` |
| `o_UART_BYTE_DATA` |
| `i_UART_BYTE_DONE_P` |

| Öğe | Kural |
|---|---|
| `G_CLK_FREQUENCY_HZ`, `G_UART_BAUD_RATE`, `G_PARITY_MODE`, `G_STOP_BITS` | Driver'a değiştirilmeden geçirilir. |
| `COMM_ADDRESS_CONFIG_PKG` | GET_RAM ve GET_REG servis tavanlarını ve telemetry payload tavanını sağlar; `use` ile veya `work.COMM_ADDRESS_CONFIG_PKG.<sabit>` ile erişilir. |
| `RAM_ADDRESS_MAP_PKG` | `C_RAM_MAP`, `C_RAM_BLOCK_COUNT` ve tek kayıtlık helper'ların sahibidir; `use` ile veya `work.RAM_ADDRESS_MAP_PKG.<sabit>` ile erişilir. |
| `C_RAM_MAP` | Tek harita kaynağıdır; TX için ikinci tablo yoktur. |
| `C_RAM_BLOCK_COUNT` | Taranan kayıt sayısının üst sınırıdır. |
| `C_ADDR_WIDTH` gibi ad çakışmaları | [Ortak RTL package seçili ad kuralı](ortak_rtl_package_sozlesmesi.md#comm_pkg-ortak-tipleri-ve-sabitleri) uygulanır. |

TX_PARSER `COMM_CONFIG_PKG` import etmez, `UART_TX_DRIVER_PKG` kullanmaz ve TX half-bit kontrolü yapmaz. Dış bağlantılar [communication](communication.md) ve [Child bağlantıları](communication.md#nested-child-bağlantıları) ile tanımlanır; bunların dışında ek register yoktur.

```vhdl
-- TX_PARSER architecture declarations:
-- signal s_UART_BYTE_VALID  : std_logic;
-- signal s_UART_BYTE_READY  : std_logic;
-- signal s_UART_BYTE_DATA   : std_logic_vector(7 downto 0);
-- signal s_UART_BYTE_DONE_P : std_logic;

    u_uart_tx_driver : entity work.UART_TX_DRIVER
        generic map (
            G_CLK_FREQUENCY_HZ            => G_CLK_FREQUENCY_HZ,
            G_UART_BAUD_RATE              => G_UART_BAUD_RATE,
            G_PARITY_MODE                 => G_PARITY_MODE,
            G_STOP_BITS                   => G_STOP_BITS
        )
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_BYTE_VALID                       => s_UART_BYTE_VALID,
            o_BYTE_READY                       => s_UART_BYTE_READY,
            i_BYTE_DATA                        => s_UART_BYTE_DATA,
            o_BYTE_DONE_P                      => s_UART_BYTE_DONE_P,
            o_UART_TX                          => o_UART_TX
        );

    o_TX_WIRE_BYTE_DONE_P <= s_UART_BYTE_DONE_P;
```

| Bildirim | Alıcı ve anlam |
|---|---|
| Yerel `s_UART_BYTE_DONE_P` | Parser'a bir byte'ın fiziksel olarak bittiğini bildirir. |
| `o_TX_WIRE_BYTE_DONE_P` | Scheduler'a bir byte'ın fiziksel olarak bittiğini bildirir. |

## Mesaj biçimleri ve wire frame

TX PSB'deki iç paket şu biçimdedir:

```text
TX PSB byte 0    : MESSAGE_TYPE
TX PSB byte 1..2 : MESSAGE_CONTEXT, big-endian
TX PSB byte 3..4 : PAYLOAD_LENGTH, big-endian
TX PSB byte 5+   : payload
```

| Alan | Kural |
|---|---|
| `MESSAGE_CONTEXT` | 16 bittir. |
| `WIRE_CONTEXT` | Genişletilmez. |
| `CMD` | Mesaj literal'larına açık bir `case` ile eşlenir; enum sırası wire kodlaması değildir. |

| Mesaj tipi | Literal | Context | Wire adres alanları |
|---|---|---|---|
| GET_RAM_RESPONSE | 02 | Fiziksel COMM INTERNAL_ADDR | `C_RAM_MAP` reverse scan sonucundaki REGION, ALIAS ve OFFSET |
| GET_REG_RESPONSE | 03 | Native REG adresi (REG kaynağının kendi adresi) | REGION=00, ALIAS=00; OFFSET=CONTEXT |
| TELEMETRY | 05 | Ayrılmış, 0000 | REGION=00, ALIAS=00; OFFSET=0000 |

Wire frame alanları şu sırayla gönderilir:

| Wire sırası | Byte sayısı ve değer |
|---|---|
| ABC | 3 |
| DIRECTION | 1; değer 41 |
| CMD, REGION, ALIAS | Her biri 1 |
| OFFSET, `LENGTH` | Her biri 2 |
| PAYLOAD | `LENGTH` |
| CRC | 2 |

Frame `13+LENGTH` byte'tır; iç başlık wire frame'e ayrıca eklenmez.

## Durum makinesi, metadata okuma ve header kontrolleri

```text
ST_IDLE → ST_READ_META → ST_CLASSIFY
  GET_RAM → ST_REVERSE_SCAN → ST_SEND_HEADER
  GET_REG / TELEMETRY ─────→ ST_SEND_HEADER
→ ST_SEND_PAYLOAD → ST_SEND_CRC → ST_WAIT_FINAL_DONE → ST_IDLE

Pre-wire hata → ST_DROP
Mid-wire invariant → ST_WIRE_ABORT
```

`PSB_FIRE`, `i_PSB_RD_VALID`=1 ve `o_PSB_RD_READY`=1 ile bir PSB byte'ının kabulüdür; `PSB_LAST_FIRE`, bu kabulde `i_PSB_RD_LAST`=1 olmasıdır. `UART_FIRE`, `s_UART_BYTE_VALID`=1 ve `s_UART_BYTE_READY`=1 ile bir byte'ın driver'a kabulüdür.

Wire başlamadan önce bulunan hata `ST_DROP`'a, wire başladıktan sonra bozulan akış değişmezi `ST_WIRE_ABORT`'a götürür (bkz. [Hatalar ve iptal](#hatalar-ve-iptal)).

| Durum | Davranış |
|---|---|
| `ST_IDLE` | Paket açık değildir; PSB READY=0 ve UART VALID=0 tutulur. PSB yeni committed paketin ilk byte'ını okuma başlatmasıyla görünür kıldığında (`i_PSB_RD_VALID`=1) `ST_READ_META`'ya geçilir; bu başlatma READY'den bağımsızdır ([PSB çevrim davranışı](packet_staging_buffer.md#çevrim-davranışı), [holding ve prefetch](packet_staging_buffer.md#holding-ve-prefetch-katmanı)). İlk metadata byte'ı bu geçişte değil, `ST_READ_META`'da `PSB_FIRE` ile tam bir kez kabul edilir. |
| `ST_READ_META` | PSB READY yalnız metadata byte'larını yakalamak için açılır. |
| `ST_CLASSIFY`, `ST_REVERSE_SCAN` | PSB READY=0 ve UART VALID=0 tutulur. |
| `ST_SEND_HEADER` | Holding register, sabitlerden ve yakalanan context'ten yüklenir; son header byte'ı `UART_FIRE` ile kabul edildiğinde payload fazına geçilir. |

Header byte 0..3'ün kabulünde `LAST`=1 gelirse bu bir short-header hatasıdır. Byte 4'te `LENGTH`, saklanan MSB ile mevcut girişteki LSB'den oluşturulur: aynı kenarda yeni yazılan LSB register'ının okunabildiği varsayılmaz.

Tam header kontrolleri şu sırayla uygulanır ve yalnız ilk başarısız kontrol hata nedeni üretir:

1. Type desteklenmelidir.
2. `LENGTH` pozitif olmalı ve type'a özgü tavanı aşmamalıdır; GET_RAM için ayrıca `LENGTH` 8'in katı olmalıdır (`LENGTH` mod 8 = 0).
3. `LENGTH` pozitifken metadata byte 4'te `LAST`=1 gelirse payload olmadığı için INTERNAL_PACKET_ERROR üretilir.
4. Type'a özgü context ve harita kontrolü yapılır.

| Type | `LENGTH` tavanı | Context ve harita kontrolü |
|---|---|---|
| GET_RAM | `LENGTH<=C_MAX_SERVICE_SIZE_GET_RAM` | Sıralı reverse scan uygulanır (bkz. [GET_RAM reverse scan](#get_ram-reverse-scan)). |
| GET_REG | `LENGTH<=C_MAX_SERVICE_SIZE_GET_REG` | Genişletilmiş `CONTEXT+LENGTH<=0400` savunma sınırı uygulanır; ihlali LENGTH_ERROR değil INTERNAL_PACKET_ERROR'dır. Register cell anlamı yeniden taranmaz. |
| TELEMETRY | `LENGTH<=C_MAX_TELEMETRY_PAYLOAD_BYTES`; bu tavan PSB bank derinliği değildir | CONTEXT=0000 olmalıdır. |

Tavan sabitlerinin sahibi `COMM_ADDRESS_CONFIG_PKG`'dir. GET_REG ve telemetry toplam `LENGTH`'i için 8 byte'ın katı olma şartı yoktur.

İlk ABC byte'ı, wire öncesi kontrollerin tümü bitmeden UART'a sunulmaz. `LENGTH` ile `LAST`'ın tutarlılığı ise payload'ın tamamı okunmadan bilinemez: metadata doğrulaması ile akış değişmezi kontrolü ayrıdır ve bozuk akışların tümünün wire öncesinde saptanması garanti edilmez.

## GET_RAM reverse scan

Taramada start=CONTEXT ve end=start+`LENGTH` en az 17 bit genişlikte hesaplanır. [RAM_ADDRESS_MAP_PKG tarama sözleşmesine](../01_GENERATOR/communication_artifact_generator.md#ram_address_map_pkg) göre her kayıt bir kez ve her clock'ta bir kayıt değerlendirilir. Bir kayıt şu üç koşul birlikte sağlanırsa eşleşir:

```text
start >= entry.ram_block_base
end <= entry.ram_block_base + entry.alias_size_bytes
(start - entry.ram_block_base) mod 8 = 0
```

Eşleşmede REGION, ALIAS ve OFFSET=start−base yakalanır. Son kayıt da eşleşmezse yeniden tarama yapılmadan REVERSE_MAP_ERROR üretilir; son indeksten sonra index+1 başa sarılmaz. Kayıtların çakışmaması generator'ın değişmezidir; ilk eşleşmenin seçilmesi çakışan bir haritayı düzeltmez.

Normal TX veri yolunda tüm tabloyu tek seferde çözen reverse fonksiyonu kullanılmaz: tek clock'ta tüm tablo üzerinde combinational fonksiyon çağrısı sıralı tarama sayılmaz. REG namespace seçim register'ı ve REG reverse scan dalı yoktur.

## Payload aktarımı, holding register ve remaining

Yerel depolama, metadata register'larından ve tek byte'lık holding register'dan oluşur; ikinci bir paket payload tamponu yoktur. Holding register, wire'a gidecek byte'ı UART kabul edene kadar tutar: byte holding'e alınır ve sonraki handshake'te UART'a geçer.

| Yerel öğe | İçerik ve görev |
|---|---|
| Holding | DATA ve VALID; ayrı bir yerel payload-last alanı saklanmaz. |
| `remaining` | `PSB_FIRE`'dan önce henüz kabul edilmemiş, başlıkta bildirilen payload byte sayısı; her payload kabulünde bir kez azalır. |
| Child sinyalleri | `s_UART_BYTE_VALID`, `s_UART_BYTE_READY`, `s_UART_BYTE_DONE_P`, `s_UART_BYTE_DATA` |

### Stall ve backpressure

- Holding VALID=1 ve UART READY=0 iken DATA ve VALID kararlı tutulur.
- Holding doluyken PSB payload READY pasiftir ve yeni PSB payload byte'ı kabul edilmez.
- UART READY'den PSB READY'ye combinational bypass yoktur.

### Son-byte bilgisi

Tutulan payload byte'ının son byte olduğu bilgisi yalnız `ST_SEND_PAYLOAD` durumu, holding VALID=1 ve `remaining`=0 koşullarının birlikte sağlanmasından türetilir. Bu bilgi yalnız `UART_FIRE` ile kabul edilen son payload byte'ını tanımak için kullanılır; header, CRC, boşta ve iptal durumlarında ve holding VALID=0 iken kullanılmaz. Türetilmiş koşul tek başına aktarım veya CRC güncellemesi üretmez.

Geçerli son payload `PSB_FIRE` kabulünden sonra `remaining`=0, geçerli son olmayan bir kabulden sonra `remaining` pozitiftir. Normal payload yolunda byte holding'de kaldığı sürece ve onu kabul eden `UART_FIRE` kenarı dahil `remaining` sıfırlanmaz, yeniden yüklenmez ve başka amaçla kullanılmaz. Son payload byte'ı için `ST_SEND_PAYLOAD` durumu da bu `UART_FIRE` kabulüne kadar korunur. Holding doluyken PSB payload kabulü kapalı olduğundan `remaining` bu süre boyunca yeni bir payload kabulüyle değişmez. Reset ve hata ya da iptal cleanup yolları kendi davranışlarını korur; türetilmiş bilgi bu yollarda sahte payload kabulü, CRC güncellemesi veya terminal üretmez.

### Gelen `LAST` kontrolü

Gelen `LAST`, `PSB_FIRE` kabulündeki kenar öncesi, azaltılmamış `remaining` değeriyle kontrol edilir:

```text
remaining > 1 → LAST=0 beklenir
remaining = 1 → LAST=1 beklenir
remaining = 0 → yeni PSB_FIRE yasaktır
```

Son-byte bilgisini türetmek bu kontrollerin yerine geçmez. Geçerli bir kabulden sonra tutulan byte için kullanılan `remaining`, o kabulün azaltılmış sonucudur; `UART_FIRE` anında azaltma öncesi değer yeniden kullanılmaz. İhlalli byte normal wire payload'ı olarak sunulmaz ve türetilmiş koşul üzerinden normal son payload kabulüne dönüştürülmez: INTERNAL_PACKET_ERROR üretilir ve `WIRE_ABORT` yoluna gidilir. Holding temizleme, PSB cleanup ve gerçek UART BYTE_DONE bekleme kuralları bu yolda da geçerlidir.

PSB ve UART kabul sayaçları aynı kenar olayını saymaz. Son payload `PSB_LAST_FIRE` ile bank'ı serbest bıraktığında byte hâlâ holding'de, CRC kuyruğu ise henüz gönderilmemiş olabilir: PSB bank serbest bırakma, fiziksel paket tamamlanması değildir.

## CRC ve paket tamamlanma

CRC yalnız `UART_FIRE` ile kabul edilen DIRECTION, CMD, REGION, ALIAS, OFFSET, `LENGTH` ve payload byte'larıyla ilerler; ABC kapsam dışıdır. Son payload kabulü yalnız `UART_FIRE` ile birlikte kenar öncesi `ST_SEND_PAYLOAD` durumu, holding VALID=1 ve `remaining`=0 sağlandığında tanınır. Bu son payload `UART_FIRE`'ı final CRC'yi oluşturur ve `ST_SEND_CRC`'ye geçiş bu kabulden sonra yapılır. Ardından CRC_MSB ve CRC_LSB, akümülatör değiştirilmeden gönderilir.

Normal `o_PACKET_TERMINAL_P` (paketi bitiren olay), final CRC_LSB'nin gerçek BYTE_DONE olayı örneklendiğinde üretilir; bu sıra değişmez. UART READY ve CRC_LSB'nin `UART_FIRE`'ı tamamlanma sayılmaz. Üst seviyedeki bank serbest bırakma gözlemcisi gerçek PSB `LAST` ve DROP olaylarını, Scheduler paket terminalini ve byte ilerlemesini ayrı ayrı izler.

Aynı kenarda BYTE_DONE önceki byte'ın borcunu (tamamlanmasının beklenmesini) kapatır; aynı kenardaki yeni `UART_FIRE` yeni bir borç kaydeder ve yeni byte'ı tamamlamaz. Son CRC byte'ından sonra yeni byte teklif edilmez.

## Hatalar ve iptal

| Olay | Anlam | Sayaç adresi (varsayılan profil) |
|---|---|---:|
| MESSAGE_TYPE_ERROR | Desteklenmeyen iç type | 0350 |
| REVERSE_MAP_ERROR | Yalnız GET_RAM'de adres, span veya OFFSET çözülemedi | 0354 |
| LENGTH_ERROR | Sıfır, tavan üstü veya GET_RAM `LENGTH` mod8 ihlali | 0358 |
| INTERNAL_PACKET_ERROR | 5 byte'lık başlık ile `LAST` uyumsuzluğu, payload sayısı ile `LAST` uyumsuzluğu veya REG ya da telemetry context değişmezi ihlali; GET_REG genişletilmiş `CONTEXT+LENGTH>0400` dahildir | 035C |

Etkin slot, adres ve ERROR_STATUS bit tanımı üretilmiş REG_ADDRESS_MAP_PKG'den alınır; [Diagnostic sayaçları ve snapshot](../03_PROTOCOL_ICD/register_interface_spec.md#diagnostic-sayaçları-ve-snapshot) ile [ERROR_STATUS](../03_PROTOCOL_ICD/register_interface_spec.md#error_status) kuralları uygulanır.

Hata pulse'ları (`o_MESSAGE_TYPE_ERROR_P`, `o_REVERSE_MAP_ERROR_P`, `o_LENGTH_ERROR_P`, `o_INTERNAL_PACKET_ERROR_P`) registered ve bir clock'tur. Varsayılan profilde hepsi ERROR_STATUS bit6'yı (TX_ERROR) set eder; özelleştirilmiş katalogda etkin model geçerlidir. Üst seviye aynı nedeni ikinci kez saymaz.

Öncelik: byte kabulünde short-header kontrolü önce gelir, ardından tam header kontrolleri, en son wire ortasındaki akış değişmezi kontrolü uygulanır. Bir paketteki ilk hatadan sonra ikinci bir neden üretilmez.

### Wire öncesi drop

Wire başlamamışsa UART'a hiç byte verilmez. Mevcut PSB paketi hâlâ açıksa `o_PSB_RD_DROP_P` (okunan paketin kalanının atılması) bir registered cycle boyunca 1 tutulur ve RD_READY=0 olur; PSB drop'u sonraki kenarda örnekler. Ardından yerel context temizlenir ve tek `o_PACKET_TERMINAL_P` üretilir.

Erken `LAST` paketi zaten serbest bırakmışsa DROP gönderilmez: short-header durumunda `LAST` handshake'i bank'ı serbest bırakır ve sıradaki bank veya paket düşürülmez. Cleanup bitmeden sonraki paket kabul edilmez.

### Wire ortasında iptal

UART'ın kabul ettiği bir byte geri alınamaz. İptalde yeni byte üretimi durur ve normal CRC kuyruğu gönderilmez. Mevcut paketin PSB'de okunmamış kalanı varsa bir kez DROP uygulanır; aynı kenarda `LAST` ile gerçekleşen serbest bırakma hesaba katılır. UART'ın kabul ettiği bir byte varsa onun gerçek BYTE_DONE olayı beklenir.

PSB cleanup ve UART byte tamamlanma borçları kapandığında tek `o_PACKET_TERMINAL_P` üretilir. Yanıt başarısızdır: host eksik veya CRC'si geçersiz bir frame görür. Kalıcı READY=0 veya gelmeyen BYTE_DONE, yerel bir zaman aşımıyla tamamlanmış sayılamaz.

## Modül geneli reset ve fallback

Reset; holding VALID'i, paket-açık durumunu, sayaçları ve pulse'ları temizler. Eş modüller aynı transaction reset kapsamındadır. Reset sonrası FSM `ST_IDLE` durumundadır ve `o_PACKET_TERMINAL_P`, DROP ve hata pulse'ları sahte olay üretmez.

## Zamanlama ve fiziksel kısıtlar

| Sabit veya sınır | Kapsam |
|---|---|
| `C_TX_FIXED` | Beş metadata byte'ının yakalanması, sınıflandırma, en uzun GET_RAM taraması, ilk teklif, final BYTE_DONE'dan terminale kadar gözlem ve cleanup üst sınırlarını kapsar. |
| UART byte-slot sınırı | Gerçek PSB yeniden dolma ve holding gecikmesiyle tutarlı olmalıdır. |
| Sayaç genişliği | `13+N` ve `5+N` toplamlarını kapsamalıdır. |

## Doğrulama

| Kontrol | Kabul ölçütü |
|---|---|
| RAM reverse scan | İlk ve son kayıtta eşleşme ile tüm kayıtların kaçırıldığı son-kayıt ıskası sınanır. |
| RAM tarama yapısı | Tarama izi, [sıralı tarama kurallarını](#get_ram-reverse-scan) ve `C_RAM_BLOCK_COUNT` sınırını doğrular. Yapısal inceleme, tüm tabloyu çözen reverse fonksiyonu yasağını doğrular. Doğru fonksiyonel sonuç tek başına yeterli değildir. |
| REG aktarımı | REGION=00, ALIAS=00 wire adres alanları ve taramanın atlanması doğrulanır. |
| Telemetry `LENGTH` | 8'in katı olmayan geçerli `LENGTH` sınanır. |
| Short-header | Bank iki kez serbest bırakılmamalıdır. |
| Stall | Holding DATA ve VALID kararlı kalmalı, dolu holding PSB payload kabulünü engellemeli ve UART READY'den PSB READY'ye combinational bypass oluşmamalıdır. |
| Tutulan payload son-byte bilgisi | Geçerli son ve son olmayan payload byte'ları keyfi UART stall'larıyla sınanır. Türetilmiş bilgi yalnız `ST_SEND_PAYLOAD`, holding VALID=1 ve `remaining`=0 birlikteyken geçerli olmalı ve yalnız `UART_FIRE` ile tüketilmelidir. `remaining`, tutulan byte'ın `UART_FIRE` kenarı dahil korunmalı; son payload durumu bu kabulden önce terk edilmemelidir. |
| CRC | Standart vektör doğrulanır. Son payload `UART_FIRE`'ı final CRC'yi güncellemeli, ardından akümülatör değişmeden CRC_MSB ve CRC_LSB gönderilmeli; PSB bank serbest bırakma ile fiziksel paket terminalinin sırası korunmalıdır. |
| Erken ve geç `LAST` | Gelen `LAST` kontrolünün azaltma öncesi `remaining` kullandığı, `remaining`=0 iken yeni `PSB_FIRE` olmadığı ve ihlalli byte'ın UART'a normal payload olarak sunulmadan wire iptaline yol açtığı doğrulanır. |
| Reset ve iptal sırasında türetme | Son ve son olmayan byte holding'deyken ve stall durumlarında reset ve iptal cleanup sınanır; türetilmiş bilgi sahte UART kabulü, CRC güncellemesi veya paket terminali üretmemelidir. |
| Tamamlanma | PSB serbest bırakma ile UART terminali ayrı olmalı ve her paket için tam olarak bir terminal üretilmelidir. |
| Çoklu header ihlali | Birden çok header kontrolünü ihlal eden beş byte'lık metadata uygulanarak [tam header kontrol sırası](#durum-makinesi-metadata-okuma-ve-header-kontrolleri) sınanır; yalnız ilk başarısız kontrol [hata tablosuna](#hatalar-ve-iptal) uygun nedeni üretmelidir. |
| Hata önceliği ve pulse | Byte 0..3 short-header [önceliği](#hatalar-ve-iptal), tek registered bir clock'luk pulse ve ikinci bir neden üretilmemesi doğrulanır. |

`LENGTH`'i geçerli GET_REG için genişletilmiş `CONTEXT+LENGTH` kontrolü ayrıca sınanır:

| Girdi | Beklenen sonuç |
|---|---|
| Toplam 0x0400 | Context sınır kontrolü geçer. |
| Toplam 0x0401 veya dar toplamı başa saran girdiler | Yalnız INTERNAL_PACKET_ERROR üretilir; LENGTH_ERROR üretilmez. |

Çoklu header ihlali, GET_REG context sınırı ve RAM son-kayıt ıskası gruplarındaki wire öncesi retlerde UART'a hiç byte sunulmadığı doğrulanır. Bu senaryolarda [wire öncesi cleanup](#wire-öncesi-drop) kuralları hem açık paket hem de kabul edilmiş `LAST` ile serbest bırakılmış bank için denetlenir.
