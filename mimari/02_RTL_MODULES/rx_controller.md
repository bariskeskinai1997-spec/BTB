# RX_CONTROLLER — RTL Uygulama Sözleşmesi

`RX_CONTROLLER`, `RX_PARSER` içinde instance edilen ve fiziksel UART RX pininden parser çekirdeğine byte akışını taşıyan alt sistem sınırıdır: child `UART_RX_DRIVER` asenkron `i_UART_RX` pinini örnekler, doğru alınan her byte `G_RX_FIFO_DEPTH_BYTES` derinlikli FIFO'ya yazılır ve FIFO'dan senkron okunan byte bir byte'lık çıkış register'ından (holding) `o_RX_VALID`, `o_RX_DATA` ve `i_RX_READY` handshake'iyle parser'a verilir. FIFO doluyken gelen byte kaybolur ve `o_RX_FIFO_OVERFLOW_P` bir clock'luk pulse verir; parity veya framing hatalı karakter FIFO'ya yazılmaz ve `o_UART_PARITY_ERROR_P` veya `o_UART_FRAMING_ERROR_P` pulse'uyla bildirilir. Bütün mantık tek `i_CLK` domain'inde çalışır ve `i_RST_N` senkron active-low reset'tir.

## Amaç ve sistem konumu

| Alan | Değer |
|---|---|
| Entity | `RX_CONTROLLER` |
| RTL dosyası | `rx_controller.vhd` |
| RTL standardı | VHDL-2002 |
| Testbench standardı | VHDL-2008 |
| Clock domain | Tek sistem clock domain'i; fiziksel `i_UART_RX` asenkrondur |

```mermaid
flowchart TD
    PIN["Physical UART RX pin<br/>communication.i_UART_RX"] -->|"RX_PARSER.i_UART_RX"| DRV
    subgraph RXP["RX_PARSER"]
        subgraph RXC["RX_CONTROLLER"]
            DRV["UART_RX_DRIVER child"] --> F["RX FIFO"]
            F --> RM["Synchronous read manager"]
            RM --> H["Single-entry output holding"]
        end
        H --> P["RX_PARSER çekirdeği<br/>(local s_RX_VALID/READY/DATA)"]
    end
```

```text
physical UART pin -> RX_PARSER.i_UART_RX
    -> UART_RX_DRIVER
    -> RX FIFO
    -> pending synchronous read
    -> output holding register
    -> RX_PARSER çekirdeği
```

Bağlantılar [instance envanteri](communication.md#hiyerarşi-ve-instancelar) ve [child bağlantıları](communication.md#nested-child-bağlantıları) içinde tanımlanır.

Start bitinin örneklenmesi, fractional baud üretimi, oversampling, bit düzeyindeki state ve fiziksel `i_UART_RX` girişinin CDC senkronizasyonu [UART_RX_DRIVER](uart_rx_driver.md) child'ının (Controller içinde instance edilen alt entity) işidir. Controller'ın FIFO ve okuma yöneticisi state'i `i_CLK` domain'indedir; async FIFO kullanılmaz.

| Sınır | Controller'ın sağlamadığı işlevler |
|---|---|
| UART | TX; RTS/CTS veya başka donanım akış kontrolü; break'e özgü diagnostic |
| FIFO gözlemi | Doluluk ve high-watermark bilgisi; `EMPTY/FULL/COUNT`, pointer veya `RD_EN` çıkışı |
| Paket işleme | Paket `LAST`; başlık arama, `DIRECTION`, `CMD`, adres haritası, `OFFSET`, `LENGTH`, CRC, byte'lar arası timeout ve watchdog, normalize transaction üretimi ve paket düzeyinde recovery. Bunlar `RX_PARSER` sorumluluğudur |
| Paket politikası | Paket atma veya flush kararı; `windowed_mode`, epoch (Scheduler'ın 10 ms periyotlu duplicate sayacının periyodu) veya duplicate semantiği |
| Runtime kontrol | `enable`, `flush`, `clear_fifo` veya kaynak mux'ı |
| Hata state'i | Sticky error register'ı, sayaç, `FATAL` veya reset isteği ağı |

## Yapılandırma ve entity arayüzü

Bağlar [ortak package sözleşmesi](ortak_rtl_package_sozlesmesi.md) ve [top-level entegrasyon](communication.md) ile tanımlanır.

### Package bağımlılıkları

`COMM_PKG`, elaboration ve configuration type'larının sahibidir; bu enum'lar haberleşme protokolünde serialize edilmez.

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

Production bileşimi aşağıdaki `COMM_CONFIG_PKG` sabitlerini `RX_PARSER` generic'lerine bağlar:

```text
C_CLK_FREQUENCY_HZ
C_UART_RX_BAUD_RATE
C_UART_RX_PARITY_MODE
C_UART_RX_STOP_BITS
C_RX_FIFO_DEPTH_BYTES
C_RX_FIFO_RAM_STYLE
```

RX ve TX ortak bir UART sabiti kullanmaz. Parser timeout'u ve diğer modüllerin türetilmiş sabitleri Controller'ın package bağımlılığı değildir.

```text
COMM_PKG        -> generated COMM_ADDRESS_CONFIG_PKG temel sabitleri; COMM_CONFIG_PKG, REG_MAP_PKG ve COMM_ENGINE_PKG'den bağımsız
COMM_CONFIG_PKG -> COMM_PKG
```

Derleme sırası [ortak package sözleşmesinde](ortak_rtl_package_sozlesmesi.md#üretim-ve-bağımlılık-sırası) tanımlanır. Production bağları [u_rx_parser bağlantı referansı](communication.md#tam-bağlantı-referansı-ve-child-entity-sınırları) ve [canonical binding adları](communication.md#canonical-binding-adları) ile belirlenir.

### Generic'ler

```vhdl
generic (
    G_CLK_FREQUENCY_HZ   : positive;
    G_UART_BAUD_RATE      : positive;
    G_UART_PARITY_MODE    : t_uart_parity_mode := PARITY_NONE;
    G_UART_STOP_BITS      : t_uart_stop_bits    := STOP_BITS_1;

    G_RX_FIFO_DEPTH_BYTES : positive;
    G_FIFO_RAM_STYLE      : string := "auto"
);
```

| Generic | İşlev |
|---|---|
| `G_CLK_FREQUENCY_HZ` | Sistem clock frekansı |
| `G_UART_BAUD_RATE` | UART baud hızı |
| `G_UART_PARITY_MODE` | UART parity seçimi; parity'nin etkin olup olmadığı bu değerden türetilir |
| `G_UART_STOP_BITS` | UART stop süresi seçimi |
| `G_RX_FIFO_DEPTH_BYTES` | FIFO RAM'indeki byte konumu sayısı |
| `G_FIFO_RAM_STYLE` | FIFO RAM'inin `ram_style` seçimi |

Generic kısıtları:

```text
G_RX_FIFO_DEPTH_BYTES >= 1
G_RX_FIFO_DEPTH_BYTES power-of-two olmak zorunda değil
G_FIFO_RAM_STYLE yalnız "auto", "block", "distributed"
G_UART_BAUD_RATE <= integer'high / 16
16 * G_UART_BAUD_RATE <= G_CLK_FREQUENCY_HZ   -- child safe helper/assertion ile doğrular
UART data width sabit 8 bit
UART start bit sabit 1 bit
UART parity NONE/EVEN/ODD
UART stop süresi 1/1.5/2 bit
```

Aşağıdaki generic'ler yoktur:

```text
G_PARITY_ENABLE
G_UART_DATA_BITS
G_UART_OVERSAMPLE
G_RX_FIFO_HIGH_WATERMARK
```

Parent `RX_PARSER` generic'leri [child bağlantıları](communication.md#nested-child-bağlantıları) üzerinden şöyle bağlar:

```text
G_CLK_FREQUENCY_HZ    => G_CLK_FREQUENCY_HZ
G_UART_BAUD_RATE       => G_UART_BAUD_RATE
G_UART_PARITY_MODE     => G_UART_PARITY_MODE
G_UART_STOP_BITS       => G_UART_STOP_BITS
G_RX_FIFO_DEPTH_BYTES  => G_RX_FIFO_DEPTH_BYTES
G_FIFO_RAM_STYLE       => G_FIFO_RAM_STYLE
```

### Entity

```vhdl
entity RX_CONTROLLER is
    generic (
        G_CLK_FREQUENCY_HZ   : positive;
        G_UART_BAUD_RATE      : positive;
        G_UART_PARITY_MODE    : t_uart_parity_mode := PARITY_NONE;
        G_UART_STOP_BITS      : t_uart_stop_bits    := STOP_BITS_1;

        G_RX_FIFO_DEPTH_BYTES : positive;
        G_FIFO_RAM_STYLE      : string := "auto"
    );
    port (
        i_CLK   : in std_logic;
        i_RST_N : in std_logic;

        -- Physical asynchronous UART RX pin
        i_UART_RX : in std_logic;

        -- RX_CONTROLLER -> RX_PARSER
        o_RX_VALID : out std_logic;
        i_RX_READY : in  std_logic;
        o_RX_DATA  : out std_logic_vector(7 downto 0);

        -- RX subsystem diagnostics
        o_UART_PARITY_ERROR_P  : out std_logic;
        o_UART_FRAMING_ERROR_P : out std_logic;
        o_RX_FIFO_OVERFLOW_P   : out std_logic
    );
end entity RX_CONTROLLER;
```

| Port | İşlev |
|---|---|
| `i_CLK` | Sistem clock'u |
| `i_RST_N` | Senkron active-low reset |
| `i_UART_RX` | Fiziksel asenkron UART RX pini |
| `o_RX_VALID` | Parser'a sunulan byte'ın geçerli olduğunu gösterir |
| `i_RX_READY` | Parser'ın byte'ı kabul etmeye hazır olduğunu gösterir |
| `o_RX_DATA` | Parser'a sunulan 8-bit byte |
| `o_UART_PARITY_ERROR_P` | UART parity hatası pulse'u |
| `o_UART_FRAMING_ERROR_P` | UART framing hatası pulse'u |
| `o_RX_FIFO_OVERFLOW_P` | FIFO taşma pulse'u |

Aşağıdaki portlar yoktur:

```text
o_UART_READY
o_RX_LAST
o_FIFO_EMPTY
o_FIFO_FULL
o_FIFO_COUNT
o_FIFO_OCCUPANCY
o_HIGH_WATERMARK
o_WR_PTR / o_RD_PTR
o_FIFO_RD_PENDING
i_FLUSH / i_CLEAR_FIFO / i_RX_ENABLE
o_ERROR_VALID / o_ERROR_CODE
o_FATAL
```

## UART_RX_DRIVER child'ı

Controller tek bir child instance içerir:

```vhdl
entity UART_RX_DRIVER is
    generic (
        G_CLK_FREQUENCY_HZ : positive;
        G_UART_BAUD_RATE    : positive;
        G_PARITY_MODE       : t_uart_parity_mode := PARITY_NONE;
        G_STOP_BITS         : t_uart_stop_bits    := STOP_BITS_1
    );
    port (
        i_CLK   : in std_logic;
        i_RST_N : in std_logic;

        i_UART_RX : in std_logic;

        o_BYTE_VALID_P    : out std_logic;
        o_BYTE_DATA       : out std_logic_vector(7 downto 0);
        o_PARITY_ERROR_P  : out std_logic;
        o_FRAMING_ERROR_P : out std_logic
    );
end entity UART_RX_DRIVER;
```

Generic ve clock/reset bağları:

```text
UART_RX_DRIVER.G_CLK_FREQUENCY_HZ = RX_CONTROLLER.G_CLK_FREQUENCY_HZ
UART_RX_DRIVER.G_UART_BAUD_RATE    = RX_CONTROLLER.G_UART_BAUD_RATE
UART_RX_DRIVER.G_PARITY_MODE       = RX_CONTROLLER.G_UART_PARITY_MODE
UART_RX_DRIVER.G_STOP_BITS         = RX_CONTROLLER.G_UART_STOP_BITS
```

```text
UART_RX_DRIVER.i_CLK   = RX_CONTROLLER.i_CLK
UART_RX_DRIVER.i_RST_N = RX_CONTROLLER.i_RST_N
```

| Child portu | Sözleşme |
|---|---|
| `o_BYTE_VALID_P` | Registered, active-high, tam bir clock süren pulse |
| `o_BYTE_DATA` | Yalnız `o_BYTE_VALID_P='1'` iken anlamlı |
| `o_PARITY_ERROR_P` | Registered, active-high, tam bir clock süren pulse; `PARITY_NONE` modunda inactive |
| `o_FRAMING_ERROR_P` | Registered, active-high, tam bir clock süren pulse |

`PARITY_NONE` modunda child parity biti beklemez. Aynı karakterin parity ve framing hataları aynı çevrimde pulse verebilir. Byte-valid pulse'u ile hata pulse'ları birbirini dışlar:

```text
o_BYTE_VALID_P = 1
    -> o_PARITY_ERROR_P = 0
    -> o_FRAMING_ERROR_P = 0

(o_PARITY_ERROR_P = 1 OR o_FRAMING_ERROR_P = 1)
    -> o_BYTE_VALID_P = 0
```

`STOP_BITS_1`, `STOP_BITS_1_5` ve `STOP_BITS_2` için stop örneklemesini [child driver](uart_rx_driver.md) yapar; Controller yalnız child'ın karakter sonunda verdiği byte-valid veya hata pulse'unu kullanır. Driver'ın byte arayüzünde `READY` girişi yoktur ve eklenmez. Parity, ayrı bir enable generic'i ile bir type generic'inin kombinasyonuyla seçilmez. Controller'da data-bit sayısı generic'i bulunmaz. Driver Controller dışına taşınarak diagnostic pulse'ları için bypass kurulmaz.

## FIFO belleği, pointer ve count

```vhdl
type t_rx_fifo_mem is array (
    0 to G_RX_FIFO_DEPTH_BYTES-1
) of std_logic_vector(7 downto 0);

signal r_RX_FIFO_MEM : t_rx_fifo_mem;
```

| Özellik | Değer |
|---|---|
| Organizasyon | Tek mantıksal 8-bit bellek |
| Derinlik | `G_RX_FIFO_DEPTH_BYTES` |
| Yazma portu | Tek; child'ın geçerli byte'ı yazılır |
| Okuma portu | Tek; senkron |
| Aynı clock'ta | Bir yazma ve bir okuma desteklenir |
| Aynı adres bağımlılığı | Yok |
| RAM reseti | Yok |

```vhdl
attribute ram_style : string;
attribute ram_style of r_RX_FIFO_MEM : signal is G_FIFO_RAM_STYLE;
```

Yasal style değerleri:

```text
"auto"
"block"
"distributed"
```

Başka bir string verilirse statik elaboration assertion'ı `severity failure` üretir.

```vhdl
signal r_WR_PTR : natural range 0 to G_RX_FIFO_DEPTH_BYTES-1;
signal r_RD_PTR : natural range 0 to G_RX_FIFO_DEPTH_BYTES-1;
signal r_FIFO_COUNT : natural range 0 to G_RX_FIFO_DEPTH_BYTES;
```

```vhdl
signal s_FIFO_EMPTY : boolean;
signal s_FIFO_FULL  : boolean;

s_FIFO_EMPTY <= (r_FIFO_COUNT = 0);
s_FIFO_FULL  <= (r_FIFO_COUNT = G_RX_FIFO_DEPTH_BYTES);
```

| Sinyal | İşlev |
|---|---|
| `r_WR_PTR` | FIFO yazma pointer'ı |
| `r_RD_PTR` | FIFO okuma pointer'ı |
| `r_FIFO_COUNT` | FIFO'da tutulan byte sayısı; okuması başlatılan byte FIFO'dan çıkmış sayılır |
| `s_FIFO_EMPTY` | FIFO boş koşulu |
| `s_FIFO_FULL` | FIFO dolu koşulu |

Pointer ilerletilirken sarma açık karşılaştırmayla yapılır; doğal binary taşma kullanılmaz:

```text
if pointer = G_RX_FIFO_DEPTH_BYTES-1 then
    next_pointer = 0
else
    next_pointer = pointer + 1
end if
```

`G_RX_FIFO_DEPTH_BYTES=1` için `0 to 0` pointer aralığı yasaldır; ilerletmede pointer `0` kalır.

Clock'lu `P_RAM` process'i RAM dizisinin ve `r_FIFO_RD_DATA` register'ının tek sürücüsüdür; ikisi de resetlenmez:

```vhdl
if rising_edge(i_CLK) then
    if i_RST_N = '1' then
        if s_UART_PUSH then
            r_RX_FIFO_MEM(r_WR_PTR) <= s_UART_BYTE_DATA;
        end if;

        if s_FIFO_RD_ISSUE then
            r_FIFO_RD_DATA <= r_RX_FIFO_MEM(r_RD_PTR);
        end if;
    end if;
end if;
```

## FIFO yazma yolu ve taşma

Clock kenarından önce FIFO dolu değilse ve child `BYTE_VALID_P=1` veriyorsa (`s_UART_PUSH`), kenarda şunlar olur:

```text
r_RX_FIFO_MEM(old r_WR_PTR) <- s_UART_BYTE_DATA
r_WR_PTR                    <- next
r_FIFO_COUNT                <- +1, aynı edge read yoksa
```

Dolu FIFO'ya byte gelmesi koşulu ve sonucu:

```text
r_FIFO_COUNT = G_RX_FIFO_DEPTH_BYTES
AND s_UART_BYTE_VALID_P = 1
```

```text
RAM write yok
WR_PTR hold
byte kaybolur
o_RX_FIFO_OVERFLOW_P = 1 clock
```

Aynı çevrimde boşalacak FIFO konumunun önceden yeniden kullanılması yasaktır. Dolu FIFO'ya byte geldiği kenarda okuma da başlatılıyorsa sonuç şudur:

```text
pre-edge FULL
+ valid UART byte
+ s_FIFO_RD_ISSUE=true
```

```text
s_UART_PUSH           = false
s_FIFO_RD_ISSUE       = true
s_FIFO_OVERFLOW_EVENT = true
post-edge count    = G_RX_FIFO_DEPTH_BYTES - 1
WR_PTR              hold
RD_PTR              advance
```

Kenar öncesinde FIFO boşken gelen geçerli byte yalnız FIFO'ya yazılır; okuması en erken sonraki normal clock kenarında başlar. Aynı kenarda okuma başlatılmaz ve byte holding'e bypass edilmez; UART byte'ından holding'e doğrudan combinational yol yoktur.

Taşma FIFO'yu ve holding'i boşaltmaz, bekleyen okumayı iptal etmez, parser'a reset veya atma isteği üretmez, child driver'ı durdurmaz ve paket sınırı yorumlamaz. `o_RX_FIFO_OVERFLOW_P` kaybı anında bildirir; kaybın parser ve protokol üzerindeki etkisi byte'ın akıştaki konumuna bağlıdır ve Controller bunu belirlemez.

## Okuma yöneticisi ve çıkış holding'i

Çıkış holding'i, FIFO'dan okunan byte'ı parser alana kadar tutan bir byte'lık register katmanıdır.

```vhdl
signal r_RX_OUT_VALID : std_logic;
signal r_RX_OUT_DATA  : std_logic_vector(7 downto 0);
```

```vhdl
signal r_FIFO_RD_PENDING : std_logic;
signal r_FIFO_RD_DATA    : std_logic_vector(7 downto 0);
```

| Register | İşlev |
|---|---|
| `r_RX_OUT_VALID` | Tek byte'lık çıkış holding'inin geçerli bayrağı |
| `r_RX_OUT_DATA` | Parser'a sunulan byte |
| `r_FIFO_RD_PENDING` | Başlatılmış, henüz tamamlanmamış tek senkron okumanın bayrağı |
| `r_FIFO_RD_DATA` | Senkron RAM okumasının veri register'ı |

| Aşama | Koşul ve sonuç |
|---|---|
| Okuma başlatma | `s_FIFO_RD_ISSUE=true` olan clock kenarında byte FIFO'dan çıkar; holding verisi henüz geçerli değildir |
| Okuma tamamlama | Sonraki kenarda, kenar öncesi `r_FIFO_RD_PENDING=1` ise veri holding'e alınır |
| Parser tüketmesi | `s_PARSER_FIRE=true` olan kenarda holding'deki byte parser'a geçer |

Okuma başlatmada:

```text
RAM read address       = old r_RD_PTR
r_RD_PTR               = next
r_FIFO_COUNT           = -1, aynı edge push yoksa
r_FIFO_RD_PENDING      = 1
```

Okuma tamamlamada:

```text
r_RX_OUT_DATA          <= r_FIFO_RD_DATA
r_RX_OUT_VALID         <= 1
r_FIFO_RD_PENDING      <= 0
```

Parser tüketmesinde:

```text
r_RX_OUT_VALID <= 0
r_RX_OUT_DATA  hold
```

Tüketme kenarında FIFO boş değilse aynı kenarda sıradaki byte'ın okuması başlatılabilir.

Kapasite bağıntıları:

```text
FIFO storage             = G_RX_FIFO_DEPTH_BYTES byte
Output holding capacity  = 1 byte
Pending read              = ownership context; ek FIFO slotu değildir
```

Bekleyen okuma ile geçerli holding, tek mantıksal çıkış konumunun birbirini dışlayan iki fazıdır:

```text
r_FIFO_RD_PENDING = 1 -> r_RX_OUT_VALID = 0
egress ownership = pending-read OR valid-holding
r_FIFO_COUNT + pending_bit + holding_valid_bit <= G_RX_FIFO_DEPTH_BYTES + 1
```

Yapısal dışlamalar:

```text
r_FIFO_RD_PENDING = 1
    -> r_RX_OUT_VALID = 0

s_FIFO_RD_COMPLETE -> not s_PARSER_FIRE
s_FIFO_RD_COMPLETE -> not s_FIFO_RD_ISSUE
```

Aynı kenarda birlikte yürütülebilen olaylar:

```text
s_PARSER_FIRE and s_FIFO_RD_ISSUE
```

## Parser VALID/READY/DATA arayüzü

Byte akışı FIFO'nun senkron okuma gecikmesini parser'dan gizler, çünkü çıkışlar doğrudan holding register'larından sürülür:

```vhdl
o_RX_VALID <= r_RX_OUT_VALID;
o_RX_DATA  <= r_RX_OUT_DATA;
```

```text
s_PARSER_FIRE = (r_RX_OUT_VALID = '1') and (i_RX_READY = '1')
```

| `o_RX_VALID` | `i_RX_READY` | Sonuç |
|---:|---:|---|
| 0 | 0 veya 1 | Geçerli byte sunulmaz |
| 1 | 0 | `o_RX_VALID` ve `o_RX_DATA` sabit kalır; byte holding'de bekler |
| 1 | 1 | Yükselen clock kenarında byte parser'a geçer |

`o_RX_DATA` yalnız `o_RX_VALID='1'` iken anlamlıdır; byte geçerliliğini yalnız `o_RX_VALID` gösterir. Ham FIFO durumu ve bekleyen okuma durumu arayüze verilmez. `o_RX_VALID`, `i_RX_READY` ile combinational olarak koşullanmaz ve FIFO okuma verisi doğrudan `o_RX_DATA`'ya bağlanmaz.

Dış çıkışların kaynakları:

```text
o_RX_VALID              <- r_RX_OUT_VALID
o_RX_DATA               <- r_RX_OUT_DATA
o_RX_FIFO_OVERFLOW_P    <- r_RX_FIFO_OVERFLOW_P
o_UART_PARITY_ERROR_P   <- child registered s_UART_PARITY_ERROR_P
o_UART_FRAMING_ERROR_P  <- child registered s_UART_FRAMING_ERROR_P
```

Parser `READY`'si ham FIFO okuma enable'ına bağlanmaz.

## Eşzamanlı olaylar ve count güncellemesi

Boolean olaylar, register ve girişlerin clock kenarı öncesi değerlerinden türetilir. `std_logic` child ve port sinyalleri açık karşılaştırmayla Boolean koşula çevrilir; aynı olayın iki temsili karıştırılmaz.

```vhdl
signal s_UART_PUSH           : boolean;
signal s_FIFO_OVERFLOW_EVENT : boolean;
signal s_PARSER_FIRE         : boolean;
signal s_FIFO_RD_COMPLETE    : boolean;
signal s_FIFO_RD_ISSUE       : boolean;

s_UART_PUSH <=
    (s_UART_BYTE_VALID_P = '1')
    and not s_FIFO_FULL;

s_FIFO_OVERFLOW_EVENT <=
    (s_UART_BYTE_VALID_P = '1')
    and s_FIFO_FULL;

s_PARSER_FIRE <=
    (r_RX_OUT_VALID = '1')
    and (i_RX_READY = '1');

s_FIFO_RD_COMPLETE <=
    (r_FIFO_RD_PENDING = '1');

s_FIFO_RD_ISSUE <=
    (r_FIFO_COUNT > 0)
    and (r_FIFO_RD_PENDING = '0')
    and (
        (r_RX_OUT_VALID = '0')
        or s_PARSER_FIRE
    );
```

```text
FIFO
  -- s_FIFO_RD_ISSUE -->
PENDING READ
  -- s_FIFO_RD_COMPLETE -->
OUTPUT HOLDING
  -- s_PARSER_FIRE -->
RX_PARSER
```

UART yazması, FIFO okuma başlatma, okuma tamamlama ve parser tüketmesi bağımsız `i_CLK` olaylarıdır; tek bir global `elsif` zinciriyle birbirini bastırmaz. Taşma da okuma ve parser olaylarını bastırmaz.

| `s_UART_PUSH` | `s_FIFO_RD_ISSUE` | Count |
|---:|---:|---|
| 0 | 0 | Değişmez |
| 1 | 0 | `+1` |
| 0 | 1 | `-1` |
| 1 | 1 | Değişmez |

Yasal kombinasyon örnekleri:

```text
s_UART_PUSH + s_FIFO_RD_ISSUE
s_UART_PUSH + s_FIFO_RD_COMPLETE
s_UART_PUSH + s_PARSER_FIRE
s_UART_PUSH + s_PARSER_FIRE + s_FIFO_RD_ISSUE
s_FIFO_OVERFLOW_EVENT + s_FIFO_RD_ISSUE
```

Aynı kenarda hem yazma hem okuma başlatılırsa şu koşullar sağlanır:

```text
s_UART_PUSH and s_FIFO_RD_ISSUE
    -> pre-edge FIFO non-full
    -> old r_WR_PTR /= old r_RD_PTR
```

Boş FIFO'da bypass yasağı ve dolu FIFO'da konumun önceden yeniden kullanılması yasağı sayesinde normal çalışmada aynı adrese eşzamanlı yazma ve okuma olmaz; bu yüzden tasarım RAM primitive'inin aynı adres moduna bağımlı değildir.

## Diagnostic pulse'ları

```text
o_UART_PARITY_ERROR_P
o_UART_FRAMING_ERROR_P
o_RX_FIFO_OVERFLOW_P
```

| Pulse | Anlam |
|---|---|
| `PARITY_ERROR` | Yapılandırılmış parity kontrolü başarısız; karakter FIFO'ya girmez |
| `FRAMING_ERROR` | Yapılandırılmış stop süresi veya framing doğrulaması başarısız; karakter FIFO'ya girmez |
| `RX_FIFO_OVERFLOW` | Fiziksel olarak geçerli bir karakter geldi ve FIFO clock kenarı öncesinde doluydu |

| Ortak özellik | Değer |
|---|---|
| Polarite | Active-high |
| Kaynak | Registered |
| Süre | Tam bir clock |
| Sticky davranış | Yok |
| Backpressure | Yok |
| Controller içi sayaç | Yok |

Diagnostic pulse'ları ortak bir error hattında OR'lanmaz. Parity ve framing pulse'ları child'ın registered çıkışlarıdır: Controller onları yeniden register etmez, hierarchy alias'ı ile dışarı verir ve gecikme eklemez.

Sistem diagnostic eşlemesi:

```text
o_UART_PARITY_ERROR_P  -> event index 0 / counter 0x0300 / ERROR_STATUS.RX_LINK_ERROR
o_UART_FRAMING_ERROR_P -> event index 1 / counter 0x0304 / ERROR_STATUS.RX_LINK_ERROR
o_RX_FIFO_OVERFLOW_P   -> event index 2 / counter 0x0308 / ERROR_STATUS.RX_LINK_ERROR
```

Hatalı karakterin etkisi:

```text
parity_error OR framing_error
    -> byte_valid = 0
    -> FIFO push yok
    -> o_RX_FIFO_OVERFLOW_P aynı karakter nedeniyle oluşmaz
```

Bit eşleme, sticky status, sayaç, snapshot (LIVE sayaçların kopyası) ve host tarafından temizleme politikası Controller kapsamı dışındadır.

## Process yapısı ve yasaklanan uygulamalar

Senkron active-low resetli `P_CONTROL` process'i aşağıdaki control register'larının tek sürücüsüdür:

```text
r_WR_PTR
r_RD_PTR
r_FIFO_COUNT
r_FIFO_RD_PENDING
r_RX_OUT_VALID
r_RX_OUT_DATA
r_RX_FIFO_OVERFLOW_P
```

Sentezlenebilir Controller RTL'sinde `variable`, `shared variable` veya ayrı bir combinational sonraki durum process'i bulunmaz. İstisna: state tutmayan pure helper function, `variable` yasağını ihlal etmeden pointer sarmasını açık karşılaştırmayla yapabilir.

| Yasaklanan uygulama | Kısıt |
|---|---|
| Çoklu sürücü | Aynı port hem process hem concurrent atama ile sürülmez |
| Byte bypass | Child byte'ı FIFO ve holding atlanarak parser'a verilmez |
| Combinational reset çıkışı | Ham `i_RST_N` hiçbir dış çıkışa combinational olarak bağlanmaz |

Controller'a `i_FLUSH`, lifecycle enable, sticky fatal, ortak error record'u, flush arayüzü veya paket anlamı eklenmez. Aşağıdakilerden herhangi biri mimari değişiklik sayılır:

- FIFO bypass'ı,
- dolu FIFO'da aynı çevrimdeki okumaya güvenilerek slotun öngörüyle yeniden kullanılması (predictive full reuse),
- doluluk veya flow-control portu,
- paket anlamı eklenmesi,
- child diagnostic'lerinin Controller dışına taşınması.

## Modül geneli reset ve fallback

```vhdl
if rising_edge(i_CLK) then
    if i_RST_N = '0' then
        -- synchronous control reset
    else
        -- normal operation
    end if;
end if;
```

Control reset değerleri:

```text
r_WR_PTR               = 0
r_RD_PTR               = 0
r_FIFO_COUNT           = 0
r_FIFO_RD_PENDING      = 0
r_RX_OUT_VALID         = 0
r_RX_OUT_DATA          = 0
r_RX_FIFO_OVERFLOW_P   = 0
```

Reset aktif olduğu clock kenarında `P_RAM` RAM yazma ve okuma enable'larını bastırır; RAM içeriği ve `r_FIFO_RD_DATA` resetlenmez. Count, pointer, bekleyen okuma ve valid reseti bu eski içeriği görünmez kılar, böylece parser'a resetten önceki bir byte verilmez.

Child, reset kenarında byte-valid, parity ve framing pulse'larını inactive yapar; child'ın Controller'dan ayrı bir reset veya flush yaşam döngüsü yoktur.

Global reset bileşimi [genel sistem mimarisine](../00_GENEL_MIMARI/haberlesme_sistemi_genel_mimarisi.md) aittir. Controller'da ayrı `r_RESET_HOLD`, reset isteği veya fatal ağı yoktur.

Controller'da açık veya enum tipli FSM ve `when others` fallback'i (geçersiz duruma düşüldüğünde uygulanan reset eşdeğeri temizleme) yoktur. Child'ın geçersiz FSM durumundaki davranışı [UART_RX_DRIVER sözleşmesine](uart_rx_driver.md) aittir.

## Zamanlama ve fiziksel kısıtlar

| Özellik | Değer |
|---|---|
| Production hedef frekans | 100 MHz |
| Production UART | 921600 baud, 8N1 (`PARITY_NONE`, `STOP_BITS_1`) |
| UART format ailesi | 8 data bit; parity NONE, EVEN veya ODD; stop 1, 1.5 veya 2 bit |
| Okuma yolu etkin throughput'u | FIFO sürekli boş değil ve parser sürekli hazırken iki clock'ta bir byte |

FIFO'nun boşalması veya parser stall'ı okuma yolu throughput'unu düşürür.

[UART_RX_DRIVER](uart_rx_driver.md)'a değiştirilmeden geçirilen UART generic'leri:

```text
G_CLK_FREQUENCY_HZ
G_UART_BAUD_RATE
G_UART_PARITY_MODE
G_UART_STOP_BITS
```

Frame biti ve yarım bit hesabı child driver'a aittir. Controller parser'ın byte'lar arası timeout hesabını yapmaz ve bunun için port, state, sayaç veya helper içermez; UART formatı ile parser timeout yapılandırmasını sistem bileşimi uyumlu seçer.

Production FIFO derinliğini sistem bileşimi belirler:

```text
configured_byte_rate =
    G_UART_BAUD_RATE / configured_uart_frame_bits

required_fifo_bytes >=
    ceil(configured_byte_rate * targeted_backpressure_time)
    + engineering_margin
```

Bu denklem yalnız bileşim düzeyinde boyutlandırma içindir: `configured_uart_frame_bits` parity ve stop formatından sistem düzeyinde hesaplanır ve Controller datapath'ına girmez. Downstream stall teorik olarak sınırsız olduğundan sonlu derinlik taşmanın hiç olmayacağını garanti etmez.

| Bileşim sabiti veya hedefi | Seçim ve kabul koşulu |
|---|---|
| `C_RX_FIFO_DEPTH_BYTES` | Hedeflenen stall veya burst süresine göre seçilir; kesin derinlik Controller RTL'sinin kararı değildir. Production değeri [COMM_CONFIG_PKG kaynak tanımında](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) 1024 byte'tır. |
| `C_RX_FIFO_RAM_STYLE` | Derinlik, kaynak ve timing sonuçlarına göre desteklenen üç değerden birine bağlanır. Production değeri [COMM_CONFIG_PKG tanımında](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) `"block"`tur. `"block"` veya `"distributed"` seçildiğinde OOC raporu eşlemeyi doğrular; `"auto"` seçildiğinde gerçekleşen primitive türü OOC kabul raporuna yazılır ve production kabul ölçütü olur. |
| Production boyutlandırma hedefi | 921600 baud 8N1 için 92160 byte/s, 10 ms backpressure ve 102 byte pay seçilmiştir. Bileşim hesabı `ceil(92160×0.010)+102=1024` byte'tır. Bu hedef sınırsız downstream stall garantisi veya Scheduler rezerv koşulu değildir. |

Controller bileşim sabitini değiştirmez ve derinlik eşiğine göre BRAM veya LUTRAM seçimini hard-code etmez.

## Doğrulama

Controller için ayrı bir doğrulama altyapısı gerekmez. Assertion'lar Controller'ın aralık ve kontrol bütünlüğünü doğrular.

### Assertion'lar ve değişmezler

#### Generic ve style

```text
G_RX_FIFO_DEPTH_BYTES >= 1
G_FIFO_RAM_STYLE in {"auto", "block", "distributed"}
G_UART_BAUD_RATE <= integer'high / 16
child C_SAMPLE_RATE_HZ = 16*G_UART_BAUD_RATE <= G_CLK_FREQUENCY_HZ
```

#### Count ve pointer

```text
0 <= r_FIFO_COUNT <= G_RX_FIFO_DEPTH_BYTES
0 <= r_WR_PTR < G_RX_FIFO_DEPTH_BYTES
0 <= r_RD_PTR < G_RX_FIFO_DEPTH_BYTES
WR_PTR yalnız accepted s_UART_PUSH ile ilerler
RD_PTR yalnız s_FIFO_RD_ISSUE ile ilerler
explicit DEPTH-1 -> 0 wrap
```

#### Push ve okuma

```text
s_UART_PUSH -> pre-edge FIFO non-full
s_FIFO_RD_ISSUE -> pre-edge r_FIFO_COUNT > 0
s_UART_PUSH and s_FIFO_RD_ISSUE -> old WR_PTR /= old RD_PTR
pre-edge FIFO full and s_FIFO_RD_ISSUE and child BYTE_VALID_P -> not s_UART_PUSH and s_FIFO_OVERFLOW_EVENT
```

#### Pending ve holding

```text
r_FIFO_RD_PENDING = 1 -> r_RX_OUT_VALID = 0
s_FIFO_RD_COMPLETE -> not s_PARSER_FIRE
s_FIFO_RD_COMPLETE -> not s_FIFO_RD_ISSUE
VALID=1 AND READY=0 -> VALID remains 1 AND DATA stable
r_FIFO_COUNT + pending_bit + holding_valid_bit <= G_RX_FIFO_DEPTH_BYTES + 1
```

#### Child sözleşmesi

```text
BYTE_VALID_P -> NOT PARITY_ERROR_P AND NOT FRAMING_ERROR_P
(PARITY_ERROR_P OR FRAMING_ERROR_P) -> NOT BYTE_VALID_P
PARITY_NONE -> PARITY_ERROR_P daima 0
```

Parity ve framing hatası aynı çevrimde birlikte aktif olabildiğinden one-hot assertion yazılmaz.

#### Overflow

```text
FIFO_OVERFLOW_EVENT = child BYTE_VALID_P AND pre-edge FIFO_FULL
overflow -> RAM write yok
overflow -> WR_PTR hold
overflow -> holding/pending/read event'leri flush edilmez
error character -> FIFO overflow aynı karakter nedeniyle oluşmaz
```

#### Yapısal koşullar

```text
Synthesizable variable = 0
Shared variable = 0
Explicit Controller FSM = 0
Latch = 0
Multiple-driven net = 0
Combinational loop = 0
FIFO RAM reset logic = 0
Same-address functional read/write dependency = 0
```

### Self-checking VHDL-2008 testleri

Controller testleri child'ın dış sözleşmesini, FIFO ve okuma yöneticisi davranışını ve parser'a giden byte akışını doğrular. Bit düzeyindeki örnekleme [UART_RX_DRIVER birim testlerine](uart_rx_driver.md#doğrulama) aittir. Controller testbench'i sözleşmeye uygun bir test architecture'ı veya modeli kullanabilir.

Asgari testler:

1. Senkron reset ve resetten çıkış.
2. Tek geçerli UART karakterinin FIFO → pending → holding → parser yolundan aktarımı.
3. Çok byte'lık sıranın korunması.
4. Parser `READY=0` iken çıkışın kararlı kalması (stall) ve byte'ların FIFO'da birikmesi.
5. Holding boşken ve FIFO boş değilken okumanın başlatılması; bekleyen okumanın sonraki clock kenarında holding'e tamamlanması.
6. Holding `VALID=1` ve parser `READY=0` iken okumanın başlatılmaması. Aynı kenardaki `s_PARSER_FIRE` stall sayılmaz: diğer koşullar sağlanıyorsa okuma başlatılabilir.
7. Aynı kenarda `s_PARSER_FIRE` ile `s_FIFO_RD_ISSUE`.
8. `s_FIFO_RD_COMPLETE` ile `s_PARSER_FIRE`'ın ve `s_FIFO_RD_COMPLETE` ile `s_FIFO_RD_ISSUE`'nun aynı kenarda oluşmaması.
9. Dolu olmayan FIFO'da aynı kenarda UART push ve FIFO okuması olduğunda count'un değişmemesi.
10. Boş FIFO'ya UART byte'ı gelirken boş FIFO bypass'ı yapılmaması.
11. Dolu FIFO'ya geçerli byte geldiğinde byte'ın atılması ve bir clock'luk overflow pulse'u.
12. Dolu FIFO'da aynı kenarda okuma ve geçerli byte olduğunda overflow, okumanın korunması ve count'un `DEPTH-1` olması.
13. Overflow sonrasında FIFO sırasının korunması; holding, pending ve parser durumunun silinmemesi.
14. Parity hatalı ve framing hatalı karakterlerin FIFO'ya girmemesi.
15. Aynı karakterde parity ve framing hatası olduğunda iki pulse ve sıfır byte push.
16. `PARITY_NONE` modunda parity pulse'unun sürekli inactive kalması.
17. Stop generic'inin 1, 1.5 ve 2 değerleri için child'ın karakteri bitiren valid ve error pulse'larının bağlantısı.
18. Depth `1`, `2` ve ikinin kuvveti olmayan `3`, `5` için pointer wrap.
19. `"auto"`, `"block"` ve `"distributed"` style'larının fonksiyonel eşdeğerliği.
20. Bekleyen okuma varken, holding geçerliyken ve FIFO doluyken reset; bu üç durum ayrı ayrı sınanır.
21. UART error pulse'u ile ondan bağımsız parser tüketme olayının aynı kenarda ikisinin de işlenmesi.
22. Overflow ile FIFO okuma ve parser olaylarının aynı kenarda birbirinden bağımsız işlenmesi.
23. Rastgele geçerli karakter ve hata dizisi ile rastgele parser backpressure altında scoreboard testi.
24. Production entegrasyonu: 100 MHz, 921600 baud, `PARITY_NONE`, `STOP_BITS_1`.
25. Child'ın yapılandırma-negatif koşumlarında `16*baud` integer taşması ve `16*baud > clock` durumlarında simülasyonun ilgili driver assertion'ıyla durması.
26. Dört UART generic'inin child generic map'ine değiştirilmeden bağlandığının yapısal kontrolü.
27. Çıkışların tek sürücülü olduğunun ve alias olarak bağlandığının yapısal kontrolü.
28. RAM array'inde ve okuma verisi register'ında reset mantığı ile aynı adrese okuma-yazma bağımlılığı bulunmadığının kontrolü.

Byte sınırındaki entegrasyon testinde parity veya framing hatası nedeniyle reddedilen karakter için beklentiler:

| Arayüz olayı | Beklenen sonuç |
|---|---|
| `o_RX_VALID` | Reddedilen karakter için yükselmez. |
| Parser sınırındaki handshake | Reddedilen karakter için oluşmaz; FIFO'da önceden bulunan byte'ların aktarımı bu nedenle durmaz. |

Bundan sonraki paket düzeyindeki davranış Controller test kapsamı dışındadır.

### Timing ve synthesis kabulü

| Özellik | Kabul koşulu |
|---|---|
| Frekans | 100 MHz |
| Production UART | 921600 baud, 8N1 |
| FIFO | 8-bit; derinlik ve RAM style generic ile seçilir; depth `1` ve ikinin kuvveti olmayan derinlikler desteklenir. |
| Bellek | Tek mantıksal bellek: bir yazma ve bir senkron okuma portu; bir pending okuma ve bir çıkış holding register'ı. |
| Child çıkışları | Register'lıdır; diagnostic pulse'ları Controller'da yeniden register edilmez. |
| Parser arayüzü | Yalnız `VALID/READY/DATA`; parser'a çıkan durum holding register'ının alias'ıdır. |
| Combinational yollar | Girişten parser'a bypass yolu ve `i_RX_READY`'den `o_RX_VALID` veya `o_RX_DATA`'ya yol bulunmaz. |

```text
WNS >= 0
TNS = 0
WHS >= 0
Unconstrained endpoint = 0
Combinational loop = 0
Latch = 0
Multiple-driven net = 0
RAM reset logic = 0
Beklenen RAM mapping doğrulandı
```

OOC koşumları en az depth `1`, `2`, `3`, `5` ve production derinliği için, desteklenen RAM style'larıyla yapılır.
