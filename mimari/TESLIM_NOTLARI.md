# Haberleşme paketi, kaynak izi ve açık üretim girdileri

`NIHAI_HABERLESME_MIMARISI` paketi 32 ayrı Markdown uygulama ve üretim sözleşmesinden oluşur. Paket genel mimariyi, tek Python generator'ını (`communication_artifact_generator.py`), kaynak `rtl.zip` içindeki bütün RTL modüllerini, kullanıcı ICD içeriğini ve Word ve Excel yayın şablonlarını kapsar.

## Dosya envanteri ve okuma sırası

| Kaynak | Kapsam ve kullanım |
|---|---|
| `rtl.zip` | 15 modül ve bir genel mimari belgesinden oluşan 16 Markdown belge içerir. Python veya VHDL implementasyonu içermez. |
| `memcfg(1).py` | Yalnız mevcut region ve blok isimlerinin ve boyutlarının kaynağıdır. |
| `memory_map_generator_v1_2_0.py` | Güncel uygulanmış generator kabul edilmez. |

Şu modüllerin sözleşmeleri kaynak belgenin ayrıntılı gövdesini içerir: [UART_RX_DRIVER](02_RTL_MODULES/uart_rx_driver.md), [RX_CONTROLLER](02_RTL_MODULES/rx_controller.md), [PACKET_STAGING_BUFFER](02_RTL_MODULES/packet_staging_buffer.md), [PACKET_TRANSACTION_FIFO](02_RTL_MODULES/packet_transaction_fifo.md), [ALGORITHM_BRAM_ACCESS_CONTROLLER](02_RTL_MODULES/algorithm_bram_access_controller.md), [GENERIC_TX_MESSAGE_WRITER](02_RTL_MODULES/generic_tx_message_writer.md) ve [UART_TX_DRIVER](02_RTL_MODULES/tx_driver.md).

UART_RX_DRIVER, RX_CONTROLLER, UART_TX_DRIVER ve PACKET_TRANSACTION_FIFO sözleşmelerinde parent ve hiyerarşi, generic ve composition bağları, sabit ve package adları ve `UART_TX_DRIVER_PKG` helper'larının konumu entegrasyonla eşleşir. Bu modüllerin FSM, port, handshake ve storage sözleşmeleri korunur.

RX_PARSER, Dispatcher, Duplicate Guard, REG_MAP, Telemetry, Engine, Scheduler ve TX_PARSER için eski ve yeni port sözleşmeleri birlikte uygulanmaz.

[Top-level entegrasyon](02_RTL_MODULES/communication.md) ve [ortak RTL package sözleşmesi](02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md) bağımsız üretim araçları değildir. Her modül sözleşmesi [genel mimari](00_GENEL_MIMARI/haberlesme_sistemi_genel_mimarisi.md), top-level entegrasyon ve ortak package sözleşmesiyle birlikte uygulanır.

## Korunan kararlar

| Konu | Karar |
|---|---|
| Genel mimari | Sistemi ve alt sözleşmelerin sınırlarını tanımlar; runtime config değildir. |
| RAM modeli | Region'lar aynı alias düzeninin kopyalarıdır. Her alias bir block'tur (Alias=Block); boyutu `word_count×8` byte'tır. |
| Wire kodları | Kullanıcı sabit, okunabilir ASCII kodlarını açıkça verir. Otomatik sayısal atama yapılmaz. |
| RAM yerleşimi | Block'lar boyuta göre azalan stabil sırayla yerleştirilir ve 8-byte hizalanır. Base ve size değerleri generator'dan gelir. |
| REG seçimi | Hedefi CMD seçer; REGION ve ALIAS alanları 00/00'dır. |
| Telemetry kaynak alanı | RAM için `SOURCE`, region/alias `telemetry_source_base` + alias içi OFFSET olarak hesaplanan fiziksel COMM byte adresidir; ASCII region/alias kodu `SOURCE`'a yazılmaz. REG için sabit FC00 + native adres (REG'in 1 KiB penceresindeki adres: SOURCE−0xFC00, alt 10 bit) kullanılır. |
| Metadata | RX metadata 7 byte, PTF metadata 4 byte, TX metadata 5 byte'tır. |
| WIRE_CONTEXT | 4-byte ek context ve metadata'nın RX'te 11, TX'te 7 byte'a genişletilmesi uygulanmaz. |
| TX reverse-map | Yalnız GET_RAM için, aynı generated RAM tablosu üzerinde clock başına bir kayıt ilerleyen sınırlı bir tarama yapılır. |
| Duplicate Guard | Key=RAM_BLOCK_BASE; depth, legal block sayısıdır. LIST_FULL ve generic16 yoktur. |
| K/L summary | Telemetry K/L özetini PREPARE sırasında hesaplar. REG_MAP'te kalıcı önbellek tutulmaz. |
| Descriptor commit | Shadow tablo yazılabilir; LIVE tabloya yayın atomiktir. Descriptor inhibit'i (Scheduler'ın `o_DESC_COMMIT_ALLOWED`'ı 0 tutarak yayını engellemesi) yalnız descriptor domain'ine uygulanır ve host shadow yazmasını engellemez. |
| ICD | Kullanıcının paket yazmasını ve çözmesini sağlar. |
| Doğrulama | Generator içindeki temel kontroller ve modül-yerel kabul maddeleri kullanılır. |

### Register modeli, alanlar ve aritmetik

| Öğe | Sözleşme |
|---|---|
| Python `RegDef`/`RegGroupDef`, normalized model, generated REG record | Shape ve effect ayrımı eşleşir. Concrete V1 erişimi cell'in tamamına yapılır; tanımsız kısmi erişim davranışı açılmaz. |
| Register ve field açıklamaları, diagnostic grubun isimli üyeleri, olay, slot ve status bağları | Açık girdidir. RAM alias'ına zorunlu uygulama parametre listesi eklenmez. |
| MODE | 32 bitin tamamıyla (whole32) değerlendirilen 0/1 enum'dur: 0 WINDOWED (bütün desteklenen profillerin reset başlangıcı), 1 FREE'dir. Üst bitler yok sayılarak 2 değeri WINDOWED'a dönüştürülmez. |
| VHDL record erişim alanı | Reserved `access` yerine `host_access` kullanılır. |
| Ortak UART enum literal'ları | Korunan driver sözleşmeleriyle eşleşir. |
| Adres sınırları | `FC00+0400=10000` dışlayıcı (exclusive) bitiştir. Wire adres alanları 16 bit, genişletilmiş ara sınırlar en az 17 bit, descriptor toplamı gerektiğinde 19 bittir. |
| MODE ve DESCRIPTOR resetleri | Bütün desteklenen profillerde yalnız sayısal 0 kabul edilir; descriptor'lar disabled başlar. Normal üretimde ve DEMO'da genişliğe sığan sıfır dışı reset, [generator statik doğrulamasında](01_GENERATOR/communication_artifact_generator.md#statik-doğrulama-ve-hata-davranışı) reset ile protokol arasında tutarsızlık olarak exit 2 ile reddedilir. Değerlerin sahibi doğrulanmış generated reset modelidir. |
| Descriptor ENABLE | 64-bit cell'in bit56 alanıdır. İlk byte'ın bit0'ı cell'in bit0'ı değildir. |
| Descriptor SOURCE | 47:32 alanıdır. |
| Descriptor `LENGTH` | 31:16 alanıdır. |
| SERVICE_LIMITS | Host servis maksimumlarını JSON, ICD ve generated temel config'e bağlayan tek kaynaktır. Q/J/W timing hesapları generator dışında kalır. |

### Hazırlık, iptal, dondurma ve package bağları

| Arayüz veya öğe | Davranış |
|---|---|
| Scheduler–Telemetry `PREPARE/SUMMARY/CANCEL/RELEASE` | İki uç aynı arayüzü uygular. START verilmemesi prepared context'i (Engine START'ı veya Scheduler CANCEL'ı gelene kadar saklanan hazırlık bilgisi) temizlemez. Yürütme START'ının tek sahibi Engine'dir. Yeni S ve PREPARE, [Scheduler cleanup sonrası seçim sınırına](02_RTL_MODULES/scheduler.md#telemetry-fırsatı-seçimi-s) göre, önceki hazırlığın veya işin kalan yükümlülüklerinin gerçek handshake ve bitiş olaylarıyla kapatılması için gereken son gözlemin yapıldığı kenardan en erken sonraki kenarda kullanılabilir. |
| Yeni uygun due ve eski borçlar | [Scheduler ledger korumasına](02_RTL_MODULES/scheduler.md#tx-ledger-ve-terminal-gözlemleri) göre yeni due (telemetry periyodunun bir vuruşu) şunları silmez: eski hazırlanmış veya kabul edilmiş işin sahipliği, terminal borçları (işi bitiren gerçek olayı bekleyen yükümlülükler), deadline'lar, ilk sebep. [WINDOWED kapanışında](02_RTL_MODULES/scheduler.md#windowed-sırası-ve-ssiz-skip) due'lar birikmez. Yeni S seçilmeyen fırsatın diagnostic üretmeden atlanması, eski kabul edilmiş işin TIMEOUT, ilk sebep ve gerçek terminal yükümlülüklerinden ayrıdır. |
| Scheduler→Engine JOB_CANCEL | Kabul edilmiş telemetry işinin execution deadline'ında, Engine terminali görülmemişse kullanılır. Wire deadline ihlali cancel gönderilmeden TIMEOUT sayılır. Native erişimin ve `GENERIC_TX_MESSAGE_WRITER`'ın sahipliği sahte DONE ile silinmez; işin kalan bütün yükümlülüklerinin gerçek handshake ve bitiş olaylarıyla kapatılması beklenir. Paket `LAST` ile ve taşma olmadan bitip okunmak üzere kuyruğa alındıktan (commit) sonra UART byte'ları geri alınamaz. |
| Descriptor dondurmasının serbest bırakılması | Kabul edilmiş aktif telemetry işinde Engine JOB terminali ve Telemetry'nin yerel `RELEASED` pulse'ı, aralarında sıra garantisi olmadan [TX ledger'da bağımsız kaydedilir](02_RTL_MODULES/scheduler.md#tx-ledger-ve-terminal-gözlemleri). İkisi de görülmeden dondurma çözülmez. Bu iki gözlem, commit edilmiş mesajın aynı ledger kuralıyla bağımsız izlenen iki yükümlülüğünü kapatmaz: PSB bankının serbest bırakılması ve fiziksel paket bitiş olayı (`TX_PACKET_TERMINAL_P`). PREPARE_ERROR ve prepared CANCEL yollarında Engine işi yoktur; yalnız gerçek Telemetry `RELEASED` gözlenir. Descriptor REQ/RSP borcu varken yeni live generation'a geçilmez. [S seçilmeyen atlama](02_RTL_MODULES/scheduler.md) bu jobsız prepared yollardan ayrıdır ve yaşam döngüsü başlatmaz. |
| `READ_CLEAR` snapshot sonrası maskesi | Değerlerin kopyalandığı snapshot anından native terminale (kaynağa doğrudan verilen erişimin gerçek bitiş olayına) kadar oluşan bütün yeni olayları korur. |
| COMM_ADDRESS_CONFIG_PKG | Dört generated package sınırı korunur. Protokol sabitlerinin ve host servis limitlerinin tek generated sahibidir. |
| COMM_PKG/COMM_CONFIG_PKG | Sabitlere adapter veya alias ile bağlanır. Timing hesapları memory-map generator'a taşınmaz. |

Peer'lerin sonlu ilerleme şartı sağlanmadıkça timeout için sonlu sürede temiz kapanış garantisi verilmez.

### Seçilmiş production girdileri

| Girdi | Seçim ve koşullar |
|---|---|
| Garantili SET_REG timing rezervi | Tek descriptor tablo yazması için 64 byte'tır. `max_set_reg_bytes >= 64` kapasite önkoşulundan ayrıdır ve servis tavanından otomatik türetilmez. Yeniden seçilecek açık girdi değildir. Kapasitenin yeterli olması süre ölçümünün veya semantic kabulün yerine geçmez. |
| Üç region'ın ve sekiz alias'ın production ASCII kodları | [Region ve alias katalogları](03_PROTOCOL_ICD/ram_interface_spec.md#region-ve-alias-katalogları): Region 0/1/2=X/Y/Z; DATA_01/02/03=1/2/3; BLK_A/B/C/D=A/B/C/D; FLAGS=F. Kodlar açık USER CONFIG'e girilir. Fiziksel taban ve source adresleri generator modelinden gelir. Kodlar eksikse normal üretim durur; eksikler örneklerle doldurulmaz. Yalnız açık DEMO kendi eşlemesini kullanabilir. |
| Production USER CONFIG METADATA | `protocol_version=2.0.0`, `map_revision=HABM-MAP-2026-11-01`, `profile_name=HABM_100MHZ_921600_8N1` açık USER CONFIG girdileridir; generator default'u değildir. `VERSION_WORD=0x02000000` aynı sürümden türetilir; bağımsız girdi veya RTL literal'i değildir. REG00/00 ve semantic değişiklikler nedeniyle eski 1.0.0 ile eşdeğer yayımlanmaz. Sürüm veya yayın kimlikleri eksik ya da boşsa normal üretim [üretim kapısında](01_GENERATOR/communication_artifact_generator.md#statik-doğrulama-ve-hata-davranışı) exit 2 ile durur; eksikler örneklerle doldurulmaz. 0.0.0 yalnız DEMO içindir; DEMO kendi sabit değerlerini kullanır. |
| Production Scheduler periyot, bütçe ve deadline seçimleri | 100 MHz'de P=100000 clock; telemetry periyodu ve WINDOWED window=1000000 clock; reset referanslı ve fazı telemetry periyodundan bağımsız duplicate epoch (GET_RAM_DUPLICATE_GUARD seen listesinin boşaltılma periyodu)=1000000 clock; execution_budget=100000 clock; due'dan start_deadline=300000 clock; byte_cost=3 clock/byte. [Scheduler profiline](02_RTL_MODULES/scheduler.md#yapılandırma-ve-entity-arayüzü) göre telemetry periyodu ortak reset sonrası ilk normal yükselen kenar R'de başlar; ilk due R+1000000'da oluşur. FREE boyunca telemetry periyodu ilerler; mode değişimleri fazını korur. [FREE→WINDOWED kuralına](02_RTL_MODULES/scheduler.md#mode-geçişleri-free-turları-ve-kontrol-fazları) göre izinli gözlemden sonraki ilk due fırsatı açar; gözlemle aynı kenardaki due kullanılmaz. Önceki WINDOWED hazırlık veya cleanup borcu sürerken de uygun due, [Scheduler state kurallarına](02_RTL_MODULES/scheduler.md) göre window, yaş ve kotaları başlatır. Son gerekli gerçek cleanup gözleminden en erken sonraki kenarda yalnız güncel fırsat, mevcut seçim sınırlarıyla değerlendirilir. Bu başlangıç, geçiş, due ve cleanup politikaları yeniden seçilecek açık ürün girdisi değildir. [İki production yeterlilik şartından](02_RTL_MODULES/scheduler.md) biri sağlanmazsa COMM_SCHEDULER_CONFIG_PKG elaboration'ı `severity failure` ile durur; bütçe veya LIMIT sessizce küçültülmez. |
| RX byte FIFO fiziksel depth ve RAM style | `C_RX_FIFO_DEPTH_BYTES` ve `C_RX_FIFO_RAM_STYLE` için [COMM_CONFIG_PKG production kaynak tanımındaki](02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) 1024-byte, `"block"` profili uygulanır; bu genel generic default'u değildir. Fiziksel block eşlemesi ve timing kabulü Controller OOC raporuyla doğrulanmalıdır. Sonlu derinlik taşma olmayacağının mutlak garantisi değildir. |
| RX byte'lar arası timeout | `C_RX_INTERBYTE_TIMEOUT_CYCLES`, [COMM_CONFIG_PKG production tanımında](02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) 1000000 seçilebilir clock'tur; 100 MHz'de nominal 10 ms'dir. RX Parser watchdog'udur; genel generic default'u, duvar saati süresi veya host yanıt SLA'sı değildir. [Board ve bridge kabulünde](02_RTL_MODULES/communication.md#ürün-entegrasyon-girdileri) paket içindeki azami host boşluğu ölçülmeli ve 10 ms'nin altında olmalıdır. Sağlanmazsa sabit aynı COMM_CONFIG_PKG profilinde ölçüme göre büyütülür. Ölçüm, değerlendirme ve kullanılan değer entegrasyon raporuna yazılır; sayısal boşluk değeri ICD'ye konmaz. Varsayılan süre veya tahmini ölçüm atanmaz. |
| Ürüne özgü RAM verilerinin sayısal anlamı | Ürün sözlüğü tanımlanmaz ve beklenmez. RAM verisi ham big-endian 64-bit bit deseni olarak taşınır ve ICD'de böyle tanımlanır; birim veya tip (double, fixed-point, integer) atanmaz. Bu karar yeniden seçilecek açık girdi değildir. |

Build girdileri Region ve Alias modelini, paket iskeletini veya klasör yapısını değiştirmez.

Wire'da profile-ID bulunmadığından host profil geçişinde [kullanıcı ICD'sindeki](03_PROTOCOL_ICD/icd_content_spec.md) FREE, readback ve sıralı yanıt prosedürü uygulanır. Descriptor atomikliği tek başına hosta eski ve yeni paketler arasındaki sınırın kanıtını vermez.

## Açık kullanıcı ve ürün girdileri

| Girdi | Gereklilik | Eksikken davranış |
|---|---|---|
| Reset sonrası host ve bridge alım sınırı | [Paket toparlanma sözleşmesine](03_PROTOCOL_ICD/packet_and_command_spec.md#hata-ret-timeout-ve-toparlanma) göre ortak reset, FPGA'daki kuyruktaki transaction ve sahiplik borçlarını kapatır. Reset öncesi byte'ların, tam veya kısmi yanıtların ve decoder'ın aday paket başlığı (candidate header) ve eşleştirme kalıntılarının dış alım yolundan yeni işlemlere taşınması ayrıca dışlanmalıdır; gecikmeli gelen eski veri de buna dahildir. Sınır, [communication kabul koşullarıyla](02_RTL_MODULES/communication.md#uçtan-uca-kabul-koşulları) entegrasyonda doğrulanır. | Ortak reset tamamlanıp dışlama sınırı sağlanmadan yeni GET, pending ve yanıt eşleştirme açılmaz. [Telemetry prosedüründeki](03_PROTOCOL_ICD/telemetry_interface_spec.md) FREE ve readback bariyeri, oluşmuş UNCERTAIN durumunu temizlemez. |
| Normal SET_REG süre ölçümü | Garantili işlemin metadata ve payload alımının başlangıcından normal doğrulama ve uygulamanın tamamlanmasına kadar geçen sürenin sonlu üst sınırı RTL'den ölçülmelidir; sayısal değer atanmamıştır. Bu sınır [R_exec'e](02_RTL_MODULES/scheduler.md#dinamik-admission) ve bu toplam üzerinden [production kabul kapısının ikinci şartına](02_RTL_MODULES/scheduler.md) dahildir. | Tahmini veya sıfır süre kullanılmaz. Reset bekleyen SET-stream değişmez hatası (invariant fault) yolu normal sonlu sınıra katılmaz. |
| Hedef RAM kapasitesi, latency ve byte-lane bağlama | Mantıksal big-endian sözleşmesi fiziksel primitive düzenini tek başına belirlemez. | Entegrasyonda doğrulanır; uygun olduğu varsayılmaz. |
| Sonlu Engine ve Scheduler timing sınırları ve izinli trafik koşulları | Engine ve TX maliyetinin, Q/J/W'nin, guard ve gözlem paylarının ve mevcut Scheduler giderlerinin sonlu sınırları ile izinli trafik ve peer koşullarının doğrulanması açıktır. RAM için admission (Engine'e teklif öncesi `ram_safe` ve Q payı denetimi) ve gerçek yanıt süresi sınırı bu verilere bağlıdır. | Ölçülmemiş sınırlara sıfır veya tahmini değer atanmaz. |

Doğrulanmamış SLA veya sabit timeout için üretim garantisi verilmez.

## Referans modeller ve kanıt sınırı

### Sayısal referans model

Memcfg boyutlarına göre bir region 624 byte=0x0270, üç region toplam 1.872 byte=0x0750'dir. Region base'leri 0x0000, 0x0270 ve 0x04E0'dır. 24 farklı RAM block vardır.

| Alias | Byte size | Region içi byte başlangıcı |
|---|---:|---:|
| DATA_01 | 128 | 0000 |
| BLK_A | 96 | 0080 |
| BLK_B | 96 | 00E0 |
| BLK_C | 96 | 0140 |
| BLK_D | 96 | 01A0 |
| DATA_03 | 80 | 0200 |
| DATA_02 | 24 | 0250 |
| FLAGS | 8 | 0268 |

| Alan | Boyut ve adres |
|---|---|
| Diagnostic bölgesi | 26 slot, toplam 104 byte; son cell 0x0364..0x0367, sonraki boşluk 0x0368..0x03FF |
| Descriptor tablosu | 8×8=64 byte; 0x0100..0x013F |

### Yerel kontrol sonuçları

Markdown envanteri dışındaki sonuçlar yeniden ölçülmemiştir.

| Yerel kontrol | Sonuç ve kapsam |
|---|---|
| Markdown envanteri | 32 dosya; beklenen dört bölüm ve iki kök dosyası; [communication.md](02_RTL_MODULES/communication.md) dahildir. |
| Kaynak RTL modül kapsamı | 15/15 modülün aynı dosya adıyla karşılığı vardır. |
| Ayrıntılı modül gövdeleri | 7/7 kaynak gövde eksiksizdir. |
| Göreli belge bağlantıları | 50/50 hedef mevcuttur. |
| Markdown code fence dengesi | 442 code block'un açılış ve kapanış fence'leri uyumludur. |
| Tam Python örnek blokları | 2/2 syntax parse başarılıdır. |
| RAM ileri ve ters eşleşme örnek aralıkları | 1.530/1.530 eşleşmiştir. |
| ICD'deki tam paket örnekleri | Sekiz DEMO referans frame için 8/8 frame uzunluğu ve CRC bit-loop ile crc_hqx sonucu uyumludur. |
| Descriptor 64-bit alan ve byte eşleşmesi | 2/2 referans vektör eşleşmiştir. |
| PREPARE, cancel ve `RELEASE` pin çiftleri | 11/11 iki uçta tanımlıdır. |
| REG_MAP K/L çıkışları ve Dispatcher LIST_FULL pini | Yeni entity sözleşmelerinde yoktur. |

Markdown, örnek ve veri kontrolleri generator implementasyonunun, RTL test başarısının veya gerçekleştirilmiş donanımın kanıtı değildir. VHDL derlemesi, RTL simülasyonu, synthesis, Fmax ve alan ölçümü ve gerçek kartta UART ve RAM testi yapılmamıştır. Önceki rapordaki 61 test sonucu yeni RTL'yi doğrulamaz.

## Kaynak izlenebilirliği ve teslim sınırları

SHA-256 değerleri kaynak dosyaları tanımlar; bitstream eşleşmesinin runtime kanıtı değildir.

| Kaynak dosya | SHA-256 |
|---|---|
| `rtl.zip` | `df33941fe5a1ab0c7f16a71b1e64d09b4d2955ee5e7d727499cb281ded06c097` |
| `ICD_MEMORY_MAP_KONTROL_RAPORU.md` | `65a8e8cd1b6bd323dfcb3e12770b93a54837d4711a34fc3b1ac2dfcfb698bb42` |
| `memcfg(1).py` | `e711e9c2d285dc85ffc6f2b77728838a44ffb4c14e453655ec793787378eca30` |

### rtl.zip içindeki kaynak MD envanteri

| Kaynak dosya | Byte | SHA-256 |
|---|---:|---|
| [algorithm_bram_access_controller.md](02_RTL_MODULES/algorithm_bram_access_controller.md) | 32086 | `1fa8b0096a354006f7f8d85c253d3f0d9455761ded421fb3b4cc1d351f274a51` |
| [comm_transaction_engine.md](02_RTL_MODULES/comm_transaction_engine.md) | 35618 | `b787a93aac81f17dd47682172dbadcef98bf7d3fcc9791c52fa6728d0040c601` |
| [generic_tx_message_writer.md](02_RTL_MODULES/generic_tx_message_writer.md) | 19269 | `e2c2807969e91f49bbbac33a554e6b3c3953ace504082ab2fe5475b5541b2684` |
| [get_ram_duplicate_guard.md](02_RTL_MODULES/get_ram_duplicate_guard.md) | 39594 | `721d46c4ab8f39b765882958fb0602ba219800944ee5cbce7381f8847a0cb766` |
| [haberlesme_sistemi_genel_mimarisi.md](00_GENEL_MIMARI/haberlesme_sistemi_genel_mimarisi.md) | 51021 | `a94ff475782cd1886621f31ca4026b140d6595eb899a57c80c30dd3340dfe331` |
| [packet_staging_buffer.md](02_RTL_MODULES/packet_staging_buffer.md) | 45208 | `4030e3ae0ae38060a59d09b3f229f0b1924f805b542db0288849d367be4291fd` |
| [packet_transaction_fifo.md](02_RTL_MODULES/packet_transaction_fifo.md) | 90736 | `afeb7d70f1fb3b4dba17e9ff8a749dc6b0aef6115351b3d12f5aad9267fa3e8e` |
| [reg_map.md](02_RTL_MODULES/reg_map.md) | 82705 | `a2e22066a3075b699363561a1d9abb12cfc15543615bcf3e22b84f5ef985b575` |
| [rx_controller.md](02_RTL_MODULES/rx_controller.md) | 34079 | `3b655f2e6c66a149496e1b5ad5ea3812b766d0a15524b3e744ad5d1216c3ae55` |
| [rx_parser.md](02_RTL_MODULES/rx_parser.md) | 98058 | `fef895373c75356f77d0cdda4f720ef981c75df7863cb407fad803f876923a28` |
| [rx_transaction_dispatcher.md](02_RTL_MODULES/rx_transaction_dispatcher.md) | 70336 | `0df7c35ea3e8146fd124ea89c130c655dbb379384153b76a5db6eae101fb75f9` |
| [scheduler.md](02_RTL_MODULES/scheduler.md) | 70952 | `3ee1dec2896761b06b76bf79adf257221ea393f847ee80e01c003d1d5100e07c` |
| [telemetry_module.md](02_RTL_MODULES/telemetry_module.md) | 42769 | `792b287468a498b10b569e8ad0bc7fc096148a8334f42fdbc322008a33148fd8` |
| [tx_driver.md](02_RTL_MODULES/tx_driver.md) | 66224 | `92848b0a958704731a17df446a14ed312fcaa56b579220942c2079af9a6971e9` |
| [tx_parser.md](02_RTL_MODULES/tx_parser.md) | 57698 | `9cbfb908dd0eeef1fd15a0b60257d7d4049ef2247e6990731e01dcf894876719` |
| [uart_rx_driver.md](02_RTL_MODULES/uart_rx_driver.md) | 51712 | `bf3e71342dfd351723d27dfd8af18eb3dc17d0aa946cb4db0272b33ff3e3a4c7` |

### Teslim sınırları

Teslim kapsamı Markdown belgeleriyle sınırlıdır. Pakette çalıştırılabilir Python veya RTL, yayımlanmış Office ICD, ayrı doğrulama klasörü veya framework'ü, test platformu ya da çoklu codegen framework'ü bulunmaz.
