# communication — Haberleşme alt sistemi entegrasyon mimarisi

`communication`, haberleşme alt sisteminin generic almayan structural üst entity'sidir. 12 doğrudan instance'ı tek clock (`i_CLK`) ve senkron active-low reset (`i_RST_N`) ile bağlar; yapılandırma değerlerini package sabitlerinden child generic'lerine aktarır. Host komutları `i_UART_RX` pininden RX_PARSER'a, oradan RX paket tamponuna ve Dispatcher'a gelir. Scheduler, `i_ALGORITHM_ACTIVE` ve `i_ALGORITHM_OUTPUT_VALID_P` ile algoritmanın RAM'i kullandığı aralığı izler ve Engine'e aynı anda en çok bir iş verir. Engine algoritma RAM'ine yalnız `o_RAM_EN`, `o_RAM_WE`, `o_RAM_ADDR`, `o_RAM_DIN` ve `i_RAM_DOUT` portlarından ulaşır, yanıt ve telemetry mesajlarını TX paket tamponuna yazar; TX_PARSER bu mesajları `o_UART_TX` pininden gönderir. Top'taki tek register, TX tamponunda bir paketin okunup bitirildiğini (son byte ya da DROP) bir clock gecikmeyle Scheduler'a bildirir.

## Amaç ve sistem konumu

`communication` (`structural` architecture), gerçek sistem top entity'sinin altındaki entegrasyon katmanıdır. Her sinyalin tek sürücüsünü ve fan-out'ları kurar, UART, RAM ve algoritma dış sınırını bağlar. Child, bir entity'nin içinde instance edilen alt entity'dir. Top'ta yalnız şu yerel mantık bulunabilir: diagnostic hatlarının tek vektörde birleştirilmesi, PTF hata hatlarının OR ile birleştirilmesi ve TX PSB okuma tarafının serbest bırakma gözlemi; bu gözlem, top'taki register yasağının istisnası olarak tek register kullanır.

Bu belge `communication` entity'si için tek bağlayıcı entegrasyon sözleşmesidir.

Top'ta transaction FSM'i, timeout veya faz sayacı, mode durumu, descriptor önbelleği, protokol çözücü, adres dönüştürücü veya RAM arbitrasyonu bulunmaz. Yeni haberleşme protokolü, Scheduler veya işlem yürütücüsü eklenmez. Bu belgede açıkça değiştirilmeyen child FSM, paket, handshake, depolama ve hata davranışlarını ilgili modül sözleşmeleri belirler.

### Hiyerarşi ve instance'lar

```text
communication
│
├── RX_PARSER
│   └── RX_CONTROLLER
│       └── UART_RX_DRIVER
│
├── RX_PACKET_STAGING_BUFFER
├── RX_TRANSACTION_DISPATCHER
│   └── GET_RAM_DUPLICATE_GUARD
│
├── SET_RAM_PTF
├── GET_REG_PTF
├── GET_RAM_PTF
│
├── REG_MAP
├── COMM_SCHEDULER
├── TELEMETRY_MODULE
├── COMM_TRANSACTION_ENGINE
│   ├── ALGORITHM_BRAM_ACCESS_CONTROLLER
│   └── GENERIC_TX_MESSAGE_WRITER
│
├── TX_PACKET_STAGING_BUFFER
│
└── TX_PARSER
    └── UART_TX_DRIVER
```

Her PTF bir `PACKET_STAGING_BUFFER` child'ı içerir. RX PSB, TX PSB ve üç PTF'nin child PSB'leri aynı generic entity'nin birbirinden bağımsız instance'larıdır; bank ve durum paylaşmazlar.

| Instance | Entity | Port sayısı | Generic sayısı | Kaynak |
|---|---|---:|---:|---|
| `u_rx_parser` | `RX_PARSER` | 20 | 7 | [RX_PARSER](rx_parser.md) |
| `u_rx_psb` | `PACKET_STAGING_BUFFER` | 13 | 2 | [PACKET_STAGING_BUFFER](packet_staging_buffer.md) |
| `u_dispatcher` | `RX_TRANSACTION_DISPATCHER` | 28 | 0 | [RX_TRANSACTION_DISPATCHER](rx_transaction_dispatcher.md) |
| `u_set_ram_ptf` | `PACKET_TRANSACTION_FIFO` | 15 | 5 | [PACKET_TRANSACTION_FIFO](packet_transaction_fifo.md) |
| `u_get_reg_ptf` | `PACKET_TRANSACTION_FIFO` | 15 | 5 | [PACKET_TRANSACTION_FIFO](packet_transaction_fifo.md) |
| `u_get_ram_ptf` | `PACKET_TRANSACTION_FIFO` | 15 | 5 | [PACKET_TRANSACTION_FIFO](packet_transaction_fifo.md) |
| `u_reg_map` | `REG_MAP` | 32 | 3 | [REG_MAP](reg_map.md) |
| `u_scheduler` | `COMM_SCHEDULER` | 38 | 0 | [COMM_SCHEDULER](scheduler.md) |
| `u_telemetry` | `TELEMETRY_MODULE` | 34 | 0 | [TELEMETRY_MODULE](telemetry_module.md) |
| `u_engine` | `COMM_TRANSACTION_ENGINE` | 60 | 0 | [COMM_TRANSACTION_ENGINE](comm_transaction_engine.md) |
| `u_tx_psb` | `PACKET_STAGING_BUFFER` | 13 | 2 | [PACKET_STAGING_BUFFER](packet_staging_buffer.md) |
| `u_tx_parser` | `TX_PARSER` | 14 | 4 | [TX_PARSER](tx_parser.md) |

Top; `RX_CONTROLLER`, `UART_RX_DRIVER`, `UART_TX_DRIVER`, `GET_RAM_DUPLICATE_GUARD` (Guard), `ALGORITHM_BRAM_ACCESS_CONTROLLER` (BRAM controller) ve `GENERIC_TX_MESSAGE_WRITER` entity'lerini doğrudan instance etmez. `SET_REG_PTF`, ikinci bir UART sarmalayıcısı veya ek RAM controller'ı bulunmaz.

### Bileşen bağımlılıkları ve uyarlama

| Belge / bileşen | Entegrasyon kuralı ve davranış sınırı |
|---|---|
| [RX_PARSER](rx_parser.md) | Controller child'ını, UART ve FIFO generic'lerini ve fiziksel RX girişini kullanır. Wire, CRC ve normalize FSM semantiği korunur. |
| [RX_CONTROLLER](rx_controller.md), [UART_RX_DRIVER](uart_rx_driver.md) | UART_RX_DRIVER `COMM_CONFIG_PKG` adını kullanmaz. Entity, byte ve UART davranışı korunur. |
| [TX_PARSER](tx_parser.md) | UART TX Driver child'ını, profil generic'lerini ve fiziksel TX çıkışını kullanır; BYTE_DONE'u dışarı aktarır. Eski byte portları parser içinde yerel sinyal olur. CRC ile normal ve hata terminali semantiği korunur. |
| [TX_DRIVER](tx_driver.md) | Parent'ı TX_PARSER'dır; tek instance vardır; driver entity'si değişmez. |
| [COMM_TRANSACTION_ENGINE](comm_transaction_engine.md) | [`o_INTERNAL_FAULT_P` semantiği](comm_transaction_engine.md#o_internal_fault_p-semantiği) ve [COMMIT/CANCEL terminal kuralı](#scheduler-cancel-ile-commit-yarışı) uygulanır. Mevcut handshake korunur; top'a yeni state veya port eklenmez. |
| [REG_MAP](reg_map.md) | Native RD_ERROR için [diagnostic sahipliği](#diagnostic-slotları-ve-hata-sahipliği) altındaki tek sahip kuralına tabidir: REG_MAP aynı sebebi diagnostic olarak yeniden saymaz. Entity, normal okuma, SET ve commit davranışı değişmez. |
| [COMM_SCHEDULER](scheduler.md) | [Ledger terminal kodlaması](scheduler.md#tx-ledger-ve-terminal-gözlemleri) ve [deadline ve commit sınırı](scheduler.md) COMMIT/CANCEL kuralını kullanır. Yeni Scheduler portu eklenmez, ACTIVE yalnız pulse'a dönüştürülmez; mevcut ledger sınırı korunur. |
| [PACKET_TRANSACTION_FIFO](packet_transaction_fifo.md) | Production 512 tablosu generated servis sabitlerine bağlanır; kapasite sahibi [package değer sahipliği](#package-değer-sahipliği) ile hizalanır. GET ve SET FIFO davranışı değişmez. |
| [Ortak RTL package sözleşmesi](ortak_rtl_package_sozlesmesi.md) | Canonical kapasite ve profil adları ile generated diagnostic indeks alias bağları kullanılır; bağımsız ikinci bir sayısal değer kaynağı oluşturulmaz. |
| [Communication artifact generator](../01_GENERATOR/communication_artifact_generator.md) | Telemetry maksimumu [kapasite tablosundaki varsayılana](#kapasite-ve-boyutlandırma) tabidir. Canonical registry alias'ları için mevcut indeksli metadata sunulur. Dört generated package sınırı ve wire geometrisi korunur. |

### V1 kapsamı

Child mimarileri değişmeden kullanılır; entegrasyon için yeni bağımsız runtime entity gerekmez. V1 şunları kapsamaz: kalıcı peer stall sonrası sistem düzeyinde toparlanma, hataya dayanıklı (fault-tolerant) RAM, ek debug ve health pinleri.

## Yapılandırma ve entity arayüzü

### Entity ve portlar

`communication` generic almaz; derleme zamanı yapılandırmasını package bağlarından alır. Dış sınırı 11 porttur.

```vhdl
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity communication is
    port (
        i_CLK                       : in  std_logic;
        i_RST_N                     : in  std_logic;
        i_UART_RX                   : in  std_logic;
        o_UART_TX                   : out std_logic;
        i_ALGORITHM_ACTIVE          : in  std_logic;
        i_ALGORITHM_OUTPUT_VALID_P  : in  std_logic;
        o_RAM_EN                    : out std_logic;
        o_RAM_WE                    : out std_logic;
        o_RAM_ADDR                  : out std_logic_vector(15 downto 0);
        o_RAM_DIN                   : out std_logic_vector(7 downto 0);
        i_RAM_DOUT                  : in  std_logic_vector(7 downto 0)
    );
end entity communication;
```

| Port | Sözleşme |
|---|---|
| `i_CLK`, `i_RST_N` | Tek clock; senkron active-low reset. |
| `i_UART_RX`, `o_UART_TX` | Asenkron RX pini ve registered TX pini. Harici byte-stream arayüzü yoktur. |
| `i_ALGORITHM_ACTIVE` | Algoritmanın bütün RAM etkilerini ve gerekli okuma dönüşlerini kapsayan seviye sinyalidir; başlangıç pulse'u değildir. |
| `i_ALGORITHM_OUTPUT_VALID_P` | Sonucun geçerli olduğunu bildiren bir clock'luk pulse'tur; RAM'in serbest bırakıldığı veya algoritmanın bittiği (END) anlamına gelmez. |
| `o_RAM_EN`, `o_RAM_WE`, `o_RAM_ADDR`, `o_RAM_DIN`, `i_RAM_DOUT` | Algoritma RAM'inin COMM portu: 16-bit byte adresi, 8-bit veri, senkron okuma ve yazma. |

İki algoritma sinyali birbirinden türetilmez. Algoritma TDPRAM'i sistem seviyesinde `communication` dışında kalır ve algoritma tarafındaki RAM portu 64-bit'tir. Haberleşme RAM portunu yalnız Engine'in child'ı `ALGORITHM_BRAM_ACCESS_CONTROLLER` sürer. Üst sınırda diagnostic veya debug portu, çalışma zamanı UART yapılandırma portu, ayrı reset portu ve RAM sahiplik portu bulunmaz.

### Package değer sahipliği

| Package | Sahiplik |
|---|---|
| Generated `COMM_ADDRESS_CONFIG_PKG` | Dört servis maksimumunun, telemetry maksimumunun, adres ve namespace sabitlerinin ve protokol sabitlerinin tek sayısal sahibidir. |
| `MEM_LAYOUT_PKG`, `RAM_ADDRESS_MAP_PKG`, `REG_ADDRESS_MAP_PKG` | Mevcut generator'ın diğer çıktılarıdır. |
| `COMM_CONFIG_PKG` | Clock, UART, RX FIFO ve watchdog fiziksel profil bağlarını sunar. |
| `COMM_ENGINE_CONFIG_PKG` | RX PSB derinliği ve RAM stili dahil RX ve TX PSB kapasitelerini, PTF paket depolama kapasitelerini, REG geçici depolamasının yalnız style sabitini (`C_REG_SET_TEMP_RAM_STYLE`) ve Engine ile `GENERIC_TX_MESSAGE_WRITER` kapasite ve zamanlama profilini sahiplenir. REG SET payload sınırı, generated `COMM_ADDRESS_CONFIG_PKG`'nin sahiplendiği servis maksimumundan REG_MAP `G_MAX_SET_LENGTH_BYTES` ile gelir. |
| `COMM_SCHEDULER_CONFIG_PKG` | [Seçilmiş production periyot, bütçe ve deadline gereksinimlerini](scheduler.md#yapılandırma-ve-entity-arayüzü) taşır. Maliyet, guard ve rezerv sınırlarını Engine zamanlama profilinden ve mevcut Scheduler giderlerinden [ortak COMM_ENGINE_CONFIG_PKG ve Scheduler profil bağlarıyla](ortak_rtl_package_sozlesmesi.md#comm_engine_config_pkg-ve-scheduler-profil-bağları) türetir. Ters yönde package bağı kurulmaz. |

Yeni adres haritası generator'ı veya `INTERNAL_ADDRESS_MAP_PKG` eklenmez. Geriye dönük uyumluluk alias'ı yalnız selected-name eşlemesidir ve ikinci bir kullanıcı değeri yaratamaz.

### Canonical binding adları

Adaptör package'ları fiziksel ve profil sabitlerini entegrasyon API'si olarak sağlamalıdır.

| Package | Sabitler | Bağlama |
|---|---|---|
| COMM_CONFIG_PKG | `C_CLK_FREQUENCY_HZ` | RX Parser ve TX Parser üzerinden UART child'larına; zamanlama profiliyle aynı clock. |
| COMM_CONFIG_PKG | `C_UART_RX_BAUD_RATE`, `C_UART_RX_PARITY_MODE`, `C_UART_RX_STOP_BITS` | RX Parser → RX Controller → UART RX Driver. |
| COMM_CONFIG_PKG | `C_UART_TX_BAUD_RATE`, `C_UART_TX_PARITY_MODE`, `C_UART_TX_STOP_BITS` | TX Parser → UART TX Driver. |
| COMM_CONFIG_PKG | `C_UART_TX_PARITY_HALF_BITS`, `C_UART_TX_STOP_HALF_BITS`, `C_UART_TX_FRAME_HALF_BITS` | Generic'e bağlanmaz; yalnız `communication` içindeki elaboration zamanı TX half-bit kontrolünde kullanılır. TX_PARSER ve Driver yalnız dört profil generic'ini taşır. |
| COMM_CONFIG_PKG | `C_RX_FIFO_DEPTH_BYTES`, `C_RX_FIFO_RAM_STYLE` | [Ortak adapter'daki production tanımının](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) 1024-byte ve `"block"` seçimi COMM_CONFIG_PKG → RX_PARSER → RX_CONTROLLER üzerinden fiziksel byte FIFO'suna taşınır. |
| COMM_CONFIG_PKG | `C_RX_INTERBYTE_TIMEOUT_CYCLES` | [Ortak adapter'daki COMM_CONFIG_PKG production tanımında](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) seçilen değer RX_PARSER'ın seçilebilir cycle'ları sayan watchdog'una bağlanır; RX_CONTROLLER'a geçirilmez. |
| COMM_ENGINE_CONFIG_PKG | `C_RX_PSB_BANK_DEPTH_BYTES`, `C_RX_PSB_RAM_STYLE` | RX PSB |
| COMM_ENGINE_CONFIG_PKG | `C_TX_PSB_BANK_DEPTH_BYTES`, `C_TX_PSB_RAM_STYLE` | TX PSB |
| COMM_ENGINE_CONFIG_PKG | `C_SET_RAM_PTF_PAYLOAD_FIFO_DEPTH`, `C_SET_RAM_PTF_METADATA_DEPTH`, `C_SET_RAM_PTF_STAGING_RAM_STYLE` | SET_RAM PTF |
| COMM_ENGINE_CONFIG_PKG | `C_GET_REG_PTF_METADATA_DEPTH`, `C_GET_RAM_PTF_METADATA_DEPTH`, `C_GET_PTF_STAGING_RAM_STYLE` | GET PTF'leri |
| COMM_ENGINE_CONFIG_PKG | `C_REG_SET_TEMP_RAM_STYLE` | REG_MAP |

RX ve TX UART bağları değerleri eşit olsa da birbirinden örtük olarak türetilmez; TX half-bit sabitleri de RX'ten türetilmez.

### TX half-bit statik kontrolleri

`communication` elaboration katmanı, [modüle yerel saf helper'lar](tx_driver.md#helperların-yeri) ve [frame half-bit sayısı](tx_driver.md#fiziksel-frame-biçimi) kurallarına göre şu eşitlikleri statik assertion ile sınar:

| Sabit | Eşitlik |
|---|---|
| `C_UART_TX_PARITY_HALF_BITS` | `C_UART_TX_PARITY_HALF_BITS = parity_half_bits(C_UART_TX_PARITY_MODE)` |
| `C_UART_TX_STOP_HALF_BITS` | `C_UART_TX_STOP_HALF_BITS = stop_half_bits(C_UART_TX_STOP_BITS)` |
| `C_UART_TX_FRAME_HALF_BITS` | `C_UART_TX_FRAME_HALF_BITS = 2 + 16 + C_UART_TX_PARITY_HALF_BITS + C_UART_TX_STOP_HALF_BITS` |

Helper'lar `uart_tx_driver.vhd` ile ortak kullanılan `UART_TX_DRIVER_PKG`'den çağrılır; kopyalanmaz. Statik kontrol donanım ya da mantık üretmez. TX_PARSER COMM_CONFIG_PKG'ye bağımlı olmaz ve generic'lerini Driver'a değiştirmeden geçirir.

### Entegrasyon kuralları

Scheduler PTF portlarının formal adları `*_SERVICE_SIZE` olmalıdır; iç sinyal adı `s_*_LENGTH` kalabilir. [Tam bağlantı referansındaki](#tam-bağlantı-referansı-ve-child-entity-sınırları) generic association'lar child profillerini açıkça bağlar. `open` ve tie-off yalnız [PTF tüketimi ve Engine iş kabulü](#ptf-tüketimi-ve-engine-iş-kabulü) altındaki GET payload kanallarında kullanılır.

### Uygulama ve derleme sırası

1. Generated temel package'lar.
2. Ortak tip ve adapter package'ları.
3. Engine kapasite ve zamanlama config'i.
4. Scheduler config'i.
5. Leaf UART: önce `UART_TX_DRIVER_PKG`, sonra UART_TX_DRIVER; bunlardan bağımsız olarak UART_RX_DRIVER; ardından PSB, Guard, BRAM access controller ve `Writer`.
6. RX Controller, PTF, REG_MAP.
7. Parser'lar, Telemetry, Engine, Scheduler.
8. `communication`.

`UART_TX_DRIVER_PKG`, `COMM_PKG`'den sonra derlenir; top'taki TX half-bit statik kontrolü onu kullanır. Gerekli package body'leri, sabit ve helper elaboration'ından önce derlenmiş olmalıdır. Package'lar arasında döngüsel bağımlılık kurulmaz.

Sıra bağları şunlardır: UART_RX_DRIVER, RX_CONTROLLER'dan önce; RX_CONTROLLER, RX_PARSER'dan önce; UART_TX_DRIVER, TX_PARSER'dan önce; RX_TRANSACTION_DISPATCHER, child'ı Guard'dan sonra ve `communication`'dan önce derlenir. RX_TRANSACTION_DISPATCHER'ın RX Controller, PTF, REG_MAP, Parser'lar, Telemetry, Engine ve Scheduler ile sıra bağı yoktur.

[Child entity sınırlarındaki](#tam-bağlantı-referansı-ve-child-entity-sınırları) parser entity değişiklikleri ve nested child port map'leri, gerçek profil, package ve child kaynaklarıyla VHDL derlemesinden ve entegrasyon testinden geçirilmelidir.

## Ortak tipler ve iç paket biçimleri

| Kavram | Sahip ve canonical tip |
|---|---|
| Job enum | `COMM_ENGINE_PKG.t_engine_job_type`; Scheduler ve Engine aynı tipi kullanır. `t_comm_job_type` kullanılmaz. |
| TX ve session payload uzunluğu (session: Engine START ile başlayıp SESSION_DONE veya SESSION_ERROR ile biten telemetry yürütme oturumu) | `COMM_ENGINE_PKG.t_tx_payload_length = unsigned(15 downto 0)` |
| REG okuma context'i (REG okumasının HOST mu INTERNAL_TELEMETRY mi olduğunu belirtir) | `REG_MAP_PKG.t_reg_read_context` |
| Descriptor indeksi | `REG_MAP_PKG.t_telemetry_descriptor_index`; aralık 0..count−1 |
| Etkin descriptor sayısı | `REG_MAP_PKG.t_telemetry_enabled_count`; aralık 0..count |
| Diagnostic vektörü | `REG_MAP_PKG.t_diag_event_vector`; sabit 26-slot RTL diagnostic kataloğu. Generated `C_DIAG_SLOT_COUNT` ile uzunluk eşitliği [elaboration denetimiyle](#diagnostic-slotları-ve-hata-sahipliği) zorlanır. |
| UART parity, stop ve PTF modu | `COMM_PKG.t_uart_parity_mode`, `t_uart_stop_bits`, `t_packet_mode` |
| PTF servis boyu ve native adres ve uzunluk portları (native: Engine'in REG_MAP veya BRAM controller'a doğrudan verdiği isteğin adresi ve uzunluğu) | Kaynak entity'deki `std_logic_vector(15 downto 0)` korunur. |
| Telemetry toplamı | Aynı genişlik gerekçesiyle bağımsız bir SLV tipi yaratılmaz. |

Top enum'u yeniden tanımlamaz. Bağlar selected-name ile yazılır, çünkü benzer adlı package'ların `use ... all` ile açılması kapsam çakışması yaratır. Genişlik ve indeks aralıkları package tanımlarıyla doğrulanmalıdır. [Ortak RTL package sahipliği](ortak_rtl_package_sozlesmesi.md) kuralları uygulanır.

| İç biçim | Byte alanları |
|---|---|
| RX normalized, 7 byte | TYPE(1), DUPLICATE_KEY(2), INTERNAL_ADDR(2), SERVICE_SIZE(2) |
| PTF metadata, 4 byte | INTERNAL_ADDR(2), SERVICE_SIZE(2) |
| TX logical, 5 byte | MESSAGE_TYPE(1), MESSAGE_CONTEXT(2), PAYLOAD_LENGTH(2) |

İki byte'lık alanlar big-endian'dır. SET'te payload metadata'nın ardından gelir; GET isteklerinde gelen payload yoktur.

## Kapasite ve boyutlandırma

```text
RX_HEADER = COMM_CONFIG_PKG.C_RX_NORMALIZED_HEADER_BYTES = 7
PTF_HEADER = COMM_CONFIG_PKG.C_PTF_HEADER_BYTES = 4
TX_HEADER = COMM_ENGINE_PKG.C_TX_MESSAGE_HEADER_BYTES = 5

C_RX_PSB_BANK_DEPTH_BYTES = RX_HEADER + max(SET_RAM_MAX, SET_REG_MAX)
C_MAX_TX_PAYLOAD_BYTES = max(GET_RAM_MAX, GET_REG_MAX, TELEMETRY_MAX)
C_TX_PSB_BANK_DEPTH_BYTES = TX_HEADER + C_MAX_TX_PAYLOAD_BYTES

SET_RAM_PTF.G_MAX_LENGTH = C_MAX_SERVICE_SIZE_SET_RAM
GET_RAM_PTF.G_MAX_LENGTH = C_MAX_SERVICE_SIZE_GET_RAM
GET_REG_PTF.G_MAX_LENGTH = C_MAX_SERVICE_SIZE_GET_REG

REG_MAP.G_MAX_SET_LENGTH_BYTES = C_MAX_SERVICE_SIZE_SET_REG
REG_MAP.G_MAX_READ_LENGTH_BYTES = C_MAX_SERVICE_SIZE_GET_REG
```

Bank derinlikleri gerekli minimuma eşit bağlanır; daha büyük bir hedef kapasite aynı profil sahibinde açıkça tanımlanmalıdır. Başlık dahil toplamlar checked elaboration ile yeterince geniş bir tipte hesaplanır: 16-bit `LENGTH` doğrudan 5+L, 7+L veya 13+L toplam sayacı olarak kullanılamaz.

| Kapasite / profil | Kısıt |
|---|---|
| `C_TX_PSB_BANK_DEPTH_BYTES` | En az `TX_HEADER + C_MAX_TX_PAYLOAD_BYTES` olmalıdır. Daha büyük kapasitede de `Writer`'ın `C_MAX_MESSAGE_BYTES` tavanı bu toplamdır; ek alan kullanılmaz. |
| SET payload FIFO derinliği | ≥ SET_RAM_MAX. Production bağı `COMM_ENGINE_CONFIG_PKG.C_SET_RAM_PTF_PAYLOAD_FIFO_DEPTH`'tir; eşitsizlik [PTF generic kuralında](packet_transaction_fifo.md#genericler) SET_RAM PTF elaboration'ında zorlanır, communication'da ayrı denetim yapılmaz. |
| Bütün metadata derinlikleri | ≥ 1 |
| SET PTF staging stili | `block` |
| GET PTF staging stili | `distributed` |
| GET `G_PAYLOAD_FIFO_DEPTH` | `1`; ortak pozitif generic için geçerli bir yer tutucudur. GET için payload RAM'i veya gizli payload kapasitesi oluşturulmaz. |
| `C_MAX_TELEMETRY_PAYLOAD_BYTES` | Tek generator girdisinden gelen compile-time parametredir; varsayılanı 512 byte'tır. Top veya child'larda production literal'i olarak yazılmaz; runtime port veya register eklenmez. |

Telemetry maksimumu değişince generator doğrulaması, ona bağlı kapasiteler ve timing sınırları birlikte güncellenir. Geçerli aralık ve ret koşulu [generator sözleşmesine](../01_GENERATOR/communication_artifact_generator.md) tabidir.

## RX yolu ve Dispatcher

| Kanal veya sinyal | Bağlantı ve sahiplik |
|---|---|
| `i_UART_RX → RX_PARSER(RX_CONTROLLER/UART_RX_DRIVER) → RX PSB → Dispatcher` | Doğrudan bağlanır; top FIFO, register veya mux eklemez. |
| Parser ile controller arasındaki byte arayüzü | RX Parser'ın yerel sinyalleridir. UART ve FIFO diagnostic pulse'ları Parser'dan değiştirilmeden dışarı verilir. |
| RX Parser → PSB | Yazma kanalı: VALID/READY/DATA/LAST ve WR_DROP_P. |
| PSB → Dispatcher | Okuma kanalı: VALID/READY/DATA/LAST ve RD_DROP_P. |
| Dispatcher → SET_RAM, GET_REG, GET_RAM PTF | Byte3'ten başlayarak ortak bir DATA/LAST bus'ı ve her route için ayrı VALID/READY kullanılır. Bir cycle'da en fazla bir route'un VALID'i 1 olur. |
| Dispatcher → REG_MAP | SET_REG metadata'sı ve payload'ı doğrudan bağlanır. |
| `WINDOWED_MODE` | WINDOWED, MODE register'ının 0 değeri ve reset varsayılanıdır; telemetry ve GET_RAM duplicate denetimi bu modda çalışır. Sinyal REG_MAP'in LIVE çıkışından Scheduler'a ve Dispatcher'a fan-out edilir; Dispatcher onu kendi Guard child'ına taşır. Tek bitlik değer kodlaması [REG_MAP `o_WINDOWED_MODE` satırındadır](reg_map.md#yapılandırma-ve-entity-arayüzü). |
| `EPOCH_CLEAR_P` | Scheduler'dan Dispatcher'a, oradan Guard'a gider. |

DROP (WR_DROP: yazılmakta olan paketin iptali; RD_DROP: okunmakta olan paketin kalanının atılması) normal handshake'ten ayrıdır. Yalnız sahip olunan mevcut pakete uygulanır; başlamamış veya terminali (bitiren olayı) gerçekleşmiş pakete verilmez.

RX Parser, CRC kabul edilmeden önce final byte'ı ve LAST'i commit etmez; commit, paketin LAST ile ve taşma olmadan bitip okunmak üzere kuyruğa alınmasıdır. CRC beklenirken PSB dolabilir. Dispatcher commit edilmemiş paketi göremez. [Final byte ve staging kuralları](rx_parser.md#normalize-çıkış-ve-psb-yazma) uygulanır.

Dispatcher ilk üç byte'ı kendisi tüketir. Seçilmemiş PTF'lerin ortak DATA'yı görmesi aktarım sayılmaz. Ortak data bus'ı üç bağımsız üretici olarak bağlanamaz.

Duplicate epoch, Scheduler'da resetten başlayan bağımsız sayacın her periyodudur; production periyodu [Scheduler profilinde](scheduler.md#yapılandırma-ve-entity-arayüzü) 1000000 clock'tur. Mevcut EPOCH_CLEAR hattı kullanılır. Telemetry periyoduyla sayısal olarak eşit olması iki sayaç arasında faz bağı kurmaz. Telemetry due'su (periyot vuruşu) ve window yüklemesi epoch sayacını yeniden başlatmaz.

## PTF tüketimi ve Engine iş kabulü

| Kanal veya sinyal | Bağlantı ve sahiplik |
|---|---|
| PTF META_VALID ve SERVICE_SIZE | Aynı iç sinyallerle Scheduler'a ve Engine'e fan-out edilir. |
| PTF adresi | Yalnız Engine'e gider. |
| PTF META_READY | Tek sürücüsü Engine'dir. |
| SET_RAM payload'ı | Tek tüketicisi Engine'dir. |
| `i_SET_RAM_SERVICE_SIZE`, `i_GET_REG_SERVICE_SIZE`, `i_GET_RAM_SERVICE_SIZE` | Scheduler'ın PTF girişleridir; `s_*_LENGTH` iç sinyalleri bunlara bağlanır. `i_*_LENGTH` adlı port eklenmez. |
| GET PTF data çıkışları | Top'ta bilinçli olarak açık bırakılan tek data portlarıdır: `open` bağlanır ve `i_RD_DATA_READY='0'` tutulur. |

Scheduler, PTF kuyruk başını Engine'e vermeden önce admission (o anki koşullarla yaptığı kabul denetimi) uygular; job, Scheduler'ın JOB_VALID/JOB_TYPE ile Engine'e verdiği tek iş birimidir.

```text
Scheduler head'i gözler → admission → JOB_VALID/JOB_TYPE
                     → JOB_FIRE → Engine context capture
                     → PTF META_FIRE → metadata consume
SET_RAM için devamı: payload DATA_FIRE ... DATA_LAST_FIRE
```

JOB_FIRE PTF'den pop değildir; META_FIRE, PTF'de paketin metadata'sına ayrılmış yeri serbest bırakır. SET payload'ının hangi pakete ait olduğunu belirleyen durum bilgisi son kabul edilmiş DATA_LAST'e kadar korunur; META_FIRE payload belleğini topluca boş saydırmaz.

Scheduler, Engine'in TAKE, OPEN ve ARMED fazlarını top üzerinden atlamaz. GET_RAM, GET_REG ve SET_RAM başarı sıralarını [Engine başarı sıraları](comm_transaction_engine.md#kontrol-fazları-ve-rtl-organizasyonu) belirler. Kritik READY, terminal ve diagnostic çıkışları açık bırakılmaz.

## REG_MAP bağlantıları

| Arayüz | Karşı uç ve sahiplik |
|---|---|
| SET metadata ve payload | Dispatcher tek üreticidir; yerel geçici saklama, doğrulama ve uygulama REG_MAP'e aittir. |
| Native REG okuması | Engine tek istek üreticisi ve tek veri tüketicisidir; HOST ve INTERNAL_TELEMETRY context'leri kullanılır. |
| Indexed descriptor REQ/RSP | Telemetry tek istekçidir; PREPARE ve yürütme aynı portu sırayla kullanır. |
| MODE ve DESC commit izinleri | Scheduler üretir; REG_MAP kendi yerel güvenlik koşullarıyla uygular. İzin yalnız ilgili bekleyen değişikliğin LIVE tabloya yayınlanmasını koşullandırır; global REG_MAP kilidi veya RAM dondurması değildir. |
| DIAG olay girişi | Vektörü top birleştirir; depolama, sayma, durum ve `READ_CLEAR` REG_MAP içindedir. |

Telemetry Module normal REG payload portuna doğrudan bağlanmaz; kaynak okumalarını Engine yürütür. Telemetry okuma context'i READ_CLEAR yan etkisine izin vermez; ihlal davranışını [REG_MAP hata davranışı](reg_map.md#native-okuma-hataları) belirler.

Shadow alımı ve diagnostic olayları kendi kurallarıyla devam edebilir. Aynı clock kenarında gelen snapshot (bir olay kenarında değerlerin kopyasının alınıp işlem boyunca o kopyanın kullanılması), commit ve diagnostic olaylarının önceliğini [REG_MAP](reg_map.md) belirler. Top REG arbiter'ı ve kalıcı descriptor toplam veya sayı önbelleği üretmez.

## Telemetry hazırlık, yürütme ve serbest bırakma

Scheduler, `ram_safe` koşulunu sağlayan (güvenli) OUTPUT_VALID olayını telemetry fırsatı için S olarak seçtikten sonra PREPARE ile Telemetry'nin hazırlık context'ini başlatır. [Scheduler due ve cleanup kuralına](scheduler.md#windowed-sırası-ve-ssiz-skip) göre uygun due, eski borç (önceki context'in henüz kapanmamış kapatma yükümlülüğü) sürerken de window'u başlatır. Cleanup, önceki işin veya iptal edilmiş işin kalan yükümlülüklerinin gerçek handshake ve terminallerle kapatılmasıdır. Yeni S seçimi ve PREPARE, eski hazırlık ve cleanup borcu kapanmadan ve son gerekli Scheduler gözleminden sonraki kenar gelmeden açılmaz. [S seçilmeden yapılan skip](scheduler.md) hazırlık yaşam döngüsünü başlatmaz; bu fırsat için CANCEL ve RELEASED beklenmez. Eski context'in gerçek serbest bırakma yükümlülüğü korunur.

```text
Scheduler -- PREPARE --> Telemetry -- descriptor REQ/RSP --> REG_MAP
Scheduler <-- SUMMARY(K,L) -- Telemetry

Ret / empty: Scheduler -- CANCEL --> Telemetry -- RELEASED --> Scheduler
PREPARE_ERROR: Telemetry -- (kendiliğinden) RELEASED --> Scheduler   (SUMMARY ve CANCEL yok)
Kabul:       Scheduler -- JOB_TELEMETRY --> Engine
             Engine -- START --> Telemetry
             Telemetry -- SESSION(total) --> Engine
             Telemetry -- sıralı ACCESS(addr,length,last) --> Engine
             Engine -- ACCESS_DONE/ERROR ve SESSION_DONE/ERROR --> Telemetry
             Telemetry -- RELEASED --> Scheduler
```

| Arayüz veya veri | Sahiplik ve koşul |
|---|---|
| PREPARE ve prepared CANCEL | Üreticisi Scheduler'dır. Prepared CANCEL, yürütmesi başlamamış hazırlık context'inin iptalidir. |
| START | Üreticisi Engine'dir. |
| SUMMARY toplamı | `t_tx_payload_length` tipindedir. |
| SUMMARY sayısı | `t_telemetry_enabled_count` tipindedir. |
| Descriptor LIVE commit inhibit | Scheduler `o_DESC_COMMIT_ALLOWED`'ı 0 tutarak REG_MAP'in bekleyen descriptor değişikliklerini LIVE tabloya yayınlamasını engeller; bunu PREPARE teklifinden önce uygular ve REG_MAP'te settle olmasını sağlar. F, F+1, F+2 register örnekleme kuralı (izin F'te değişirse REG_MAP F+1'de örnekler, Scheduler bağlı işi en erken F+2'de yapar) yeni bir top register'ıyla örtük olarak değiştirilmez. |
| Telemetry kaynak adresi | Engine, generated FC00 sınırına göre kaynağın RAM mi REG mi olduğunu seçer; top adresi çözmez. Descriptor span ve limit geçerliliği REG_MAP'e aittir. |

Engine JOB_FIRE'dan sonra Scheduler aynı prepared context'e CANCEL göndermez. Aynı context için START ile prepared CANCEL'ın birlikte kabulü invariant ihlalidir. Aktif session, Engine JOB_CANCEL'ı ve gerçek session terminaliyle iptal edilir.

Aktif session'da Engine JOB terminali ile Telemetry RELEASED arasında göreli sıra garantisi yoktur. Scheduler, RELEASED önce gelse de [iki olayı bağımsız kaydeder](scheduler.md#tx-ledger-ve-terminal-gözlemleri) ve ikisini de görmeden descriptor inhibit'ini kaldırmaz. Telemetry, RELEASED'ı [gerçek SESSION terminaline ve yerel borçların kapanmasına bağlı koşulla](telemetry_module.md#tamamlanma-yolları) üretir.

SESSION kabul edilmeden ACCESS sunulmaz. Bir ACCESS'in gerçek terminali gelmeden sonraki descriptor'a geçilmez. Descriptor ve RAM okumaları paralel yapılmaz. PREPARE kaynak payload'ı okumaz ve `GENERIC_TX_MESSAGE_WRITER` mesajı açmaz. Top, normal REG okumalarını ve descriptor okumalarını mux'lamaz.

| Hazırlık sonucu | Davranış |
|---|---|
| K=0 ve L=0 | Normal boş özettir. Engine işi başlatılmaz; normal diagnostic üretilmez. |
| Prepared ret veya cancel | Kabul edilmemiş Engine işi için JOB terminali beklenmez. |
| PREPARE_ERROR | Scheduler yalnız RELEASED_P bekler; kabul edilmemiş Engine işi için JOB terminali beklemez. [Telemetry hataları](telemetry_module.md#hatalar) ve [Scheduler PREPARE](scheduler.md#prepare-summary-ve-cancel) kuralları uygulanır. |

Ayrıntılar: [Telemetry akışı](telemetry_module.md#prepare-ve-summary), [Scheduler PREPARE](scheduler.md#prepare-summary-ve-cancel), [Engine yönlendirmesi](comm_transaction_engine.md#adresler-ve-telemetry-kaynak-seçimi).

## Algoritma RAM erişimi ve RAM koruması

| Port veya koşul | Sözleşme |
|---|---|
| `o_RAM_ADDR` | COMM byte adresidir. Top taban adresi eklemez veya çıkarmaz, word adresine çevirmez ve kontrolsüz üst bit kırpması yapmaz. |
| Hedef bellek sınırı | Belgelenmiş sabit lane bağlaması fiziksel adres dönüşümü gerektirebilir. |
| RAM kapasitesi | Generated yerleşim ve telemetry REG namespace sınırıyla uyumlu olmalıdır. 16-bit port, 65536 byte'ın tamamını geçerli RAM yapmaz. |
| Controller sınırı | ERROR, ABORT veya ACTIVE portu yoktur ve eklenmez. |

| E kenarından önce | RAM'in E kenarındaki işlemi | Controller açısından sonuç |
|---|---|---|
| EN=0 | Erişim yok | Yeni okuma sonucu beklenmez. |
| EN=1, WE=0 | ADDR'dan senkron byte okuma | DOUT E'den sonra oluşur ve E+1 kenarında yakalanabilir. |
| EN=1, WE=1 | DIN, ADDR'a yazılır | Yazma E kenarında tamamlanır; DOUT kullanılmaz. |

Ek RAM çıkış pipeline katmanı, gecikme generic'i veya gizli top register'ı eklenmez. Controller, resetin örneklendiği kenarda RAM erişimini ve yazmayı bastırmalıdır; bu davranış hedef sarmalayıcıyla sınanır.

Algoritma word'ü `0x1122334455667788`, artan mantıksal COMM adreslerinde `11 22 33 44 55 66 77 88` olarak görünmelidir; byte'lar bu sırayla yazıldığında aynı word oluşmalıdır. Bellek primitive'inin kendi lane sırası farklıysa sistem RAM sarmalayıcısında sabit olarak düzenlenir; çalışma zamanı serileştiricisi gerekmez. [Controller entegrasyon önkoşulları](algorithm_bram_access_controller.md#engine-bağlantı-sözleşmesi) uygulanır.

Engine'in `o_ALGO_RAM_*` ve `i_ALGO_RAM_DOUT` portları doğrudan `communication.o_RAM_*` ve `i_RAM_DOUT` portlarına bağlanır. Top ikinci bir RAM master'ı veya ACTIVE kapısı eklemez.

### Algoritma admission koşulları

Scheduler, RAM işi için admission kararını algoritma fazı, ACTIVE, Q, J, W ve guard paylarıyla hesaplar.

| Sinyal veya koşul | Sınır |
|---|---|
| ACTIVE=0 | Tek başına erişim izni vermez. |
| OUTPUT_VALID | RAM'in güvenli olduğunun kanıtı değildir. |
| FREE modu (MODE register'ının 1 değeri: yeni telemetry başlatılmaz ve global window koşulu uygulanmaz) | RAM güvenlik koşulunu kaldırmaz; RAM koruması sürer. |
| Beklenen ACTIVE yükselişinin gelmemesi | Fazı yeni RAM işi için geçersiz kılar. |
| `ALGORITHM_START_P` | Yalnız pulse'a dayalı dönüşüm yapılmaz; Scheduler bu amaçla değiştirilmez. |

Controller erişimi ACTIVE ile kapılamaz. Top, algoritmanın erken yeniden başlamasını veya sonlu sınırın ihlalini fiziksel olarak engellemez. [Scheduler RAM koruması](scheduler.md#fiziksel-ram-koruması) ve [admission kuralları](scheduler.md#dinamik-admission) uygulanır.

## TX mesajı oluşturma, COMMIT ve iptal

Engine, BRAM controller ve `Writer` child'larını içerir.

| Bağlantı / iş | Sözleşme |
|---|---|
| SET_RAM | PTF payload'ı controller'ın `WRITE` kanalına verilir; Engine gerçek controller DONE'unu bekler. |
| GET_RAM | Veri controller `READ` kanalı üzerinden `Writer`'a akar. |
| GET_REG | Veri native REG okuması üzerinden `Writer`'a akar. |
| Telemetry | Kaynak türüne göre Engine'in RAM veya REG yolunu kullanır. |
| Controller ERROR, ABORT, BUSY | Bu portlar yoktur; bağlantı kurulmaz. |
| `Writer` | TX PSB'ye yazan tek bileşendir. |
| TYPE, CONTEXT, TOTAL | Engine bunları mevcut 5-byte biçimle üretir; top mesaj hazırlamaz. |
| Final WR_LAST handshake'i | Overflow görülmemişse commit sınırıdır. PSB overflow'undan sonra LAST bir atma veya iptal terminali olabilir; ham LAST başarı sayılmaz. |
| GET ve telemetry JOB_DONE | `Writer`'ın gerçek COMMITTED terminalinden sonra üretilir; host teslim onayı veya UART tamamlanması anlamına gelmez. |

TX commit'inden önceki `Writer` veya native hata yolu gerçek borçları kapatır. Commit'ten sonra paket geri alınamaz. Kalıcı bir karşı taraf stall'u sahte DONE veya serbest bırakma pulse'u ya da RAM EN'inin zorla kapatılmasıyla sonlandırılamaz.

[Engine iş sıraları](comm_transaction_engine.md#kontrol-fazları-ve-rtl-organizasyonu), [PSB overflow](packet_staging_buffer.md#taşma) ve [`Writer` COMMIT/ABORT](generic_tx_message_writer.md#commit) kuralları uygulanır.

### Scheduler CANCEL ile COMMIT yarışı

Scheduler'da ayrı bir Engine COMMIT durumu portu yoktur; mesaj üreten bir job'un terminali şunu bildirir:

```text
Mesaj üreten job için:
JOB_DONE  -> Writer COMMITTED görüldü; TX reader/wire borçları izlenir.
JOB_ERROR -> Writer hiç commit etmedi; varsa OPEN/ABORT borcu gerçekten kapandı.
```

Bu terminal özeti, kabul edilmiş telemetry işinde START ve SESSION başlangıç yükümlülüklerini de içeren [gerçek Engine cleanup'ına](comm_transaction_engine.md#iptal-ve-hata-kapanışı) tabidir. `Writer`'ın hiç commit etmemesi ve varsa OPEN/ABORT borcunun kapanması, açık başlangıç borçlarını tek başına kaldırmaz. Bu terminaller deadline başarısını bildirmez. SET_RAM JOB_DONE'unun TX mesajıyla ilgisi yoktur.

İptalin teklif öncesindeki, COMMIT_VALID stall'undaki, COMMIT_FIRE'daki, COMMITTED_P'deki ve JOB terminal çevrimindeki ile sonrasındaki (kaybedilmiş yarış) davranışı [Engine kaynak ve `Writer` yükümlülüklerinin kapatılması](comm_transaction_engine.md#iptal-ve-hata-kapanışı) kurallarına tabidir; Scheduler JOB_CANCEL bu iptal kaynaklarından biridir.

| COMMIT öncesi sınır | Sahiplik ve kapanış |
|---|---|
| Kabul edilmiş telemetry işinde START_FIRE veya SESSION_FIRE öncesi JOB_CANCEL | Başlangıç teklifleri ve kabulleri [Engine başlangıç kapanışına](comm_transaction_engine.md#iptal-ve-hata-kapanışı) göre tamamlanır. Başlangıç borçları açıkken JOB_ERROR üretilmez; var olmayan OPEN için yapay ABORT borcu oluşturulmaz. |
| GET_REG veya REG telemetry okumasında RD_ERROR_P sırasında bekleyen PAYLOAD | [Korunan teklif](comm_transaction_engine.md#korunan-teklif-ve-aynı-kenardaki-çakışmalar) native hata kaydıyla geri çekilmez. Kaynak ile `Writer`'ın ortak kabulü ve kaydedilmiş native hata terminali [Engine cleanup sırasına](comm_transaction_engine.md#iptal-ve-hata-kapanışı) göre ayrı izlenir. İkinci bir native terminal beklenmez; gerçek `ABORT` ve `ABORTED_P` kapanışı gerekir. RD_ERROR_P, MESSAGE_ERROR_P değildir. PAYLOAD kabulü commit veya native başarı sayılmaz. |
| Aktif telemetry `READ`'inde JOB_CANCEL sırasında PAYLOAD_VALID=1 ve PAYLOAD_READY=0 | [Korunan PAYLOAD teklifi](comm_transaction_engine.md#korunan-teklif-ve-aynı-kenardaki-çakışmalar) `Writer` onu kabul edene kadar sürer. Kabul edilen byte iptal edilecek mesaja dahildir; sonraki byte'lar atılır. Bekleyen teklif ve gerçek native terminal kapandıktan sonra [Engine cleanup sırasıyla](comm_transaction_engine.md#iptal-ve-hata-kapanışı) `ABORT` ve `ABORTED_P` beklenir. PAYLOAD kabulü commit sayılmaz. Gerçek cleanup bitmeden JOB_ERROR üretilmez. |
| Sıradan Scheduler JOB_CANCEL | `Writer`'ın [MESSAGE_ERROR_P ile teklif kaldırma sınırını](generic_tx_message_writer.md#hata-bildirimi-ve-iptal-sınırları) oluşturmaz. |

Commit yarışı kazandığında kaydedilmiş Scheduler TIMEOUT silinmez; yeni bir SOURCE_ERROR veya INTERNAL_FAULT sayılmaz. COMMIT kabulünden önce `Writer`'ın açık MESSAGE_ERROR iptal sınırı oluşursa, [`Writer` sözleşmesine](generic_tx_message_writer.md#hata-bildirimi-ve-iptal-sınırları) göre başarısız teklif kaldırılıp gerçek `ABORTED_P` beklenebilir; sonuç JOB_ERROR'dur.

COMMIT_FIRE ile bir `Writer` arızasının çakışması, geri alınamaz final LAST aşamasında yeni bir storage veya invariant arızası ve PSB taşma bildiriminin (`i_PSB_OVERFLOW_ERROR_P`) `abort_fire` ile aynı kenarda ya da `MW_ABORT_DRAIN` sırasında gelmesi desteklenen iptal garantisinin dışındadır. Bu durumda TX ledger (Scheduler'ın mesaj üreten tek açık işin kayıtlarını tuttuğu kayıt defteri) sahte başarı veya commit öncesi hata terminaliyle silinmez; ortak reset ya da harici recovery hata sınırı uygulanır.

Engine terminali kendi mevcut teklif, kabul ve commit context'ine göre seçer; top state veya completion portu eklemez. [Engine iptal ve cleanup](comm_transaction_engine.md#iptal-ve-hata-kapanışı), [`Writer` COMMIT](generic_tx_message_writer.md#commit), [Scheduler ledger](scheduler.md#tx-ledger-ve-terminal-gözlemleri) ve [deadline](scheduler.md#telemetry-diagnosticleri-ve-deadlinelar) kuralları uygulanır.

## TX Parser, UART çıkışı ve PSB serbest bırakma gözlemi

TX PSB'nin okuma tarafı doğrudan TX Parser'a bağlanır; UART_TX_DRIVER, TX Parser'ın child'ıdır.

| Port / sinyal | Bağlantı ve anlam |
|---|---|
| UART byte VALID, READY, DATA, DONE | Parser içinde yerel kalır. |
| Child `o_BYTE_DONE_P` | Parser çekirdeğine ve ek register olmadan top'a `o_TX_WIRE_BYTE_DONE_P` olarak dağıtılır. |
| Fiziksel TX | Doğrudan `communication.o_UART_TX` olur. |
| Scheduler `i_TX_PSB_WR_READY` | TX PSB yazma tarafının hazır olduğunu bildirir. Admission'da boş ledger, uygun Engine context'i ve tek `Writer` üreticisi önkoşuluyla birlikte değerlendirilir. Paket ortasında da yüksek olabilir; tek başına yeni bir paket için boş bank garantisi vermez. |
| Scheduler `i_TX_PSB_PACKET_RELEASE_P` | Top'taki registered gözlemciden gelir; commit edilmiş mevcut paketin PSB okuma terminalini bildirir. |
| Scheduler `i_TX_WIRE_BYTE_DONE_P` | TX Parser üzerinden UART TX Driver'dan gelir; kabul edilmiş bir UART karakterinin fiziksel bitişini bildirir. Yalnız gözlem ve doğrulama girdisidir: [TX ledger](scheduler.md#tx-ledger-ve-terminal-gözlemleri) kapanışını, J ve J+W deadline'larını, W bütçesini veya admission durumunu güncellemez. |
| Scheduler `i_TX_PACKET_TERMINAL_P` | TX Parser'dan gelir; paket yaşam döngüsünün normal veya hata cleanup terminalidir, başarı anlamına gelmez. |

| PACKET_TERMINAL yolu | Koşul |
|---|---|
| Normal | Son CRC byte'ının fiziksel bitişinden sonra oluşur. |
| Wire öncesi ret | Hiç UART byte'ı çıkmadan, PSB cleanup'ından sonra oluşabilir. |
| Wire ortasında iptal | Mevcut UART byte'ının borcu ve PSB'deki paket kalanı kapandıktan sonra oluşur; host geçerli bir frame almamış olabilir. |

TX Parser'ın sebebe özgü diagnostic çıkışları PACKET_TERMINAL'den ayrıdır.

### Registered PSB serbest bırakma gözlemcisi

```text
raw_release = (RD_VALID AND RD_READY AND RD_LAST) OR RD_DROP_P
registered_release(E sonrası) = raw_release(E öncesi), reset yoksa
```

PSB mevcut paketi E kenarında serbest bırakır; top aynı kenar öncesi olayı register'a alır ve Scheduler pulse'u E+1 kenarında örnekler.

| Parametre / sinyal | Koşul |
|---|---|
| `C_TX_FIXED` | Registered gözlemci gecikmesini içerir; [tam bağlantı referansı](#tam-bağlantı-referansı-ve-child-entity-sınırları) uygulanır. |
| RD_DROP | Yalnız hâlâ sahip olunan, commit edilmiş veya okunmakta olan mevcut paket için bir cycle verilir; bu sırada RD_READY=0 olmalıdır. Erken LAST bankı bırakmışsa yeniden DROP verilmez. |
| RD_VALID | Serbest bırakma denklemini körlemesine kapılamak için kullanılmaz; commit edilmiş paketin sıradaki byte'ı tüketici istemeden RAM'den önceden okunurken (prefetch) düşük olabilir. |
| WR_DROP | Okuma tarafının serbest bırakması değildir; denkleme katılmaz. |

PSB boş kuyruktaki DROP'u yok sayar ve top'a doluluk bilgisi gelmez; bu yüzden boşta DROP verilmemesi bir bağlantı önkoşuludur ve assertion ile denetlenir.

Commit öncesi `Writer` iptalinde commit edilmiş paket oluşmamışsa Scheduler, okuma tarafı serbest bırakmasını veya paket terminalini beklemeden Engine hata terminaliyle commit edilmemiş rezervasyonu kapatır.

Scheduler, Engine terminalini, PSB bankının serbest bırakılmasını ve fiziksel paket terminalini ayrı ayrı kaydeder. Hızlı okuma veya aşağı yön stall'u gözlem sırasını değiştirebilir; top sabit bir cycle sırası zorlamaz. SET_RAM terminali önceki mesajın ledger'ını kapatmaz. TX PSB iki banklı olsa da Scheduler aynı anda en çok bir tamamlanmamış mesaj politikasını korur.

[PSB okuma tarafında DROP](packet_staging_buffer.md#okuma-tarafında-paket-atma), [Scheduler ledger ve deadline](scheduler.md#tx-ledger-ve-terminal-gözlemleri), [TX Parser pre-wire drop](tx_parser.md#wire-öncesi-drop) ve [fiziksel bitiş](tx_parser.md#crc-ve-paket-tamamlanma) kuralları uygulanır.

## Diagnostic slotları ve hata sahipliği

| Terminal veya olay | Sözleşme |
|---|---|
| Engine DONE ve ERROR | Her kabul edilmiş job için birbirini dışlayan gerçek terminallerdir. Reset dışında hiçbir kapanış sahte pulse ile üretilmez. [Kabul olayları ve context](comm_transaction_engine.md#iş-kabulü-ve-ptf-metadata-alımı) uygulanır. |
| `JOB_CANCEL_P` | Yalnız kabul edilmiş telemetry işi için anlamlıdır. Host SET ve GET işleri zamanlama veya mode değişimi yüzünden yarıda kesilmez. |
| Native REG okumasının başarısı | Son DATA_VALID∧DATA_READY∧DATA_LAST terminaldir; ayrı DONE portu yoktur. |
| Native REG okumasının hatası | RD_ERROR_P terminaldir. |
| REG_MAP SET stream ve anlam hataları | Yerel tanılama REG_MAP'e aittir. |
| Engine'e RD_ERROR_P ile bildirilen native okuma hatasının sebebi | REG_MAP'in yerel slot24'üne ayrıca sayılmaz; Engine `o_INTERNAL_FAULT_P` semantiğinde tanımlanan tek sahipli native okuma terminal yolunu kullanır. |

### Slot eşlemesi ve canonical indeksler

Top vektörü yalnız dış olay pulse'larını taşır; REG_MAP kendi yerel olaylarını içeride birleştirir ve yerel tanılamayı sürdürür.

| Sabit / package | Sahiplik ve kısıt |
|---|---|
| `C_DIAG_IDX_*` | `REG_MAP_PKG` içinde generated registry slot indekslerine alias olan canonical adapter adlarıdır. Birbiriyle çakışamaz; yeni register veya adres tanımlamaz. İlgili generated slot indeksi sembolü adıyla çözülemezse derleme veya elaboration hata verir. |
| REG_ADDRESS_MAP_PKG | Sayısal slot ve adres tanımının tek kaynağı generated registry'dir. Top ikinci bir sayısal eşleme veya sayaç tanımlamaz. |
| `C_DIAG_SLOT_COUNT` | Generated değerdir. `t_diag_event_vector` ve top giriş vektörü uzunluğuyla eşitliği, [REG_MAP_PKG sözleşmesi](ortak_rtl_package_sozlesmesi.md#reg_map_pkg-ve-comm_engine_pkg) uyarınca REG_MAP_PKG'de severity failure düzeyinde elaboration denetimiyle zorlanır. Generator bu uyumu denetlemez. |

Slot → ad → native adres eşlemesinin sahibi [register arayüzü diagnostic snapshot tablosudur](../03_PROTOCOL_ICD/register_interface_spec.md#diagnostic-sayaçları-ve-snapshot); [generator concrete REG kataloğu](../01_GENERATOR/communication_artifact_generator.md#concrete-reg-kataloğu) bu sahipliği kullanır. Aşağıdaki registry üyesi veya native adres sahip belgeyle çelişirse sahip belge geçerlidir; kaynak, REG_MAP_PKG alias'ı ve olay/çıkış bağlantıları bağlayıcıdır. Tablodaki native adres sütunu varsayılan profil değerlerini verir; etkin slot ve adres tanımı üretilmiş REG_ADDRESS_MAP_PKG'dedir.

| Slot | Generated registry üyesi / native adres | Kaynak | REG_MAP_PKG alias |
|---:|---|---|---|
| 0 | `UART_PARITY_ERROR_COUNT` / `0x0300` | RX_PARSER / RX_CONTROLLER child | `C_DIAG_IDX_UART_PARITY_ERROR` |
| 1 | `UART_FRAMING_ERROR_COUNT` / `0x0304` | RX_PARSER / RX_CONTROLLER child | `C_DIAG_IDX_UART_FRAMING_ERROR` |
| 2 | `RX_FIFO_OVERFLOW_COUNT` / `0x0308` | RX_PARSER / RX_CONTROLLER child | `C_DIAG_IDX_RX_FIFO_OVERFLOW` |
| 3 | `DIRECTION_ERROR_COUNT` / `0x030C` | RX_PARSER | `C_DIAG_IDX_DIRECTION_ERROR` |
| 4 | `CMD_ERROR_COUNT` / `0x0310` | RX_PARSER | `C_DIAG_IDX_CMD_ERROR` |
| 5 | `REGION_ERROR_COUNT` / `0x0314` | RX_PARSER | `C_DIAG_IDX_REGION_ERROR` |
| 6 | `ALIAS_ERROR_COUNT` / `0x0318` | RX_PARSER | `C_DIAG_IDX_ALIAS_ERROR` |
| 7 | `RESERVED_RAM_ACCESS` / `0x031C` | Ayrılmış; dış olay = 0 | `C_DIAG_IDX_RESERVED_RAM_ACCESS` |
| 8 | `REG_ACCESS_ERROR_COUNT` / `0x0320` | RX_PARSER | `C_DIAG_IDX_REG_ACCESS_ERROR` |
| 9 | `OFFSET_ERROR_COUNT` / `0x0324` | RX_PARSER | `C_DIAG_IDX_OFFSET_ERROR` |
| 10 | `LENGTH_ERROR_COUNT` / `0x0328` | RX_PARSER | `C_DIAG_IDX_LENGTH_ERROR` |
| 11 | `CRC_ERROR_COUNT` / `0x032C` | RX_PARSER | `C_DIAG_IDX_CRC_ERROR` |
| 12 | `TIMEOUT_ERROR_COUNT` / `0x0330` | RX_PARSER | `C_DIAG_IDX_RX_TIMEOUT_ERROR` |
| 13 | `GET_RAM_DUPLICATE_COUNT` / `0x0334` | Dispatcher | `C_DIAG_IDX_GET_RAM_DUPLICATE` |
| 14 | `TELEM_SOURCE_ERROR_COUNT` / `0x0338` | Scheduler | `C_DIAG_IDX_TELEM_SOURCE_ERROR` |
| 15 | `REG_SET_SEMANTIC_REJECT_COUNT` / `0x033C` | REG_MAP yerel; dış giriş = 0 | `C_DIAG_IDX_REG_SET_SEMANTIC_REJECT` |
| 16 | `TELEM_DESCRIPTOR_INVALID_COUNT` / `0x0340` | REG_MAP yerel; dış giriş = 0 | `C_DIAG_IDX_TELEM_DESCRIPTOR_INVALID` |
| 17 | `TELEM_DESCRIPTOR_TOTAL_OVERFLOW_COUNT` / `0x0344` | REG_MAP yerel; dış giriş = 0 | `C_DIAG_IDX_TELEM_DESCRIPTOR_TOTAL_OVERFLOW` |
| 18 | `TELEM_CFG_OVER_BUDGET_COUNT` / `0x0348` | Scheduler | `C_DIAG_IDX_TELEM_CFG_OVER_BUDGET` |
| 19 | `TELEM_TIMEOUT_COUNT` / `0x034C` | Scheduler | `C_DIAG_IDX_TELEM_TIMEOUT` |
| 20 | `TX_MESSAGE_TYPE_ERROR_COUNT` / `0x0350` | TX_PARSER | `C_DIAG_IDX_TX_MESSAGE_TYPE_ERROR` |
| 21 | `TX_REVERSE_MAP_ERROR_COUNT` / `0x0354` | TX_PARSER | `C_DIAG_IDX_TX_REVERSE_MAP_ERROR` |
| 22 | `TX_LENGTH_ERROR_COUNT` / `0x0358` | TX_PARSER | `C_DIAG_IDX_TX_LENGTH_ERROR` |
| 23 | `TX_INTERNAL_PACKET_ERROR_COUNT` / `0x035C` | TX_PARSER | `C_DIAG_IDX_TX_INTERNAL_PACKET_ERROR` |
| 24 | `INTERNAL_FAULT_COUNT` / `0x0360` | Slot24 OR birleşimi ve REG_MAP'in yerel [SET-stream invariant](reg_map.md#set-alımı-ve-candidate-uygulama) katkısı | `C_DIAG_IDX_INTERNAL_FAULT` |
| 25 | `TELEM_MISSED_COUNT` / `0x0364` | Scheduler | `C_DIAG_IDX_TELEM_MISSED` |

| Olay / çıkış | Top bağlantısı |
|---|---|
| `s_TELEM_PREPARE_ERROR_P` | Scheduler'a ve slot24 birleşimine dağıtılır. |
| Scheduler `o_TELEM_SOURCE_ERROR_P` ve diğer üç diagnostic çıkışı | Sırasıyla slot14, 18, 19 ve 25'e bağlanır. Source-error çıkışı açık bırakılmaz. Diagnostic formal adları child kaynaklarıyla eşleşmelidir. |

### Slot24 birleşimi ve sayım politikası

```text
RX PSB writer overflow
OR Dispatcher INVALID_TYPE
OR Dispatcher MALFORMED_HEADER
OR OR-reduce(SET_RAM_PTF.ERROR_FLAGS_P)
OR OR-reduce(GET_REG_PTF.ERROR_FLAGS_P)
OR OR-reduce(GET_RAM_PTF.ERROR_FLAGS_P)
OR Telemetry PREPARE_ERROR_P
OR Engine INTERNAL_FAULT_P
```

REG_MAP'in yerel SET payload-stream invariant katkısı REG_MAP içinde slot24'e OR'lanır ve Dispatcher INVALID_TYPE ile MALFORMED_HEADER katkısından ayrıdır. [SET transaction atomikliği](reg_map.md#set-alımı-ve-candidate-uygulama) ve [diagnostic sayaç](reg_map.md#diagnostic-olaylar-ve-snapshot-clear) kuralları uygulanır.

Native RD_ERROR_P'nin tek sahipli yolu REG_MAP ve Engine diagnostic sahipliğine tabidir.

PTF'nin beş hata biti aynı cycle'da farklı paketlere ait olabilir; bu yüzden OR sonucu paket başına kök sebep veya tam hata adedi vermez. Aynı slotta aynı kenardaki sebepler tek olay olarak sayılabilir; farklı slotlar bağımsız sayılır. OR, aynı sebebin farklı clock'larda farklı sahipler tarafından yeniden raporlanmasını tekilleştirmez.

| Hata kaynağı | Yönlendirme |
|---|---|
| RX PSB overflow | Parser'a yeni geri bildirim pini eklenmez; olay slot24'e gider. |
| TX PSB overflow | Yalnız Engine'in mevcut overflow girişine gider; ham pulse top'ta slot24'e ayrıca bağlanmaz. Host işindeki olay Engine üzerinden slot24'e, telemetry işindeki olay Scheduler'ın source-error veya timeout yoluna gider. Her overflow bir Engine INTERNAL_FAULT değildir. |
| TX Parser hataları | Slot20–23'te kalır; top bunları slot24'e kopyalamaz. |

Engine `o_INTERNAL_FAULT_P` portunun semantiği [COMM_TRANSACTION_ENGINE belgesinde](comm_transaction_engine.md#o_internal_fault_p-semantiği) verilir.

## Tam bağlantı referansı ve child entity sınırları

| Process / helper | Tür ve kural |
|---|---|
| `p_tx_psb_release` | Top'un tek clocked process'idir. Registered PSB serbest bırakma gözlemcisi, top'ta register kullanılmaması kuralının tek istisnasıdır. |
| `p_diag_vector` | Combinational'dır. |
| Diagnostic indirgeme helper'ı | Yalnız combinational'dır. |

Top'a yeni arbitrasyon veya state eklenmez.

Aşağıdaki entity ve nested child port map tanımları, [RX_PARSER](rx_parser.md) ve [TX_PARSER](tx_parser.md) belgelerindeki tanımlarla çelişirse önceliklidir.

### Tam `communication` architecture

Architecture iki yerel mantık grubu ile 12 doğrudan instance içerir. Bu iki grup, registered PSB serbest bırakma gözlemcisi ile PTF hata bitlerinin OR'lanması ve diagnostic olay vektörünün kurulmasıdır.

- Tipler ve profil sabitleri [Ortak tipler ve iç paket biçimleri](#ortak-tipler-ve-iç-paket-biçimleri) ile [Package değer sahipliği](#package-değer-sahipliği) kurallarına uyar.
- Diagnostic indeks takma adları [Slot eşlemesi ve canonical indeksler](#slot-eşlemesi-ve-canonical-indeksler) kurallarına uyar.
- OR indirgeme helper'ı (`f_or_reduce`) ve açık sensitivity listesi architecture içinde yerel olarak tanımlanır. `process(all)` ve tanımsız `or_reduce` kullanılmaz.
- `C_DIAG_SLOT_COUNT = t_diag_event_vector'length` eşitliği `REG_MAP_PKG` içinde denetlenir.

```vhdl
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity communication is
    port (
        i_CLK                       : in  std_logic;
        i_RST_N                     : in  std_logic;
        i_UART_RX                   : in  std_logic;
        o_UART_TX                   : out std_logic;
        i_ALGORITHM_ACTIVE          : in  std_logic;
        i_ALGORITHM_OUTPUT_VALID_P  : in  std_logic;
        o_RAM_EN                    : out std_logic;
        o_RAM_WE                    : out std_logic;
        o_RAM_ADDR                  : out std_logic_vector(15 downto 0);
        o_RAM_DIN                   : out std_logic_vector(7 downto 0);
        i_RAM_DOUT                  : in  std_logic_vector(7 downto 0)
    );
end entity communication;

architecture structural of communication is
    function f_or_reduce(v : std_logic_vector) return std_logic is
        variable r : std_logic := '0';
    begin
        for k in v'range loop
            r := r or v(k);
        end loop;
        return r;
    end function;

    signal s_RX_PSB_WR_VALID                        : std_logic;
    signal s_RX_PSB_WR_READY                        : std_logic;
    signal s_RX_PSB_WR_DATA                         : std_logic_vector(7 downto 0);
    signal s_RX_PSB_WR_LAST                         : std_logic;
    signal s_RX_PSB_WR_DROP_P                       : std_logic;
    signal s_DIRECTION_ERROR_P                      : std_logic;
    signal s_CMD_ERROR_P                            : std_logic;
    signal s_REGION_ERROR_P                         : std_logic;
    signal s_ALIAS_ERROR_P                          : std_logic;
    signal s_REG_ACCESS_ERROR_P                     : std_logic;
    signal s_OFFSET_ERROR_P                         : std_logic;
    signal s_LENGTH_ERROR_P                         : std_logic;
    signal s_CRC_ERROR_P                            : std_logic;
    signal s_RX_TIMEOUT_ERROR_P                     : std_logic;
    signal s_UART_PARITY_ERROR_P                    : std_logic;
    signal s_UART_FRAMING_ERROR_P                   : std_logic;
    signal s_RX_FIFO_OVERFLOW_P                     : std_logic;
    signal s_RX_PSB_WR_OVERFLOW_ERROR_P             : std_logic;
    signal s_RX_PSB_RD_VALID                        : std_logic;
    signal s_RX_PSB_RD_READY                        : std_logic;
    signal s_RX_PSB_RD_DATA                         : std_logic_vector(7 downto 0);
    signal s_RX_PSB_RD_LAST                         : std_logic;
    signal s_RX_PSB_RD_DROP_P                       : std_logic;
    signal s_WINDOWED_MODE                          : std_logic;
    signal s_EPOCH_CLEAR_P                          : std_logic;
    signal s_PTF_WR_DATA                            : std_logic_vector(7 downto 0);
    signal s_PTF_WR_LAST                            : std_logic;
    signal s_SET_RAM_WR_VALID                       : std_logic;
    signal s_SET_RAM_WR_READY                       : std_logic;
    signal s_GET_RAM_WR_VALID                       : std_logic;
    signal s_GET_RAM_WR_READY                       : std_logic;
    signal s_GET_REG_WR_VALID                       : std_logic;
    signal s_GET_REG_WR_READY                       : std_logic;
    signal s_SET_REG_META_VALID                     : std_logic;
    signal s_SET_REG_META_READY                     : std_logic;
    signal s_SET_REG_INTERNAL_ADDR                  : std_logic_vector(15 downto 0);
    signal s_SET_REG_SERVICE_SIZE                   : std_logic_vector(15 downto 0);
    signal s_SET_REG_DATA_VALID                     : std_logic;
    signal s_SET_REG_DATA_READY                     : std_logic;
    signal s_SET_REG_DATA                           : std_logic_vector(7 downto 0);
    signal s_SET_REG_DATA_LAST                      : std_logic;
    signal s_DISP_INVALID_TYPE_P                    : std_logic;
    signal s_DISP_MALFORMED_HEADER_P                : std_logic;
    signal s_GET_RAM_DUPLICATE_P                    : std_logic;
    signal s_SET_RAM_META_VALID                     : std_logic;
    signal s_SET_RAM_META_READY                     : std_logic;
    signal s_SET_RAM_ADDR                           : std_logic_vector(15 downto 0);
    signal s_SET_RAM_LENGTH                         : std_logic_vector(15 downto 0);
    signal s_SET_RAM_DATA_VALID                     : std_logic;
    signal s_SET_RAM_DATA_READY                     : std_logic;
    signal s_SET_RAM_DATA                           : std_logic_vector(7 downto 0);
    signal s_SET_RAM_DATA_LAST                      : std_logic;
    signal s_SET_RAM_PTF_ERROR_FLAGS_P              : std_logic_vector(4 downto 0);
    signal s_GET_REG_META_VALID                     : std_logic;
    signal s_GET_REG_META_READY                     : std_logic;
    signal s_GET_REG_ADDR                           : std_logic_vector(15 downto 0);
    signal s_GET_REG_LENGTH                         : std_logic_vector(15 downto 0);
    signal s_GET_REG_PTF_ERROR_FLAGS_P              : std_logic_vector(4 downto 0);
    signal s_GET_RAM_META_VALID                     : std_logic;
    signal s_GET_RAM_META_READY                     : std_logic;
    signal s_GET_RAM_ADDR                           : std_logic_vector(15 downto 0);
    signal s_GET_RAM_LENGTH                         : std_logic_vector(15 downto 0);
    signal s_GET_RAM_PTF_ERROR_FLAGS_P              : std_logic_vector(4 downto 0);
    signal s_REG_RD_REQ_VALID                       : std_logic;
    signal s_REG_RD_REQ_READY                       : std_logic;
    signal s_REG_RD_CONTEXT                         : work.REG_MAP_PKG.t_reg_read_context;
    signal s_REG_RD_ADDR                            : std_logic_vector(15 downto 0);
    signal s_REG_RD_LENGTH                          : std_logic_vector(15 downto 0);
    signal s_REG_RD_DATA_VALID                      : std_logic;
    signal s_REG_RD_DATA_READY                      : std_logic;
    signal s_REG_RD_DATA                            : std_logic_vector(7 downto 0);
    signal s_REG_RD_DATA_LAST                       : std_logic;
    signal s_REG_RD_ERROR_P                         : std_logic;
    signal s_MODE_COMMIT_ALLOWED                    : std_logic;
    signal s_DESC_COMMIT_ALLOWED                    : std_logic;
    signal s_DESC_REQ_VALID                         : std_logic;
    signal s_DESC_REQ_READY                         : std_logic;
    signal s_DESC_REQ_INDEX                         : work.REG_MAP_PKG.t_telemetry_descriptor_index;
    signal s_DESC_RSP_VALID                         : std_logic;
    signal s_DESC_RSP_READY                         : std_logic;
    signal s_DESC_ENABLE                            : std_logic;
    signal s_DESC_SOURCE_INTERNAL_ADDR              : std_logic_vector(15 downto 0);
    signal s_DESC_LENGTH                            : std_logic_vector(15 downto 0);
    signal s_DIAG_EVENT_P                           : work.REG_MAP_PKG.t_diag_event_vector;
    signal s_TELEM_PREPARE_VALID                    : std_logic;
    signal s_TELEM_PREPARE_READY                    : std_logic;
    signal s_TELEM_SUMMARY_VALID                    : std_logic;
    signal s_TELEM_SUMMARY_READY                    : std_logic;
    signal s_TELEM_SUMMARY_ENABLED_COUNT            : work.REG_MAP_PKG.t_telemetry_enabled_count;
    signal s_TELEM_SUMMARY_TOTAL_LENGTH             : work.COMM_ENGINE_PKG.t_tx_payload_length;
    signal s_TELEM_CANCEL_VALID                     : std_logic;
    signal s_TELEM_CANCEL_READY                     : std_logic;
    signal s_TELEM_PREPARE_ERROR_P                  : std_logic;
    signal s_TELEM_RELEASED_P                       : std_logic;
    signal s_JOB_VALID                              : std_logic;
    signal s_JOB_TYPE                               : work.COMM_ENGINE_PKG.t_engine_job_type;
    signal s_JOB_READY                              : std_logic;
    signal s_JOB_DONE_P                             : std_logic;
    signal s_JOB_ERROR_P                            : std_logic;
    signal s_JOB_CANCEL_P                           : std_logic;
    signal s_TX_PSB_WR_READY                        : std_logic;
    signal s_TX_PSB_PACKET_RELEASE_P                : std_logic;
    signal s_TX_WIRE_BYTE_DONE_P                    : std_logic;
    signal s_TX_PACKET_TERMINAL_P                   : std_logic;
    signal s_TELEM_CFG_OVER_BUDGET_P                : std_logic;
    signal s_TELEM_MISSED_P                         : std_logic;
    signal s_TELEM_TIMEOUT_P                        : std_logic;
    signal s_TELEM_SOURCE_ERROR_P                   : std_logic;
    signal s_TELEM_START_VALID                      : std_logic;
    signal s_TELEM_START_READY                      : std_logic;
    signal s_TELEM_SESSION_VALID                    : std_logic;
    signal s_TELEM_SESSION_READY                    : std_logic;
    signal s_TELEM_TOTAL_LENGTH                     : work.COMM_ENGINE_PKG.t_tx_payload_length;
    signal s_TELEM_ACCESS_VALID                     : std_logic;
    signal s_TELEM_ACCESS_READY                     : std_logic;
    signal s_TELEM_ACCESS_ADDR                      : std_logic_vector(15 downto 0);
    signal s_TELEM_ACCESS_LENGTH                    : std_logic_vector(15 downto 0);
    signal s_TELEM_ACCESS_LAST                      : std_logic;
    signal s_TELEM_ACCESS_DONE_P                    : std_logic;
    signal s_TELEM_ACCESS_ERROR_P                   : std_logic;
    signal s_TELEM_SESSION_DONE_P                   : std_logic;
    signal s_TELEM_SESSION_ERROR_P                  : std_logic;
    signal s_TX_PSB_WR_VALID                        : std_logic;
    signal s_TX_PSB_WR_DATA                         : std_logic_vector(7 downto 0);
    signal s_TX_PSB_WR_LAST                         : std_logic;
    signal s_TX_PSB_WR_DROP_P                       : std_logic;
    signal s_TX_PSB_OVERFLOW_ERROR_P                : std_logic;
    signal s_ENGINE_INTERNAL_FAULT_P                : std_logic;
    signal s_TX_PSB_RD_VALID                        : std_logic;
    signal s_TX_PSB_RD_READY                        : std_logic;
    signal s_TX_PSB_RD_DATA                         : std_logic_vector(7 downto 0);
    signal s_TX_PSB_RD_LAST                         : std_logic;
    signal s_TX_PSB_RD_DROP_P                       : std_logic;
    signal s_TX_MESSAGE_TYPE_ERROR_P                : std_logic;
    signal s_TX_REVERSE_MAP_ERROR_P                 : std_logic;
    signal s_TX_LENGTH_ERROR_P                      : std_logic;
    signal s_TX_INTERNAL_PACKET_ERROR_P             : std_logic;
    signal s_SET_RAM_PTF_INTERNAL_FAULT_P           : std_logic;
    signal s_GET_REG_PTF_INTERNAL_FAULT_P           : std_logic;
    signal s_GET_RAM_PTF_INTERNAL_FAULT_P           : std_logic;
    signal s_INTERNAL_FAULT_P                       : std_logic;

begin

    -- TX half-bit static check (communication.md: Canonical binding adları): elaboration-time only, no hardware.
    assert work.COMM_CONFIG_PKG.C_UART_TX_PARITY_HALF_BITS =
           work.UART_TX_DRIVER_PKG.parity_half_bits(work.COMM_CONFIG_PKG.C_UART_TX_PARITY_MODE)
        report "C_UART_TX_PARITY_HALF_BITS mismatch"
        severity failure;

    assert work.COMM_CONFIG_PKG.C_UART_TX_STOP_HALF_BITS =
           work.UART_TX_DRIVER_PKG.stop_half_bits(work.COMM_CONFIG_PKG.C_UART_TX_STOP_BITS)
        report "C_UART_TX_STOP_HALF_BITS mismatch"
        severity failure;

    assert work.COMM_CONFIG_PKG.C_UART_TX_FRAME_HALF_BITS =
           2 + 16 +
           work.UART_TX_DRIVER_PKG.parity_half_bits(work.COMM_CONFIG_PKG.C_UART_TX_PARITY_MODE) +
           work.UART_TX_DRIVER_PKG.stop_half_bits(work.COMM_CONFIG_PKG.C_UART_TX_STOP_BITS)
        report "C_UART_TX_FRAME_HALF_BITS mismatch"
        severity failure;

    -- The sole clocked observer at this integration boundary.
    p_tx_psb_release : process(i_CLK)
    begin
        if rising_edge(i_CLK) then
            if i_RST_N = '0' then
                s_TX_PSB_PACKET_RELEASE_P <= '0';
            else
                s_TX_PSB_PACKET_RELEASE_P <=
                    (s_TX_PSB_RD_VALID and s_TX_PSB_RD_READY and
                     s_TX_PSB_RD_LAST) or s_TX_PSB_RD_DROP_P;
            end if;
        end if;
    end process;

    s_SET_RAM_PTF_INTERNAL_FAULT_P <= f_or_reduce(s_SET_RAM_PTF_ERROR_FLAGS_P);
    s_GET_REG_PTF_INTERNAL_FAULT_P <= f_or_reduce(s_GET_REG_PTF_ERROR_FLAGS_P);
    s_GET_RAM_PTF_INTERNAL_FAULT_P <= f_or_reduce(s_GET_RAM_PTF_ERROR_FLAGS_P);

    s_INTERNAL_FAULT_P <=
        s_RX_PSB_WR_OVERFLOW_ERROR_P or
        s_DISP_INVALID_TYPE_P or
        s_DISP_MALFORMED_HEADER_P or
        s_SET_RAM_PTF_INTERNAL_FAULT_P or
        s_GET_REG_PTF_INTERNAL_FAULT_P or
        s_GET_RAM_PTF_INTERNAL_FAULT_P or
        s_TELEM_PREPARE_ERROR_P or
        s_ENGINE_INTERNAL_FAULT_P;

    p_diag_vector : process(
        s_UART_PARITY_ERROR_P,
        s_UART_FRAMING_ERROR_P,
        s_RX_FIFO_OVERFLOW_P,
        s_DIRECTION_ERROR_P,
        s_CMD_ERROR_P,
        s_REGION_ERROR_P,
        s_ALIAS_ERROR_P,
        s_REG_ACCESS_ERROR_P,
        s_OFFSET_ERROR_P,
        s_LENGTH_ERROR_P,
        s_CRC_ERROR_P,
        s_RX_TIMEOUT_ERROR_P,
        s_GET_RAM_DUPLICATE_P,
        s_TELEM_SOURCE_ERROR_P,
        s_TELEM_CFG_OVER_BUDGET_P,
        s_TELEM_TIMEOUT_P,
        s_TX_MESSAGE_TYPE_ERROR_P,
        s_TX_REVERSE_MAP_ERROR_P,
        s_TX_LENGTH_ERROR_P,
        s_TX_INTERNAL_PACKET_ERROR_P,
        s_INTERNAL_FAULT_P,
        s_TELEM_MISSED_P)
        variable v_diag : work.REG_MAP_PKG.t_diag_event_vector;
    begin
        v_diag := (others => '0');
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_UART_PARITY_ERROR) := s_UART_PARITY_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_UART_FRAMING_ERROR) := s_UART_FRAMING_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_RX_FIFO_OVERFLOW) := s_RX_FIFO_OVERFLOW_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_DIRECTION_ERROR) := s_DIRECTION_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_CMD_ERROR) := s_CMD_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_REGION_ERROR) := s_REGION_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_ALIAS_ERROR) := s_ALIAS_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_REG_ACCESS_ERROR) := s_REG_ACCESS_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_OFFSET_ERROR) := s_OFFSET_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_LENGTH_ERROR) := s_LENGTH_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_CRC_ERROR) := s_CRC_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_RX_TIMEOUT_ERROR) := s_RX_TIMEOUT_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_GET_RAM_DUPLICATE) := s_GET_RAM_DUPLICATE_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_TELEM_SOURCE_ERROR) := s_TELEM_SOURCE_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_TELEM_CFG_OVER_BUDGET) := s_TELEM_CFG_OVER_BUDGET_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_TELEM_TIMEOUT) := s_TELEM_TIMEOUT_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_TX_MESSAGE_TYPE_ERROR) := s_TX_MESSAGE_TYPE_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_TX_REVERSE_MAP_ERROR) := s_TX_REVERSE_MAP_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_TX_LENGTH_ERROR) := s_TX_LENGTH_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_TX_INTERNAL_PACKET_ERROR) := s_TX_INTERNAL_PACKET_ERROR_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_INTERNAL_FAULT) := s_INTERNAL_FAULT_P;
        v_diag(work.REG_MAP_PKG.C_DIAG_IDX_TELEM_MISSED) := s_TELEM_MISSED_P;
        -- Slot 7 and REG_MAP-local input slots 15..17 stay zero.
        s_DIAG_EVENT_P <= v_diag;
    end process;

    u_rx_parser : entity work.RX_PARSER
        generic map (
            G_INTERBYTE_TIMEOUT_CYCLES    => work.COMM_CONFIG_PKG.C_RX_INTERBYTE_TIMEOUT_CYCLES,
            G_CLK_FREQUENCY_HZ            => work.COMM_CONFIG_PKG.C_CLK_FREQUENCY_HZ,
            G_UART_BAUD_RATE              => work.COMM_CONFIG_PKG.C_UART_RX_BAUD_RATE,
            G_UART_PARITY_MODE            => work.COMM_CONFIG_PKG.C_UART_RX_PARITY_MODE,
            G_UART_STOP_BITS              => work.COMM_CONFIG_PKG.C_UART_RX_STOP_BITS,
            G_RX_FIFO_DEPTH_BYTES         => work.COMM_CONFIG_PKG.C_RX_FIFO_DEPTH_BYTES,
            G_FIFO_RAM_STYLE              => work.COMM_CONFIG_PKG.C_RX_FIFO_RAM_STYLE
        )
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            o_STAGING_WR_VALID                 => s_RX_PSB_WR_VALID,
            i_STAGING_WR_READY                 => s_RX_PSB_WR_READY,
            o_STAGING_WR_DATA                  => s_RX_PSB_WR_DATA,
            o_STAGING_WR_LAST                  => s_RX_PSB_WR_LAST,
            o_STAGING_WR_DROP_P                => s_RX_PSB_WR_DROP_P,
            o_DIRECTION_ERROR_P                => s_DIRECTION_ERROR_P,
            o_CMD_ERROR_P                      => s_CMD_ERROR_P,
            o_REGION_ERROR_P                   => s_REGION_ERROR_P,
            o_ALIAS_ERROR_P                    => s_ALIAS_ERROR_P,
            o_REG_ACCESS_ERROR_P               => s_REG_ACCESS_ERROR_P,
            o_OFFSET_ERROR_P                   => s_OFFSET_ERROR_P,
            o_LENGTH_ERROR_P                   => s_LENGTH_ERROR_P,
            o_CRC_ERROR_P                      => s_CRC_ERROR_P,
            o_TIMEOUT_ERROR_P                  => s_RX_TIMEOUT_ERROR_P,
            i_UART_RX                          => i_UART_RX,
            o_UART_PARITY_ERROR_P              => s_UART_PARITY_ERROR_P,
            o_UART_FRAMING_ERROR_P             => s_UART_FRAMING_ERROR_P,
            o_RX_FIFO_OVERFLOW_P               => s_RX_FIFO_OVERFLOW_P
        );

    u_rx_psb : entity work.PACKET_STAGING_BUFFER
        generic map (
            G_BANK_DEPTH_BYTES            => work.COMM_ENGINE_CONFIG_PKG.C_RX_PSB_BANK_DEPTH_BYTES,
            G_RAM_STYLE                   => work.COMM_ENGINE_CONFIG_PKG.C_RX_PSB_RAM_STYLE
        )
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_WR_VALID                         => s_RX_PSB_WR_VALID,
            o_WR_READY                         => s_RX_PSB_WR_READY,
            i_WR_DATA                          => s_RX_PSB_WR_DATA,
            i_WR_LAST                          => s_RX_PSB_WR_LAST,
            i_WR_DROP_P                        => s_RX_PSB_WR_DROP_P,
            o_WR_OVERFLOW_ERROR_P              => s_RX_PSB_WR_OVERFLOW_ERROR_P,
            o_RD_VALID                         => s_RX_PSB_RD_VALID,
            i_RD_READY                         => s_RX_PSB_RD_READY,
            o_RD_DATA                          => s_RX_PSB_RD_DATA,
            o_RD_LAST                          => s_RX_PSB_RD_LAST,
            i_RD_DROP_P                        => s_RX_PSB_RD_DROP_P
        );

    u_dispatcher : entity work.RX_TRANSACTION_DISPATCHER
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_WINDOWED_MODE                    => s_WINDOWED_MODE,
            i_EPOCH_CLEAR_P                    => s_EPOCH_CLEAR_P,
            i_STAGING_VALID                    => s_RX_PSB_RD_VALID,
            o_STAGING_READY                    => s_RX_PSB_RD_READY,
            i_STAGING_DATA                     => s_RX_PSB_RD_DATA,
            i_STAGING_LAST                     => s_RX_PSB_RD_LAST,
            o_STAGING_DROP_P                   => s_RX_PSB_RD_DROP_P,
            o_FIFO_DATA                        => s_PTF_WR_DATA,
            o_FIFO_LAST                        => s_PTF_WR_LAST,
            o_SET_RAM_VALID                    => s_SET_RAM_WR_VALID,
            i_SET_RAM_READY                    => s_SET_RAM_WR_READY,
            o_GET_RAM_VALID                    => s_GET_RAM_WR_VALID,
            i_GET_RAM_READY                    => s_GET_RAM_WR_READY,
            o_GET_REG_VALID                    => s_GET_REG_WR_VALID,
            i_GET_REG_READY                    => s_GET_REG_WR_READY,
            o_SET_REG_META_VALID               => s_SET_REG_META_VALID,
            i_SET_REG_META_READY               => s_SET_REG_META_READY,
            o_SET_REG_INTERNAL_ADDR            => s_SET_REG_INTERNAL_ADDR,
            o_SET_REG_SERVICE_SIZE             => s_SET_REG_SERVICE_SIZE,
            o_SET_REG_DATA_VALID               => s_SET_REG_DATA_VALID,
            i_SET_REG_DATA_READY               => s_SET_REG_DATA_READY,
            o_SET_REG_DATA                     => s_SET_REG_DATA,
            o_SET_REG_DATA_LAST                => s_SET_REG_DATA_LAST,
            o_INVALID_TYPE_P                   => s_DISP_INVALID_TYPE_P,
            o_MALFORMED_HEADER_P               => s_DISP_MALFORMED_HEADER_P,
            o_GET_RAM_DUPLICATE_P              => s_GET_RAM_DUPLICATE_P
        );

    u_set_ram_ptf : entity work.PACKET_TRANSACTION_FIFO
        generic map (
            G_PACKET_MODE                 => work.COMM_PKG.SET,
            G_MAX_LENGTH                  => work.COMM_ADDRESS_CONFIG_PKG.C_MAX_SERVICE_SIZE_SET_RAM,
            G_PAYLOAD_FIFO_DEPTH          => work.COMM_ENGINE_CONFIG_PKG.C_SET_RAM_PTF_PAYLOAD_FIFO_DEPTH,
            G_METADATA_DEPTH              => work.COMM_ENGINE_CONFIG_PKG.C_SET_RAM_PTF_METADATA_DEPTH,
            G_STAGING_RAM_STYLE           => work.COMM_ENGINE_CONFIG_PKG.C_SET_RAM_PTF_STAGING_RAM_STYLE
        )
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_WR_VALID                         => s_SET_RAM_WR_VALID,
            o_WR_READY                         => s_SET_RAM_WR_READY,
            i_WR_DATA                          => s_PTF_WR_DATA,
            i_WR_LAST                          => s_PTF_WR_LAST,
            o_RD_META_VALID                    => s_SET_RAM_META_VALID,
            i_RD_META_READY                    => s_SET_RAM_META_READY,
            o_RD_INTERNAL_ADDR                 => s_SET_RAM_ADDR,
            o_RD_SERVICE_SIZE                  => s_SET_RAM_LENGTH,
            o_RD_DATA_VALID                    => s_SET_RAM_DATA_VALID,
            i_RD_DATA_READY                    => s_SET_RAM_DATA_READY,
            o_RD_DATA                          => s_SET_RAM_DATA,
            o_RD_DATA_LAST                     => s_SET_RAM_DATA_LAST,
            o_ERROR_FLAGS_P                    => s_SET_RAM_PTF_ERROR_FLAGS_P
        );

    u_get_reg_ptf : entity work.PACKET_TRANSACTION_FIFO
        generic map (
            G_PACKET_MODE                 => work.COMM_PKG.GET,
            G_MAX_LENGTH                  => work.COMM_ADDRESS_CONFIG_PKG.C_MAX_SERVICE_SIZE_GET_REG,
            G_PAYLOAD_FIFO_DEPTH          => 1,
            G_METADATA_DEPTH              => work.COMM_ENGINE_CONFIG_PKG.C_GET_REG_PTF_METADATA_DEPTH,
            G_STAGING_RAM_STYLE           => work.COMM_ENGINE_CONFIG_PKG.C_GET_PTF_STAGING_RAM_STYLE
        )
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_WR_VALID                         => s_GET_REG_WR_VALID,
            o_WR_READY                         => s_GET_REG_WR_READY,
            i_WR_DATA                          => s_PTF_WR_DATA,
            i_WR_LAST                          => s_PTF_WR_LAST,
            o_RD_META_VALID                    => s_GET_REG_META_VALID,
            i_RD_META_READY                    => s_GET_REG_META_READY,
            o_RD_INTERNAL_ADDR                 => s_GET_REG_ADDR,
            o_RD_SERVICE_SIZE                  => s_GET_REG_LENGTH,
            o_RD_DATA_VALID                    => open,
            i_RD_DATA_READY                    => '0',
            o_RD_DATA                          => open,
            o_RD_DATA_LAST                     => open,
            o_ERROR_FLAGS_P                    => s_GET_REG_PTF_ERROR_FLAGS_P
        );

    u_get_ram_ptf : entity work.PACKET_TRANSACTION_FIFO
        generic map (
            G_PACKET_MODE                 => work.COMM_PKG.GET,
            G_MAX_LENGTH                  => work.COMM_ADDRESS_CONFIG_PKG.C_MAX_SERVICE_SIZE_GET_RAM,
            G_PAYLOAD_FIFO_DEPTH          => 1,
            G_METADATA_DEPTH              => work.COMM_ENGINE_CONFIG_PKG.C_GET_RAM_PTF_METADATA_DEPTH,
            G_STAGING_RAM_STYLE           => work.COMM_ENGINE_CONFIG_PKG.C_GET_PTF_STAGING_RAM_STYLE
        )
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_WR_VALID                         => s_GET_RAM_WR_VALID,
            o_WR_READY                         => s_GET_RAM_WR_READY,
            i_WR_DATA                          => s_PTF_WR_DATA,
            i_WR_LAST                          => s_PTF_WR_LAST,
            o_RD_META_VALID                    => s_GET_RAM_META_VALID,
            i_RD_META_READY                    => s_GET_RAM_META_READY,
            o_RD_INTERNAL_ADDR                 => s_GET_RAM_ADDR,
            o_RD_SERVICE_SIZE                  => s_GET_RAM_LENGTH,
            o_RD_DATA_VALID                    => open,
            i_RD_DATA_READY                    => '0',
            o_RD_DATA                          => open,
            o_RD_DATA_LAST                     => open,
            o_ERROR_FLAGS_P                    => s_GET_RAM_PTF_ERROR_FLAGS_P
        );

    u_reg_map : entity work.REG_MAP
        generic map (
            G_MAX_SET_LENGTH_BYTES        => work.COMM_ADDRESS_CONFIG_PKG.C_MAX_SERVICE_SIZE_SET_REG,
            G_MAX_READ_LENGTH_BYTES       => work.COMM_ADDRESS_CONFIG_PKG.C_MAX_SERVICE_SIZE_GET_REG,
            G_SET_TEMP_RAM_STYLE          => work.COMM_ENGINE_CONFIG_PKG.C_REG_SET_TEMP_RAM_STYLE
        )
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_SET_REG_META_VALID               => s_SET_REG_META_VALID,
            o_SET_REG_META_READY               => s_SET_REG_META_READY,
            i_SET_REG_INTERNAL_ADDR            => s_SET_REG_INTERNAL_ADDR,
            i_SET_REG_SERVICE_SIZE             => s_SET_REG_SERVICE_SIZE,
            i_SET_REG_DATA_VALID               => s_SET_REG_DATA_VALID,
            o_SET_REG_DATA_READY               => s_SET_REG_DATA_READY,
            i_SET_REG_DATA                     => s_SET_REG_DATA,
            i_SET_REG_DATA_LAST                => s_SET_REG_DATA_LAST,
            i_RD_REQ_VALID                     => s_REG_RD_REQ_VALID,
            o_RD_REQ_READY                     => s_REG_RD_REQ_READY,
            i_RD_CONTEXT                       => s_REG_RD_CONTEXT,
            i_RD_INTERNAL_ADDR                 => s_REG_RD_ADDR,
            i_RD_LENGTH                        => s_REG_RD_LENGTH,
            o_RD_DATA_VALID                    => s_REG_RD_DATA_VALID,
            i_RD_DATA_READY                    => s_REG_RD_DATA_READY,
            o_RD_DATA                          => s_REG_RD_DATA,
            o_RD_DATA_LAST                     => s_REG_RD_DATA_LAST,
            o_RD_ERROR_P                       => s_REG_RD_ERROR_P,
            i_MODE_COMMIT_ALLOWED              => s_MODE_COMMIT_ALLOWED,
            i_DESC_COMMIT_ALLOWED              => s_DESC_COMMIT_ALLOWED,
            i_DESC_REQ_VALID                   => s_DESC_REQ_VALID,
            o_DESC_REQ_READY                   => s_DESC_REQ_READY,
            i_DESC_REQ_INDEX                   => s_DESC_REQ_INDEX,
            o_DESC_RSP_VALID                   => s_DESC_RSP_VALID,
            i_DESC_RSP_READY                   => s_DESC_RSP_READY,
            o_DESC_ENABLE                      => s_DESC_ENABLE,
            o_DESC_SOURCE_INTERNAL_ADDR        => s_DESC_SOURCE_INTERNAL_ADDR,
            o_DESC_LENGTH                      => s_DESC_LENGTH,
            i_DIAG_EVENT_P                     => s_DIAG_EVENT_P,
            o_WINDOWED_MODE                    => s_WINDOWED_MODE
        );

    u_scheduler : entity work.COMM_SCHEDULER
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_WINDOWED_MODE                    => s_WINDOWED_MODE,
            o_TELEM_PREPARE_VALID              => s_TELEM_PREPARE_VALID,
            i_TELEM_PREPARE_READY              => s_TELEM_PREPARE_READY,
            i_TELEM_SUMMARY_VALID              => s_TELEM_SUMMARY_VALID,
            o_TELEM_SUMMARY_READY              => s_TELEM_SUMMARY_READY,
            i_TELEM_SUMMARY_ENABLED_COUNT      => s_TELEM_SUMMARY_ENABLED_COUNT,
            i_TELEM_SUMMARY_TOTAL_LENGTH       => s_TELEM_SUMMARY_TOTAL_LENGTH,
            o_TELEM_CANCEL_VALID               => s_TELEM_CANCEL_VALID,
            i_TELEM_CANCEL_READY               => s_TELEM_CANCEL_READY,
            i_TELEM_PREPARE_ERROR_P            => s_TELEM_PREPARE_ERROR_P,
            i_TELEM_RELEASED_P                 => s_TELEM_RELEASED_P,
            o_MODE_COMMIT_ALLOWED              => s_MODE_COMMIT_ALLOWED,
            o_DESC_COMMIT_ALLOWED              => s_DESC_COMMIT_ALLOWED,
            i_ALGORITHM_OUTPUT_VALID_P         => i_ALGORITHM_OUTPUT_VALID_P,
            i_ALGORITHM_ACTIVE                 => i_ALGORITHM_ACTIVE,
            i_SET_RAM_META_VALID               => s_SET_RAM_META_VALID,
            i_SET_RAM_SERVICE_SIZE             => s_SET_RAM_LENGTH,
            i_GET_REG_META_VALID               => s_GET_REG_META_VALID,
            i_GET_REG_SERVICE_SIZE             => s_GET_REG_LENGTH,
            i_GET_RAM_META_VALID               => s_GET_RAM_META_VALID,
            i_GET_RAM_SERVICE_SIZE             => s_GET_RAM_LENGTH,
            o_JOB_VALID                        => s_JOB_VALID,
            o_JOB_TYPE                         => s_JOB_TYPE,
            i_JOB_READY                        => s_JOB_READY,
            i_JOB_DONE_P                       => s_JOB_DONE_P,
            i_JOB_ERROR_P                      => s_JOB_ERROR_P,
            o_JOB_CANCEL_P                     => s_JOB_CANCEL_P,
            i_TX_PSB_WR_READY                  => s_TX_PSB_WR_READY,
            i_TX_PSB_PACKET_RELEASE_P          => s_TX_PSB_PACKET_RELEASE_P,
            i_TX_WIRE_BYTE_DONE_P              => s_TX_WIRE_BYTE_DONE_P,
            i_TX_PACKET_TERMINAL_P             => s_TX_PACKET_TERMINAL_P,
            o_EPOCH_CLEAR_P                    => s_EPOCH_CLEAR_P,
            o_TELEM_CFG_OVER_BUDGET_P          => s_TELEM_CFG_OVER_BUDGET_P,
            o_TELEM_MISSED_P                   => s_TELEM_MISSED_P,
            o_TELEM_TIMEOUT_P                  => s_TELEM_TIMEOUT_P,
            o_TELEM_SOURCE_ERROR_P             => s_TELEM_SOURCE_ERROR_P
        );

    u_telemetry : entity work.TELEMETRY_MODULE
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_PREPARE_VALID                    => s_TELEM_PREPARE_VALID,
            o_PREPARE_READY                    => s_TELEM_PREPARE_READY,
            o_SUMMARY_VALID                    => s_TELEM_SUMMARY_VALID,
            i_SUMMARY_READY                    => s_TELEM_SUMMARY_READY,
            o_SUMMARY_ENABLED_COUNT            => s_TELEM_SUMMARY_ENABLED_COUNT,
            o_SUMMARY_TOTAL_LENGTH             => s_TELEM_SUMMARY_TOTAL_LENGTH,
            i_CANCEL_VALID                     => s_TELEM_CANCEL_VALID,
            o_CANCEL_READY                     => s_TELEM_CANCEL_READY,
            o_PREPARE_ERROR_P                  => s_TELEM_PREPARE_ERROR_P,
            o_RELEASED_P                       => s_TELEM_RELEASED_P,
            o_DESC_REQ_VALID                   => s_DESC_REQ_VALID,
            i_DESC_REQ_READY                   => s_DESC_REQ_READY,
            o_DESC_REQ_INDEX                   => s_DESC_REQ_INDEX,
            i_DESC_RSP_VALID                   => s_DESC_RSP_VALID,
            o_DESC_RSP_READY                   => s_DESC_RSP_READY,
            i_DESC_ENABLE                      => s_DESC_ENABLE,
            i_DESC_SOURCE_INTERNAL_ADDR        => s_DESC_SOURCE_INTERNAL_ADDR,
            i_DESC_LENGTH                      => s_DESC_LENGTH,
            i_TELEM_START_VALID                => s_TELEM_START_VALID,
            o_TELEM_START_READY                => s_TELEM_START_READY,
            o_TELEM_SESSION_VALID              => s_TELEM_SESSION_VALID,
            i_TELEM_SESSION_READY              => s_TELEM_SESSION_READY,
            o_TELEM_TOTAL_LENGTH               => s_TELEM_TOTAL_LENGTH,
            o_TELEM_ACCESS_VALID               => s_TELEM_ACCESS_VALID,
            i_TELEM_ACCESS_READY               => s_TELEM_ACCESS_READY,
            o_TELEM_ACCESS_ADDR                => s_TELEM_ACCESS_ADDR,
            o_TELEM_ACCESS_LENGTH              => s_TELEM_ACCESS_LENGTH,
            o_TELEM_ACCESS_LAST                => s_TELEM_ACCESS_LAST,
            i_TELEM_ACCESS_DONE_P              => s_TELEM_ACCESS_DONE_P,
            i_TELEM_ACCESS_ERROR_P             => s_TELEM_ACCESS_ERROR_P,
            i_TELEM_SESSION_DONE_P             => s_TELEM_SESSION_DONE_P,
            i_TELEM_SESSION_ERROR_P            => s_TELEM_SESSION_ERROR_P
        );

    u_engine : entity work.COMM_TRANSACTION_ENGINE
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_JOB_VALID                        => s_JOB_VALID,
            o_JOB_READY                        => s_JOB_READY,
            i_JOB_TYPE                         => s_JOB_TYPE,
            o_JOB_DONE_P                       => s_JOB_DONE_P,
            o_JOB_ERROR_P                      => s_JOB_ERROR_P,
            i_JOB_CANCEL_P                     => s_JOB_CANCEL_P,
            i_SET_RAM_META_VALID               => s_SET_RAM_META_VALID,
            o_SET_RAM_META_READY               => s_SET_RAM_META_READY,
            i_SET_RAM_ADDR                     => s_SET_RAM_ADDR,
            i_SET_RAM_LENGTH                   => s_SET_RAM_LENGTH,
            i_SET_RAM_DATA_VALID               => s_SET_RAM_DATA_VALID,
            o_SET_RAM_DATA_READY               => s_SET_RAM_DATA_READY,
            i_SET_RAM_DATA                     => s_SET_RAM_DATA,
            i_SET_RAM_DATA_LAST                => s_SET_RAM_DATA_LAST,
            i_GET_RAM_META_VALID               => s_GET_RAM_META_VALID,
            o_GET_RAM_META_READY               => s_GET_RAM_META_READY,
            i_GET_RAM_ADDR                     => s_GET_RAM_ADDR,
            i_GET_RAM_LENGTH                   => s_GET_RAM_LENGTH,
            i_GET_REG_META_VALID               => s_GET_REG_META_VALID,
            o_GET_REG_META_READY               => s_GET_REG_META_READY,
            i_GET_REG_ADDR                     => s_GET_REG_ADDR,
            i_GET_REG_LENGTH                   => s_GET_REG_LENGTH,
            o_TELEM_START_VALID                => s_TELEM_START_VALID,
            i_TELEM_START_READY                => s_TELEM_START_READY,
            i_TELEM_SESSION_VALID              => s_TELEM_SESSION_VALID,
            o_TELEM_SESSION_READY              => s_TELEM_SESSION_READY,
            i_TELEM_TOTAL_LENGTH               => s_TELEM_TOTAL_LENGTH,
            i_TELEM_ACCESS_VALID               => s_TELEM_ACCESS_VALID,
            o_TELEM_ACCESS_READY               => s_TELEM_ACCESS_READY,
            i_TELEM_ACCESS_ADDR                => s_TELEM_ACCESS_ADDR,
            i_TELEM_ACCESS_LENGTH              => s_TELEM_ACCESS_LENGTH,
            i_TELEM_ACCESS_LAST                => s_TELEM_ACCESS_LAST,
            o_TELEM_ACCESS_DONE_P              => s_TELEM_ACCESS_DONE_P,
            o_TELEM_ACCESS_ERROR_P             => s_TELEM_ACCESS_ERROR_P,
            o_TELEM_SESSION_DONE_P             => s_TELEM_SESSION_DONE_P,
            o_TELEM_SESSION_ERROR_P            => s_TELEM_SESSION_ERROR_P,
            o_REG_RD_REQ_VALID                 => s_REG_RD_REQ_VALID,
            i_REG_RD_REQ_READY                 => s_REG_RD_REQ_READY,
            o_REG_RD_CONTEXT                   => s_REG_RD_CONTEXT,
            o_REG_RD_ADDR                      => s_REG_RD_ADDR,
            o_REG_RD_LENGTH                    => s_REG_RD_LENGTH,
            i_REG_RD_DATA_VALID                => s_REG_RD_DATA_VALID,
            o_REG_RD_DATA_READY                => s_REG_RD_DATA_READY,
            i_REG_RD_DATA                      => s_REG_RD_DATA,
            i_REG_RD_DATA_LAST                 => s_REG_RD_DATA_LAST,
            i_REG_RD_ERROR_P                   => s_REG_RD_ERROR_P,
            o_ALGO_RAM_EN                      => o_RAM_EN,
            o_ALGO_RAM_WE                      => o_RAM_WE,
            o_ALGO_RAM_ADDR                    => o_RAM_ADDR,
            o_ALGO_RAM_DIN                     => o_RAM_DIN,
            i_ALGO_RAM_DOUT                    => i_RAM_DOUT,
            o_TX_PSB_WR_VALID                  => s_TX_PSB_WR_VALID,
            i_TX_PSB_WR_READY                  => s_TX_PSB_WR_READY,
            o_TX_PSB_WR_DATA                   => s_TX_PSB_WR_DATA,
            o_TX_PSB_WR_LAST                   => s_TX_PSB_WR_LAST,
            o_TX_PSB_WR_DROP_P                 => s_TX_PSB_WR_DROP_P,
            i_TX_PSB_OVERFLOW_ERROR_P          => s_TX_PSB_OVERFLOW_ERROR_P,
            o_INTERNAL_FAULT_P                 => s_ENGINE_INTERNAL_FAULT_P
        );

    u_tx_psb : entity work.PACKET_STAGING_BUFFER
        generic map (
            G_BANK_DEPTH_BYTES            => work.COMM_ENGINE_CONFIG_PKG.C_TX_PSB_BANK_DEPTH_BYTES,
            G_RAM_STYLE                   => work.COMM_ENGINE_CONFIG_PKG.C_TX_PSB_RAM_STYLE
        )
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_WR_VALID                         => s_TX_PSB_WR_VALID,
            o_WR_READY                         => s_TX_PSB_WR_READY,
            i_WR_DATA                          => s_TX_PSB_WR_DATA,
            i_WR_LAST                          => s_TX_PSB_WR_LAST,
            i_WR_DROP_P                        => s_TX_PSB_WR_DROP_P,
            o_WR_OVERFLOW_ERROR_P              => s_TX_PSB_OVERFLOW_ERROR_P,
            o_RD_VALID                         => s_TX_PSB_RD_VALID,
            i_RD_READY                         => s_TX_PSB_RD_READY,
            o_RD_DATA                          => s_TX_PSB_RD_DATA,
            o_RD_LAST                          => s_TX_PSB_RD_LAST,
            i_RD_DROP_P                        => s_TX_PSB_RD_DROP_P
        );

    u_tx_parser : entity work.TX_PARSER
        generic map (
            G_CLK_FREQUENCY_HZ            => work.COMM_CONFIG_PKG.C_CLK_FREQUENCY_HZ,
            G_UART_BAUD_RATE              => work.COMM_CONFIG_PKG.C_UART_TX_BAUD_RATE,
            G_PARITY_MODE                 => work.COMM_CONFIG_PKG.C_UART_TX_PARITY_MODE,
            G_STOP_BITS                   => work.COMM_CONFIG_PKG.C_UART_TX_STOP_BITS
        )
        port map (
            i_CLK                              => i_CLK,
            i_RST_N                            => i_RST_N,
            i_PSB_RD_VALID                     => s_TX_PSB_RD_VALID,
            o_PSB_RD_READY                     => s_TX_PSB_RD_READY,
            i_PSB_RD_DATA                      => s_TX_PSB_RD_DATA,
            i_PSB_RD_LAST                      => s_TX_PSB_RD_LAST,
            o_PSB_RD_DROP_P                    => s_TX_PSB_RD_DROP_P,
            o_PACKET_TERMINAL_P                => s_TX_PACKET_TERMINAL_P,
            o_MESSAGE_TYPE_ERROR_P             => s_TX_MESSAGE_TYPE_ERROR_P,
            o_REVERSE_MAP_ERROR_P              => s_TX_REVERSE_MAP_ERROR_P,
            o_LENGTH_ERROR_P                   => s_TX_LENGTH_ERROR_P,
            o_INTERNAL_PACKET_ERROR_P          => s_TX_INTERNAL_PACKET_ERROR_P,
            o_UART_TX                          => o_UART_TX,
            o_TX_WIRE_BYTE_DONE_P              => s_TX_WIRE_BYTE_DONE_P
        );

end architecture structural;
```

RX_PARSER'ın dış entity'si ve yerel RX sinyalleri [RX_PARSER yapılandırma ve entity arayüzü](rx_parser.md#yapılandırma-ve-entity-arayüzü) bölümündedir.

TX_PARSER dış entity'si ve dış entity'den kaldırılan UART byte portları için [TX_PARSER yapılandırma ve entity arayüzü](tx_parser.md#yapılandırma-ve-entity-arayüzü) geçerlidir.

### Nested child bağlantıları

| Instance | Parent architecture |
|---|---|
| `u_rx_controller` | `RX_PARSER` |
| `u_uart_tx_driver` | `TX_PARSER` |

Bu iki instance yalnız kendi parent architecture'ında bulunur; `communication` architecture'ında ayrıca instance edilmez. Yerel sinyaller kendi parent architecture'ında bir kez tanımlanır. RX_CONTROLLER diagnostic çıkışlarının ve TX BYTE_DONE pulse'ının parent portlarına aktarımı ek register içermez.

```vhdl
-- RX_PARSER architecture declarations:
-- signal s_RX_VALID : std_logic;
-- signal s_RX_READY : std_logic;
-- signal s_RX_DATA  : std_logic_vector(7 downto 0);

-- TX_PARSER architecture declarations:
-- signal s_UART_BYTE_VALID  : std_logic;
-- signal s_UART_BYTE_READY  : std_logic;
-- signal s_UART_BYTE_DATA   : std_logic_vector(7 downto 0);
-- signal s_UART_BYTE_DONE_P : std_logic;
```

```vhdl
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

### Engine sınırı

`COMM_TRANSACTION_ENGINE` entity'sinin port listesinin sonuna, gerekli ayırıcıyla şu çıkış eklenir:

```vhdl
o_INTERNAL_FAULT_P : out std_logic
```

| Port | Sözleşme |
|---|---|
| `o_INTERNAL_FAULT_P` | [Engine `o_INTERNAL_FAULT_P` semantiği](comm_transaction_engine.md#o_internal_fault_p-semantiği) koşullarına uyan registered diagnostic kaynağıdır. Top bağlantısı bu pini gerektirir. |
| `o_JOB_ERROR_P` | `o_INTERNAL_FAULT_P` pinine doğrudan alias edilirse telemetry cancel ve kaynak hata yolları slot24'e yanlış taşınır. |

Bu port eklendiği için eski Engine entity'siyle birebir derleme uyumu garanti edilmez.

## Modül geneli reset ve fallback

| Sinyal | Reset koşulu |
|---|---|
| `i_RST_N` | `'0'` değeri en az bir etkin yükselen clock kenarında örneklenmelidir. |

Ortak reset, host ve bridge tamponlarının ya da host decoder, candidate ve yanıt eşleştirme bağlamının temizlendiğini kanıtlamaz. Host'ta yeni GET veya pending isteğin ve yanıt eşleştirmesinin açılması [paket toparlanma önkoşuluna](../03_PROTOCOL_ICD/packet_and_command_spec.md#hata-ret-timeout-ve-toparlanma) ve [dış entegrasyon kabulüne](#doğrulama) tabidir.

| Kaynak / olay | Ortak reset davranışı |
|---|---|
| PSB ve PTF kontrol ve görünürlük durumları | Temizlenir. |
| Engine, Scheduler ve Telemetry sahiplik durumları ile parser holding register'ları | Temizlenir. |
| Scheduler telemetry periyodu | [Scheduler başlangıç kuralına](scheduler.md#telemetry-periyodu-due-window-ve-epoch-sayaçları) göre reset bırakıldıktan sonraki ilk normal yükselen clock kenarı R'dir; ilk due R+1000000'dadır. READY gecikmesi ve güvenilir ACTIVE beklentisi bu referansı değiştirmez. RAM admission güvenlik koşulları sürer. |
| RAM dizilerinin fiziksel içeriği | Temizlenmez; yazılmış SET_RAM byte'ları geri alınmaz. |
| REG_MAP | Generated reset modeliyle WINDOWED, sıfır descriptor, sıfır diagnostic durumu ve boş pending transaction durumuna döner. MODE ve DESCRIPTOR için [generator'ın sıfır reset kabul kuralı](../01_GENERATOR/communication_artifact_generator.md#izinli-değerler-ve-kombinasyonlar) uyarınca bu başlangıç bütün desteklenen profillerde geçerlidir. |
| `PROTOCOL_VERSION` | Sürüm sabitidir; resetten etkilenmez. |
| JOB_DONE, JOB_ERROR, COMMIT, DROP, RELEASED, PACKET_TERMINAL | Reset nedeniyle sahte olay üretilmez. |
| Yarım kalmış wire aktarımı | Başarılı sayılmaz. |

Modüller resetten birlikte çıkar. READY ilk normal cycle'da açılmayabilir; üretici VALID/READY handshake'iyle bekler. Scheduler RAM admission'ı, güvenilir bir ACTIVE yükselişi görülüp ACTIVE aralığı tamamlanana kadar kapalıdır.

Desteklenen başlangıçta reset algoritma kontrolünü de temizler: ACTIVE ve OUTPUT_VALID_P pasiftir ve ilk gerçek ACTIVE yükselişi ortak reset bırakıldıktan sonra olur. Resetten çıkarken ACTIVE zaten yüksekse edge-detector register'ının başlangıç davranışı V1'de kararlaştırılmamıştır. Reset sırasında çalışmayı sürdüren algoritma V1 kapsamı dışındadır.

Başlangıç, [ürün entegrasyon girdilerine](#zamanlama-ve-fiziksel-kısıtlar) ve [uçtan uca kabul koşullarına](#doğrulama) tabidir; top'a gizli state eklenmez.

## Zamanlama ve fiziksel kısıtlar

Bütün instance'lar ve child'lar aynı clock'u ve aynı reset'i kullanır. Top üretilmiş veya kapılı clock, reset senkronlayıcısı, child reset sıralaması veya başlangıç FSM'i üretmez. Asenkron harici reseti senkron sistem resetine gerçek sistem top'u dönüştürür.

UART RX CDC'sini yalnız `RX_PARSER → RX_CONTROLLER → UART_RX_DRIVER` zincirindeki senkronlayıcı sağlar. Algoritma sinyalleri ve COMM RAM aynı clock domain'inde olmalıdır; top bu yollara register veya senkronlayıcı eklemez.

Scheduler observation-delay değeri, doğrudan kablo bağlantısındaki gerçek üretici ve tüketici örnekleme gecikmesini kapsamalıdır.

Referans profil 100 MHz / 921600 / 8N1'dir; gerçek clock ve UART profil uyumu seçilip doğrulanmalıdır. RX watchdog bütün fiziksel duraklamaları kapsayan bir duvar saati timeout'u değildir.

### Ürün entegrasyon girdileri

| Production seçimi | Değer ve koşul |
|---|---|
| Clock ve periyotlar | 100 MHz'de P=100000 clock'tur. Telemetry periyodu (due üreten periyodik sayaç) ve WINDOWED window uzunluğu 1000000 clock'tur. Reset referanslı bağımsız duplicate epoch 1000000 clock'tur; telemetry periyoduna ve window'a faz bağı yoktur. Telemetry periyodu resetten sonraki ilk normal kenarda (clock kenarı) başlar; değerler [Scheduler profil girdisinde](scheduler.md#yapılandırma-ve-entity-arayüzü) tanımlıdır. Faz FREE boyunca ilerler ve mode değişiminde korunur. [FREE→WINDOWED geçişinde](scheduler.md#mode-geçişleri-free-turları-ve-kontrol-fazları) fırsatı, izinli gözlemden sonraki ilk due açar; gözlemle aynı kenardaki due ve daha eski due kullanılmaz. Eski WINDOWED borcu varken uygun due referansı [Scheduler state politikasına](scheduler.md#telemetry-periyodu-due-window-ve-epoch-sayaçları) göre korunur. |
| `execution_budget`, `start_deadline` | `COMM_SCHEDULER_CONFIG_PKG` sahipliğindedir; sırasıyla 100000 ve 300000 clock'tur. Deadline due'dan ölçülür; Engine ölçümleri onu değiştirmez. Cleanup sonrası fırsat, [Scheduler admission kurallarına](scheduler.md#dinamik-admission) göre yalnız son window'un kalan süresiyle değerlendirilir; cleanup beklemesi süreyi yeniden başlatmaz. |
| `byte_cost` | Telemetry J formülünde byte başına 3 clock'tur. [Statik LIMIT(K)](scheduler.md#statik-limitk) uygulanır. |
| Garantili SET_REG boyutu | [Scheduler production profilinde](scheduler.md#yapılandırma-ve-entity-arayüzü) 64 byte'tır. Normal servis süresi ayrıca ölçülmelidir. |
| FIFO | [COMM_CONFIG_PKG production tanımındaki](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) 1024-byte, `"block"` profili kullanılır. Sonlu derinlik mutlak taşmazlık garantisi vermez. |
| Timeout | [COMM_CONFIG_PKG production tanımında](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) 1000000 seçilebilir clock'tur; 100 MHz'de nominal 10 ms'dir. Bu değer RX Parser watchdog'udur; duvar saati süresi veya host yanıt SLA'sı değildir. Board ve bridge entegrasyonunda paket içindeki en büyük host boşluğu ölçülür. Ölçülen büyüklük, aynı paketteki ardışık iki byte'ın UART start bitlerinin başlangıç kenarları arasındaki süredir; bu, byte'lar arası boşta hat süresi ile bir karakter çerçevesinin toplamına eşdeğerdir. Bu büyüklük 100 MHz referansta 10 ms'den küçük olmalıdır. Bu sağlanmazsa `C_RX_INTERBYTE_TIMEOUT_CYCLES` aynı COMM_CONFIG_PKG profilinde ölçüme göre büyütülür. Ölçüm, değerlendirme ve kullanılan watchdog değeri entegrasyon raporuna yazılır. |
| RAM ASCII kodları ve alias word_count | [Production Region ve alias kataloğundaki](../03_PROTOCOL_ICD/ram_interface_spec.md#region-ve-alias-katalogları) kodlar açık USER CONFIG girdileridir. Varsayılan alias word_count değerleri aynı katalogda kayıtlı, UK-11 kaynaklı (karar veren: kullanıcı, 2026-09-25) düzenlenebilir USER CONFIG ALIASES girdileridir. Word_count ve fiziksel yerleşim kod seçiminden bağımsızdır; fiziksel yerleşim generator modelinden türetilir. |
| Protokol ve sürüm kimliği | [METADATA kuralına](../01_GENERATOR/communication_artifact_generator.md#system_config-servis-tavanları-ve-sürüm) göre açık USER CONFIG girdileri kullanılır. UK-02 kaynaklı kayıt değerleri protocol_version=2.0.0, map_revision=`HABM-MAP-2026-11-01` ve profile_name=`HABM_100MHZ_921600_8N1`'dir. Bunlar 2026-11-01 tarihli, ajan kaynaklı kayıt değerleridir. Köken ve onay kaydı [Metadata kaynak kaydında](../00_GENEL_MIMARI/source_of_truth_ve_artifact_uretimi.md#metadata) belirtilir. Sürüm word'ü aynı metadata'dan generated package'a türetilir. |

### Açık ölçüm ve entegrasyon işleri

| İş | Kabul koşulu |
|---|---|
| Fiziksel bağlantılar | Gerçek pin ve IOSTANDARD atamalarının ve seçili clock profilinin hedef tasarımla uyumu doğrulanır. |
| Reset sonrası host alım sınırı | Ortak reset, FPGA içindeki kuyruğa alınmış işlem ve sahiplik borçlarını kapatmalıdır. [Paket toparlanma önkoşulu](../03_PROTOCOL_ICD/packet_and_command_spec.md#hata-ret-timeout-ve-toparlanma), [Doğrulama tablosunun 'Reset sonrası dış host/bridge alım sınırı' satırındaki](#doğrulama) host ve bridge dışlama sınırıyla doğrulanır. |
| RAM primitive | Kapasite, okuma gecikmesi ve byte-lane sırası doğrulanır. |
| FIFO fiziksel kabulü | Seçilmiş profilin mapping ve timing kabulü Controller OOC raporuyla doğrulanır. |
| Timing closure | Sonlu Q, J, W, guard ve observation katsayıları ölçülür veya türetilir. Kapsama girenler: garantili boydaki normal SET_REG için metadata ve payload alımı, doğrulama ve uygulama süre sınırı; garantili RAM işlem boyundaki Engine süre sınırları; mevcut registered-offer, sınıf geçişi ve settle giderleri. |
| Trafik ve peer koşulları | İzinli RX trafiği ([Scheduler production kapısı, rezerv ve host servis hedefi](#scheduler-production-kapısı-rezerv-ve-host-servis-hedefi)), sonlu peer süre sınırları, kuyruk başı boyutu ve paketin ve kuyruk başı kaydının zamanında hazır olması doğrulanır. |
| RAM yerleşimi | Varsayılan alias word_count değerleri [RAM kataloğundaki](../03_PROTOCOL_ICD/ram_interface_spec.md#region-ve-alias-katalogları) UK-11 profilidir ve düzenlenebilir USER CONFIG girdisi olarak kalır. Gerçek fiziksel yerleşim girdileri entegrasyonda tamamlanır; gerçek fiziksel RAM kapasitesinin generated toplam boyla uyumu [RAM kapasitesi satırına](#algoritma-ram-erişimi-ve-ram-koruması) göre doğrulanır. Boyut ve source adresleri generator modelinden gelir. |
| Board ve bridge kaynaklı host boşluğu | Paket içindeki en büyük host boşluğu, [Ürün entegrasyon girdilerindeki](#ürün-entegrasyon-girdileri) tanımla (ardışık iki byte'ın start başlangıç kenarları arası süre) ölçülür; 100 MHz referansta 10 ms'den küçük olmalıdır. Bu sağlanmazsa watchdog sabiti aynı COMM_CONFIG_PKG profilinde ölçüme göre büyütülür. Ölçüm, değerlendirme ve kullanılan watchdog değeri entegrasyon raporuna yazılır. Sayısal boşluk değeri generator girdisi veya ICD alanı yapılmaz. |
| PTF metadata depth girdileri | `C_SET_RAM_PTF_METADATA_DEPTH`, `C_GET_REG_PTF_METADATA_DEPTH` ve `C_GET_RAM_PTF_METADATA_DEPTH` production değerleri bu sürümde seçilmez; her biri tasarımla belirlenecek ≥1 pozitif tamsayı açık parametredir. Parametrelerin bu sürümde açık bırakılması bilinçli bir karardır; çözülmemiş tasarım kararı sayılmaz ve sayısal değer yazılmaz. Bu başlık altında yer almaları bu sürümde yeniden sayı seçme yükümlülüğü doğurmaz. Sahiplik ve değer kuralı [COMM_ENGINE_CONFIG_PKG sözleşmesinde](ortak_rtl_package_sozlesmesi.md#comm_engine_config_pkg-ve-scheduler-profil-bağları) tanımlıdır. Her biri [Kapasite ve boyutlandırma](#kapasite-ve-boyutlandırma) altındaki alt sınırı sağlamalıdır. |

### Scheduler production kapısı, rezerv ve host servis hedefi

Seçili Scheduler profilinin iki production yeterlilik şartı [Scheduler'ın tek kabul kapısında](scheduler.md#zamanlama-ve-fiziksel-kısıtlar) tanımlıdır. Şartlardan biri ihlal edilirse COMM_SCHEDULER_CONFIG_PKG elaboration'ı üretim profilinde `severity failure` ile durur; fonksiyon profilinde aynı kapının `severity warning` kuralı uygulanır. Bu kapı, her fırsattaki admission denetiminin ve fiziksel entegrasyon doğrulamasının yerine geçmez.

Rezerv; [admission rezervlerinden](scheduler.md#dinamik-admission), [Scheduler profil girdilerinden](scheduler.md#yapılandırma-ve-entity-arayüzü) ve [ortak Scheduler profil bağlarından](ortak_rtl_package_sozlesmesi.md#comm_engine_config_pkg-ve-scheduler-profil-bağları) türetilir. Rezerv her WINDOWED telemetry kabulünde, o anki trafik, READY, pending ve kuyruk başı durumundan bağımsız olarak korunur.

Host servis hedefi izinli trafiğe, paketin ve kuyruk başı kaydının zamanında hazır olmasına, kuyruk başı boyutuna, `ram_safe` aralığına ve sonlu peer koşullarına bağlıdır. Hedef yalnız sayılan bir SET_REG, bir 8-byte SET_RAM ve bir 8-byte GET_RAM işini kapsar; aynı WINDOWED window'undaki GET_REG host servis hedefinin kapsadığı trafiğe dahil değildir. WINDOWED GET_REG, mevcut [Scheduler sırası](scheduler.md#windowed-sırası-ve-ssiz-skip) ve [admission koşullarıyla](scheduler.md#dinamik-admission) desteklenir; GET_REG bulunan window'da sayılan hedef garanti edilmez, koşullu kalır. Üretim profilinde ölçülmemiş süre sınırlarına rastgele değer atanmaz; fonksiyon profilinde [zamanlama profili kuralı](scheduler.md#yapılandırma-ve-entity-arayüzü) uygulanır. Timing closure, izinli trafik ve entegrasyon doğrulaması tamamlanmadan koşulsuz 10 ms host yanıt SLA'sı veya performans sonucu verilemez. SET_REG'in [reset bekleyen SET-stream invariant fault'u](reg_map.md#set-stream-fault) normal servis süre sınırına sonlu bir kapanış olarak dahil edilmez.

## Doğrulama

| Kontrol | Kabul şartı |
|---|---|
| Reset | Bütün eş modüllerin sahiplik durumu birlikte temizlenir. Bütün desteklenen profillerde doğrulanmış generated reset modelinden MODE=WINDOWED ve descriptor shadow/LIVE kopyalarının bütün bitleri 0 olmalıdır; [REG_MAP reset kabulü](reg_map.md#doğrulama) uygulanır. Sahte terminal veya diagnostic üretilmez. RAM dizisi resetlenmez. |
| Reset sonrası dış host/bridge alım sınırı | GET_RAM ve GET_REG ayrı sınanır. Sınanan durum şudur: host/bridge yolunda reset öncesinden kalan aynı tuple'lı, tam ve CRC-geçerli yanıt, kısmi byte veya frame, decoder aday başlığı (candidate) ve eşleştirme durumu bulunur; gecikmeli gelen eski veri de kapsanır. Ortak reset tamamlansa bile [paket toparlanma sözleşmesindeki](../03_PROTOCOL_ICD/packet_and_command_spec.md#hata-ret-timeout-ve-toparlanma) dışlama sınırı sağlanmadan yeni GET, pending ve yanıt eşleştirmesi açılmaz. Sınırdan sonra aynı tuple yeniden kullanıldığında eski veri başarı üretmez; yeni geçerli yanıt normal header, direction, CMD, uzunluk, CRC ve tuple doğrulamasından geçer. Yalnız pending temizlemek, reset veya yerel flush yeterli değildir. FPGA sahiplik testi ve Office içerik denetimi fiziksel host/bridge entegrasyon kanıtının yerine geçmez. |
| Startup | Reset ve ACTIVE önkoşulu sağlanır; güvenilir faz yokken yeni RAM işi kabul edilmez. [Scheduler reset/FREE/geçiş matrisi](scheduler.md#doğrulama) uçtan uca uygulanır. Aynı reset ve MODE geçişi stimulus'unda REG_MAP `o_WINDOWED_MODE` çıkışının Scheduler kolunda ve Dispatcher üzerinden Guard kolunda [merkezi kodlamaya](reg_map.md#yapılandırma-ve-entity-arayüzü) göre aynı mod olarak tüketildiği gözlenir; Guard kolu [Guard Mod kontrolüyle](get_ram_duplicate_guard.md#doğrulama) uçtan uca sınanır. İlk normal kenar R, R+1000000'daki ilk due ve sonraki periyotlar doğrulanır. READY veya ACTIVE gecikmesi telemetry periyodunun referansını değiştirmez. Host descriptor yazması yokken generated sıfır tablodan başlayan ilk uygun hazırlık, [Scheduler boş başlangıç kabulü](scheduler.md#doğrulama) ve [Telemetry boş sonuç kontrolüyle](telemetry_module.md#doğrulama) sınanır; K=L=0 sonucu diagnostic veya Engine JOB/START oluşturmadan gerçek CANCEL→tek RELEASED ile kapanmalıdır. |
| RX CRC | Final commit CRC kabulünden önce oluşmaz. Hatalı mevcut paket sonraki paketi düşürmez. |
| Production RX watchdog | [COMM_CONFIG_PKG production tanımında](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) seçilen `C_RX_INTERBYTE_TIMEOUT_CYCLES` değerinin RX_PARSER `G_INTERBYTE_TIMEOUT_CYCLES` actual değerine eşit olduğu doğrulanır. Büyütme gerekmeyen başlangıç profilinde beklenen değer `1_000_000` seçilebilir çevrimdir. [Ürün entegrasyon koşuluna](#ürün-entegrasyon-girdileri) göre büyütülmüş profilde actual değer, aynı COMM_CONFIG_PKG profilinde seçilen ve entegrasyon raporunda kullanılan watchdog değeri olarak kaydedilen değere eşit olmalıdır. [Parser self-checking kabul senaryolarında](rx_parser.md#doğrulama) seçilebilir çevrim izi üzerinden eşik, tek timeout, bekleyen okuma boşluğu, yerel tutma, sahip olunan iptal ve recovery denetlenir. |
| Board/bridge host gap kabulü | [Ürün entegrasyon koşulundaki](#ürün-entegrasyon-girdileri) fiziksel ölçüm, gap<10 ms değerlendirmesi, gerekiyorsa watchdog artırımı ve raporlama doğrulanır. RTL testi veya statik bağlantı envanteri fiziksel ölçümün yerine geçmez. |
| Dispatcher one-hot | Aynı cycle'da en çok bir PTF route VALID'i 1 olur. Ortak DATA ve LAST stall boyunca kararlı kalır. |
| PTF tüketimi | META_READY yalnız Engine'den gelir. JOB_FIRE ile META_FIRE ayrı olaylardır. SET payload'ı başka bir kuyruk başının verisiyle karışmaz. [Engine TAKE öncesinde GET için mesaj yazıcısı hatası](comm_transaction_engine.md#doğrulama) olduğunda GET_RAM ve GET_REG'in yakalanmış kuyruk başı tek PTF_META_FIRE ile bırakılır; sonraki kuyruk başı kesintisiz sunumda ve aynı kenardaki commit/bubble varyasyonlarında korunur ve yanlış tüketilmez; native veya child isteği oluşmaz. |
| Tip ve genişlik | Paylaşılan job, total ve context tipleri birebir aynıdır. Descriptor sayısı üst sınırı dahil temsil edilir. |
| START/SESSION başlangıcında erken JOB_CANCEL | [Engine başlangıç iptal matrisi](comm_transaction_engine.md#doğrulama), [Telemetry bileşim kontrolü](telemetry_module.md#doğrulama) ve [Scheduler başlangıç deadline matrisi](scheduler.md#doğrulama) uçtan uca uygulanır. Gerçek START ve SESSION teklifleri ile kabulleri korunmalıdır. Kabul edilmiş telemetry işine prepared CANCEL gönderilmemelidir. Başlangıç cleanup'ı tamamlanmadan JOB_ERROR, gerçek SESSION terminali ve yerel descriptor kapanışı tamamlanmadan RELEASED oluşmamalıdır. Sunulmamış `Writer` veya native işi açılmamalı, mevcut olmayan borç veya OPEN için ABORT beklenmemelidir. JOB_FIRE referanslı tek TIMEOUT/JOB_CANCEL ve gerçek JOB_ERROR'a kadar ledger rezervasyonu doğrulanır. JOB ile RELEASED bağımsız gözlenmeli ve ikisi tamamlanana kadar descriptor inhibit sürmelidir. Kalıcı stall'da sahte terminal veya sonlu kapanış beklenmez. |
| Telemetry | [Telemetry hazırlık, yürütme ve serbest bırakma](#telemetry-hazırlık-yürütme-ve-serbest-bırakma) koşulları denetlenir. [Scheduler due/cleanup matrisinde](scheduler.md#doğrulama) tek ve çoklu due yüklemeleri, borç sürerken yeni S ve PREPARE açılmaması, son gerekli gözlemle due aynı kenarda gelirse seçim yapılmaması ve sonraki kenardan itibaren koşullu seçim uçtan uca sınanır. [Scheduler seçim kabulünde](scheduler.md) uygun due'dan ölçülen yaş, sonraki output ile yenilenmeyen seçilmiş geri sayım ve admission'daki Q kontrolü sınanır. S seçimi, MODE geçişi ve S'siz sınırlar WINDOWED telemetry host rezervi kontrollerine tabidir. Boş prepared, prepared MISSED ve PREPARE_ERROR kapanışları ayrı ayrı korunur. S sonrası bütçe reddi production Scheduler bileşiminde [Scheduler'ın tamamlanmış SUMMARY sonrası ret kontrolüyle](scheduler.md#doğrulama) sınanır: JOB_FIRE ve START oluşmaması, tek MISSED, gerçek CANCEL handshake'i, iptal boyunca SUMMARY_READY=1 ve karşı uçların ilerlediği izde tek gerçek RELEASED gözlemi doğrulanır. SUMMARY backpressure kararlılığı iptal birleşimlerinden ayrı sınanır. Erken CANCEL, son response+CANCEL ve SUMMARY_FIRE+CANCEL birleşimleri [Telemetry yerel stimulus kontrollerine](telemetry_module.md#doğrulama) aittir; yerel stimulus production Scheduler erişilebilirliğinin kanıtı sayılmaz. Descriptor boşaltma [prepared CANCEL kurallarına](telemetry_module.md#prepared-cancel) göre yalnız mevcut gerçek borçlar için aranır; Scheduler iptalinde mevcut olmayan descriptor veya bekleyen SUMMARY aktarımı aranmaz. |
| Descriptor inhibit | Settle PREPARE'den önce tamamlanır. [Scheduler due/cleanup matrisi](scheduler.md#doğrulama) boyunca eski descriptor borçları ile erken JOB ve RELEASED gözlemleri korunur. İki gözlemin tamamlanması committed mesajın bank ve hat borçlarını kapatmaz; yeni seçim matrisin son gerekli gözlem sınırına uyar. [Scheduler iki-terminal matrisi](scheduler.md#doğrulama), JOB önce, RELEASED önce ve aynı kenar durumlarının JOB_DONE ve JOB_ERROR ile her birleşimi için araya faz ve window geçişleri konarak sınanır. Yalnız bir gözlem varken LIVE generation değişmez ve inhibit sürer. RELEASED önce gözlenirse JOB terminali (JOB_DONE veya JOB_ERROR), JOB terminali önce gözlenirse RELEASED beklenir; JOB_ERROR sonrasında da eksik RELEASED bekleyişi korunur ve iki gözlem tamamlanana kadar descriptor inhibit sürer. İkinci gözlemden sonraki ilk uygun apply adımı, mevcut izin, settle ve REG_MAP'in yerel güvenli koşullarıyla atomik yayını değerlendirir. Gerçek SESSION, yerel descriptor boşaltma koşulları ve bağımsız TX bank ve hat borçları korunur. |
| Normal diagnostic snapshot yenilemesi ve stall | [REG_MAP'in sonraki snapshot bankı yenilemesi ve stall kontrolü](reg_map.md#doğrulama) ile [Engine'in normal REG snapshot birleşim kontrolü](comm_transaction_engine.md#doğrulama), GET_REG (`HOST`) ve REG telemetry (`INTERNAL_TELEMETRY`) için uygulanır. Kabul edilmiş yanıtın tutulan teklifi ve kalan bütün byte'ları ilk seçilmiş transaction kopyasında kalmalı; sonraki native istek güncel bankı görmelidir. Normal başarı kapanışı doğrulanır. Production bileşiminde ulaşılabilir uçtan uca izler ile yerel native veya bileşim stimulus'u ayrı değerlendirilir; yerel HOST testi production HOST örtüşmesinin erişilebilirliğinin kanıtı sayılmaz. |
| RAM zamanlaması | EN ve WE'nin sahibi controller'dır. Gerçek okuma gecikmesi ve lane eşlemesi sözleşmeye uyar. Son okuma dönüşü Q kapsamındadır. |
| Production Scheduler profil kabulü | Gerçek bileşim, COMM_SCHEDULER_CONFIG_PKG'deki [tek production kapısının](scheduler.md#zamanlama-ve-fiziksel-kısıtlar) iki şartını uygular. [Scheduler elaboration kabul matrisinde](scheduler.md#doğrulama) eşitlikte kabul ve her şartın tek başına bir clock aşılmasında üretim profilinde `severity failure`, fonksiyon profilinde `severity warning` doğrulanır. Küçük LIMIT veya yalnız taşmasız hesap yeterli değildir. Telemetry periyodu, epoch ve P arasındaki kesin bağlar ile epoch fazının bağımsızlığı, aynı kabul kontrollerinin sayaç, yaş ve reset/FREE/geçiş koşullarına izlenir. FREE'de birden çok periyot sınanır. İzinli MODE gözleminin due'dan bir kenar önce, aynı kenarda ve bir kenar sonra olduğu durumlar sınanır. MODE geçişi telemetry periyodunun fazını değiştirmez ve birikmiş due kullanılmaz. |
| Production RX FIFO | Gerçek depth ve stilin [COMM_CONFIG_PKG production tanımındaki](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) 1024/`"block"` seçimine eşit olduğu ve RX_PARSER üzerinden RX_CONTROLLER'a ulaştığı doğrulanır. Fiziksel block eşlemesi ve timing kabulü [Controller OOC raporuyla](rx_controller.md#timing-ve-synthesis-kabulü) kapatılır. |
| WINDOWED telemetry host rezervi | [Scheduler due/cleanup matrisine](scheduler.md#doğrulama) göre cleanup sonrasında yalnız mevcut window'un kalan süresi kullanılır. Süresi dolan ya da sonraki due tarafından geride bırakılan, hâlâ açık her S'siz fırsat diagnostic'siz tek bir skip üretir; birikme oluşmaz. [İki admission eşitsizliği](scheduler.md#dinamik-admission), yalnız S seçildikten sonra, bu fırsatın tamamlanmış SUMMARY K/L değerleriyle her telemetry kabulünde birlikte denetlenir. [Scheduler sınır senaryolarıyla](scheduler.md) şunlar sınanır: her karşılaştırma eşitlikte geçer ve bir clock eksikte kalır; yürütme (execution) eşiği sağlanırken toplam TX eşiğinin sağlanmadığı durum; geçerli boş olmayan bir ret tek MISSED+CANCEL→RELEASED üretir. Profil, production 64-byte SET_REG'in normal metadata/payload alımının başlangıcından doğrulama ve uygulamanın tamamlanmasına kadar ölçülen sınıra, garantili SET_RAM ve GET_RAM J değerlerine, mevcut teklif, geçiş ve settle giderlerine ve aynı GET_RAM W değerine izlenir; fonksiyon profilinde SET_REG sınırına [zamanlama profili kuralı](scheduler.md#yapılandırma-ve-entity-arayüzü) uygulanır. Çalışma zamanı eşik ve ret testleri [production elaboration kapısının](scheduler.md) yerine geçmez. RAM Q, seçilmiş fırsat, ledger'ın gerçek terminalleri ve descriptor inhibit korunur. [Scheduler S'siz sınır matrisi](scheduler.md) uçtan uca, ulaşılabilir izlerle uygulanır. [Faz ve win_open türetimine](scheduler.md#telemetry-periyodu-due-window-ve-epoch-sayaçları) göre `remaining_window=0` olduğunda yaş karşılaştırması da başarısızdır. İki koşulun birlikte doğru olması birlikte ilk kapanış tetiklenmesi anlamına gelmez; bağımsız window kapanışı veya birlikte ilk tetiklenme ayrı zorunlu iz olarak aranmaz. Kenar öncesinde açık fırsat ve S yokken ulaşılabilir ilk başarısız yaş kenarında `ram_safe` OUTPUT_VALID bulunsa da S seçilmemeli; kapanış output'a öncelikli olarak tek, diagnostic'siz skip üretmelidir. Kapanmış fırsat yeniden sayılmamalıdır. `selected_age+1=start_deadline` ve `remaining_window>0` iken güvenli output S seçmelidir. Skip erken descriptor yayın izni vermemelidir. Due ile OUTPUT_VALID aynı kenarda oluşursa o kenarda S seçimi yalnız due uygun olduğunda yapılır; güvenli olmayan output seçilmez. [Scheduler geçiş matrisinde](scheduler.md) izinli FREE→WINDOWED MODE gözlemi, due ve `ram_safe` output çakışması fırsat, S, PREPARE veya JOB açmaz. Gözlemden sonraki ilk uygun due'da pozitif kontrol uygulanır; bu due `selected_age` ve window başlangıcını birlikte belirler. Geçişte dışlanan due, açılmış bir fırsatın skip'i sayılmaz. S'den önce varsayımsal J veya W yetersizliği tek başına skip üretmez. [Skip dalında](scheduler.md) bu fırsat için PREPARE veya descriptor trafiği, CANCEL veya RELEASED bekleyişi, yeni JOB veya START, ledger veya terminal borcu oluşmaz. Önceki borçların muhasebesi, aynı kenarda gelenler dahil gerçek terminal gözlemleri ve ilgisiz diagnostic olayları korunur; Scheduler mevcut apply ve host sırasına ilerler. Skip, dört Scheduler diagnostic çıkışında olay, [TELEM_MISSED_COUNT](../03_PROTOCOL_ICD/register_interface_spec.md#diagnostic-sayaçları-ve-snapshot) artışı veya ilgili ERROR_STATUS bitinde (varsayılan profilde bit5) yeni olay üretmez; eski TIMEOUT ve ilk sebep korunur. S sonrası geçerli boş olmayan eşik reddinde yalnız ilgili MISSED olayı sayacı bir kez artırır. [Slot25 bağlantısı](#slot-eşlemesi-ve-canonical-indeksler), varsayılan profilde 0x0364 adresi ve ERROR_STATUS bit5 eşlemesi korunur. Sınanan profilde TELEM_MISSED_COUNT adresi generated REG_ADDRESS_MAP_PKG'den, ilgili olayların status-bit eşlemesi [register ICD ERROR_STATUS kuralına](../03_PROTOCOL_ICD/register_interface_spec.md#errorstatus) göre etkin modelden alınır. Prepared rette production Scheduler bileşimi için [Scheduler'ın tamamlanmış SUMMARY sonrası bütçe reddi kontrolü](scheduler.md#doğrulama) uygulanır. SUMMARY backpressure kararlılığı ile erken CANCEL, son response+CANCEL ve SUMMARY_FIRE+CANCEL birleşimleri [Telemetry yerel kontrollerinin](telemetry_module.md#doğrulama) ayrı kapsamlarında sınanır; yerel stimulus production erişilebilirliğinin kanıtı sayılmaz. Descriptor boşaltma yalnız mevcut gerçek borçlar için aranır; yeni fırsat sonraki due'dadır. Bitmiş bir window için iş kabulü garantisi çıkarılmaz. |
| Dispatcher route öncesi ve metadata öncesi erken LAST | RX PSB'ye önce kısa bir paket, ardından geçerli bir paket olmak üzere iki committed paket konur. Her geçerli TYPE için normalize offset0/1/2'de ve SET_REG için metadata3/4/5/6'da kabul edilmiş LAST, [Dispatcher kabul koşullarıyla](rx_transaction_dispatcher.md#doğrulama) sınanır. Offset2'de Guard ve PTF hazırken ve offset6'da META_READY 1 iken de tek registered MALFORMED üretilir. Yeni Guard GET_RAM tekrar denetimi isteği, PTF byte'ı veya SET_REG metadata teklifi oluşmaz. Kabul kenarında kısmi context kapanır ve Dispatcher yerel IDLE'a döner. DROP verilmez; kuyruktaki sonraki paket temiz kabul edilir. Metadata öncesi rette yeni META_FIRE, REG_MAP geçici context'i veya yerel fault oluşmaz. Önceden sunulmuş veya kabul edilmiş borçlar korunur. Metadata sonrasında reset bekleyen SET-stream fault'u ayrı sınanır. |
| Dispatcher→REG_MAP SET-stream invariant fault | Erken LAST, geç LAST ve bildirilen boyut uyuşmazlığı enjeksiyonlarında [REG_MAP fault sözleşmesi](reg_map.md#set-stream-fault), [REG_MAP doğrulama kontrolleri](reg_map.md#doğrulama) ve aşağıdaki dinamik fault koşulları denetlenir. |
| TX PSB | [Registered PSB serbest bırakma gözlemcisi](#registered-psb-serbest-bırakma-gözlemcisi) koşulları denetlenir. |
| UART | [TX Parser ve UART çıkışı](#tx-parser-uart-çıkışı-ve-psb-serbest-bırakma-gözlemi) koşulları denetlenir. |
| UART link bağları | COMM_CONFIG_PKG `C_UART_RX_*` ve `C_UART_TX_*` bağları, [generator COMM_ADDRESS_CONFIG_PKG](../01_GENERATOR/communication_artifact_generator.md#comm_address_config_pkg) içindeki PROTOCOL_SPEC link referans sabitleriyle, RX ve TX için [ortak RTL adapter'larındaki](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) ayrı elaboration assertion'larıyla eşlenir. [Ortak RTL package kabul kontrolleri](ortak_rtl_package_sozlesmesi.md#değişmezler-ve-kabul-kontrolleri) uygulanır. Bu kontrol, [Canonical binding adları](#canonical-binding-adları) ve [TX half-bit statik kontrolleri](#tx-half-bit-statik-kontrolleri) altındaki communication TX half-bit kontrolünden ayrıdır. Generator sabit adları ve kodlaması burada yeniden sabitlenmez. |
| TX hatası | Hatta çıkmadan önceki DROP ve hat ortasındaki iptal için terminal koşulları denetlenir. |
| [Scheduler CANCEL ile COMMIT yarışı](#scheduler-cancel-ile-commit-yarışı) | GET_REG ve REG telemetry için [Engine REG RD_ERROR_P-stall matrisi](comm_transaction_engine.md#doğrulama), [REG_MAP native hata ve temizleme kontrolleri](reg_map.md#doğrulama) ve [mesaj yazıcısı birleşim kontrolleri](generic_tx_message_writer.md#doğrulama) birlikte uygulanır. Son olmayan byte, access'in son byte'ı ve mesajın son byte'ı için, READY aynı kenarda veya gecikmeli geldiğinde şunlar doğrulanır: tek ortak kabul, hata kaydının korunması, READ_CLEAR yan etkisinin ve başarının oluşmaması, yeni mesaj yazıcısı byte'ı, COMMIT ve hat paketi oluşmaması. Korunan teklif kapanmadan `ABORT` oluşmaz. Gerçek `ABORTED` gelmeden JOB_ERROR veya yeni iş kabulü oluşmaz. Kaydedilmiş native hata için ikinci terminal beklenmez. Teklif öncesi, stall, COMMIT_FIRE ve COMMITTED ile aynı kenar senaryoları denetlenir. Aktif telemetry `READ` erişiminde PAYLOAD_VALID=1 ve PAYLOAD_READY=0 iken JOB_CANCEL, BRAM/REG × son olmayan/access sonu/mesaj sonu matrisiyle [Engine cancel-stall kabul ölçütlerine](comm_transaction_engine.md) göre sınanır: teklif ve context kararlılığı, erken native ilerleme olmaması, tek ortak kabul ve kalan native byte'ların atılması izlenir. REG'in son LAST handshake'i ile BRAM'in ek DONE gözlemi ayrı tutulur. Gerçek native terminal → `ABORT` → `ABORTED` sırasından sonra eş sonuçlu JOB ERROR ve SESSION ERROR doğrulanır. İptal edilen mesaj committed paket veya hat paketi oluşturmaz. Telemetry'nin gerçek SESSION terminaline ve yerel borçların kapanmasına bağlı RELEASED'i, descriptor inhibit matrisiyle birlikte sınanır; JOB önce, RELEASED önce ve aynı kenar gözlemleri gerekirse Scheduler'a yerel testle kapsanır. Aktif iş için prepared CANCEL açılmaz. Top'a yeni state, READY kapısı, port veya register eklenmez. Sahte terminal üretilmez. |
| Ledger | Bağımsız terminallerin ve commit edilmemiş rezervasyonun muhasebesi denetlenir. [Scheduler due/cleanup matrisi](scheduler.md#doğrulama), mesaj yazıcısının son olmayan holding'i ve FINAL_HOLD kontrolleri ile gerçek cleanup sonrasında tek `ABORTED` kontrolüyle birlikte uygulanır. Committed mesajda gerçek bank serbest bırakma ve fiziksel paket terminali gözlemlerinin her biri ayrı ayrı son borç olabilir. [Registered PSB serbest bırakma gözlemcisi](#registered-psb-serbest-bırakma-gözlemcisi) yolunda ham serbest bırakma R kenarındaysa Scheduler onu R+1'de gözler; bu son borçsa en erken yeni seçim R+2'dedir. Jobsız yollarda JOB, commit edilmemiş ERROR'da okuyucu veya hat terminali beklenmez. [Scheduler REG native hata/deadline matrisinde](scheduler.md) RD_ERROR_P rezervasyonu erken kapatmaz; gerçek cleanup sonrasındaki JOB_ERROR rezervasyonu kapatır ve committed okuyucu terminali beklenmez. Bekleme sırasında yeni due, window veya mode geçişi mevcut borçları silmez. Bağımsız JOB ve RELEASED gözlemleri ile descriptor inhibit matrisi telemetry periyodu geçişlerinde ve native hata cleanup'ında korunur. [Engine TAKE öncesinde GET için mesaj yazıcısı hatasında](comm_transaction_engine.md), yakalanan kuyruk başının metadata borcu ve gerçek mesaj yazıcısı cleanup'ı kapanmadan JOB_ERROR veya yeni iş kabulü oluşmaz; gerçek JOB_ERROR commit edilmemiş rezervasyonu kapatır; committed paket, hat paketi veya beklenecek okuyucu terminali oluşmaz. Mevcut bank/hat ve JOB/RELEASED gözlem matrisleri korunur. Aktif telemetry'de JOB terminali ile RELEASED bağımsız gözlenir ve aralarında göreli sıra garantisi yoktur; MODE değerinden veya FREE modundan RELEASED'in önce geldiği sonucu çıkarılmaz. |
| Diagnostic | 26 slot eşlemesi, yerel olay geri besleme yasağı ve tek sahip koşulları denetlenir. [Engine REG native hata matrisinde](comm_transaction_engine.md#doğrulama) host GET_REG için gerçek JOB_ERROR ile tek INTERNAL_FAULT ve tek slot24 sayımı doğrulanır; REG_MAP ve mesaj yazıcısı aynı sebebi yeniden saymaz. REG telemetry için [Scheduler deadline ve ilk sebep matrisi](scheduler.md#doğrulama) uygulanır: SOURCE_ERROR veya daha önce oluşmuş TIMEOUT tek kez kaydedilir ve cleanup ek sayım üretmez. [Engine TAKE öncesinde GET için mesaj yazıcısı hatasında](comm_transaction_engine.md), metadata ve mesaj yazıcısı borçları kapandıktan sonraki JOB_ERROR ile aynı kenarda, her hata dönemi için tek Engine INTERNAL_FAULT ve tek slot24 sayımı doğrulanır. Mesaj yazıcısının depolama hatası ikinci kaynak olarak sayılmaz; slot24 sahipliği Engine'de kalır. |
| Aynı kenardaki olaylar | LAST/DROP, DONE/yeni byte, terminal/deadline ve commit/istek sıraları child kurallarına uyar. |
| Boyutlandırma | En büyük 5+L, 7+L ve 13+L değerleri taşmadan temsil edilir. Gerçek servis generic'leri üretilmiş maksimumlara eşittir. Gerçek `C_TX_PSB_BANK_DEPTH_BYTES` ve `C_RX_PSB_BANK_DEPTH_BYTES` değerleri [Kapasite ve boyutlandırma](#kapasite-ve-boyutlandırma) altındaki alt sınırları sağlar: TX için en az `TX_HEADER + C_MAX_TX_PAYLOAD_BYTES`, RX için en az `RX_HEADER + max(SET_RAM_MAX, SET_REG_MAX)` olmalıdır. Bu kabul, varsayılan eşit profilde ve profil sahibinde açıkça tanımlanmış daha büyük derinlikte değerce sınanır. |

Dispatcher→REG_MAP SET-stream invariant fault'u için dinamik kabul koşulları:

| Durum | Koşul |
|---|---|
| READY | Hata kenarından sonra iki SET READY'si 0 olur. |
| Başarısız transaction | Candidate, shadow, pending, live ve komut uygulanmaz. |
| SET geçici sahipliği | Ortak resete kadar sürer. |
| Kabul edilmemiş teklifler | [Dispatcher kabul kontrollerine](rx_transaction_dispatcher.md#doğrulama) göre kararlı kalır. |
| Hata kenarı | Gerçekleşmiş DATA ve LAST handshake'leri geri alınmaz. |
| Kabul edilmiş erken LAST | Dispatcher aktarımını bitirebilir; REG_MAP'in geçici context'i reset bekler. |
| Stall'daki veya geç terminal | Dispatcher seçili route'u ve henüz kabul edilmemiş DATA ve LAST değerlerini (skid borcu) erken bırakmaz. |
| Ortak reset | Eş modüllerin holding ve sahiplik durumu birlikte temizlenir. Sahte terminal üretilmez. |
| Diagnostic ve arayüz | Yerel slot24 sahipliği ve mevcut pinler korunur. |
| Fault kapanışı | Yeni ACK, sonuç, boşaltma, timeout veya sonlu bir fault-cleanup beklenmez. |

### Uçtan uca kabul koşulları

Pozitif S seçimi kabul koşulları, önceki hazırlık veya cleanup borcu bulunmayan izler için geçerlidir. Borç bulunan izlerde [Scheduler due/cleanup kabul matrisi](scheduler.md#doğrulama) uçtan uca uygulanır.

### Bağlantı envanteri ve doğrulama sınırları

| Statik bağlantı kontrolü | Sonuç |
|---|---:|
| Doğrudan instance | 12 / 12 |
| Dış port | 11 |
| Formal→actual port association | 297 |
| Açık generic association | 33 |
| Internal signal | 141 |
| Diagnostic slot kapsamı | 26 / 26 |
| Formal listesine göre eksik veya fazladan port | 0 |
| Modelde aynı net üzerinde farklı port tip adı veya açık genişlik | 0 |
| Modelde sürücüsüz / çok sürücülü internal net | 0 / 0 |
| Modelde tüketicisiz internal net | 0 |
| Bilinçli açık bırakılan output | 6; yalnız iki GET PTF'nin üçer payload çıkışı |
| Bilinçli 0'a bağlanan input | 2; yalnız iki GET PTF'nin DATA_READY girişi |

Statik kontrol child entity metinlerine ve RX Parser, TX Parser ve Engine'in üç sınırına dayanır. Port ve generic map'lerini, internal net üretici/tüketici ilişkilerini, tip adını, açık genişliği, tek sürücü koşulunu ve profil sabitlerinin sembolik bağlanmasını kapsar.

Ortak tiplerin gerçek package kaynaklarında yeniden veya yanlış declare edilmediği, kaynaklar üretildikten sonra derlemeyle doğrulanır.

Gerçek sabit değerleri, package body ve range tanımları, sentezlenebilirlik, Fmax, Q/J/W timing doğruluğu ve waveform davranışı statik kontrolün kapsamı dışındadır; bunlar VHDL derlemesi, simülatör ve dinamik kabul doğrulaması gerektirir.

### Kaynak izlenebilirliği

`NIHAI_HABERLESME_MIMARISI_MD_1_0(1).zip` (MD-1.0, 32 MD), TESLIM_NOTLARI içinde listelenen `rtl.zip` arşivinden farklı bir arşivdir. SHA-256 değeri:

```text
396db5a828437e8bd51dae4ab5478e8799cc65a5eb99621be06d3e83b2255e48
```

Hash ve dosya önekleri yalnız bu belge setinin dışındaki kaynakları tanımlar; bitstream eşleşmesini veya çalışma anı davranışını kanıtlamaz. Tablodaki SHA-256 önekleri hash'in ilk 12 hexadecimal karakteridir.

| Kaynak dosya | Bağlantı kapsamı | SHA-256 öneki |
|---|---|---|
| `haberlesme_top_level.md` (MD-1.0 top belgesi; bu sette yer almaz) | §2–10; top, registered serbest bırakma, diagnostic'ler, kapasite | `4516e858d43e` |
| [ortak_rtl_package_sozlesmesi.md](ortak_rtl_package_sozlesmesi.md#comm_pkg-ortak-tipleri-ve-sabitleri) | Ortak tip ve yapılandırma sahipliği | `c3bcf4211e26` |
| [rx_parser.md](rx_parser.md#yapılandırma-ve-entity-arayüzü) | Entity, RX7, commit ve drop | `1d148f998eef` |
| [rx_controller.md](rx_controller.md) | Entity, generic, diagnostic ve nested UART sınırı | `bad28bfbd98c` |
| [uart_rx_driver.md](uart_rx_driver.md) | Entity ile clock, reset ve UART sahipliği | `572869660fb4` |
| [packet_staging_buffer.md](packet_staging_buffer.md#yapılandırma-ve-entity-arayüzü) | Entity, okuma ve drop, overflow ve reset | `3c30b632c966` |
| [rx_transaction_dispatcher.md](rx_transaction_dispatcher.md#yapılandırma-ve-entity-arayüzü) | Ortak DATA bus, epoch, route | `c65559d8c8d4` |
| [get_ram_duplicate_guard.md](get_ram_duplicate_guard.md) | Entity; child'ın mode, epoch ve query sınırı | `3ce1b7e7a4da` |
| [packet_transaction_fifo.md](packet_transaction_fifo.md#configuration-ve-composition) | Entity, kapasite, metadata ve payload, fault | `4945bf159903` |
| [reg_map.md](reg_map.md#native-okuma-yaşam-döngüsü) | Native okuma, commit, yerel diagnostic'ler | `67e16ef58751` |
| [scheduler.md](scheduler.md#dinamik-admission) | Formüller, admission, telemetry ve TX ledger | `6476d5d7a8f0` |
| [telemetry_module.md](telemetry_module.md#yapılandırma-ve-entity-arayüzü) | PREPARE, START, SESSION, ACCESS ve serbest bırakma | `c699bc29545e` |
| [comm_transaction_engine.md](comm_transaction_engine.md#yapılandırma-ve-entity-arayüzü) | Native erişim ve mesaj yazıcısının yaşam döngüsü, hata sahipliği | `c1963ee755ab` |
| [algorithm_bram_access_controller.md](algorithm_bram_access_controller.md#yapılandırma-ve-entity-arayüzü) | Entity, sabit RAM gecikmesi, hata ve cancel portlarının bulunmaması | `cf6b688340d4` |
| [generic_tx_message_writer.md](generic_tx_message_writer.md) | Entity; OPEN, ARMED, COMMIT, ABORT ve overflow yolu | `07c5fa17f7b8` |
| [tx_parser.md](tx_parser.md#yapılandırma-ve-entity-arayüzü) | Nested yeniden yapılandırma, normal ve hata terminali | `740079954c87` |
| [tx_driver.md](tx_driver.md) | Entity, generic, BYTE_DONE ve fiziksel UART sözleşmesi | `26c35385c82d` |
| [communication_artifact_generator.md](../01_GENERATOR/communication_artifact_generator.md#system_config-servis-tavanları-ve-sürüm) | Service limits, generated registry | `1b7559ff4bb9` |
| [register_interface_spec.md](../03_PROTOCOL_ICD/register_interface_spec.md#diagnostic-sayaçları-ve-snapshot) | 26 slotun gerçek ad ve adres registry'si | `261155da78ea` |
