# TX_DRIVER — RTL Uygulama Sözleşmesi

`UART_TX_DRIVER`, [TX_PARSER](tx_parser.md)'ın sunduğu 8-bit byte'ı `i_BYTE_VALID`, `o_BYTE_READY` ve `i_BYTE_DATA` handshake'iyle alır ve registered, ters çevrilmemiş, boşta HIGH duran `o_UART_TX` hattında bir UART karakteri olarak gönderir. Karakter bir START biti, LSB-first sekiz data biti, `G_PARITY_MODE` ile seçilen isteğe bağlı parity biti ve `G_STOP_BITS` ile seçilen 1, 1.5 veya 2 bitlik stop alanından oluşur. Byte, `i_BYTE_VALID` ve `o_BYTE_READY` aynı clock kenarında 1 olduğunda (`BYTE_FIRE`) kabul edilir; Driver aynı anda en çok bir byte taşır ve bu byte'ın son stop yarım-biti bitene kadar `o_BYTE_READY`'yi 0 tutar. Bit süreleri, `G_CLK_FREQUENCY_HZ` ile `2 * G_UART_BAUD_RATE` oranıyla ilerleyen kesirli bir accumulator'ün ürettiği yarım-bit adımlarıyla oluşturulur; ayrı bir clock üretilmez. Son stop yarım-biti tamamlandığında Driver bir clock süren `o_BYTE_DONE_P` pulse'u üretir ve bu pulse ek register olmadan TX_PARSER çekirdeğine ve `TX_PARSER.o_TX_WIRE_BYTE_DONE_P` üzerinden `COMM_SCHEDULER`'a gider.

## Amaç ve sistem konumu

| Alan | Değer |
|---|---|
| Entity | `UART_TX_DRIVER` |
| RTL dosyası | `uart_tx_driver.vhd` |
| RTL / testbench standardı | VHDL-2002 / VHDL-2008 |
| Clock domain | Tek sistem clock domain'i |
| Reset | Senkron, active-low `i_RST_N` |
| Production hedefi | 100 MHz; baseline 921600 baud, 8N1 |

Paket oluşturma ve üst sistem zamanlaması Driver'ın kapsamı dışındadır.

```mermaid
flowchart TD
    E["COMM_TRANSACTION_ENGINE"] --> W["GENERIC_TX_MESSAGE_WRITER"]
    W --> P["TX PACKET_STAGING_BUFFER\n2 bank"]
    subgraph TXP["TX_PARSER"]
        T["TX_PARSER çekirdeği"]
        U["UART_TX_DRIVER"]
        T -->|"local BYTE_VALID / BYTE_READY / BYTE_DATA"| U
        U -. "local BYTE_DONE_P" .-> T
    end
    P --> T
    U -->|"registered UART line<br/>TX_PARSER.o_UART_TX → communication.o_UART_TX"| X["Physical UART TX pin"]

    U -. "BYTE_DONE_P<br/>TX_PARSER.o_TX_WIRE_BYTE_DONE_P (ek register yok)" .-> S["COMM_SCHEDULER"]
    T -. "PACKET_TERMINAL_P" .-> S
```

Commit edilmiş (`LAST` ile ve taşma olmadan tamamlanıp okunmak üzere kuyruğa alınmış) mantıksal TX paketinden fiziksel pine kadar sıra:

```text
committed logical TX packet
    -> TX_PARSER wire-byte üretimi
    -> UART_TX_DRIVER byte ownership
    -> START
    -> D0 ... D7
    -> optional PARITY
    -> configured STOP
    -> physical BYTE_DONE_P
    -> physical UART TX pin
```

Parser'ın tek byte'lık holding register'ı (Parser çıkışında bir byte'ı Driver alana kadar tutan register) Driver'ın FIFO'su değildir.

Driver aşağıdaki işlevleri gerçekleştirmez:

| Alan | İşlevler |
|---|---|
| Paket | Başlık, CMD, adres, payload veya CRC yorumlama; paket `LAST`'ı veya paket terminali üretimi; paket etiketi |
| İşlem yönetimi | Yeniden deneme veya yeniden oynatma; ACK veya NACK bekleme |
| Çalışma anı kontrolü | Baud, parity veya stop değişikliği; enable veya flush |
| Fiziksel kontrol ve RX | CTS/RTS donanım akış kontrolü; UART RX; TX hattının geri döngüyle veya framing açısından doğrulanması |
| Diagnostic ve reset | Kalıcı (sticky) diagnostic sayaç; `FATAL`, `RESET_REQUEST` veya bağımsız yerel reset üretimi |

### `UART_RX_DRIVER` ile ortaklıklar ve farklar

| Konu | [UART_RX_DRIVER](uart_rx_driver.md) | `UART_TX_DRIVER` | Ortak anlam |
|---|---|---|---|
| Clock ve reset | Tek clock, senkron active-low reset | Tek clock, senkron active-low reset | Aynı sistem bileşimi |
| Data genişliği | Sabit 8 bit | Sabit 8 bit | Çalışma anında genişlik seçimi yok |
| Hat sırası | D0→D7 toplar | D0→D7 gönderir | LSB-first |
| Parity | NONE, EVEN, ODD doğrular | NONE, EVEN, ODD üretir | Aynı enum ve format |
| Stop | 1, 1.5, 2 bitlik stop alanını denetler | 1, 1.5, 2 bitlik stop süresini üretir | Aynı enum ve nominal format |
| Kesirli zamanlama | 16× örnekleme NCO'su | 2× yarım-bit NCO'su | Tamsayı bölücü kayması yok |
| Frame içi faz | Bit ve state sınırında accumulator kalanı korunur | Bit ve state sınırında accumulator kalanı korunur | NCO karakter boyunca kesintisiz ilerler |
| Frame başlangıcı | Senkronize edilmiş start kenarında faz yeniden başlatılır | `BYTE_FIRE` kenarında faz yeniden başlatılır | Her karakterin fazı bağımsızdır |
| Fiziksel sınır | Asenkron giriş ve 2-FF synchronizer | Register'dan sürülen senkron çıkış | Yöne bağlı |
| Veri terminali | Geçerli veri veya hata pulse'u | Fiziksel `BYTE_DONE_P` | Register'dan sürülen bir clock'luk olay |
| Hata | Parity ve framing hatası algılar | Ürettiği hattı doğrulamaz | TX'te hata pulse'u yok |
| Backpressure | Çıkışta yok; Controller FIFO kullanır | Byte girişinde `READY` | Yöne ve sahipliğe bağlı |
| Depolama | Register ve sayaç | Register ve sayaç | Driver içinde paket depolaması yok |

RX ve TX ortak UART format tiplerini, variable kullanmayan tek clock'lu FSM stilini ve aynı production profil ailesini kullanır. TX asenkron giriş örneklemesi, synchronizer veya majority voter kullanmaz.

### Mimari sınırlar

| Konu | Kural |
|---|---|
| Fiziksel görev | `UART_TX_DRIVER`, [TX_PARSER](tx_parser.md)'ın yeniden kullanılabilir tek-byte serileştiricisidir. |
| Tek TX driver | Bu sözleşme mevcut `UART_TX_DRIVER` entity'sini tanımlar; ikinci bir TX driver tasarlanmaz. |
| Çıkış yolu | TX PSB sonrasında Parser ile Driver arasına controller, `TX_CONTROLLER`, byte veya skid FIFO'su, ikinci byte için holding register'ı ya da ikinci paket depolaması eklenmez. |
| Paket sınırı | Dış bileşim fiziksel byte ilerlemesini `BYTE_DONE_P` ile gözler. |
| Mimari değişiklik | Şu kurallar yalnız mimari revizyonla değişir: üst handshake, aynı anda en çok bir tamamlanmamış byte sınırı, `BYTE_DONE_P` zamanı, aynı kenarda `DONE+FIRE` birleşimi, yarım-bit NCO, LSB-first sıra, parity ve stop formatı ve çıkışların register'dan sürülmesi. |

## Yapılandırma ve entity arayüzü

### Package sahipliği ve bağımlılıklar

Bağımlılıklar [ortak package sözleşmesi](ortak_rtl_package_sozlesmesi.md) ve [top-level entegrasyon](communication.md) ile belirlenir. `COMM_PKG`, hatta serileştirilmeyen elaboration ve yapılandırma enum'larının tek sahibidir:

```vhdl
type t_uart_parity_mode is (
    PARITY_NONE,
    PARITY_EVEN,
    PARITY_ODD
);

type t_uart_stop_bits is (
    STOP_BITS_1,
    STOP_BITS_1_5,
    STOP_BITS_2
);
```

RTL bağımlılıkları:

```text
ieee.std_logic_1164
ieee.numeric_std
work.COMM_PKG
work.UART_TX_DRIVER_PKG   -- parity_half_bits/stop_half_bits, §4.3
```

### Production bağları ve `COMM_CONFIG_PKG`

Driver yerel sabitlerini `COMM_CONFIG_PKG`'den okumaz; yapılandırmayı generic'lerinden alır. Production bağları [canonical binding adları](communication.md#canonical-binding-adları) ve [tam bağlantı referansı](communication.md#tam-bağlantı-referansı-ve-child-entity-sınırları) ile belirlenir. [Child bağlantıları](communication.md#nested-child-bağlantıları) uyarınca `u_tx_parser` generic değerlerini Driver'a değiştirmeden geçirir. `TX_PARSER`, `COMM_CONFIG_PKG`'ye bağımlı değildir ve yarım-bit kontrolünün sahibi değildir.

Generic'e bağlanan sabitler:

```text
C_CLK_FREQUENCY_HZ
C_UART_TX_BAUD_RATE
C_UART_TX_PARITY_MODE
C_UART_TX_STOP_BITS
```

Yalnız statik kontrolde kullanılan sabitler:

```text
C_UART_TX_PARITY_HALF_BITS
C_UART_TX_STOP_HALF_BITS
C_UART_TX_FRAME_HALF_BITS
```

| `COMM_CONFIG_PKG` sabiti | İşlev | Kullanım |
|---|---|---|
| `C_CLK_FREQUENCY_HZ` | Sistem clock frekansı | `u_tx_parser` generic'i |
| `C_UART_TX_BAUD_RATE` | TX baud | `u_tx_parser` generic'i |
| `C_UART_TX_PARITY_MODE` | TX parity seçimi | `u_tx_parser` generic'i |
| `C_UART_TX_STOP_BITS` | TX stop seçimi | `u_tx_parser` generic'i |
| `C_UART_TX_PARITY_HALF_BITS` | Parity yarım-bit sayısı | Yalnız statik kontrol |
| `C_UART_TX_STOP_HALF_BITS` | Stop yarım-bit sayısı | Yalnız statik kontrol |
| `C_UART_TX_FRAME_HALF_BITS` | Frame yarım-bit sayısı | Yalnız statik kontrol |

Baseline bağlar:

```text
C_CLK_FREQUENCY_HZ       = 100_000_000
C_UART_TX_BAUD_RATE      = 921_600
C_UART_TX_PARITY_MODE    = PARITY_NONE
C_UART_TX_STOP_BITS      = STOP_BITS_1
```

Kontrol edilen referans değer:

```text
C_UART_TX_FRAME_HALF_BITS = 20
```

RX ve TX baseline değerlerinin eşit olması bir full-duplex bağlantı yapılandırma kararıdır. TX profili, RX baud veya profil değerinden ya da RX gerçekleştirme ayrıntısından örtük olarak türetilmez; şu varsayım yasaktır:

```text
C_UART_TX_BAUD_RATE := C_UART_RX_BAUD_RATE   -- varsayım olarak yasak
```

Production bağlarında TX için `C_UART_TX_*`, RX için `C_UART_RX_*` sabitleri kullanılır; ortak bir RX/TX UART sabiti yoktur.

Production bileşimindeki eşitlikler yalnız `communication` top-level elaboration katmanındaki statik assertion'larla kontrol edilir; bu kontroller donanım üretmez:

```text
C_UART_TX_PARITY_HALF_BITS = parity_half_bits(C_UART_TX_PARITY_MODE)
C_UART_TX_STOP_HALF_BITS = stop_half_bits(C_UART_TX_STOP_BITS)
C_UART_TX_FRAME_HALF_BITS = 2 + 16 + C_UART_TX_PARITY_HALF_BITS + C_UART_TX_STOP_HALF_BITS
```

Generic'ler değiştirilmeden geçtiğinden bu değerler Driver'ın yerel sabitlerine ([Fiziksel frame biçimi](#fiziksel-frame-biçimi)) eşittir; top-level kontrol Driver'ın yerel sabit adlarına referans vermez.

### Helper'ların yeri

Aşağıdaki saf (pure) helper'lar `uart_tx_driver.vhd` architecture'ının declarative bölgesinde veya yalnız TX Driver'a ait küçük bir package'ta bulunabilir:

```text
safe_times_2
safe_acc_threshold
parity_bit_for_byte
```

Aşağıdaki helper'lar yalnız `UART_TX_DRIVER_PKG` içinde bulunur; architecture içinde tutulmaz ve kopyalanmaz. `uart_tx_driver.vhd` ve `communication` statik kontrolü bunları bu package'tan çağırır:

```text
parity_half_bits
stop_half_bits
```

Helper'lar yalnız sabit elaboration hesabı veya küçük XOR ya da decode denklemi üretir: çalışma anı state'i, map veya yapılandırma tablosu kopyası tutmaz ve çarpıcı veya bölücü datapath'i oluşturmaz.

### Generic'ler

```vhdl
generic (
    G_CLK_FREQUENCY_HZ : positive;
    G_UART_BAUD_RATE    : positive;
    G_PARITY_MODE       : t_uart_parity_mode := PARITY_NONE;
    G_STOP_BITS         : t_uart_stop_bits    := STOP_BITS_1
);
```

| Generic | İşlev |
|---|---|
| `G_CLK_FREQUENCY_HZ` | Clock frekansı |
| `G_UART_BAUD_RATE` | TX baud |
| `G_PARITY_MODE` | Parity seçimi |
| `G_STOP_BITS` | Stop süresi |

Yapılandırma koşulları:

```text
G_CLK_FREQUENCY_HZ > 0
G_UART_BAUD_RATE > 0
2 * G_UART_BAUD_RATE integer aralığına sığar
2 * G_UART_BAUD_RATE <= G_CLK_FREQUENCY_HZ
UART data width = 8
UART start width = 1 bit
C_HALF_BIT_FACTOR = 2
```

Aşağıdaki generic'ler eklenmez:

```text
G_UART_DATA_BITS
G_PARITY_ENABLE
G_UART_OVERSAMPLE
G_TX_FIFO_DEPTH
G_INVERT_TX
G_IDLE_LEVEL
G_START_BITS
G_READY_MODE
G_DONE_STRETCH
G_INTERBYTE_GAP
G_RETRY_ENABLE
G_CTS_ENABLE
G_RUNTIME_BAUD
```

Parity enable koşulu:

```text
G_PARITY_MODE /= PARITY_NONE
```

Driver instance'ı `TX_PARSER` architecture'ındadır; parent generic eşlemeleri:

```text
G_CLK_FREQUENCY_HZ => G_CLK_FREQUENCY_HZ
G_UART_BAUD_RATE    => G_UART_BAUD_RATE
G_PARITY_MODE       => G_PARITY_MODE
G_STOP_BITS         => G_STOP_BITS
```

Baseline'da çözümlenen değerler:

```text
100_000_000 / 921_600 / PARITY_NONE / STOP_BITS_1
```

### Entity ve portlar

```vhdl
entity UART_TX_DRIVER is
    generic (
        G_CLK_FREQUENCY_HZ : positive;
        G_UART_BAUD_RATE    : positive;
        G_PARITY_MODE       : t_uart_parity_mode := PARITY_NONE;
        G_STOP_BITS         : t_uart_stop_bits    := STOP_BITS_1
    );
    port (
        i_CLK   : in std_logic;
        i_RST_N : in std_logic;

        -- TX_PARSER -> UART_TX_DRIVER
        i_BYTE_VALID : in  std_logic;
        o_BYTE_READY : out std_logic;
        i_BYTE_DATA  : in  std_logic_vector(7 downto 0);

        -- Physical character completion
        o_BYTE_DONE_P : out std_logic;

        -- Physical non-inverted UART TX pin
        o_UART_TX : out std_logic
    );
end entity UART_TX_DRIVER;
```

| Port | Sözleşme |
|---|---|
| `i_CLK` | Tek gerçek clock |
| `i_RST_N` | Senkron active-low reset |
| `i_BYTE_VALID` | TX_PARSER'ın byte sunduğunu belirtir |
| `o_BYTE_READY` | Driver'ın yeni byte kabul edebildiğini gösteren, register'dan sürülen ve `i_BYTE_VALID`'den bağımsız çıkış; `i_BYTE_VALID` gelmeden önce 1 olabilir; 0 iken Driver byte'ı kabul etmez |
| `i_BYTE_DATA` | 8-bit byte; yalnız `BYTE_FIRE` kenarında yakalanır ve yalnız orada işlevsel olarak kullanılır |
| `o_BYTE_DONE_P` | Kabul edilmiş mevcut byte'ın yapılandırılmış fiziksel karakterinin tamamlandığını bildiren, register'dan sürülen bir clock'luk pulse |
| `o_UART_TX` | Register'dan sürülen, ters çevrilmemiş fiziksel UART çıkışı |

Aşağıdaki portlar eklenmez:

```text
i_BYTE_LAST
i_PACKET_TYPE
i_PACKET_VALID
i_CRC
i_ENABLE
i_FLUSH
i_ABORT
i_RETRY
i_CTS
i_INVERT

o_BUSY
o_IDLE
o_BYTE_ACCEPTED_P
o_PACKET_DONE_P
o_PARITY_ERROR_P
o_FRAMING_ERROR_P
o_UNDERRUN_P
o_TIMEOUT_P
o_FATAL
o_RESET_REQUEST
o_BAUD_TICK
o_HALF_BIT_TICK
o_BIT_INDEX
o_FIFO_LEVEL
```

Byte'ın kabul edilememesinin paket düzeyindeki sebebi Driver'ın kapsamı dışındadır.

### `TX_PARSER` bağlantıları

[communication](communication.md) ve [Child bağlantıları](communication.md#nested-child-bağlantıları) uyarınca yerel bağlantılar:

```text
s_UART_BYTE_VALID  -> UART_TX_DRIVER.i_BYTE_VALID
s_UART_BYTE_READY  <- UART_TX_DRIVER.o_BYTE_READY
s_UART_BYTE_DATA   -> UART_TX_DRIVER.i_BYTE_DATA
s_UART_BYTE_DONE_P <- UART_TX_DRIVER.o_BYTE_DONE_P
```

Fiziksel çıkış yolu:

```text
UART_TX_DRIVER.o_UART_TX -> TX_PARSER.o_UART_TX -> communication.o_UART_TX -> pin/transceiver input
```

`UART_TX_DRIVER.o_BYTE_DONE_P` ek register olmadan iki uca dağıtılır:

```text
TX_PARSER çekirdeği (local s_UART_BYTE_DONE_P)
TX_PARSER.o_TX_WIRE_BYTE_DONE_P -> communication -> COMM_SCHEDULER.i_TX_WIRE_BYTE_DONE_P
```

`TX_PARSER` ve `communication` bu pulse'u yeniden üretmez, uzatmaz ve anlamını değiştirmez ([TX Parser ve gözlemler](communication.md#tx-parser-uart-çıkışı-ve-psb-serbest-bırakma-gözlemi)). PSB'nin okuma tarafı serbest bırakma gözlemi ise register'dan geçer: Scheduler o pulse'u E+1'de örnekler ([Registered PSB-release](communication.md#registered-psb-serbest-bırakma-gözlemcisi)). Bu register `o_BYTE_DONE_P` yoluna uygulanmaz; gecikmeyi veya WCEC'yi değiştiren ikinci bir register ayrı bir entegrasyon değişikliği gerektirir.

## Kesirli yarım-bit zaman tabanı

1.5 stop alanı için gereken en küçük nominal adım yarım bit olduğundan Driver zamanı yarım-bit adımlarıyla sayar. Yarım-bit oranı generic değildir:

```text
C_HALF_BIT_FACTOR = 2
C_HALF_BIT_RATE_HZ = 2 * G_UART_BAUD_RATE
```

```text
1 stop   = 2 half-bit
1.5 stop = 3 half-bit
2 stop   = 4 half-bit
```

TX deterministik bit sınırları üretir ve 16× oversampling kullanmaz. Zaman tabanı 2× yarım-bit oranında ilerleyen kesirli modulo accumulator'dür (NCO). Yarım-bit olayı bir clock-enable'dır, üretilmiş bir clock değildir; 1.5 stop da yuvarlanmadan aynı zaman tabanıyla üretilir ve ayrı bölücü kullanılmaz.

Taşmaya karşı korumalı helper'lar:

```vhdl
function safe_times_2(
    value : positive
) return positive is
begin
    if value > integer'high / 2 then
        assert false
            report "UART_TX_DRIVER half-bit-rate multiplication overflow"
            severity failure;
        return 1;
    else
        return value * 2;
    end if;
end function;

function safe_acc_threshold(
    clock_hz    : positive;
    half_bit_hz : positive
) return natural is
begin
    if half_bit_hz > clock_hz then
        assert false
            report "UART_TX_DRIVER requires 2*baud <= system clock"
            severity failure;
        return 0;
    else
        return clock_hz - half_bit_hz;
    end if;
end function;
```

Yerel sabitler:

```vhdl
constant C_HALF_BIT_FACTOR : positive := 2;

constant C_HALF_BIT_RATE_HZ : positive :=
    safe_times_2(G_UART_BAUD_RATE);

constant C_ACC_THRESHOLD : natural :=
    safe_acc_threshold(
        G_CLK_FREQUENCY_HZ,
        C_HALF_BIT_RATE_HZ
    );
```

Yapılandırma geçersizse helper, dizi veya aralık oluşmadan önce `severity failure` üretir ve güvenli bir fallback sabiti döndürür.

### Accumulator ilerlemesi

Aktif state'ler:

```text
ST_START
ST_DATA
ST_PARITY
ST_STOP
```

Concurrent olay tanımı:

```text
s_TRANSMITTER_ACTIVE = state bu dört state'ten biri

s_HALF_BIT_FIRE =
    s_TRANSMITTER_ACTIVE
    AND (r_BAUD_ACC >= C_ACC_THRESHOLD)
```

Aktif state'teki modulo güncellemesi:

```text
if s_HALF_BIT_FIRE = 1 then
    r_BAUD_ACC_next = r_BAUD_ACC - C_ACC_THRESHOLD
else
    r_BAUD_ACC_next = r_BAUD_ACC + C_HALF_BIT_RATE_HZ
end if;
```

Fire koşulu çıkarmada alt taşmayı önler. Fire olmayan çevrimde `r_BAUD_ACC < G_CLK_FREQUENCY_HZ-C_HALF_BIT_RATE_HZ` olduğundan toplam en çok `G_CLK_FREQUENCY_HZ-1` olur; çalışma anında geniş çarpım veya integer taşması oluşmaz.

Modulo eşdeğeri:

```text
acc + half_bit_rate >= clock_rate
    -> fire
    -> acc = acc + half_bit_rate - clock_rate
```

`ST_IDLE` sırasında:

```text
r_BAUD_ACC = 0
s_HALF_BIT_FIRE = 0
```

`BYTE_FIRE` kenarında:

```text
r_BAUD_ACC = 0
```

Accumulator'de kalan değer şu geçişlerde korunur:

```text
START -> DATA -> optional PARITY -> STOP
```

Bit sınırlarında accumulator sıfırlanmaz, çünkü sıfırlama kuantalama hatasını her bitte tekrarlar ve baud kaymasına yol açar.

NCO önceliği (physical terminal: son stop yarım-bitinin bittiği olay):

```text
reset / fallback / idle / BYTE_FIRE / physical terminal
    -> accumulator 0

active normal cycle + half_bit_fire
    -> modulo subtract

active normal cycle + no half_bit_fire
    -> half-bit-rate add
```

### Yarım-bit olay zamanı

`BYTE_FIRE` ile `k` numaralı yarım-bit olayı arasındaki system clock uzaklığı:

```text
n_k = ceil(
          k * G_CLK_FREQUENCY_HZ
          / C_HALF_BIT_RATE_HZ
      )
```

Kuantalama gecikmesi ideal kesirli zamana göre bir system clock'tan küçüktür; karakter içinde sistematik kayma birikmez. Terminal olayı `k=C_FRAME_HALF_BITS` olayıdır.

Production değerleri:

```text
G_CLK_FREQUENCY_HZ = 100_000_000
G_UART_BAUD_RATE    = 921_600
C_HALF_BIT_RATE_HZ  = 1_843_200
```

Bu değerlerle yarım-bit aralıkları 54 veya 55 system clock'tur.

### NCO ve faz assertion'ları

```text
s_HALF_BIT_FIRE -> transmitter active
idle -> accumulator 0 ve no half-bit fire
BYTE_FIRE -> accumulator 0, half phase 1
frame içi bit/state sınırında accumulator resetlenmez
half phase yalnız half-bit fire ile ilerler
full-bit transition yalnız phase-2 fire ile
stop index yalnız `ST_STOP` ara half-bit fire edge'lerinde artırılır
stop index reset/fallback, `BYTE_FIRE`, `ST_STOP` girişi ve terminal cleanup sırasında 1'e yeniden yüklenebilir
final stop index range dışına ilerlemez
```

### Zaman tabanı yasakları

Yalnız tam sayı kullanan sabit baud bölücü yasaktır. Yarım-bit olayı dış porta verilmez.

## Fiziksel frame biçimi

Kabul edilmiş her byte bir frame üretir:

```text
IDLE  = 1
START = 0
DATA  = D0, D1, D2, D3, D4, D5, D6, D7
PARITY= optional
STOP  = 1 for configured duration
```

```text
IDLE-HIGH
START-LOW
D0
D1
D2
D3
D4
D5
D6
D7
[PARITY]
STOP-HIGH
IDLE-HIGH
```

Alan süreleri:

```text
START                         = 2 half-bit
8 DATA                        = 16 half-bit
PARITY_NONE                   = 0 half-bit
PARITY_EVEN / PARITY_ODD      = 2 half-bit
STOP_BITS_1                   = 2 half-bit
STOP_BITS_1_5                 = 3 half-bit
STOP_BITS_2                   = 4 half-bit
```

```text
C_FRAME_HALF_BITS =
      2
    + 16
    + C_PARITY_HALF_BITS
    + C_STOP_HALF_BITS
```

Generic'lerden türeyen yerel sabitler:

```vhdl
constant C_PARITY_HALF_BITS : natural :=
    parity_half_bits(G_PARITY_MODE);

constant C_STOP_HALF_BITS : positive :=
    stop_half_bits(G_STOP_BITS);

constant C_FRAME_HALF_BITS : positive :=
      2                      -- START
    + 16                     -- 8 DATA
    + C_PARITY_HALF_BITS
    + C_STOP_HALF_BITS;
```

| Sabit | Anlam |
|---|---|
| `C_PARITY_HALF_BITS` | Yapılandırılmış parity alanının yarım-bit sayısı |
| `C_STOP_HALF_BITS` | Yapılandırılmış stop alanının yarım-bit sayısı |
| `C_FRAME_HALF_BITS` | START, sekiz DATA, isteğe bağlı PARITY ve STOP toplamı |

`parity_half_bits` helper'ı:

```vhdl
function parity_half_bits(
    parity_mode : t_uart_parity_mode
) return natural is
begin
    case parity_mode is
        when PARITY_NONE =>
            return 0;
        when PARITY_EVEN | PARITY_ODD =>
            return 2;
    end case;
end function;
```

| Format | Parity yarım-bit | Stop yarım-bit | Toplam yarım-bit | Nominal bit süresi |
|---|---:|---:|---:|---:|
| 8N1 | 0 | 2 | 20 | 10 |
| 8N1.5 | 0 | 3 | 21 | 10.5 |
| 8N2 | 0 | 4 | 22 | 11 |
| 8E1 / 8O1 | 2 | 2 | 22 | 11 |
| 8E1.5 / 8O1.5 | 2 | 3 | 23 | 11.5 |
| 8E2 / 8O2 | 2 | 4 | 24 | 12 |

`o_UART_TX` yalnız aşağıdaki clock kenarlarında, register üzerinden değişebilir; bitin ortasındaki yarım-bit olayında değişmez.

| Kenar | Hat geçişi |
|---|---|
| `BYTE_FIRE` | Boşta HIGH → START-LOW |
| START tam-bit sınırı | START → D0 |
| Data tam-bit sınırları | `Dn → Dn+1` |
| D7 tam-bit sınırı | D7 → PARITY veya STOP-HIGH |
| Parity tam-bit sınırı | PARITY → STOP-HIGH |
| Reset veya fallback | Herhangi bir değer → IDLE-HIGH |

`i_BYTE_DATA=x"A5" = 1010_0101` için hattaki data sırası:

```text
D0 D1 D2 D3 D4 D5 D6 D7
 1  0  1  0  0  1  0  1
```

Byte ters çevrilmez ve döndürülmez; bitler doğrudan `r_BYTE_DATA(r_BIT_INDEX)` ile seçilir. RS-232 transceiver'ının veya başka bir kart düzeyi fiziksel katmanın elektriksel inversion'ı Driver RTL'inin dışındadır.

### `stop_half_bits` helper'ı

```vhdl
function stop_half_bits(
    stop_mode : t_uart_stop_bits
) return positive is
begin
    case stop_mode is
        when STOP_BITS_1 =>
            return 2;
        when STOP_BITS_1_5 =>
            return 3;
        when STOP_BITS_2 =>
            return 4;
    end case;
end function;
```

### UART hattı ve data assertion'ları

```text
reset -> UART_TX=1
idle -> UART_TX=1
start -> UART_TX=0
data -> UART_TX=captured_data(bit_index)
parity -> UART_TX=captured_parity
stop -> UART_TX=1
UART_TX yalnız registered edge'de değişir
half-phase 1 fire line değiştirmez
```

```text
bit_index 0..7
ilk wire data biti captured_data(0)
son wire data biti captured_data(7)
bit_index yalnız data phase-2 boundary'de ilerler
bit_index+1 yalnız bit_index<7 dalında hesaplanır
input data busy boyunca functional olarak okunmaz
captured data active byte boyunca stable
```


## Byte kabulü ve sahiplik

`TX_PARSER` byte'ı register'dan sürülen `BYTE_VALID / BYTE_READY / BYTE_DATA` handshake'iyle verir. Tek kabul olayı şudur:

```text
BYTE_FIRE = i_BYTE_VALID AND r_BYTE_READY
```

```text
TX_PARSER holding
    -- BYTE_FIRE -->
UART_TX_DRIVER current-byte context
    -- final required stop completion -->
physical line complete + BYTE_DONE_P
```

| `i_BYTE_VALID` | `o_BYTE_READY` | Yükselen kenar davranışı |
|---:|---:|---|
| 0 | 0 | Driver byte kabul etmez; meşgul state'lerde ve reset veya fallback'ten çıkış çevriminde `ST_IDLE`'da READY=0 olur; yeni byte yok |
| 0 | 1 | Driver boşta; byte sunulmuyor |
| 1 | 0 | Üretici byte'ı tutar; Driver kabul etmez |
| 1 | 1 | `BYTE_FIRE`; byte'ın sahipliği Driver'a geçer |

```text
Driver READY=0
    -> Parser VALID/DATA stable
```

TX Parser byte'ı handshake olmadan değiştirmez ve geri çekmez. TX Parser, `VALID` ve `DATA`'yı handshake gerçekleşene kadar tutar; READY beklerken `VALID`'i tek clock sonunda geri çekmez, bu yüzden `VALID` birden çok clock sürebilir. [TX_PARSER](tx_parser.md) holding koşulu:

```text
r_HOLD_VALID=1 && UART_READY=0
    -> VALID/DATA stable
```

Ready 1 olduğunda holding'deki byte en erken sonraki yükselen kenarda kabul edilir.

Driver aynı anda en çok bir kabul edilmiş ama fiziksel olarak tamamlanmamış byte taşır: meşgulken ikinci byte'ı kabul etmez ve yerel kuyruk kurmaz.

```text
BYTE_FIRE
    -> Driver current byte ownership = 1
    -> o_BYTE_READY = 0

final stop completion
    -> Driver current byte ownership = 0
    -> o_BYTE_DONE_P = 1 clock
    -> o_BYTE_READY = 1
```

Sahipliğin tek kaynağı state kodlamasıdır:

```text
ST_START / ST_DATA / ST_PARITY / ST_STOP -> one byte in flight
ST_IDLE                                  -> no byte in flight
```

Ayrı bir mevcut-byte valid bitmap'i veya kuyruk sayacı gerekmez. Kabul edilmiş byte, karakter bitene kadar register'da tutulur.

Aynı byte'ın kabulü ve tamamlanması farklı kenarlarda oluşur:

```text
BYTE_FIRE
    = logical ownership acceptance

BYTE_DONE_P
    = configured physical UART character completion
```

Dış bileşim `BYTE_DONE_P` pulse'unu fiziksel byte ilerlemesini izlemek için kullanabilir, ancak pulse tek başına paket terminali (paketi bitiren olay) veya depolama serbest bırakma olayı sayılamaz. Son `CRC_LSB` byte'ında, kenar öncesi `final_byte_in_flight=1` bilgisiyle paket terminalini yorumlamak TX_PARSER'ın işidir ve bu yasağın dışındadır ([Stop alanı ve karakter tamamlanması](#stop-alanı-ve-karakter-tamamlanması), [TX_PARSER eşzamanlı olaylar](tx_parser.md#crc-ve-paket-tamamlanma)).

### `ST_IDLE` ve byte yakalama

Normal idle değerleri:

```text
o_UART_TX     = 1
o_BYTE_READY  = 1
o_BYTE_DONE_P = 0, önceki terminal pulse çevrimi hariç
r_BAUD_ACC    = 0
```

`BYTE_FIRE` kenarındaki atamalar:

```text
r_BYTE_DATA       <= i_BYTE_DATA
r_PARITY_BIT      <= parity_bit_for_byte(i_BYTE_DATA, G_PARITY_MODE)
r_BIT_INDEX       <= 0
r_HALF_PHASE      <= 1
r_STOP_HALF_INDEX <= 1
r_BAUD_ACC        <= 0
r_UART_TX         <= 0        -- START
r_BYTE_READY      <= 0
r_STATE           <= ST_START
```

### Handshake ve sahiplik assertion'ları

```text
BYTE_FIRE -> pre-edge r_BYTE_READY=1
BYTE_FIRE -> pre-edge r_STATE=ST_IDLE
busy state -> r_BYTE_READY=0
normal idle state -> r_BYTE_READY=1, reset/fallback release cycle hariç
bir busy interval içinde ikinci BYTE_FIRE yok
accepted byte -> reset/fallback yoksa exactly one terminal DONE
DONE pulse -> current state ST_IDLE, UART_TX=1, READY=1
DONE pulse width exactly one clock
DONE pulse backpressure içermez
```

### Handshake yasağı

`READY`, `VALID`e combinational bağlanmaz.

## Karakter FSM'i ve hat sürme

### State tipi ve görevler

```vhdl
type t_uart_tx_state is (
    ST_IDLE,
    ST_START,
    ST_DATA,
    ST_PARITY,
    ST_STOP
);

signal r_STATE : t_uart_tx_state;
```

Aşağıdaki state'ler yasaktır:

```text
ST_RESET
ST_LOAD
ST_WAIT_READY
ST_DONE
ST_RESULT
ST_ERROR
ST_ABORT
ST_GAP
ST_BREAK
```

| State | Görev | `BYTE_READY` |
|---|---|---|
| `ST_IDLE` | Byte handshake'ini bekler. | Reset veya fallback'ten çıkış çevrimi hariç 1 |
| `ST_START` | Tam bir start biti üretir. | 0 |
| `ST_DATA` | LSB-first sekiz data biti üretir. | 0 |
| `ST_PARITY` | EVEN veya ODD parity biti üretir. | 0 |
| `ST_STOP` | Yapılandırılmış stop süresini ve fiziksel karakter terminalini üretir. | Terminale kadar 0 |

```mermaid
flowchart TD
    I[ST_IDLE] -->|BYTE_FIRE| S[ST_START]
    S -->|2 half-bit| D[ST_DATA]
    D -->|D0..D6 each 2 half-bit| D
    D -->|D7 done + PARITY_NONE| T[ST_STOP]
    D -->|D7 done + EVEN/ODD| P[ST_PARITY]
    P -->|2 half-bit| T
    T -->|configured 2/3/4 half-bit + DONE| I
```

State'e göre hat değeri:

```text
ST_IDLE   -> UART_TX=1
ST_START  -> UART_TX=0
ST_DATA   -> UART_TX=r_BYTE_DATA(r_BIT_INDEX)
ST_PARITY -> UART_TX=r_PARITY_BIT
ST_STOP   -> UART_TX=1
```

Hat değeri, state geçişi ve tam bit sınırı kenarlarında `r_UART_TX` register'ına yüklenir; combinational mux kullanılmaz.

### Tam bit fazı

`BYTE_FIRE` kenarında:

```text
r_HALF_PHASE = 1
```

START, DATA ve PARITY alanlarında her `s_HALF_BIT_FIRE` için:

```text
phase 1 -> phase 2; line/state değişmez
phase 2 -> full-bit boundary; phase 1 ve sonraki bit/state
```

```text
phase-1 fire = bitin ilk yarısının sonu
phase-2 fire = bitin tamamının sonu
```

Kesintisiz frame sırası:

```text
BYTE_FIRE
    -> START half 1 / half 2
    -> D0 half 1 / half 2
    -> ...
    -> D7 half 1 / half 2
    -> optional PARITY half 1 / half 2
    -> STOP half 1 .. configured terminal
```

### `ST_START`

```text
o_UART_TX    = 0
o_BYTE_READY = 0
```

Geçişler:

```text
phase 1 fire:
    r_HALF_PHASE = 2
    UART_TX hold 0

phase 2 fire:
    r_HALF_PHASE = 1
    r_BIT_INDEX  = 0
    r_UART_TX    = r_BYTE_DATA(0)
    r_STATE      = ST_DATA
```

`ST_START` START doğrulaması (qualification) veya false-start tespiti içermez.

### `ST_DATA`

```text
o_UART_TX = r_BYTE_DATA(r_BIT_INDEX)
o_BYTE_READY = 0
```

Yarım-bit fazı ilerlemesi:

```text
phase 1 fire:
    phase = 2
    line hold current Dn

phase 2 fire:
    current Dn tamamlanır
```

`D0..D6` için, `r_BIT_INDEX < 7` iken phase 2 fire olduğunda:

```text
r_BIT_INDEX  <= r_BIT_INDEX + 1
r_HALF_PHASE <= 1
r_UART_TX    <= r_BYTE_DATA(r_BIT_INDEX + 1)
r_STATE      <= ST_DATA
```

`D7` için, `r_BIT_INDEX=7` iken phase 2 fire olduğunda:

```text
PARITY_NONE:
    r_UART_TX         <= 1
    r_STOP_HALF_INDEX <= 1
    r_HALF_PHASE      <= 1
    r_STATE           <= ST_STOP

PARITY_EVEN / PARITY_ODD:
    r_UART_TX    <= r_PARITY_BIT
    r_HALF_PHASE <= 1
    r_STATE      <= ST_PARITY
```

D7'nin başlangıcı ve bit merkezi tamamlanma değildir.

### `ST_PARITY`

`ST_PARITY`'ye yalnız şu koşulda erişilir:

```text
G_PARITY_MODE = PARITY_EVEN
OR
G_PARITY_MODE = PARITY_ODD
```

```text
o_UART_TX    = r_PARITY_BIT
o_BYTE_READY = 0
```

Geçişler:

```text
phase 1 fire:
    r_HALF_PHASE = 2
    line hold parity

phase 2 fire:
    r_HALF_PHASE      = 1
    r_STOP_HALF_INDEX = 1
    r_UART_TX         = 1
    r_STATE           = ST_STOP
```

### Hat ve sıra yasakları

`o_UART_TX`, state veya giriş üzerinden kurulan combinational bir mux'tan doğrudan sürülmez; giriş verisi hatta combinational bağlanmaz. MSB-first gönderim ve byte'ın ters çevrilmesi veya döndürülmesi yasaktır.

## Parity üretimi

Saf XOR indirgeme helper'ı:

```vhdl
function xor_reduce_byte(
    data_value : std_logic_vector(7 downto 0)
) return std_logic is
begin
    return data_value(0) xor data_value(1)
       xor data_value(2) xor data_value(3)
       xor data_value(4) xor data_value(5)
       xor data_value(6) xor data_value(7);
end function;
```

Parity denklemleri:

```text
DATA_XOR = D0 xor D1 xor ... xor D7

PARITY_EVEN bit = DATA_XOR
PARITY_ODD  bit = NOT DATA_XOR
PARITY_NONE     = fiziksel parity alanı yok
```

```vhdl
function parity_bit_for_byte(
    data_value : std_logic_vector(7 downto 0);
    parity_mode: t_uart_parity_mode
) return std_logic is
begin
    case parity_mode is
        when PARITY_NONE =>
            return '0';
        when PARITY_EVEN =>
            return xor_reduce_byte(data_value);
        when PARITY_ODD =>
            return not xor_reduce_byte(data_value);
    end case;
end function;
```

`BYTE_FIRE` kenarında mevcut `i_BYTE_DATA` ve ondan hesaplanan parity birlikte yakalanır:

```text
r_BYTE_DATA  <= i_BYTE_DATA
r_PARITY_BIT <= parity_bit_for_byte(i_BYTE_DATA, G_PARITY_MODE)
```

Parity hesabı aynı kenarda yeni atanmış `r_BYTE_DATA`'yı geri okumaz; böylece VHDL signal güncelleme gecikmesi önceki byte'ın parity'sinin üretilmesine yol açmaz.

| Koşul | State ve hat davranışı | Parity register'ı ve diagnostic |
|---|---|---|
| `PARITY_NONE` | D7 tam-bit sınırında `ST_PARITY` atlanır ve doğrudan `ST_STOP`'a geçilir; parity bit süresi eklenmez | Register değeri işlevsel değildir; parity hatası veya diagnostic üretilmez |

Driver gönderdiği parity bitini geri okumaz ve doğrulamaz. `PARITY_NONE` yapılandırmasında `ST_PARITY`'ye erişilmesi simülasyon assertion ihlalidir; bu durum için savunmacı fallback gerekmez.

### Parity assertion'ları

```text
captured parity current i_BYTE_DATA'dan BYTE_FIRE edge'inde hesaplanır
newly-assigned r_BYTE_DATA parity hesabı için geri okunmaz
EVEN parity = xor_reduce(data)
ODD parity = not xor_reduce(data)
PARITY_NONE -> ST_PARITY erişilemez
EVEN/ODD -> ST_PARITY tam iki half-bit
```

### Parity yasakları

`PARITY_NONE` için parity süresi eklenmez. EVEN ve ODD parity, eski (önceki kabulden kalmış) yakalanmış byte'tan hesaplanmaz.

## Stop alanı ve karakter tamamlanması

Son gerekli stop yarım-bitinin süresi tamamlandığında Driver, kabul edilmiş her byte için register'dan sürülen bir clock'luk `o_BYTE_DONE_P` pulse'unu set eder. Tamamlanma, parity ve stop dahil yapılandırılmış fiziksel karakterin bitmesidir. Pulse backpressure taşımaz; uzatılmaz, tekrarlanmaz ve kuyruğa alınmaz.

Önceki byte'ın `DONE` pulse'u ile sonraki byte'ın `BYTE_FIRE` olayı tüketicinin aynı örnekleme kenarında görülebilir; önceki byte tamamlanmış olduğundan bu durumda iki tamamlanmamış byte oluşmaz.

`i_BYTE_VALID` sürekli 1 iken iki karakter arasında Driver kaynaklı en çok bir sistem clock'luk boşta HIGH uzaması olur.

### `ST_STOP`

```text
o_UART_TX    = 1
o_BYTE_READY = 0, terminal edge'ine kadar
```

Driver stop alanını örneklemez.

| Yapılandırma | Nominal stop süresi |
|---|---:|
| `STOP_BITS_1` | 1 bit |
| `STOP_BITS_1_5` | 1.5 bit |
| `STOP_BITS_2` | 2 bit |

`ST_STOP`'a girişte:

```text
r_STOP_HALF_INDEX = 1
```

Her stop yarım-bit olayında:

```text
index < C_STOP_HALF_BITS -> index + 1
index = C_STOP_HALF_BITS -> physical character terminal
```

`C_STOP_HALF_BITS` eşlemesi:

```text
STOP_BITS_1   -> 2
STOP_BITS_1_5 -> 3
STOP_BITS_2   -> 4
```

Ara stop olayının koşulu ve atamaları:

```text
s_HALF_BIT_FIRE=1
AND r_STOP_HALF_INDEX < C_STOP_HALF_BITS
```

```text
r_STOP_HALF_INDEX <= r_STOP_HALF_INDEX + 1
r_UART_TX         <= 1
r_STATE           <= ST_STOP
r_BYTE_READY      <= 0
```

Fiziksel karakter terminalinin koşulu ve aynı kenardaki atamalar:

```text
s_HALF_BIT_FIRE=1
AND r_STOP_HALF_INDEX = C_STOP_HALF_BITS
```

```text
r_UART_TX         <= 1
r_BYTE_DONE_P     <= 1
r_BYTE_READY      <= 1
r_STATE           <= ST_IDLE
r_BAUD_ACC        <= 0
r_HALF_PHASE      <= 1
r_STOP_HALF_INDEX <= 1
r_BIT_INDEX       <= 0
```

Yakalanan byte ve parity, deterministik reset veya fallback dışında eski değerlerini tutabilir. Stop alanının başlangıcı ve ilk stop yarım-bit olayı terminal değildir.

### Registered completion ve gözlenmesi

Son stop olayını örnekleyen `E_TERM` rising kenarından sonra:

```text
o_BYTE_DONE_P = 1
o_BYTE_READY  = 1
o_UART_TX     = 1
state         = ST_IDLE
```

```text
pulse width = tam bir i_CLK çevrimi
```

Aynı clock domain'indeki doğrudan tüketici `r_BYTE_DONE_P`'yi `E_TERM`'den sonraki rising kenarda kenar öncesi 1 değeriyle örnekler; senkron gecikme bir clock'tur. Pulse yeniden register edilmez.

### Önceki completion ve yeni kabul

Terminalden sonraki tam çevrimde:

```text
r_BYTE_DONE_P = 1
r_BYTE_READY  = 1
```

[TX_PARSER](tx_parser.md) sonraki byte için `VALID=1` tutuyorsa sonraki rising kenar `E_NEXT` iki olayı birlikte örnekler:

```text
UART_BYTE_DONE = 1              -- previous byte
BYTE_FIRE      = VALID & READY  -- new byte
```

`E_NEXT` önceki `DONE_P`'yi ve ready'yi düşürür, yeni `i_BYTE_DATA`'yı yakalar, START LOW yükler ve NCO fazını sıfırlar:

```text
previous byte physical ownership = zaten tamamlandı
new byte physical ownership      = E_NEXT ile başladı
outstanding byte count           = 1
```

Yeni byte kendi son stop yarım-bitinin sonunda tamamlanma üretir.

### Arka arkaya karakterler

`VALID` önceden 1 tutulan sürekli akışta:

```text
previous final stop completion
    -> en fazla 1 system-clock idle-HIGH
    -> next START
```

Bu ek idle çevrimi geçerlidir ve stop alanını kısaltmaz; production 100 MHz'de 10 ns'dir ve 921600 baud bit süresinden kısadır. Ek baud-bit idle, paketler arasında farklı boşluk veya `BYTE_DONE_P` bekleme state'i yoktur. Sonraki byte gelmezse hat `ST_IDLE`'da süresiz HIGH kalır.

### `TX_PARSER` in-flight durumu ve son byte

[TX_PARSER](tx_parser.md) in-flight olayları:

```text
UART_FIRE      -> current byte in-flight set
UART_BYTE_DONE -> previous byte in-flight clear
```

Aynı kenar güncellemesi:

```text
byte_in_flight_next =
    (byte_in_flight AND NOT UART_BYTE_DONE)
    OR UART_FIRE
```

Bu güncellemede [Önceki completion ve yeni kabul](#önceki-completion-ve-yeni-kabul) kuralı uygulanır.

Son `CRC_LSB` byte'ının akışı:

1. `BYTE_FIRE` byte'ın sahipliğini Driver'a geçirir.
2. Driver START, DATA, isteğe bağlı parity ve stop alanlarını gönderir.
3. Driver son `CRC_LSB` byte'ı için de diğer byte'larla aynı anlamda `o_BYTE_DONE_P` üretir; paket terminali üretmez.

Driver son byte'ı bilmez ve `BYTE_FIRE` paket terminali değildir.

### Stop, tamamlanma ve aynı kenar assertion'ları

```text
STOP_BITS_1 -> terminal index 2
STOP_BITS_1_5 -> terminal index 3
STOP_BITS_2 -> terminal index 4
ready final stop event'inden önce açılmaz
done final stop event'inden önce üretilmez
final stop event -> line high, ready high, state idle, done high
accepted byte başına done count = 1
```

```text
pre-edge DONE=1 AND VALID=1 AND READY=1 legal
same-edge DONE + BYTE_FIRE -> DONE previous byte, FIRE new byte
same-edge sonrası state START, READY=0, DONE=0, UART_TX=0
same-edge iki outstanding byte oluşturmaz
```

### Tamamlanma yasakları

Son data veya parity bitinin başlangıcı ve stop alanının ilk yarım-biti fiziksel tamamlanma değildir. Done, ready için uzatılmaz veya kuyruğa alınmaz. Yeni byte'ın `BYTE_FIRE`'ı önceki done'u iptal etmez.

## Register'lar ve P_CONTROL organizasyonu

```vhdl
signal r_BYTE_READY  : std_logic;
signal r_BYTE_DONE_P : std_logic;
signal r_UART_TX     : std_logic;
```

| Register veya alan | Kullanım |
|---|---|
| `r_BYTE_READY` | Register'dan sürülen kabul kapasitesi |
| `r_BYTE_DONE_P` | Register'dan sürülen tamamlanma pulse'u |
| `r_UART_TX` | Register'dan sürülen fiziksel hat |
| `r_BYTE_DATA` | Kabul edilmiş mevcut byte |
| `r_PARITY_BIT` | Mevcut byte için yakalanan parity |
| `r_BIT_INDEX` | Yakalanan byte register'ında bit seçimi |

Port alias'ları:

```vhdl
o_BYTE_READY  <= r_BYTE_READY;
o_BYTE_DONE_P <= r_BYTE_DONE_P;
o_UART_TX     <= r_UART_TX;
```

Process içinde `out` portlar geri okunmaz ve girişten çıkışa combinational bypass bulunmaz.

Zorunlu storage:

```text
FSM state
fractional half-bit accumulator
full-bit half-phase          1..2
stop half-bit index          1..C_STOP_HALF_BITS (STOP_BITS_1: 1..2; STOP_BITS_1_5: 1..3; STOP_BITS_2: 1..4)
current data bit index       0..7
captured BYTE_DATA           8 bit
captured parity bit          1 bit
registered BYTE_READY
registered BYTE_DONE_P
registered UART_TX
```

Bulunmayan storage:

```text
byte FIFO
second-byte holding
packet FIFO
packet-sized RAM
CRC register
packet LAST
packet type/context
tag/transaction ID
retry buffer
baud-period sample history
```

Yakalanan byte register'ı kabul edilmiş mevcut karaktere aittir; kuyruk kapasitesi değildir. Depolama register ve sayaçlarla sınırlıdır: BRAM, LUTRAM, DSP ve skid buffer kullanılmaz.

Sentezlenen kodda `variable`, shared variable ve combinational sonraki durum process'i içeren FSM kullanılmaz.

### Register sahipliği

`P_CONTROL`, aşağıdaki register'ları süren tek clocked process'tir:

```text
r_STATE
r_BAUD_ACC
r_HALF_PHASE
r_STOP_HALF_INDEX
r_BIT_INDEX
r_BYTE_DATA
r_PARITY_BIT
r_BYTE_READY
r_BYTE_DONE_P
r_UART_TX
```

| Register | Görev |
|---|---|
| `r_STATE` | Karakter FSM state'i |
| `r_BAUD_ACC` | Kesirli yarım-bit accumulator'ü |
| `r_HALF_PHASE` | Tam bit içindeki yarım-bit fazı |
| `r_STOP_HALF_INDEX` | Stop alanındaki yarım-bit indeksi |
| `r_BIT_INDEX` | Gönderilen data bitinin indeksi |
| `r_BYTE_DATA` | Kabul edilmiş byte |
| `r_PARITY_BIT` | Kabul kenarında hesaplanan parity biti |
| `r_BYTE_READY` | Yeni byte kabul edilebilirliği |
| `r_BYTE_DONE_P` | Tamamlanma pulse'u |
| `r_UART_TX` | Fiziksel hat |

Register aralıkları:

```vhdl
signal r_BAUD_ACC : natural range 0 to G_CLK_FREQUENCY_HZ-1;
```

```vhdl
signal r_HALF_PHASE : natural range 1 to 2;
```

```vhdl
signal r_STOP_HALF_INDEX : natural range 1 to C_STOP_HALF_BITS;
```

```vhdl
signal r_BIT_INDEX : natural range 0 to 7;
```

Aşağıdaki saf concurrent ifadeler ve helper'lar register sürmez:

```text
s_BYTE_FIRE
s_TRANSMITTER_ACTIVE
s_HALF_BIT_FIRE
safe_times_2
safe_acc_threshold
xor_reduce_byte
parity_bit_for_byte
parity_half_bits
stop_half_bits
```

| Sinyal | Sözleşme |
|---|---|
| `s_TRANSMITTER_ACTIVE` | `r_STATE`'in aktif gönderim state'lerinden birinde olduğunu çözer. |
| `s_HALF_BIT_FIRE` | Kenar öncesi değerlerden üretilen iç olaydır; register, port veya clock değildir. Yalnız `i_CLK` process'inde clock-enable ya da olay olarak kullanılır. |

### `P_CONTROL` process'i

```vhdl
P_CONTROL : process(i_CLK)
begin
    if rising_edge(i_CLK) then
        if i_RST_N = '0' then
            -- deterministic synchronous reset
        else
            -- r_BYTE_DONE_P zero-default
            -- single FSM case
            -- idle BYTE_FIRE or active fractional timebase progression
            -- explicit terminal and illegal-state handling
        end if;
    end if;
end process;
```

Aynı kenardaki kararlar kenar öncesi `r_*` değerlerinden, mevcut girişlerden ve saf `s_*` olaylarından türetilir; aynı kenarda yeni atanmış bir signal geri okunmaz.

### Olay öncelikleri

Global öncelik sırası:

```text
1. Synchronous reset
2. Illegal-state reset-equivalent fallback
3. ST_STOP final physical terminal
4. ST_IDLE BYTE_FIRE
5. Active-state normal half-bit fire progression
6. Active-state accumulator progression without fire
7. Hold
```

`r_BYTE_DONE_P` her normal clock'ta önce 0 değerini alır; yalnız son stop dalı 1 yükler.

| Hat veya state olayı | Öncelik davranışı |
|---|---|
| `BYTE_FIRE` | Idle HIGH değerini tutmak yerine START LOW yükler. |
| Tam bit sınırındaki phase 2 olayı | Fazı artırmak yerine sonraki biti veya state'i yükler. |
| D7 sınırı | Açık bir generic dalıyla parity'yi veya stop'u seçer. |
| Son stop olayı | Stop indeksini artırmak yerine tamamlanma üretir. |
| Reset veya fallback | Normal handshake, zaman tabanı ve hat ilerlemesini bastırır. |

## Modül geneli reset ve fallback

Reset; TX Parser, UART TX Driver ve ilgili Scheduler sahiplik state'leri için ortak sistem kurtarma aracıdır. Illegal-state fallback (geçersiz bir state'e, `when others` dalına düşüldüğünde uygulanan temizleme) yerel ve reset eşdeğeridir; aktif byte için kurtarma garantisi vermez ve fatal üretmez. Ready'nin hiç gelmemesi veya `DONE` pulse'unun gelmemesi durumu yerel timeout, kendiliğinden iptal veya sahte tamamlanma ile kapatılmaz.

### Senkron reset

```vhdl
if rising_edge(i_CLK) then
    if i_RST_N = '0' then
        -- synchronous reset
    else
        -- normal operation
    end if;
end if;
```

Reset değerleri:

```text
r_STATE           = ST_IDLE
r_BAUD_ACC        = 0
r_HALF_PHASE      = 1
r_STOP_HALF_INDEX = 1
r_BIT_INDEX       = 0
r_BYTE_DATA       = 0
r_PARITY_BIT      = 0
r_BYTE_READY      = 0
r_BYTE_DONE_P     = 0
r_UART_TX         = 1
```

Reset aktif karakteri keser: karakter başarılı sayılmaz ve kesilen karakterin bilgisi dışarı görünmez. `i_RST_N=0` örneklendiği kenarda, kenar öncesi `READY=1` ve `VALID=1` olsa bile aktarım, `BYTE_FIRE` veya tamamlanma uygulanmaz. Ortak reset Parser ve Driver sahiplik state'lerini birlikte temizler.

Reset bırakıldıktan sonraki ilk normal `ST_IDLE` clock'unda:

```text
r_BYTE_READY <= 1
```

`VALID=1` tutulursa handshake en erken bir sonraki rising kenarda gerçekleşir. Ham `i_RST_N`, `o_UART_TX`, `o_BYTE_READY` veya `o_BYTE_DONE_P` için combinational koşul olarak kullanılmaz.

Production'da en az aşağıdaki uçlar ortak sistem TX reset ve kurtarma kaynağını kullanır:

```text
COMM_TRANSACTION_ENGINE / GENERIC_TX_MESSAGE_WRITER i_RST_N
TX PACKET_STAGING_BUFFER.i_RST_N
TX_PARSER.i_RST_N
UART_TX_DRIVER.i_RST_N
COMM_SCHEDULER.i_RST_N
```

### Illegal-state fallback

Her FSM `case`'i bir `when others` dalı içerir. Simülasyon assertion'ı:

```vhdl
assert false
    report "UART_TX_DRIVER illegal FSM state"
    severity failure;
```

Donanımda yerel fallback [Senkron reset](#senkron-reset) değerlerini yükler. Illegal state retry, replay veya `ILLEGAL_STATE_P` üretmez; karakter başarılı tamamlanmış sayılmaz ve kalan bitlerin gönderilmesi garanti edilmez. Fallback sonrasındaki ilk normal idle clock'u ready'yi açabilir; dış sahiplik tutarlılığı garanti edilmez ve kurtarma garantisini senkron ortak reset verir.

### İlerleme kaybı

Geçerli generic ve yapılandırma altında Driver, kabul edilmiş byte'ı ortak reset dışında kendiliğinden düşürmez; [TX_PARSER](tx_parser.md) da sahipliği timeout ile bırakmaz. Dış bileşim ilerleme sınırı, assertion ve ortak reset ile kurtarma kullanır.

### Reset ve fallback assertion'ları

```text
reset -> line high, ready 0, done 0, state idle
reset edge'inde BYTE_FIRE yok
reset active byte için fake done üretmez
illegal state -> severity failure + local reset-equivalent cleanup
illegal state -> no done/fatal/reset-request pulse
```

[Registered completion ve gözlenmesi](#registered-completion-ve-gözlenmesi), [Senkron reset](#senkron-reset) ve [Illegal-state fallback](#illegal-state-fallback) bölümlerine dayanan geçerli bit sınırı kuralları, aktif byte reset veya fallback ile kesilmediğinde geçerlidir; reset veya fallback sırasında hattın idle'a çekilmesi bu kuralların istisnasıdır.

### İlerleme, reset ve diagnostic yasakları

Hiç ready vermeyen veya done üretmeyen bir durum yerel timeout ile maskelenmez; bir zamanlayıcının dolması kabul edilmiş byte'ın sahipliğini silemez. Asenkron reset ve ham resetin dış çıkışlara combinational bağlanması yasaktır. Driver içinde yerel fatal-hold, otomatik reset ağı ve sticky diagnostic sayaç kullanılmaz.

## Zamanlama ve fiziksel kısıtlar

### Fiziksel terminal süresi ve gözlem sınırı

Production 8N1 fiziksel terminal süresi:

```text
ceil(20 * 100_000_000 / 1_843_200) = 1086 clock
```

Kabul edilmiş byte için ideal fiziksel terminal sınırı:

```text
L_TX_PHYSICAL_TERMINAL(format) =
    ceil(
        G_CLK_FREQUENCY_HZ * C_FRAME_HALF_BITS(format)
        / (2 * G_UART_BAUD_RATE)
    )
```

Sınır, bağlı baud, parity ve stop generic'leriyle hesaplanır. Driver RTL'i taşabilecek doğrudan integer çarpımı kullanmaz; dış bileşim elaboration ve doğrulama sınırını taşma korumalı oran hesabıyla bulur.

Aynı clock domain'indeki doğrudan tüketicinin gözlem sınırı:

```text
physical terminal cycles
+ 1 clock registered feedback observation
```

### Sürekli byte kabulü ve bileşim

`VALID` önceden 1 tutulduğunda en erken sonraki kabul ve START LOW:

```text
physical terminal edge + 1 system clock
```

Yalnız Driver'a ait start-to-start üst sınırı:

```text
L_TX_NEXT_FIRE_MAX =
    L_TX_PHYSICAL_TERMINAL + 1
```

Bu yerel sınır upstream holding ve yükleme boşluklarını içermez. Dış bileşim, uçtan uca paket sınırı için Driver'ın fiziksel karakter ve sonraki kabul katkılarına upstream üretim ve okuma gecikmelerini ekler.

| Production bağlantısı | Değer veya koşul |
|---|---|
| Paketin fiziksel karakter maliyeti | Fractional accumulator her byte başında yeniden fazlandığından byte sayısı × 1086 clock'tur; paketin tamamına tek ceil uygulanarak daha kısa süre varsayılmaz. |
| [Scheduler W bütçesi](scheduler.md#uart-w-bütçesi) | Parser ve PSB sonraki byte hazırlığını karakter süresi içinde bitiriyorsa 1087 clock'luk byte slotu (bir UART byte'ının hat süresi) kullanılabilir. |
| Yerel slota dahil olmayan işler | İlk byte başlangıcı, reverse-map taraması, paket temizliği ve paket terminali gözlemi |

Süreler hesaplanmış değerlerdir, RTL veya kart ölçümü değildir. Driver'a paket veya bütçe portu eklenmez.

### Fiziksel çıkış ve XDC

| Öğe | Sözleşme |
|---|---|
| `i_CLK` | Tek gerçek clock'tur. Top-level XDC primary clock constraint'ini sağlar; iç register'lar normal system clock timing analizine tabidir. |
| `s_HALF_BIT_FIRE` | NCO enable olayıdır. Bunun için `create_clock`, generated-clock veya gated-clock constraint yazılmaz ve ayrı fiziksel clock tanımlanmaz. |
| İç NCO yolları | False-path yapılmaz. |
| `o_UART_TX` | Aynı clock domain'inde register'dan çıkar; asenkron giriş CDC zinciri gerekmez. Pin location ve `IOSTANDARD` karta göre bağlanır; output register'dan package pin'e giden yol constraint alır. |
| Dış alıcı | UART'ı asenkron örnekler; senkron source-synchronous data-clock ilişkisi yoktur. Kart düzeyi output delay ve max-delay kısıtları platform constraint standardına uyar. RTL'e baud clock portu eklenmez. |
| `r_UART_TX` | Output FF'i IOB register'a yerleştirilebilir; işlev değişmez. Kesin attribute ve cihaz bağlaması build akışının kararıdır. |

### Timing ve kaynak kabulü

| Öğe | Koşul |
|---|---|
| Hedef | 100 MHz |
| Production yarım-bit olay hızı | Ortalama 1.8432 MHz |
| Akış | Giriş backpressure desteklenir; throughput çıkış hattı hızıyla sınırlıdır. |
| Kullanılmayan kaynaklar | FIFO, BRAM, LUTRAM, DSP, çalışma anı çarpıcı ve bölücü, CDC synchronizer |

Olası critical path'ler:

```text
baud accumulator compare -> add/sub accumulator register
state/phase/bit-index compare -> UART_TX/state register
8-bit XOR reduction + parity-mode select -> captured parity register
stop-index compare -> done/ready/state register
```

Parity XOR yalnız `BYTE_FIRE` yakalama yolundadır.

Kabul ölçütleri:

```text
WNS >= 0 ns
TNS = 0 ns
WHS >= 0 ns
Unconstrained endpoint = 0
Combinational loop = 0
Latch = 0
Multiple-driven net = 0
Generated/gated clock = 0
BRAM = 0
LUTRAM = 0
DSP = 0
```

### Yapılandırma assertion'ları

```text
C_HALF_BIT_FACTOR = 2
G_UART_BAUD_RATE <= integer'high / 2
C_HALF_BIT_RATE_HZ = 2 * G_UART_BAUD_RATE
C_HALF_BIT_RATE_HZ <= G_CLK_FREQUENCY_HZ
C_PARITY_HALF_BITS in {0,2}
C_STOP_HALF_BITS in {2,3,4}
C_FRAME_HALF_BITS in {20,21,22,23,24}
```

Production yapılandırması:

```text
100 MHz / 921600 / PARITY_NONE / STOP_BITS_1
C_FRAME_HALF_BITS = 20
```

### Yapısal değişmezler

```text
Synthesizable variable = 0
Shared variable = 0
Combinational next-state process = 0
Clocked control process = 1
Input-to-output combinational bypass = 0
FIFO/RAM/DSP = 0
Generated/gated clock = 0
```

## Doğrulama

Birim kabul ve test maddeleri implementasyon kontrolü olarak uygulanır; ayrı doğrulama altyapısı gerekmez.

### Doğrulama yöntemi

Self-checking bir VHDL-2008 testbench kullanılır. Scoreboard, UART dalga biçimini, zamanlamayı ve sahipliği implementasyonun state adlarından bağımsız olarak denetler.

| Koşul | Uygulama ve kabul |
|---|---|
| Negatif yapılandırma | `severity failure` bekleyen koşumlar ayrı testlerdir. |
| Illegal-state temizliği | Simülasyon koşumu değildir; incelemeyle doğrulanır. |
| Zorlanmış state ve SEU | Standart enum üzerinde taşınabilir bir zorlanmış state testi ve kesin SEU dayanımı kabul ölçütü değildir. |
| Assertion | Testin geçmesi için assertion beklenen sebeple ve doğru sınırda görülmelidir. |
| Fallback koşumu | Simulator'ın durdurma politikası assertion'ı kaydedip koşuma devam eder; RTL assertion severity'si değiştirilmez. |

### Yapılandırma ve helper

| Kapsam | Doğrulama |
|---|---|
| Production | `100 MHz / 921600 / 8N1` elaboration |
| Negatif koşullar | `2*baud` çarpımında taşma; `2*baud > clock` |
| Sınır | `2*baud = clock` iken her aktif clock'ta yarım-bit olayı oluşur. |
| Format helper'ları | `parity_half_bits` ve `stop_half_bits` için üçer enum sonucu; frame yarım-bit matrisi `20,21,22,23,24` |
| Parity helper'ları | 256 byte'ın tamamında XOR indirgemesi ve EVEN/ODD parity'nin referansa eşitliği |

### Reset ve idle

| Koşul | Beklenen sonuç |
|---|---|
| Reset | `UART_TX=1`, `READY=0`, `DONE=0` |
| Resetin bırakılması | Ready ilk normal kenarda açılır. `VALID=0` iken idle korunur. `VALID=1` iken handshake, ready'nin görünür olduğu sonraki kenarda olur. |
| Uzun idle | Hat HIGH, accumulator sıfır, done sıfır |
| Idle'da giriş verisinin değişmesi | Hat ve saklanan bilgiler etkilenmez. |

### Handshake ve yakalama

| Kapsam | Doğrulama |
|---|---|
| Valid zamanı | Ready'den önce 1 olan `VALID` stall boyunca kararlı kalır; ready ile aynı çevrimde 1 olan `VALID` de denenir. |
| Kabul | `VALID=0`, `READY=1` iken veya ready olmadan `BYTE_FIRE` oluşmaz. Ready, valid'den bağımsız olarak 1 olabilir. |
| Yakalama | Veri yalnız `BYTE_FIRE` kenarında yakalanır. Meşgulken giriş verisinin değişmesi mevcut frame'i etkilemez. |
| Meşgul durum ve üretici | Meşgulken gelen `VALID` pulse'u ikinci kabul üretmez. Üreticinin `VALID` ve `DATA`'yı tutması, terminal sonrasında doğru kabulü sağlar. |
| Sahiplik | Her `BYTE_FIRE` için scoreboard'da tam bir sahiplik kaydı |

### Kesirli NCO

| Kapsam | Doğrulama |
|---|---|
| Production aralığı | Yalnız 54 veya 55 clock |
| Olay zamanı | Uzun dizide `n_k=ceil(k*FCLK/FHB)` eşitliği ve ilk yarım-bit olayının zamanı |
| Tam bit sınırı | Her sınır çift `k` olayındadır. |
| Kalan ve yeniden fazlama | START, DATA, PARITY ve STOP sınırlarında accumulator'deki kalan korunur. Accumulator her yeni `BYTE_FIRE`'da yeniden fazlanır ve idle'da sıfır kalır. |
| Yapı | Yarım-bit olayı bir enable'dır; clock değildir. |
| Yapılandırmalar | Aralarında asal olan ve olmayan clock ve baud çiftleri; `C_ACC_THRESHOLD=0` sınırı |

### Start ve data serileştirme

| Kapsam | Doğrulama |
|---|---|
| Start | Kabul kenarında LOW başlar ve tam iki yarım-bit olayı sürer. |
| Yönlendirilmiş dalga biçimi | `x"00"` ve `x"FF"` LSB-first; `x"55"`, `x"AA"`; `x"01"` için yalnız D0 HIGH; `x"80"` için yalnız D7 HIGH; `x"A5"` için açık bit sırası vektörü |
| Kapsamlı dalga biçimi | 256 byte'ın tamamı için dalga biçimi scoreboard'u |
| Data sınırları | Her bit tam iki yarım-bit olayı sürer. Bit index yalnız faz 2 sınırında ilerler. D7 tamamlanmadan parity veya stop başlamaz. |

### Parity

| Koşul | Doğrulama |
|---|---|
| `PARITY_NONE` | Parity state'i ve fiziksel parity süresi yoktur. |
| EVEN | Data'daki 1 sayısı çiftse parity 0, tekse 1 |
| ODD | Data'daki 1 sayısı çiftse parity 1, tekse 0 |
| Yakalama | Parity kabul edilen byte'a aittir ve sonraki çevrimdeki giriş değişiminden etkilenmez. Eski `r_BYTE_DATA` değeri için yönlendirilmiş test uygulanır. |
| Süre | Parity tam iki yarım-bit olayı sürer. Stop'un HIGH geçişi parity sonrasındaki tam sınırdadır. |

### Stop ve tamamlanma

| Kapsam | Doğrulama |
|---|---|
| Stop süresi | `STOP_BITS_1`: iki, `STOP_BITS_1_5`: üç, `STOP_BITS_2`: dört yarım-bit HIGH; ardından terminal |
| Ready ve done | Stop başlangıcında ve ara olaylarda 0, son olayda 1 |
| Pulse | `BYTE_DONE_P` tam bir clock sürer ve terminalden önce oluşmaz. Kabul edilen her byte için tam bir done vardır; idle'da tekrarlanan done yoktur. |
| Format matrisi | Dokuz parity ve stop generic kombinasyonunun her birinde terminal yarım-bit sıra numarası, o kombinasyonun `C_FRAME_HALF_BITS` değerine eşittir. |

### Aynı kenar ve arka arkaya karakterler

| Kapsam | Doğrulama |
|---|---|
| Önceki done + sonraki kabul | Önceki done pulse'unun çevriminde sonraki valid zaten 1'dir. Pulse'u bitiren kenarda `DONE + BYTE_FIRE`, yeni byte'ın yakalanması ve START LOW birlikte oluşur. Net tamamlanmamış byte sayısı birdir. |
| Yeni tamamlanma | Yeni byte'ın done pulse'u kendi terminalinden önce oluşmaz. |
| Sürekli akış | Uzun sürekli akışta sıra korunur. Önceden 1 tutulan sürekli `VALID` altında Driver kaynaklı karakter arası boşluk en fazla bir sistem clock'udur. Arka arkaya gönderim, dönüşümlü parity ve data desenleriyle doğrulanır. |
| Geç valid | Sonraki byte için `VALID` gelene kadar hat süresiz HIGH kalır. |
| Dağıtım | Bütün doğrudan tüketiciler aynı registered `DONE` pulse'unu ek gecikme, uzatma veya anlam dönüşümü olmadan görür. |

### Reset ve fallback enjeksiyonu

| Kapsam | Doğrulama |
|---|---|
| Reset konumları | `ST_IDLE`; `ST_START` faz 1 ve 2; `ST_DATA` bütün bit index ve faz çiftleri; `ST_PARITY` faz 1 ve 2; `ST_STOP` bütün stop indeksleri |
| Aktif reset | Hat HIGH, done yok, ready 0; reset sonrasında eski done, ready veya saklanan bilgi kalmaz. |
| Illegal FSM (simülasyon koşumu değildir; incelemeyle doğrulanır) | `when others` dalı beklenen `severity failure`'ı verir; ardından hat HIGH, ready ve done 0 olur. Sahte tamamlanma oluşmaz. |
| Yeniden çalışma | Ortak reset sonrasında normal yeni byte gönderimi |

### Rastgele referans model

| Kapsam | Doğrulama |
|---|---|
| Rastgele girdiler | Byte, giriş valid aralıkları, parity ve stop elaboration matrisi, reset enjeksiyonu ve geçerli clock ve baud çiftleri |
| Referans | Olay zamanı ve hat dalga biçimi eşitliği |
| Sahiplik | Reset ve fallback dışındaki aralıkta kabul sayısı = done sayısı + gönderilmekte olan byte |
| Uzun koşum | Byte kaybı, tekrarı veya sıra değişikliği yoktur. Hat geçişleri yalnız geçerli sınırlardadır. |

### `TX_PARSER` entegrasyonu

| Kapsam | Doğrulama |
|---|---|
| Akış | [TX_PARSER](tx_parser.md) header byte akışı Driver dalga biçiminde doğru sıradadır. |
| Stall | UART uzun süre meşgulken Parser `VALID` ve `DATA`'yı kararlı tutar. |
| Aynı kenar | Önceki `DONE` ile Parser'ın sonraki `UART_FIRE`'ı aynı kenardadır. |
| Son byte | [`TX_PARSER` in-flight durumu ve son byte](#tx_parser-in-flight-durumu-ve-son-byte) bölümündeki ilişki doğrulanır. |
| Yapı | Driver'da paket `LAST`, `CMD` veya `CRC` portu yoktur. `BYTE_DONE_P` doğrudan dağıtılır; ek pulse register'ı yoktur. |
| Reset | Parser ve Driver'ın ortak sahiplik temizliği |

### Sentez, timing ve yapı

| Kapsam | Kabul kontrolü |
|---|---|
| Process | Clocked process sayısı 1; sentezlenebilir variable, shared variable ve combinational sonraki durum process'i sayısı 0 |
| Clock | Üretilmiş veya kapılı clock sayısı 0 |
| Kaynak | FIFO, BRAM, LUTRAM ve DSP sayısı 0 |
| Mantık | Girişten çıkışa combinational bypass, latch, çoklu sürücü ve combinational döngü sayısı 0 |
| Timing | Kısıtlanmamış uç noktası 0; 100 MHz OOC timing kapanışı |
| Format | Dokuz parity ve stop generic kombinasyonunda elaboration ve sentez |
| Constraint | Production çıkış register'ından pine giden yolun constraint kontrolü; NCO iç yollarında false-path olmadığını doğrulayan constraint lint |
