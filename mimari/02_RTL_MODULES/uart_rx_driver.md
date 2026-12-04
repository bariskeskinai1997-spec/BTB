# UART_RX_DRIVER — RTL Uygulama Sözleşmesi

`UART_RX_DRIVER`, asenkron fiziksel `i_UART_RX` hattını iki kademeli bir senkronizer (`r_RX_META`, `r_RX_SYNC`) üzerinden tek sistem clock'u `i_CLK` alanına alır ve 8 veri bitli, LSB önce gönderilen UART karakterlerini çözer. Sürücü boşta iken senkronize hatta 1'den 0'a bir geçiş gördüğünde karakter alımını başlatır. Örnekleme anlarını baud oranının 16 katında çalışan, taşmasız kesirli bir accumulator üretir; start, data, parity ve stop bitlerinin her biri, bit merkezi çevresinde alınan üç örneğin çoğunluk (2-of-3) sonucuyla belirlenir. Son gerekli stop örneklemesinde hata yoksa sürücü `o_BYTE_VALID_P` üzerinde bir clock süren bir pulse verir ve byte o clock boyunca `o_BYTE_DATA` üzerinde kararlı durur; hatalı karakterde bunun yerine `o_PARITY_ERROR_P`, `o_FRAMING_ERROR_P` ya da ikisi aynı clock'ta pulse verir. Çıkışlar doğrudan register'dan sürülür ve tüketiciden ready veya backpressure alınmaz: sürücü pulse'u uzatmaz ve tekrarlamaz. Framing hatasından sonra hat yeniden HIGH görülene kadar yeni karakter başlatılmaz; reset `i_RST_N` senkron ve active-low'dur.

## Amaç ve sistem konumu

| Alan | Değer |
|---|---|
| Entity | `UART_RX_DRIVER` |
| RTL dosyası / standardı | `uart_rx_driver.vhd` / VHDL-2002 |
| Testbench standardı | VHDL-2008 |
| Clock domain | Tek sistem clock domain'i; `i_UART_RX` asenkron fiziksel sınırdır |
| Reset | Senkron, active-low `i_RST_N` |
| Depolama | Yalnız register ve sayaç; BRAM ve DSP kullanılmaz |

```mermaid
flowchart LR
    PIN["Physical asynchronous i_UART_RX"] --> S1["r_RX_META"]
    S1 --> S2["r_RX_SYNC"]
    S2 --> E["Edge history + 16x fractional sampler"]
    E --> F["START / DATA / PARITY / STOP FSM"]
    F --> O["BYTE_VALID / BYTE_DATA / parity-framing pulses"]
```

```text
i_UART_RX
    -> r_RX_META
    -> r_RX_SYNC
    -> UART sampling/control
    -> registered result outputs
```

Aşağıdaki işlevler bu modülün sorumluluğunda değildir:

- UART TX; byte düzeyinde `READY`, yeniden deneme ve geçerli byte'ın yeniden gönderilmesi.
- RX FIFO tamponlama, kapasite, backpressure ve overflow algılama.
- Paket, başlık ve CRC yorumlama, paket sınırı ve parser'ın byte'lar arası zaman aşımı.
- Çalışma anında UART biçimi, enable ve flush, data biti sayısı ve oversampling oranı seçimi.
- Break süresinin ölçülmesi, break pulse'u ve break'e özgü diagnostic.
- Analog hat kalitesinin ölçülmesi.
- Kalıcı (sticky) hata register'ı, host ve protokol diagnostic sayaçları, `FATAL`, reset isteği ve ortak hata kaydı.
- Async FIFO ve ikinci bir clock domain'i.

Ortak bağlantılar: [package sözleşmesi](ortak_rtl_package_sozlesmesi.md) ve [top-level entegrasyon](communication.md).

## Yapılandırma ve entity arayüzü

### Ortak tipler ve package bağımlılıkları

`COMM_PKG`, wire protokolünde alan olarak yer almayan, elaboration sırasında yapılandırma için kullanılan enum tiplerinin sahibidir:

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
```

Üretim sabitleri parent'ın generic map'i üzerinden bağlanır; sürücü `COMM_CONFIG_PKG` sabitlerini doğrudan kullanmaz.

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
| `G_CLK_FREQUENCY_HZ` | Sistem clock frekansı |
| `G_UART_BAUD_RATE` | UART baud oranı |
| `G_PARITY_MODE` | NONE, EVEN veya ODD parity seçimi; parity `G_PARITY_MODE /= PARITY_NONE` iken etkindir |
| `G_STOP_BITS` | 1, 1.5 veya 2 stop biti seçimi |

Yapılandırma şu koşulları sağlamalıdır:

```text
G_CLK_FREQUENCY_HZ > 0
G_UART_BAUD_RATE > 0
16 * G_UART_BAUD_RATE integer aralığına sığar
16 * G_UART_BAUD_RATE <= G_CLK_FREQUENCY_HZ
UART data width = 8
UART start width = 1 bit
C_OVERSAMPLE_FACTOR = 16
```

Aşağıdakiler ayrı generic olarak bulunmaz:

```text
G_UART_DATA_BITS
G_PARITY_ENABLE
G_UART_OVERSAMPLE
G_START_FILTER_LENGTH
G_MAJORITY_WIDTH
G_BREAK_LENGTH
```

Parent [RX_CONTROLLER](rx_controller.md), generic'leri [Child `UART_RX_DRIVER` sözleşmesine](rx_controller.md#uart_rx_driver-childı) göre bağlar:

```text
G_CLK_FREQUENCY_HZ => RX_CONTROLLER.G_CLK_FREQUENCY_HZ
G_UART_BAUD_RATE    => RX_CONTROLLER.G_UART_BAUD_RATE
G_PARITY_MODE       => RX_CONTROLLER.G_UART_PARITY_MODE
G_STOP_BITS         => RX_CONTROLLER.G_UART_STOP_BITS
```

RX_CONTROLLER bu değerleri parent RX_PARSER'ın generic'lerinden, RX_PARSER ise communication profil bağlantısından alır; zincir [Modüller ve hiyerarşi](communication.md#hiyerarşi-ve-instancelar) ve [Child bağlantıları](communication.md#nested-child-bağlantıları) bölümlerinde tanımlıdır.

Baseline referans profil:

```text
G_CLK_FREQUENCY_HZ => 100_000_000
G_UART_BAUD_RATE    => 921_600
G_PARITY_MODE       => PARITY_NONE
G_STOP_BITS         => STOP_BITS_1
```

### Entity ve portlar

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

| Port | Yön | Anlam |
|---|---|---|
| `i_CLK` | in | Sistem clock'u |
| `i_RST_N` | in | Senkron active-low reset |
| `i_UART_RX` | in | Asenkron fiziksel UART RX hattı |
| `o_BYTE_VALID_P` | out | Geçerli byte pulse'u |
| `o_BYTE_DATA` | out | Alınan 8-bit byte |
| `o_PARITY_ERROR_P` | out | Parity hatası pulse'u |
| `o_FRAMING_ERROR_P` | out | Framing hatası pulse'u |

Aşağıdaki portlar bulunmaz:

```text
i_BYTE_READY
o_BUSY
o_IDLE
o_START_ERROR_P
o_BREAK_P
o_SAMPLE_TICK
o_BAUD_LOCKED
o_FATAL
i_ENABLE
i_FLUSH
```

## Çıkış register'ları ve byte tüketici sınırı

Çıkışlar doğrudan register'lardan sürülür; girişten çıkışa combinational bypass yoktur:

```vhdl
o_BYTE_VALID_P    <= r_BYTE_VALID_P;
o_BYTE_DATA       <= r_BYTE_DATA;
o_PARITY_ERROR_P  <= r_PARITY_ERROR_P;
o_FRAMING_ERROR_P <= r_FRAMING_ERROR_P;
```

```vhdl
signal r_BYTE_VALID_P    : std_logic;
signal r_BYTE_DATA       : std_logic_vector(7 downto 0);
signal r_PARITY_ERROR_P  : std_logic;
signal r_FRAMING_ERROR_P : std_logic;
```

| Kural | Davranış |
|---|---|
| Pulse genişliği | `o_BYTE_VALID_P`, `o_PARITY_ERROR_P` ve `o_FRAMING_ERROR_P` tam bir `i_CLK` çevrimi sürer: reset dışındaki her clock başında bu pulse register'larına önce `0` atanır |
| Data geçerliliği | `o_BYTE_DATA` yalnız `o_BYTE_VALID_P='1'` iken anlamlıdır ve o çevrim boyunca kararlıdır; `o_BYTE_VALID_P='0'` iken (hatalı karakter dahil) `o_BYTE_DATA` eski ya da alınmış değeri tutabilir |
| Tüketici kabulü | Tüketici byte pulse'unu o clock'ta kabul eder ya da kendi kapasite ve kayıp politikasını uygular |
| Sürücü davranışı | Sürücü pulse'u uzatmaz, tekrarlamaz ve tüketici tarafındaki kapasite hatasını algılamaz |

Valid ve hata pulse'ları birbirini dışlar:

```text
o_BYTE_VALID_P = 1
    -> o_PARITY_ERROR_P = 0
    -> o_FRAMING_ERROR_P = 0

(o_PARITY_ERROR_P = 1 OR o_FRAMING_ERROR_P = 1)
    -> o_BYTE_VALID_P = 0
```

Parity ve framing hataları aynı karakterde birlikte aktif olabilir; hata çıkışları one-hot değildir.

### Byte tüketici sınırı

Doğrudan tüketici aynı `i_CLK` ve `i_RST_N` alanında olmalı ve UART biçim generic'leriyle uyumlu olmalıdır. Generic ve reset bağlantılarının sistem düzeyinde bileşimi bu modülün dışındadır. Karakter terminalinden (karakterin sonucunu belirleyen clock kenarı) sonraki zamanlama:

```text
Driver terminal rising edge:
    result register'ları yüklenir

Sonraki tam cycle:
    BYTE_VALID/error pulse'ları ve BYTE_DATA tüketici sınırında görünür

Takip eden rising edge:
    tüketici pulse'u örnekleyebilir
```

### Çıkış kısıtları

| Öğe | Kısıt |
|---|---|
| Dört dış çıkış | Yalnız register alias'ıdır; hem process hem concurrent atama ile iki kez sürülemez. |
| Byte düzeyi arayüz | `READY`, retry, pulse uzatma veya ikinci bir data holding register eklenemez. |

```text
BYTE_VALID, PARITY_ERROR, FRAMING_ERROR registered one-clock pulse
BYTE_VALID -> no error pulse
error pulse -> BYTE_VALID=0
parity + framing birlikte legal
BYTE_DATA valid pulse boyunca stable
```

Parity etkinse aynı karakterin parity ve framing hataları aynı terminal kenarında iki hata pulse'u üretir.

## Senkronizer ve kenar geçmişi

```vhdl
signal r_RX_META   : std_logic;
signal r_RX_SYNC   : std_logic;
signal r_RX_SYNC_D : std_logic;
```

```text
i_UART_RX -> r_RX_META -> r_RX_SYNC
```

| Register | Kullanım |
|---|---|
| `r_RX_META` | Ham `i_UART_RX` yalnız bu register yüklenirken okunur |
| `r_RX_SYNC` | Start, data, parity ve stop kararlarında kullanılan tek hat kaynağıdır |
| `r_RX_SYNC_D` | Start kenarını bulmak için `r_RX_SYNC`'in bir önceki değeri; üçüncü senkronizer kademesi değildir |

```vhdl
P_SYNC : process(i_CLK)
begin
    if rising_edge(i_CLK) then
        if i_RST_N = '0' then
            r_RX_META   <= '1';
            r_RX_SYNC   <= '1';
            r_RX_SYNC_D <= '1';
        else
            r_RX_META   <= i_UART_RX;
            r_RX_SYNC   <= r_RX_META;
            r_RX_SYNC_D <= r_RX_SYNC;
        end if;
    end if;
end process;
```

### Kenar geçmişi güncellemesinin bağımsızlığı

`P_SYNC` her normal clock'ta `r_RX_SYNC_D <= r_RX_SYNC` atamasını yapar. Terminal ve start kararları, çıkış pulse'ları ve durum geçişleri bu güncellemeyi durdurmaz.

### Senkronizer değişmezleri

```text
raw i_UART_RX yalnız r_RX_META tarafından okunur
r_RX_META functional olarak yalnız r_RX_SYNC'i besler
FSM sampling kaynağı yalnız r_RX_SYNC
r_RX_SYNC_D ASYNC_REG değildir
```

## Durum makinesi ve process yapısı

Sentezlenebilir RTL tam olarak iki clocked process kullanır; her register'ı yalnız sahibi olan process sürer.

`P_SYNC`'in sürdüğü register'lar:

```text
r_RX_META
r_RX_SYNC
r_RX_SYNC_D
```

`P_CONTROL`'ün sürdüğü register'lar:

```text
r_STATE
r_BAUD_ACC
r_BIT_PHASE
r_STOP_PHASE
r_SAMPLE_A
r_SAMPLE_B
r_BIT_INDEX
r_BYTE_DATA
r_PARITY_ACC
r_PARITY_ERROR_SEEN
r_FRAMING_ERROR_SEEN
r_BYTE_VALID_P
r_PARITY_ERROR_P
r_FRAMING_ERROR_P
```

```vhdl
P_CONTROL : process(i_CLK)
begin
    if rising_edge(i_CLK) then
        if i_RST_N = '0' then
            -- deterministic synchronous reset
        else
            -- pulse zero-defaults
            -- NCO default/active update
            -- single FSM case with terminal/start/sample priorities
        end if;
    end if;
end process;
```

Process `out` portlarını geri okumaz; kararlarını iç `r_*` ve `s_*` sinyallerinden verir. Aşağıdaki concurrent saf ifadeler ve helper fonksiyonlar register sürmez:

```text
s_RECEIVER_ACTIVE
s_START_EDGE
s_SAMPLE_FIRE
majority_3
safe_times_16
safe_acc_threshold
```

### Durumlar ve geçişler

```vhdl
type t_uart_rx_state is (
    ST_IDLE,
    ST_START,
    ST_DATA,
    ST_PARITY,
    ST_STOP,
    ST_WAIT_LINE_HIGH
);

signal r_STATE : t_uart_rx_state;
```

FSM yalnız bu altı durumu kullanır; `ST_RESET`, `ST_DONE`, `ST_RESULT`, `ST_ERROR`, `ST_BREAK` ya da çıkış üretmeye ayrılmış bir durum eklenemez.

| Durum | İşlem ve geçiş |
|---|---|
| `ST_IDLE` | Yalnız `s_START_EDGE=true` olduğunda start adayı kabul edilir ve `ST_START`'a geçilir |
| `ST_START` | Faz 9'daki sonuç HIGH ise start sahtedir: çıkış üretilmeden `ST_IDLE`'a dönülür. LOW ise karakter bağlamı sıfırlanır ve faz 16'da `ST_DATA`'ya geçilir |
| `ST_DATA` | Faz 16'da bit indeksi 7'den küçükse artırılır; indeks 7 ise (D7'den sonra) artırılmaz ve parity seçimine göre `ST_PARITY`'ye ya da `ST_STOP`'a geçilir |
| `ST_PARITY` | Yalnız EVEN veya ODD yapılandırmasında girilir; faz 16'da `ST_STOP`'a geçilir |
| `ST_STOP` | Son gerekli pencerenin üçüncü örneğinin alındığı clock kenarı karakter terminalidir: çıkış ve sonraki durum bu kenarda belirlenir. Framing hatası yoksa `ST_IDLE`'a, varsa `ST_WAIT_LINE_HIGH`'a geçilir |
| `ST_WAIT_LINE_HIGH` | [Hat HIGH ile yeniden kurma](#framing-kurtarma-ve-hat-high-yeniden-kurma) uygulanır; hat HIGH olduğunda `ST_IDLE`'a geçilir |

```mermaid
flowchart TD
    I[ST_IDLE] -->|falling edge| S[ST_START]
    S -->|false start| I
    S -->|valid start + phase 16| D[ST_DATA]
    D -->|D7 phase 16, parity NONE| T[ST_STOP]
    D -->|D7 phase 16, EVEN/ODD| P[ST_PARITY]
    P -->|phase 16| T
    T -->|terminal, framing clean| I
    T -->|terminal, framing error| W[ST_WAIT_LINE_HIGH]
    W -->|line HIGH| I
```

### Global öncelik sırası

Aynı clock kenarında birden fazla olay gerçekleşirse `P_CONTROL` aşağıdaki sırayla karar verir; üstteki olay alttakileri bastırır. False-start terminali, sahte start'ın faz 9 kenarıdır.

```text
1. Senkron reset
2. Illegal-state reset-eşdeğer fallback
3. Character terminal / false-start terminal
4. Accepted new start edge
5. Normal sample-fire state ilerlemesi
6. Hold
```

Karakter terminali dalı, gereken pulse register'larını her clock başındaki `0` atamasının ardından aynı kenarda `1` yapar.

### Yasaklanan RTL uygulamaları

İki clocked process kuralı gereği şunlar yasaktır:

- Sentezlenebilir `variable` ve shared variable.
- Ayrı bir combinational sonraki durum process'i.
- Kontrol register'larını süren üçüncü bir clocked process.
- Pulse'lar veya çıkışlar için ayrı bir sürücü process'i.
- Aynı register'ı birden fazla kaynağın sürmesi.

## Kesirli 16× örnekleme zaman tabanı

Oversampling oranı sabittir ve dış generic değildir:

```text
C_OVERSAMPLE_FACTOR = 16
C_SAMPLE_RATE_HZ     = 16 * G_UART_BAUD_RATE
```

Sabitler, taşmaya karşı korumalı elaboration helper'larıyla hesaplanır:

```vhdl
function safe_times_16(
    value : positive
) return positive is
begin
    if value > integer'high / 16 then
        assert false
            report "UART_RX_DRIVER sample-rate multiplication overflow"
            severity failure;
        return 1;
    else
        return value * 16;
    end if;
end function;

function safe_acc_threshold(
    clock_hz  : positive;
    sample_hz : positive
) return natural is
begin
    if sample_hz > clock_hz then
        assert false
            report "UART_RX_DRIVER requires 16*baud <= system clock"
            severity failure;
        return 0;
    else
        return clock_hz - sample_hz;
    end if;
end function;
```

```vhdl
constant C_OVERSAMPLE_FACTOR : positive := 16;
constant C_SAMPLE_RATE_HZ : positive :=
    safe_times_16(G_UART_BAUD_RATE);
constant C_ACC_THRESHOLD : natural :=
    safe_acc_threshold(G_CLK_FREQUENCY_HZ, C_SAMPLE_RATE_HZ);
```

Kesirli NCO accumulator'ı:

```vhdl
signal r_BAUD_ACC : natural range 0 to G_CLK_FREQUENCY_HZ-1;
```

Alıcının aktif sayıldığı durumlar:

```text
ST_START
ST_DATA
ST_PARITY
ST_STOP
```

```vhdl
signal s_RECEIVER_ACTIVE : boolean;
signal s_SAMPLE_FIRE     : boolean;

s_RECEIVER_ACTIVE <=
       (r_STATE = ST_START)
    or (r_STATE = ST_DATA)
    or (r_STATE = ST_PARITY)
    or (r_STATE = ST_STOP);

s_SAMPLE_FIRE <=
    s_RECEIVER_ACTIVE
    and (r_BAUD_ACC >= C_ACC_THRESHOLD);
```

`s_SAMPLE_FIRE`, clock kenarı öncesinde hesaplanan iç bir örnekleme olayıdır: register veya dış port değildir ve yalnız `i_CLK` process'inde clock-enable olarak kullanılır; clock, türetilmiş clock ya da gated clock değildir.

Alıcı aktifken accumulator taşmasız modulo ile güncellenir:

```text
if s_SAMPLE_FIRE then
    r_BAUD_ACC_next = r_BAUD_ACC - C_ACC_THRESHOLD
else
    r_BAUD_ACC_next = r_BAUD_ACC + C_SAMPLE_RATE_HZ
end if
```

Örnekleme koşulu çıkarma dalında underflow'u önler. Toplama dalında `r_BAUD_ACC < G_CLK_FREQUENCY_HZ-C_SAMPLE_RATE_HZ` olduğu için toplam en çok `G_CLK_FREQUENCY_HZ-1` olur; bu yüzden geniş ara toplam ya da integer overflow oluşmaz. Eşdeğer modulo davranışı:

```text
acc + sample_rate >= clock_rate
    -> fire, acc = acc + sample_rate - clock_rate
```

`ST_IDLE` ve `ST_WAIT_LINE_HIGH` sırasında:

```text
r_BAUD_ACC = 0
s_SAMPLE_FIRE = false
```

Start adayının kabul edildiği clock kenarında:

```text
r_BAUD_ACC = 0
```

Accumulator ayrıca sahte start reddinde, karakter terminalinde, reset'te ve geçersiz durumdan temizleme ulaşılabildiği ölçüde uygulandığında `0` yapılır. Start, data, parity ve stop bitleri arasındaki sınırlarda accumulator'daki kalan değer korunur.

### Örnekleme anlarının zaman garantisi

Start adayının kabul edildiği clock kenarından `k` numaralı örnekleme olayına kadar geçen system clock sayısı:

```text
n_k = ceil(k * G_CLK_FREQUENCY_HZ / C_SAMPLE_RATE_HZ)
```

İdeal kesirli zamana göre quantization gecikmesi bir system clock'tan küçüktür ve uzun dönemde sistematik kayma oluşmaz. Üretim hedefi 100 MHz, 921600 baud, 8N1'dir; bu profilde örnekler arası aralıklar çoğunlukla 6 ve 7 system clock'tur.

### Yapılandırma koşulları

Aşağıdaki koşullar elaboration sırasında sağlanmalıdır:

```text
C_OVERSAMPLE_FACTOR = 16
G_UART_BAUD_RATE <= integer'high / 16
C_SAMPLE_RATE_HZ <= G_CLK_FREQUENCY_HZ
```

### Accumulator güncellemesi

`r_BAUD_ACC` her clock'ta şu kurala göre güncellenir:

```text
reset / fallback / inactive / accepted new start / terminal
    -> accumulator 0

active normal cycle + sample_fire
    -> modulo subtract

active normal cycle + no sample_fire
    -> sample-rate add
```

### NCO kısıtları

Yalnız tam sayı bölmeli sabit baud bölücüsü yasaktır. `s_SAMPLE_FIRE`, registered bir tick'in eski değeri kullanılarak bir clock geciktirilemez.

```text
s_SAMPLE_FIRE -> receiver active
receiver inactive -> accumulator 0 ve no sample fire
accepted start -> accumulator 0, bit phase 1
bit/stop phase yalnız sample fire ile ilerler
frame içi bit sınırında accumulator resetlenmez
sample phase 7/8/9 fiziksel 7/16, 8/16, 9/16 noktalarıdır
```

## Faz sayaçları

```vhdl
signal r_BIT_PHASE : natural range 1 to 16;
```

```vhdl
signal r_STOP_PHASE : natural range 1 to 25;
```

Her iki faz 1 tabanlıdır. Start adayının kabul edildiği clock kenarında:

```text
r_BIT_PHASE = 1
```

İlk `s_SAMPLE_FIRE`, kabul edilen start referansından yaklaşık `1/16` bit sonra gelir ve `r_BIT_PHASE=1` adımını yürütür. Fazların bit içindeki konumu:

```text
phase 7 = 7/16 bit
phase 8 = 8/16 bit, ideal merkez
phase 9 = 9/16 bit
phase 16 = bit periyodu sınırı
```

`ST_START`, `ST_DATA` ve `ST_PARITY` içinde bit fazı yalnız `s_SAMPLE_FIRE=true` iken ilerler:

```text
phase 1..15 -> +1
phase 16    -> 1 ve sonraki bit/state
```

`ST_STOP`'a girişte:

```text
r_STOP_PHASE = 1
```

Stop fazı da yalnız `s_SAMPLE_FIRE=true` iken ilerler; son gerekli çoğunluk penceresi karakter terminalidir.

Bir frame içindeki faz akışı:

```text
accepted START
    -> continuous NCO
    -> START phase 1..16
    -> D0 phase 1..16
    -> ...
    -> D7 phase 1..16
    -> optional PARITY phase 1..16
    -> STOP phase
```

### Faz ve durum güncelleme olayları

| Olay | Sonuç |
|---|---|
| Sahte start'ın faz 9 kenarı | Normal bit fazı artışı bastırılır. |
| Karakter terminali kenarı | Normal stop fazı artışı bastırılır. |
| `ST_START`, `ST_DATA` veya `ST_PARITY` içinde faz 16 sınır geçişi | `r_BIT_PHASE` değerine `1` atanır; `r_STOP_PHASE` bu kurala girmez. |
| Reset veya fallback | Bütün durum, faz ve diagnostic ilerlemesi bastırılır. |

0 tabanlı ya da yoruma açık bir faz sayacı yasaktır.

## Üç örnekli çoğunluk kararı

Start, data, parity ve stop kararları aynı saf 2-of-3 çoğunluk fonksiyonunu kullanır:

```vhdl
function majority_3(
    a : std_logic;
    b : std_logic;
    c : std_logic
) return std_logic is
begin
    return (a and b) or (a and c) or (b and c);
end function;
```

İlk iki örnek register'larda tutulur:

```vhdl
signal r_SAMPLE_A : std_logic;
signal r_SAMPLE_B : std_logic;
```

```text
ilk sample  -> r_SAMPLE_A <= r_RX_SYNC
ikinci      -> r_SAMPLE_B <= r_RX_SYNC
üçüncü      -> current_majority = majority_3(
                  r_SAMPLE_A,
                  r_SAMPLE_B,
                  r_RX_SYNC
              )
```

Üçüncü örnek o anki `r_RX_SYNC` değeridir ve ayrı bir register gerektirmez. Aynı clock kenarında yüklenen bir `r_SAMPLE_C` register'ının eski değeri kullanılamaz.

```text
000 -> 0
001 -> 0
010 -> 0
100 -> 0
011 -> 1
101 -> 1
110 -> 1
111 -> 1
```

### Çoğunluk kısıtları

```text
üçüncü sample current r_RX_SYNC'tir
karar eski sample-C register'ından verilmez
majority truth table doğru
```

## Start algılama ve doğrulama

```vhdl
signal s_START_EDGE : boolean;

s_START_EDGE <=
    (r_STATE = ST_IDLE)
    and (r_RX_SYNC_D = '1')
    and (r_RX_SYNC = '0');
```

Yeni start adayını yalnız `ST_IDLE` içinde senkronize hatta görülen `1 -> 0` geçişi oluşturur. Stuck-low hatta karakteri tekrar tekrar başlatan seviye tabanlı start yasaktır:

```text
ST_IDLE and r_RX_SYNC=0 -> doğrudan start
```

`s_START_EDGE=true` olan yükselen clock kenarında aday kabul edilir; start doğrulanana kadar `r_BYTE_DATA` ve karakterin hata bağlamı değişmez. Adayın kabulünde yapılan atamalar:

```text
r_STATE       = ST_START
r_BAUD_ACC    = 0
r_BIT_PHASE   = 1
r_SAMPLE_A/B  = 0
```

Start örneklemesi ve çoğunluk kararı:

```text
phase 7 -> r_SAMPLE_A <= r_RX_SYNC
phase 8 -> r_SAMPLE_B <= r_RX_SYNC
phase 9 -> start_majority = majority_3(A, B, current r_RX_SYNC)
```

```text
majority = 0 -> valid start
majority = 1 -> false start
```

Geçerli start'ta faz 9'da karakter bağlamı sıfırlanır:

```text
r_BYTE_DATA          = 0
r_BIT_INDEX          = 0
r_PARITY_ACC         = 0
r_PARITY_ERROR_SEEN  = 0
r_FRAMING_ERROR_SEEN = 0
```

Durum faz 16'ya kadar `ST_START` kalır; faz 16'da:

```text
r_BIT_PHASE = 1
r_STATE     = ST_DATA
```

Sahte start'ta yapılan atamalar:

```text
r_STATE    = ST_IDLE
r_BAUD_ACC = 0
```

Sahte start aşağıdaki olayların hiçbirini üretmez:

```text
BYTE_VALID
PARITY_ERROR
FRAMING_ERROR
START_ERROR
```

Aday değerlendirilirken hatta görülen diğer geçişler ayrı diagnostic üretmez.

Reset bırakılırken hat HIGH ise senkronizer register'larının `'1'` reset değeri sahte düşen kenar üretmez. Hat LOW ise LOW seviye senkronizerden ilerler ve start adayı oluşturabilir.

### Start kısıtları

Start adayının kabul edildiği clock'ta byte valid veya hata pulse'u üretilemez.

```text
ST_IDLE -> ST_START yalnız synchronized falling-edge ile
continuous LOW yeni start üretmez
false start diagnostic üretmez
valid start majority LOW'dur
```

## Data alımı

Wire sırası LSB öncedir:

```text
START, D0, D1, D2, D3, D4, D5, D6, D7, [PARITY], STOP
```

```vhdl
signal r_BIT_INDEX : natural range 0 to 7;
```

Her data biti şöyle örneklenir:

```text
phase 7 -> sample A
phase 8 -> sample B
phase 9 -> data_bit = majority_3(A, B, current line)
```

Faz 9'da yapılan atamalar:

```text
r_BYTE_DATA(r_BIT_INDEX) = data_bit
r_PARITY_ACC = r_PARITY_ACC xor data_bit
```

```text
ilk wire data biti  -> r_BYTE_DATA(0)
...
son wire data biti  -> r_BYTE_DATA(7)
```

Bitler indeksle doğrudan yerine yazılır; shift, reverse veya rotate zinciri kullanılmaz. Bit indeksi, fiziksel bit süresini tamamlayan faz 16 olayında ilerler:

```text
bit_index < 7:
    bit_index = bit_index + 1
    bit_phase = 1
    state = ST_DATA

bit_index = 7:
    bit_phase = 1
    PARITY_NONE -> stop_phase = 1, ST_STOP
    EVEN/ODD    -> ST_PARITY
```

`r_BIT_INDEX`, faz 9..16 boyunca fiziksel olarak alınmakta olan data bitini gösterir. D7'nin alınması valid üretmez: `o_BYTE_VALID_P` için parity ve gerekli stop doğrulamasının tamamlanması gerekir.

### Data kısıtları

Data sabit 8 bit ve LSB öncedir; bitleri MSB önce toplayıp sonradan reverse veya rotate etmek yasaktır.

```text
bit_index 0..7
ilk data biti BYTE_DATA(0)
son data biti BYTE_DATA(7)
normal data-bit update yalnız ST_DATA phase-9 majority kararında; qualified START phase-9 byte clear ve reset/fallback clear ayrı initialization olaylarıdır
bit_index yalnız phase-16 data boundary'de ilerler
```

## Parity

```vhdl
signal r_PARITY_ACC : std_logic;
```

```vhdl
signal r_PARITY_ERROR_SEEN : std_logic;
```

`r_PARITY_ACC`, data çoğunluk sonuçlarının XOR toplamıdır:

```text
r_PARITY_ACC = D0 xor D1 xor ... xor D7
```

Beklenen parity:

```text
PARITY_EVEN expected = r_PARITY_ACC
PARITY_ODD  expected = not r_PARITY_ACC
```

| Mod | Davranış |
|---|---|
| `PARITY_NONE` | `ST_PARITY` ve fiziksel parity bit süresi atlanır; `r_PARITY_ERROR_SEEN` doğrulanmış start'tan karakter terminaline kadar `0` kalır; `o_PARITY_ERROR_P` hiç aktif olmaz |
| `PARITY_EVEN`, `PARITY_ODD` | `ST_PARITY`'deki çoğunluk sonucu beklenen parity ile karşılaştırılır |

Parity örneklemesi:

```text
phase 7 -> sample A
phase 8 -> sample B
phase 9 -> received parity majority
```

Faz 9'da uyuşmazlık kararı:

```text
received /= expected
    -> r_PARITY_ERROR_SEEN = 1
```

`r_PARITY_ERROR_SEEN` yalnız etkin karakterin parity hatasını tutar; alt sistem düzeyinde kalıcı (sticky) diagnostic değildir. Uyuşmazlık frame'i erken kesmez: parity faz 16'nın sonunda `r_STOP_PHASE <= 1` yüklenir ve `ST_STOP`'a geçilir. Dış parity pulse'u yalnız karakter terminalinde üretilir.

### Parity kısıtları

Parity accumulator'ı data çoğunluk kararlarıyla XOR edilir; ham örneklerden hesaplanamaz. `PARITY_NONE` için fiziksel parity süresi eklenemez.

```text
parity accumulation yalnız accepted data majority sonucu ile
PARITY_NONE -> ST_PARITY erişilemez
PARITY_NONE -> PARITY_ERROR_P daima 0
parity mismatch stop kontrolünü iptal etmez
```

## Stop doğrulama ve karakter sonuçlandırma

```vhdl
signal r_FRAMING_ERROR_SEEN : std_logic;
```

Stop bitinin doğru değeri HIGH'dır. `r_FRAMING_ERROR_SEEN`, ilk ve ara stop pencerelerinde görülen LOW çoğunluk sonucunu tutar.

| Yapılandırma | İlk pencere | Ek pencere | Terminal faz | Denetlenen yer |
|---|---|---|---:|---|
| `STOP_BITS_1` | 7 / 8 / 9 | Yok | 9 | İlk stop bitinin merkezi |
| `STOP_BITS_1_5` | 7 / 8 / 9 | 19 / 20 / 21 | 21 | İlk merkez ve sondaki yarım stop bitinin merkezi |
| `STOP_BITS_2` | 7 / 8 / 9 | 23 / 24 / 25 | 25 | İki tam stop bitinin merkezleri |

Her pencere şöyle örneklenir:

```text
ilk phase  -> sample A
ikinci     -> sample B
üçüncü     -> current majority
```

`STOP_BITS_1_5` ve `STOP_BITS_2`'de ilk pencerenin faz 9 çoğunluk sonucu LOW ise:

```text
r_FRAMING_ERROR_SEEN = 1
```

Bu hata sonraki gerekli pencerenin değerlendirilmesini engellemez.

`STOP_BITS_1_5` ek penceresi:

```text
phase 19 -> sample A
phase 20 -> sample B
phase 21 -> final majority + terminal
```

`STOP_BITS_2` ek penceresi:

```text
phase 23 -> sample A
phase 24 -> sample B
phase 25 -> final majority + terminal
```

Sürücü yalnız seçili çoğunluk pencerelerini denetler; her oversample adımında hattın sürekli HIGH olduğunu denetlemez. Karakter son gerekli pencerede alıcının sorumluluğundan çıkar; stop kuyruğunun tamamını sürekli denetlemek bu davranışı değiştirir.

### Karakter terminali ve sonuç

Karakter terminal kararı, son gerekli stop penceresinin üçüncü örneğinin alındığı clock kenarında verilir:

```text
STOP_BITS_1   -> phase 9
STOP_BITS_1_5 -> phase 21
STOP_BITS_2   -> phase 25
```

Nihai framing sonucu:

```text
final_framing_error =
    r_FRAMING_ERROR_SEEN
    OR (current_final_stop_majority = 0)
```

| Parity error seen | Final framing error | Çıkış |
|---:|---:|---|
| 0 | 0 | `BYTE_VALID_P=1` |
| 1 | 0 | `PARITY_ERROR_P=1` |
| 0 | 1 | `FRAMING_ERROR_P=1` |
| 1 | 1 | `PARITY_ERROR_P=1`, `FRAMING_ERROR_P=1` |

Clocked dal, aynı kenarda hesaplanan son çoğunluk sonucunu ve frame boyunca tutulan önceki hata register'larını kullanır:

```text
if r_PARITY_ERROR_SEEN=0
   and r_FRAMING_ERROR_SEEN=0
   and current_final_stop_majority=1 then

    r_BYTE_VALID_P = 1

else
    if r_PARITY_ERROR_SEEN=1 then
        r_PARITY_ERROR_P = 1
    end if

    if r_FRAMING_ERROR_SEEN=1
       or current_final_stop_majority=0 then
        r_FRAMING_ERROR_P = 1
    end if
end if
```

Bu dal için sentezlenebilir variable gerekmez.

### Ardışık karakterler

İki karakter arasındaki en kısa aralık yapılandırılmış stop süresidir; ek idle bit gerekmez. Frame içinde kesirli faz kesintisiz sürer, her yeni frame ise kendi start düşen kenarıyla yeni bir kesirli faz başlatır:

```text
continuous fractional phase
```

```text
new start falling-edge -> new fractional phase
```

Stop sırasındaki HIGH seviye `r_RX_SYNC_D`'yi `'1'` yaparak bir sonraki start kenarının algılanmasını hazırlar. Son gerekli stop çoğunluğundan sonra `ST_IDLE`, sonraki senkronize düşen kenarı yakalar. Nominal stop kuyruğu içindeki kısa bir LOW glitch de yeni start adayı oluşturabilir.

### Karakter terminali temizliği ve sonraki durum

Karakter terminali kenarında `P_CONTROL` şu atamaları yapar:

```text
r_PARITY_ERROR_SEEN  = 0
r_FRAMING_ERROR_SEEN = 0
r_BAUD_ACC           = 0
r_BIT_PHASE          = 1
r_STOP_PHASE         = 1
```

`r_BYTE_DATA` bu kenarda değişmez: alınan değeri bir sonraki doğrulanmış start'a kadar tutar. Sonraki durum nihai framing sonucuna göre seçilir:

```text
final_framing_error = 0 -> ST_IDLE
final_framing_error = 1 -> ST_WAIT_LINE_HIGH
```

### Stop ve framing kısıtları

Gerekli pencereler dışında stop kuyruğu boyunca sürekli HIGH denetimi eklenemez. 1.5 ve 2 stop biçimlerinde yalnız ilk pencereyi denetlemek yasaktır.

```text
STOP_BITS_1 required window = 7/8/9
STOP_BITS_1_5 required windows = 7/8/9 ve 19/20/21
STOP_BITS_2 required windows = 7/8/9 ve 23/24/25
final framing = previous seen OR current final majority LOW
framing error -> ST_WAIT_LINE_HIGH
wait-high sırasında yeni pulse/start yok
```

Son penceredeki çoğunluk hatası yalnız `r_FRAMING_ERROR_SEEN` register'ının eski değerinden değerlendirilemez; nihai karar o kenardaki son çoğunluk sonucunu da içermelidir.

## Framing kurtarma ve hat HIGH yeniden kurma

Stuck-low hat karakter sonunda framing hatası üretir. `ST_WAIT_LINE_HIGH` hatalarının tekrar tekrar üretilmesini engeller: framing hatasından sonra sürücünün yeni start kabul edebilmesi için hattın yeniden HIGH görülmesi gerekir.

`ST_WAIT_LINE_HIGH` geçişleri:

```text
r_RX_SYNC = 0 -> bekle
r_RX_SYNC = 1 -> ST_IDLE
```

Sürücü, senkronize hattın HIGH görüldüğü ilk yükselen sistem clock kenarında `ST_IDLE`'a geçer. `ST_WAIT_LINE_HIGH` içindeki davranış:

| Öğe | `ST_WAIT_LINE_HIGH` davranışı |
|---|---|
| NCO | Etkin değildir; accumulator `0`'dır. |
| Örnekleme fazı | İlerlemez. |
| Start adayı | Kabul edilmez. |
| Byte ve hata pulse'ları | Üretilmez. |
| Data register | Değişmez. |

`ST_IDLE`'a geçilen kenarda start kabul edilmez; yeni karakter için sonraki senkronize `1 -> 0` geçişi gerekir. Start'ın yeniden kabul edilebilir olması yalnız FSM durumundan çıkar; ayrı bir `r_START_ARMED` register'ı yoktur. Yalnız parity hatası olan karakter framing kurtarması gerektirmez.

Break'e özgü port veya pulse, kalıcı (sticky) hata, fatal ya da reset isteği ağı eklenemez.

## Modül geneli reset ve fallback

### Senkron active-low reset

`i_RST_N` aktifken `P_SYNC` şu değerleri yükler:

```text
r_RX_META   = 1
r_RX_SYNC   = 1
r_RX_SYNC_D = 1
```

`P_CONTROL` şu değerleri yükler:

```text
r_STATE                = ST_IDLE
r_BAUD_ACC             = 0
r_BIT_PHASE            = 1
r_STOP_PHASE           = 1
r_SAMPLE_A             = 0
r_SAMPLE_B             = 0
r_BIT_INDEX            = 0
r_BYTE_DATA            = 0
r_PARITY_ACC           = 0
r_PARITY_ERROR_SEEN    = 0
r_FRAMING_ERROR_SEEN   = 0
r_BYTE_VALID_P         = 0
r_PARITY_ERROR_P       = 0
r_FRAMING_ERROR_P      = 0
```

`i_RST_N` çıkışlara combinational koşul olarak bağlanmaz. Reset kalktıktan sonra `ST_IDLE` senkronize bir düşen kenar bekler.

### Illegal-state fallback ve kurtarma sınırı

Fallback, geçersiz bir duruma (`when others`) düşüldüğünde uygulanan reset eşdeğeri yerel temizlemedir. Enum FSM bütün yasal durum literallerinin geçişlerini açıkça işler; sentez aracı `when others` dalını korursa bu dal ek bir savunma katmanı (defense-in-depth) sağlar. Standart enum RTL ulaşılabilir bir illegal kodlamayı ya da taşınabilir hard-SEU kurtarmasını garanti etmez.

Dal simülasyon veya implementation modelinde erişilebilirse şu assertion verilir:

```vhdl
assert false
    report "UART_RX_DRIVER illegal FSM state"
    severity failure;
```

Dal şu yerel temizleme atamalarını yapar:

```text
r_STATE                = ST_IDLE
r_BAUD_ACC             = 0
r_BIT_PHASE            = 1
r_STOP_PHASE           = 1
r_SAMPLE_A/B           = 0
r_BIT_INDEX            = 0
r_BYTE_DATA            = 0
r_PARITY_ACC           = 0
r_PARITY_ERROR_SEEN    = 0
r_FRAMING_ERROR_SEEN   = 0
r_BYTE_VALID_P         = 0
r_PARITY_ERROR_P       = 0
r_FRAMING_ERROR_P      = 0
```

Fallback senkronizer register'larını sürmez; `P_SYNC` normal çalışmaya devam eder. Temizleme en iyi çaba (best-effort) düzeyindedir: parity veya framing diagnostic'i, `ILLEGAL_STATE_P` ya da `FATAL` üretmez ve o sırada alınan fiziksel karakterin kurtarılması garanti edilmez.

Illegal state veya kontrol durumu bozulmasından sonra garantili yeniden başlangıç yalnız senkron sistem resetidir. Hard-SEU kurtarması ayrı bir sistem gereksinimidir; istenirse açık vektör kodlaması ve geçerlilik çözümü, sentezde safe-FSM kuralı ve sentez sonrası fault-injection doğrulaması gerekir.

### Reset ve fallback değişmezleri

```text
reset -> output pulses 0, data 0, state IDLE
reset release HIGH line -> false start yok
illegal-state branch retained/reached -> assertion + best-effort local cleanup
guaranteed recovery -> synchronous system reset
best-effort cleanup -> no parity/framing/fatal pulse
```

### Mimari değişiklik sayılan değişiklikler

Oversampling oranının, çıkış arayüzünün, stop doğrulama anlamının, faz tanımının, CDC kademe sayısının veya karakter sonucu zamanlamasının değiştirilmesi mimari değişikliktir.

## Zamanlama ve fiziksel kısıtlar

### Senkronizer fiziksel attribute'ları

```vhdl
attribute ASYNC_REG : string;
attribute ASYNC_REG of r_RX_META : signal is "TRUE";
attribute ASYNC_REG of r_RX_SYNC : signal is "TRUE";

attribute SHREG_EXTRACT : string;
attribute SHREG_EXTRACT of r_RX_META : signal is "NO";
attribute SHREG_EXTRACT of r_RX_SYNC : signal is "NO";
```

`r_RX_SYNC_D` bu attribute'ların kapsamına alınmaz.

### Asenkron sınır ve XDC kısıtları

| Port | Rol |
|---|---|
| `i_UART_RX` | Tek asenkron UART giriş noktası. |

| Top-level XDC yolu veya hedefi | Kısıt |
|---|---|
| `i_UART_RX` → `r_RX_META/D` | False-path yapılır; kısıtsız bırakılmaz. |
| `r_RX_META -> r_RX_SYNC` | Normal register'dan register'a timing analizi korunur; false-path yapılmaz. |
| İki senkronizer kademesi | Aynı clock altında normal yerleşim ve timing analizi korunur. |

Kavramsal constraint:

```tcl
set_false_path \
    -from [get_ports i_UART_RX] \
    -to   [get_pins <uart_rx_driver_instance>/r_RX_META_reg/D]
```

Build script sentezlenmiş cell'in ve hiyerarşinin gerçek adını kendisi çözer; kısıta sabit bir hiyerarşi adı gömülmez.

False-path yalnız asenkron port ile ilk metastability yakalama FF'inin D pini arasındaki timing arc'ını analiz dışı bırakır. Veri kaybını veya metastability'nin ikinci kademeye yayılmasını engellemez; CDC ve yerleşim ayrıca denetlenir.

### CDC kabulü

CDC raporu şu koşulları sağlamalıdır:

```text
raw async pin functional fanout = yalnız r_RX_META/D
r_RX_META functional fanout     = yalnız r_RX_SYNC/D
FSM raw async endpoint          = 0
synchronizer stages             = 2
```

| Öğe | Kısıt |
|---|---|
| `r_RX_SYNC_D` | Kenar geçmişi register'ıdır; CDC kademesi sayılmaz ve `ASYNC_REG` değildir. |
| Kademe sayısı | Generic olamaz. |
| Senkronizer zinciri | Debounce veya glitch filtresi eklenemez. |
| CDC attribute'ları | Zorunludur. |

### Timing, throughput ve kaynak

| Özellik | Kural veya değer |
|---|---|
| Gerçek clock | Yalnız `i_CLK`. |
| `s_SAMPLE_FIRE` | Clock-enable olarak kullanılan bir olaydır. |
| Generated veya gated clock | Yoktur. |
| Üretim profilinde 16× iç örnekleme hızı | 14.7456 MHz. |
| UART byte düzeyinde backpressure | Yoktur. |
| Throughput | Hat hızıyla sınırlıdır; her karakter tek terminal kenarı (tek sonuç olayı) üretir. Öncelikler [Global öncelik sırası](#global-öncelik-sırası) altında verilir. |
| BRAM, DSP, RAM çıkarımı | Yoktur. |

Muhtemel critical path'ler:

```text
baud accumulator compare -> add/sub register
sample A/B + current line -> majority -> state/data/error register
parity accumulator compare -> error-seen register
```

Sentez ve timing kabul ölçütleri:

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
DSP = 0
```

Onaylanmış bir baud uyumsuzluğu toleransı yoktur: üretim profili dahil hiçbir generic kombinasyonu için tolerans yüzdesi garanti edilmez. Ölçülen geçti/kaldı sınırı doğrulama raporuna kaydedilir.

## Doğrulama

Ayrı bir verification altyapısı gerekmez. Statik configuration-negative koşumlarında elaboration helper'ının assertion'ı `severity failure` üretmelidir.

Configuration-negative koşumda beklenen assertion doğru sebeple oluşmalıdır. Standart enum RTL'de kaynak düzeyinde "illegal state force" taşınabilir bir doğrulama yöntemi değildir; hard-SEU koşullarında [Illegal-state fallback ve kurtarma sınırı](#illegal-state-fallback-ve-kurtarma-sınırı) geçerlidir. Aşağıdaki koşumlar self-checking VHDL-2008 koşumlarıdır.

### Yapılandırma ve helper

| Koşum | Kontrol |
|---|---|
| 1 | Üretim profili `100 MHz / 921600 / 8N1` elaboration. |
| 2 | `16*baud` çarpım taşması negatif koşumu. |
| 3 | `16*baud > clock` negatif koşumu. |
| 4 | `16*baud = clock` sınırında her clock'ta sample fire. |

### Reset ve senkronizer

| Koşum | Kontrol |
|---|---|
| 5 | Reset altında bütün çıkış ve karakter bağlamı değerleri. |
| 6 | Fiziksel hat HIGH iken reset kalktıktan sonra sahte start olmaması. |
| 7 | Fiziksel hat LOW iken reset kalktıktan sonra en fazla bir framing terminali ve wait-high. |
| 8 | İki kademeli senkronizasyon gecikmesi. |
| 9 | `r_RX_SYNC_D`'nin sürekli geçmiş davranışı. |
| 10 | Ham pinin işlevsel mantığa fanout vermediğinin yapısal kontrolü. |

### Start doğrulama

| Koşum | Kontrol |
|---|---|
| 11 | Normal düşen kenar ve geçerli LOW start. |
| 12 | Start çoğunluğunun sekiz truth-table kombinasyonu. |
| 13 | Kısa LOW glitch → sessiz sahte start. |
| 14 | Sürekli LOW → doğrulanmış frame, tek framing hatası, wait-high. |
| 15 | Sahte start sonrası yeni HIGH→LOW ile kurtarma. |
| 16 | IDLE'da hattın yalnız LOW olmasının start üretmemesi. |

### Kesirli NCO ve faz

| Koşum | Kontrol |
|---|---|
| 17 | Üretim profilinde örnekleme aralığı dağılımında 6 ve 7 clock'luk aralıklar. |
| 18 | Uzun koşumda örnek sayısının modulo referans modeline eşitliği. |
| 19 | `n_k = ceil(k*FCLK/FS)` olay zamanı kontrolü. |
| 20 | İlk örnekleme fazı 1'in yaklaşık 1/16 bitte oluşması. |
| 21 | Faz 7/8/9'un fiziksel 7/16, 8/16, 9/16 noktalarına yerleşmesi. |
| 22 | IDLE ve WAIT_LINE_HIGH sırasında sample fire olmaması. |
| 23 | Frame içi bit ve durum sınırında accumulator kalanının korunması. |
| 24 | İki ardışık frame başlangıcında accumulator'ın yeniden sıfırlanması. |

### Çoğunluk ve eski üçüncü örnek

| Koşum | Kontrol |
|---|---|
| 25 | Ortak çoğunluk helper'ının sekiz kombinasyonu. |
| 26 | `A=0, B=0, current C=1 -> 0`. |
| 27 | `A=1, B=1, current C=0 -> 1`. |
| 28 | Eski sample-C zıt değerdeyken kararın mevcut hat değeriyle doğru kalması. |
| 29 | Start, data, parity ve stop sınıflarının tamamında eski üçüncü örnek için yönlendirilmiş test. |

### Data birleştirme

| Koşum | Kontrol |
|---|---|
| 30–33 | Sırasıyla `x"00"`, `x"FF"`, `x"55"`, `x"AA"`. |
| 34–35 | `x"01"` ile D0, `x"80"` ile D7 konumu. |
| 36 | Her data bitinde tek örnek bozulduğunda çoğunluk kararıyla doğru byte elde edilmesi. |
| 37 | Her data bitinde iki örnek bozulduğunda kararın tersine dönmesi. |
| 38 | Bit index'in yalnız faz 16 sınırında ilerlemesi. |

### Parity koşumları

| Koşum | Kontrol |
|---|---|
| 39 | `PARITY_NONE`: ST_PARITY erişilemez; parity pulse 0. |
| 40–41 | EVEN: çift sayıda 1 + parity 0; tek sayıda 1 + parity 1. |
| 42 | EVEN yanlış parity → yalnız parity hatası. |
| 43–44 | ODD: çift sayıda 1 + parity 1; tek sayıda 1 + parity 0. |
| 45 | ODD yanlış parity → yalnız parity hatası. |
| 46 | Parity çoğunluğunda tek örnek gürültü toleransı. |
| 47 | Parity uyuşmazlığından sonra stop doğrulamasının sürmesi. |

### Stop ve framing

| Koşum | Kontrol |
|---|---|
| 48 | `STOP_BITS_1`: geçerli 7/8/9 çoğunluğu. |
| 49 | `STOP_BITS_1`: dört LOW çoğunluk kombinasyonu → framing. |
| 50–53 | `STOP_BITS_1_5`: pencere çiftleri sırasıyla geçerli/geçerli, geçersiz/geçerli, geçerli/geçersiz, geçersiz/geçersiz. |
| 54–57 | `STOP_BITS_2`: pencere çiftleri sırasıyla geçerli/geçerli, geçersiz/geçerli, geçerli/geçersiz, geçersiz/geçersiz. |
| 58 | Son çoğunluk ilk framing kaynağıyken aynı terminal kenarında framing pulse'u. |
| 59 | Önceden görülmüş framing hatası ile geçerli son çoğunluğun birleşimi. |
| 60 | Stop kuyruğu: son gerekli pencereden sonraki düşen kenarın yeni start adayı olması. |
| 61 | Gerekli pencere dışındaki tek kısa glitch'in framing üretmemesi. |

### Çıkış pulse'u ve kurtarma

| Koşum | Kontrol |
|---|---|
| 62 | Geçerli karakter → yalnız bir clock'luk BYTE_VALID. |
| 63 | Yalnız parity hatası → yalnız parity pulse'u. |
| 64 | Yalnız framing hatası → yalnız framing pulse'u. |
| 65 | Parity + framing → aynı clock'ta iki pulse; valid 0. |
| 66 | Bütün pulse'ların tam bir clock sürmesi. |
| 67 | BYTE_DATA'nın valid pulse'u boyunca kararlı olması. |
| 68 | Hatalı karakterde data değerinin işlevsel olarak kullanılmaması. |
| 69 | Framing sonrası stuck-low hatta yalnız bir terminal pulse'u. |
| 70 | WAIT_LINE_HIGH sırasında uzun LOW boyunca yeni pulse olmaması. |
| 71 | HIGH görülünce IDLE'a dönüp start'ın yeniden kabul edilebilir olması. |
| 72 | HIGH sonrası yeni LOW frame'in kabulü. |

### Ardışık karakterler ve biçim matrisi

| Koşum | Kontrol |
|---|---|
| 73–78 | Ek idle olmadan sırasıyla `8N1`, `8E1`, `8O1`, `8N1.5`, `8N2`, `8E2` karakterleri; `8N1` koşumunda iki karakter. |
| 79 | Uzun ardışık byte akışında sıra scoreboard'u. |
| 80 | Önceki çıkış pulse'unun yeni start algılamasını bastırmaması. |

### Faz, baud farkı ve gürültü

| Koşum | Kontrol |
|---|---|
| 81 | Start kenarının sistem clock fazına göre bir periyot boyunca taranması. |
| 82–84 | Verici baud sapması sırasıyla `+/-0.5%`, `+/-1%`, `+/-2%`. |
| 85 | Daha geniş tarama ile ölçülen geçti/kaldı tolerans sınırı. |
| 86 | Rastgele tek örnek hat gürültüsü. |
| 87 | Rastgele faz + baud sapması + gürültü birleşimi. |

Baud sapması koşumları ve geniş tarama ölçüm amaçlıdır: üç sapma koşumunda hatasız karakter alımı geçme koşulu değildir. Sonuçlar [Timing, throughput ve kaynak](#timing-throughput-ve-kaynak) altındaki tolerans kuralına göre raporlanır.

### Reset ve fallback koşumları

| Koşum | Kontrol |
|---|---|
| 88–89 | Sırasıyla `ST_IDLE` ve `ST_START` içinde reset. |
| 90 | `ST_DATA` içinde bütün bit index'lerinde reset. |
| 91 | `ST_PARITY` içinde reset. |
| 92 | `ST_STOP` içinde bütün gerekli pencerelerde reset. |
| 93 | `ST_WAIT_LINE_HIGH` içinde reset. |
| 94 | Reset sonrası pulse, data ve karakter bağlamı değerleri. |
| 95 | Bütün yasal durumlarda senkron reset sonrası çevrimde `ST_IDLE`, sıfır pulse ve temiz karakter bağlamı. |
| 96 | Sentez aracı `when others` dalını koruyor ve hedef teknoloji durum biti fault injection'ını destekliyorsa teknolojiye özgü best-effort temizleme koşumu; taşınabilir RTL kabul testi değildir. |
| 97 | Garantili kurtarma yolunun senkron sistem reseti ile doğrulanması. |

### Rastgele ve entegrasyon

| Koşum | Kontrol |
|---|---|
| 98 | Her parity ve stop elaboration kombinasyonunda rastgele UART dalga biçimi + scoreboard. |
| 99 | Rastgele reset enjeksiyonu. |
| 100 | Rastgele sahte start, stuck-low ve kurtarma dizisi. |
| 101 | Geçerli karakterde byte tüketici sınırında bir clock `BYTE_VALID=1` ve kararlı `BYTE_DATA`. |
| 102 | Parity veya framing hatasında `BYTE_VALID=0` ve ilgili hata pulse'ları. |
| 103 | Tüketici kapasitesinden bağımsız olarak `BYTE_VALID` pulse'unun uzatılmaması ve tekrarlanmaması. |
| 104 | Dört çıkışın yalnız register alias'ı olduğunun yapısal kontrolü. |

### Sentez, CDC ve timing

| Koşum | Kontrol |
|---|---|
| 105 | Tam iki clocked process. |
| 106 | Sentezlenebilir ve shared variable sayısı 0. |
| 107 | Combinational sonraki durum process'i sayısı 0. |
| 108 | Gated ve generated clock sayısı 0. |
| 109–110 | İki senkronizer register'ında `ASYNC_REG=TRUE` ve `SHREG_EXTRACT=NO`. |
| 111 | Ham pin fanout'u yalnız ilk kademe. |
| 112 | İlk kademeden ikinci kademeye giden yol false-path değil. |
| 113 | Asenkron porttan ilk kademe D pinine giden yol bilinçli olarak kısıtlanmış (false-path). |
| 114 | Kısıtsız endpoint 0. |
| 115 | Latch, birden fazla sürücü ve combinational döngü 0. |
| 116 | BRAM 0, DSP 0. |
| 117 | 100 MHz OOC timing kapanışı. |
| 118 | Dokuz parity ve stop generic kombinasyonunda OOC elaboration ve sentez. |
