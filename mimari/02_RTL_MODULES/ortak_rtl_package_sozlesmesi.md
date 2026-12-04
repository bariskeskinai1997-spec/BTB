# Ortak RTL package sahipliği ve bağlama sözleşmesi

Haberleşme RTL'inin ortak tipleri, sabitleri ve yapılandırma bağları iki tür package'ta tutulur: tek Python memory-map generator'ının ürettiği dört package ve generated değerleri alias ile sunup fiziksel ve süre profillerini taşıyan elle yazılmış package'lar. Her tip ve sabitin tek yetkili kaynağı vardır; package'lar tek yönlü bir derleme sırasıyla birbirine bağlanır.

- Elle yazılan adapter'lar adres ve kod literal'lerini yeniden tanımlamaz.
- Bağımsız Python kodu, runtime configuration bus'ı veya gizli register listesi eklenmez.
- Bu sözleşme ek bir runtime modülü tanımlamaz.

## Sistem sınırı ve bileşenler

|Package|İçerik|Tüketen|
|---|---|---|
|COMM_ADDRESS_CONFIG_PKG|Adres genişliği ve port oranı, FC00/0400, yapısal payload ve servis tavanları, protokol ve sürüm sabitleri|Bütün map'ler ve ortak adapter'lar|
|MEM_LAYOUT_PKG|Region ve alias sembolik ID'leri, COMM ve ALGO base, offset ve count değerleri|Algorithm RTL, RAM map|
|RAM_ADDRESS_MAP_PKG|Son blok base'i, boyu, wire kodları; tek kayıt ve span helper'ları|RX, TX, REG_MAP descriptor doğrulayıcısı, Guard derinliği|
|REG_ADDRESS_MAP_PKG|Somut cell, field, mask, reset, diagnostic ad ve indeksleri, descriptor sayısı|REG_MAP, RX, ortak REG tip bağları|

- COMM_ADDRESS_CONFIG_PKG üretim girdisi sabitlerinin tek kaynağıdır; Q, J ve W süre hesaplarını içermez.
- Descriptor sayısı REG grubundan türetilir; temel package'ta sayılmaz.
- INTERNAL_ADDRESS_MAP_PKG üretilmez.

## COMM_PKG ortak tipleri ve sabitleri

```vhdl
type t_uart_parity_mode is (PARITY_NONE, PARITY_EVEN, PARITY_ODD);
type t_uart_stop_bits is (STOP_BITS_1, STOP_BITS_1_5, STOP_BITS_2);
type t_packet_mode is (GET, SET);
subtype t_duplicate_key is std_logic_vector(15 downto 0);
type t_duplicate_result is (RESULT_ACCEPT, RESULT_DUPLICATE);
subtype t_message_type is std_logic_vector(7 downto 0);
subtype t_message_context is std_logic_vector(15 downto 0);
```

Bu tiplerin tek sahibi COMM_PKG'dir; modüller deklarasyonları kopyalamaz. UART parity ve stop literal adları [UART_RX_DRIVER](uart_rx_driver.md) ve [TX_DRIVER](tx_driver.md) ile aynıdır.

|Sabit veya bağ|Kural|
|---|---|
|C_ADDR_WIDTH / t_addr|Import kapsamında ad çakışması olursa seçili package adı (selected name) veya açık subtype alias kullanılır.|
|C_TRANSACTION_TYPE_*|Wire kodları: SET_RAM 01, GET_RAM 02, GET_REG 03, SET_REG 04.|
|Mesaj tipi sabitleri|C_MSG_TYPE_GET_RAM_RESPONSE 02, GET_REG_RESPONSE 03, TELEMETRY 05.|
|Header, direction, CMD, CRC, reserved|Generated temel sabitlere bağlanır: header 41/42/43, direction 50/41, CMD 01..05, CRC 1021/FFFF/0000, REG ve telemetry reserved alanı 0. COMM_PKG header, direction, CMD ve CRC bağlarını kendi adlarıyla, generated COMM_ADDRESS_CONFIG_PKG sabitlerinin selected-name alias'ı ya da deferred sabit eşlemesi olarak sunar; adlar [adapter bağ adları](#adapter-bağ-adları) tablosundadır. Reserved alanın (REG ve telemetry çerçevelerinde REGION ve ALIAS wire byte'ları) generated karşılığı yoktur: COMM_PKG bunu bir wire byte'ı genişliğinde, `(others => '0')` ile tanımlı adlandırılmış bir sabit olarak sunar; sıfır doldurma bağımsız production literal'i sayılmaz.|

- TX, iç ve wire literal'leri eşit olsa da mesaj tipinden CMD'ye eşleme açıkça yazılır.
- Wire kodlaması için enum `'pos` veya `'val` kullanılmaz.
- Ortak CRC byte güncellemesi saf matematiksel bir helper olabilir; modüller aynı polinomu ayrı ayrı hardcode etmez.

## REG_MAP_PKG ve COMM_ENGINE_PKG

Her satırın tek sahibi Sahibi sütunundaki package'tır; diğer package o tipi veya sabiti yeniden tanımlamaz.

|Tip, alan veya sabit|Sahibi|Sözleşme|
|---|---|---|
|C_TELEMETRY_DESCRIPTOR_COUNT|REG_MAP_PKG|Generated REG_ADDRESS_MAP_PKG'deki descriptor sayısının alias'ıdır.|
|Descriptor indeksi, enabled_count|REG_MAP_PKG|Tipleri `t_telemetry_descriptor_index` ve `t_telemetry_enabled_count`'tur; aralıkları sırasıyla 0..count-1 ve 0..count'tur.|
|Wire toplamı ve session toplamı|COMM_ENGINE_PKG|unsigned16; tipi `t_tx_payload_length`'tir (session: kabul edilmiş tek telemetry işinin Engine START'ından SESSION_DONE veya SESSION_ERROR'a yürütmesi). REG_MAP'teki candidate (doğrulanmış, shadow tabloya henüz uygulanmamış SET_REG değer kümesi) toplamı daha geniş tutulur.|
|t_telemetry_descriptor|REG_MAP_PKG|Yalnız `enable`, `source_internal_addr16` ve `length16` alanlarını içerir. Reserved depolama okunduğunda 0 döner.|
|t_reg_read_context|REG_MAP_PKG|(REG_READ_HOST, REG_READ_INTERNAL_TELEMETRY).|
|t_diag_event_vector / C_DIAG_SLOT_COUNT|REG_MAP_PKG|Boyu 26'dır; slot 7 reserved'dir ve girişi 0'dır. Bu sabit bir RTL kataloğudur. Generated C_DIAG_SLOT_COUNT ile uzunluk eşitliğini REG_MAP_PKG içindeki package düzeyi elaboration assertion'ı `severity failure` ile zorlar; communication'da ayrı denetim yapılmaz.|
|Sayaç ve üye adları|REG_MAP_PKG|Generated registry'den gelir.|
|MODE varsayılanı, sürüm, descriptor reset değerleri|REG_MAP_PKG|Generated reset modeline bağlanır; literal tekrarlanmaz.|
|C_DIAG_IDX_*|REG_MAP_PKG|REG_MAP_PKG, [diagnostic slot tablosundaki](communication.md#slot-eşlemesi-ve-canonical-indeksler) her adı bir adapter alias'ı ile ilgili REG_ADDRESS_MAP_PKG registry üyesinin tek generated slot indeks sembolüne bağlar. Kuralın sahibi [generator REG_ADDRESS_MAP_PKG](../01_GENERATOR/communication_artifact_generator.md#reg_address_map_pkg)'dir. Sembol ad üzerinden çözülemezse derleme veya elaboration hata verir.|
|t_engine_job_type|COMM_ENGINE_PKG|(JOB_SET_RAM, JOB_GET_RAM, JOB_GET_REG, JOB_TELEMETRY); wire literal'i değil, iç enum arayüzüdür.|
|t_tx_payload_length|COMM_ENGINE_PKG|unsigned(15 downto 0).|
|C_TX_MESSAGE_HEADER_BYTES|COMM_ENGINE_PKG|Sabit TX mesaj header biçimi gereği 5 byte'tır. Tek tanımı COMM_ENGINE_PKG'dedir; COMM_CONFIG_PKG'de yalnız selected-name alias olarak görünür.|
|C_MODE_RESET_VALUE, C_PROTOCOL_VERSION_VALUE, C_DESC_RESET_VALUE|REG_MAP_PKG|MODE varsayılanı, sürüm sözcüğü ve descriptor reset değeri bağlarının adlarıdır; her biri generated reset modelindeki karşılığına bağlanır. `C_DESC_RESET_VALUE` tipi `t_telemetry_descriptor`'dır.|

- Diagnostic alias'ları değer, register veya adres eklemez ve slot ya da adres literal'ini tekrarlamaz. Generator çıktısına yeni ad dayatılmaz.
- `GENERIC_TX_MESSAGE_WRITER` ortak t_message_type, t_message_context ve payload uzunluğu tiplerini import eder.
- BRAM controller isteğindeki `READ` ve `WRITE` seçimi mevcut port bit ve tip sözleşmesini korur.
- Engine'in doğrudan okuma ve yazma isteği verdiği native hedefler yalnız RAM ve REG'dir; dinamik backend-ID sistemi yoktur.

## Adapter bağ adları

Bu belgedeki tablolarda bir package'a verilen her sabit ya da bağ o package'da kendi adıyla (selected-name alias, deferred sabit ya da fonksiyon) sunulur. Öteki tabloların ad vermediği COMM_PKG bağlarının adları aşağıdadır; doğrulama bağlara bu adlarla başvurur.

|Package|Ad|Bağ|
|---|---|---|
|COMM_PKG|C_PKT_HEADER_BYTE_0, C_PKT_HEADER_BYTE_1, C_PKT_HEADER_BYTE_2|Generated header byte'ları (41, 42, 43).|
|COMM_PKG|C_PKT_DIR_HOST_TO_FPGA, C_PKT_DIR_FPGA_TO_HOST|Generated direction byte'ları (50, 41).|
|COMM_PKG|C_PKT_RESERVED_BYTE|REG ve telemetry çerçevelerindeki reserved wire byte'ı; `(others => '0')`.|
|COMM_PKG|C_MSG_TYPE_GET_RAM_RESPONSE_CMD, C_MSG_TYPE_GET_REG_RESPONSE_CMD, C_MSG_TYPE_TELEMETRY_CMD|Mesaj tipinden wire CMD'ye açık eşleme: generated CMD 02, 03 ve 05.|
|COMM_PKG|C_CRC16_POLY, C_CRC16_INIT, C_CRC16_XOROUT|Generated CRC parametreleri (1021, FFFF, 0000).|

## COMM_PKG ve COMM_CONFIG_PKG adapter'ları

COMM_PKG import adı korunabilir. Generated sabitler gerektiğinde selected-name alias veya deferred sabit eşlemesiyle sunulur; x"01" gibi bağımsız production literal'i tekrarlanmaz. COMM_CONFIG_PKG yapısal ve fiziksel profil adapter'ıdır.

|Sabit veya bağ|Kaynak ve kural|
|---|---|
|Dört servis maksimumu ve telemetry maksimumu|Generated temel sabitlerin alias'larıdır; ayrı kullanıcı yapılandırma değeri yoktur.|
|C_RX_NORMALIZED_HEADER_BYTES / C_PTF_HEADER_BYTES|Sabit biçim gereği sırasıyla 7 ve 4.|
|C_RX_FIFO_DEPTH_BYTES|COMM_CONFIG_PKG production seçimi 1024 byte'tır; generic'in genel varsayılanı veya generated yapısal değer değildir.|
|C_RX_FIFO_RAM_STYLE|COMM_CONFIG_PKG production seçimi `"block"`tur. Fiziksel eşleme ve timing [Controller OOC kabulüyle](rx_controller.md#timing-ve-synthesis-kabulü) doğrulanır.|
|Clock frekansı, UART baud, parity ve stop|Hedef RTL profilinden gelir.|
|C_RX_INTERBYTE_TIMEOUT_CYCLES|COMM_CONFIG_PKG production seçimi `1_000_000` seçilebilir çevrimdir; 100 MHz'de nominal 10 ms'dir. Generic'in genel varsayılanı veya generated yapısal sabit değildir. Watchdog yalnız seçilebilir çevrimleri sayar; bütün fiziksel duraklamaları kapsayan bir duvar saati süresi veya cevap SLA'sı değildir. Board ve bridge boşluklarının kabulü, değerin ölçüme göre büyütülmesi ve kullanılan değerin raporlanması [ürün entegrasyon koşullarına](communication.md#ürün-entegrasyon-girdileri) uyar; değişiklik COMM_CONFIG_PKG'de yapılır.|
|C_UART_RX_BAUD_RATE / C_UART_RX_PARITY_MODE / C_UART_RX_STOP_BITS ve C_UART_TX_BAUD_RATE / C_UART_TX_PARITY_MODE / C_UART_TX_STOP_BITS|RX ve TX için ayrı elaboration assertion'larıyla PROTOCOL_SPEC link referans sabitlerine karşı kontrol edilir.|
|C_UART_RX_* / C_UART_TX_*|[Canonical binding adları](communication.md#canonical-binding-adları) kullanılır. Parity ve stop assertion'ları yalnız COMM_ADDRESS_CONFIG_PKG'deki adlandırılmış generated kod sabitleriyle açık eşleme üzerinden karşılaştırır; `'pos` veya `'val` kullanılmaz.|
|Data bit referansı|Sürücülerin sabit 8-bit data sözleşmesiyle karşılaştırılır; yeni generic eklenmez.|
|512 değerleri|Compile-time varsayılanıdır, değişmez değildir. Değiştirildiğinde ilgili bütün bağlar birlikte değiştirilir.|

- COMM_CONFIG_PKG karşılaştırmalarını [generator yapılandırma şemasındaki](../01_GENERATOR/communication_artifact_generator.md#girdi-yapılandırması-ve-şema) PROTOCOL_SPEC referanslarıyla tanımlar.
- COMM_PKG ve generated package'lar daha önce derlendiği için enum ile kod arasındaki karşılaştırma COMM_CONFIG_PKG'de yapılır.
- Ad ve kodlama kuralının sahibi [generator COMM_ADDRESS_CONFIG_PKG](../01_GENERATOR/communication_artifact_generator.md#comm_address_config_pkg)'dir.
- Binding değerleri referansın alias'ı olarak tanımlanmaz.
- Link assertion'ları, [communication](communication.md) sahipliğindeki TX half-bit eşitlik kontrolünden ayrıdır.

### Servis tavanı bağları

|Bağ|Kural|
|---|---|
|SET_RAM, GET_RAM ve GET_REG PTF `G_MAX_LENGTH`; REG_MAP `G_MAX_SET_LENGTH_BYTES` / `G_MAX_READ_LENGTH_BYTES`|communication üst bileşiminde doğrudan `COMM_ADDRESS_CONFIG_PKG.C_MAX_SERVICE_SIZE_*` sabitlerine bağlanır.|
|PTF `G_MAX_LENGTH` aralık assertion'ı|Yalnız kendi generic değerinin geçerliliğini sınar.|

- RX_PARSER'da servis tavanı generic'i yoktur.
- Bağın sahibi COMM_CONFIG_PKG değil, [communication bileşimidir](communication.md#kapasite-ve-boyutlandırma).
- Sembolik bağ [statik bağlantı kontrolünde](communication.md#bağlantı-envanteri-ve-doğrulama-sınırları) denetlenir. Gerçek servis generic'lerinin generated maksimumlara değerce eşitliği [communication doğrulamasının Boyutlandırma satırında](communication.md#doğrulama) denetlenir; bu eşitlik için ayrı elaboration assertion'ı tanımlanmaz.

## COMM_ENGINE_CONFIG_PKG ve Scheduler profil bağları

COMM_ENGINE_CONFIG_PKG, gerçek backend, `GENERIC_TX_MESSAGE_WRITER`, PSB, PTF ve UART bileşiminin süre ve kapasite profilidir. RX ve TX PSB ile PTF depolamasının kapasite ve style sabitlerinin, REG geçici depolamasının ise yalnız style sabitinin (`C_REG_SET_TEMP_RAM_STYLE`) tek sahibidir; PSB ve REG style sabitlerinin production seçimi aşağıdaki production parametreleri tablosundadır. REG geçici depolamasının payload sınırı REG_MAP `G_MAX_SET_LENGTH_BYTES` üzerinden gelir; bu generic communication'da `COMM_ADDRESS_CONFIG_PKG.C_MAX_SERVICE_SIZE_SET_REG`'e bağlanır ([servis tavanı bağları](#servis-tavanı-bağları)). Fiziksel derinlik dayatılmaz. [Değer sahipliği](communication.md#package-değer-sahipliği) gereği geriye dönük alias yalnız selected-name olabilir.

|Canonical kapasite ve profil sabitleri|
|---|
|C_RX_PSB_BANK_DEPTH_BYTES, C_RX_PSB_RAM_STYLE|
|C_TX_PSB_BANK_DEPTH_BYTES, C_TX_PSB_RAM_STYLE|
|C_SET_RAM_PTF_PAYLOAD_FIFO_DEPTH, C_SET_RAM_PTF_METADATA_DEPTH, C_SET_RAM_PTF_STAGING_RAM_STYLE|
|C_GET_REG_PTF_METADATA_DEPTH, C_GET_RAM_PTF_METADATA_DEPTH, C_GET_PTF_STAGING_RAM_STYLE|
|C_REG_SET_TEMP_RAM_STYLE|

| Production parametreleri | Değer kuralı |
|---|---|
| `C_RX_PSB_RAM_STYLE`, `C_TX_PSB_RAM_STYLE`, `C_REG_SET_TEMP_RAM_STYLE` | Production seçimi üçünde de `"auto"`tur. Gerçekleşen primitive türü OOC kabul raporuna yazılır ve production kabul ölçütü olur. Sahibi COMM_ENGINE_CONFIG_PKG'dir. |
| `C_SET_RAM_PTF_METADATA_DEPTH`, `C_GET_REG_PTF_METADATA_DEPTH`, `C_GET_RAM_PTF_METADATA_DEPTH` | Production değerleri bu sürümde seçilmez; her biri ≥1 pozitif tamsayı olan, tasarımla belirlenecek açık parametredir. Parametrelerin bu sürümde açık bırakılması bilinçli bir karardır; çözülmemiş tasarım kararı sayılmaz ve sayısal değer yazılmaz. Sahibi COMM_ENGINE_CONFIG_PKG'dir. Entegrasyon kaydı [açık ölçüm ve entegrasyon işlerinde](communication.md#açık-ölçüm-ve-entegrasyon-işleri), kapasite davranışı [metadata kapasitesi sözleşmesinde](packet_transaction_fifo.md#metadata-kapasitesi) tanımlıdır. |

- COMM_ENGINE_CONFIG_PKG Scheduler tiplerine, entity'sine veya yapılandırmasına bağımlı olmaz.
- [Zamanlama profili](scheduler.md#yapılandırma-ve-entity-arayüzü) seçim sabitinin tek sahibi COMM_SCHEDULER_CONFIG_PKG'dir; COMM_ENGINE_CONFIG_PKG bu sabite bağımlı olmaz. Fonksiyon profilinin başlık işareti COMM_ENGINE_CONFIG_PKG'deki süre değerlerine de uygulanır.
- COMM_SCHEDULER_PKG yalnız Scheduler'a özgü tipleri ve saf yardımcı fonksiyonları (genişletilmiş ve denetimli aritmetik, ACCESS_COST ve LIMIT tablo üreticileri) içerir.
- COMM_SCHEDULER_CONFIG_PKG seçilmiş periyot, bütçe, deadline ve garantili boy gereksinimlerini, türetilmiş maliyet, guard (admission eşitsizliklerine eklenen negatif olmayan clock payı) ve rezerv değerlerini, ACCESS_COST(0..8) ve LIMIT(0..8) tablolarını ve production kapısı assertion'larını içerir. Türetilmiş değerleri ve tabloları Engine süre profilinden ve Scheduler'ın mevcut giderlerinden, COMM_SCHEDULER_PKG fonksiyonlarıyla tek yönlü türetir.
- Seçilmiş periyot, bütçe, deadline ve boy gereksinimleri [Scheduler production profilinde](scheduler.md#yapılandırma-ve-entity-arayüzü) taşınır; ölçülen sınırlara göre sessizce değiştirilmez.
- [Scheduler admission rezervleri](scheduler.md#dinamik-admission) bu profil bağıyla türetilir. Admission, Scheduler'ın bir işi Engine'e teklif etmeden önce o anki koşullarla yaptığı kabul denetimidir.
- Süre hesabı elle yazılan package'larda kalır ve generated kapasite ve map değerlerinden ayrıdır.

|Profil bağı|Yetkili kaynak ve kapsam|
|---|---|
|Garantili host işlem boyları|COMM_SCHEDULER_CONFIG_PKG garantili RAM boyunu (varsayılan 8 byte), production için seçilmiş 64 byte'lık garantili SET_REG boyunu ve normal işletim varsayımlarını taşır. Bu boylar memory layout geometrisinden veya servis maksimumundan türetilmez ve genel servis maksimumu veya minimumu değildir.|
|SET_REG yerel servis sınırı|Production'daki garantili SET_REG işlemi için [doğrudan REG_MAP yolunda](reg_map.md#set-alımı-ve-candidate-uygulama) metadata ve payload alımının başlangıcından normal doğrulama ve uygulamanın tamamlanmasına kadar RTL'den ölçülen sonlu sınırdır. R_exec üzerinden [production kabul kapısının ikinci şartına](scheduler.md#zamanlama-ve-fiziksel-kısıtlar) girer. SET_REG bir Engine işi değildir. SET akışında reset bekleten bir değişmez hatası oluşursa SET_REG'in sonlu sürede bitmesi garanti edilmez.|
|Yürütme rezervinin türetimi|[Admission toplamı](scheduler.md#dinamik-admission); SET_REG yerel sınırını, garantili RAM boyunda Engine süre profilinden gelen SET_RAM ve GET_RAM J sınırlarını ve Scheduler'ın mevcut registered teklif, sınıf geçişi ve settle (izin çıkışı değiştikten sonra karşı uçta geçerli olması için beklenen kenarlar) giderlerini kullanır.|
|TX rezervinin türetimi|Aynı GET_RAM cevabının [W hesabı](scheduler.md#uart-w-bütçesi) kullanılır. Gerçek COMMIT'ten bank serbest bırakmaya kadarki süre ve paketin bitiş olayının gözlemi kapsamda tutulur.|
|Rezerv gösterimleri|`R_exec` ve `R_tx` yalnız matematiksel gösterimdir; zorunlu sabit adı, bağımsız kopya kullanıcı girdisi, COMM_PKG wire alanı veya generated çıktı değildir.|

## Tutarlılık ve kapasite sınırları

|Değer veya profil|Kural|
|---|---|
|C_MAX_TX_PAYLOAD_BYTES|max(getram, getreg, telemetry).|
|C_TX_PSB_BANK_DEPTH_BYTES|Varsayılan ve asgari değeri 5 + C_MAX_TX_PAYLOAD_BYTES'tır. [Kapasite kısıtlarına](communication.md#kapasite-ve-boyutlandırma) tabidir.|
|C_MAX_MESSAGE_BYTES|`GENERIC_TX_MESSAGE_WRITER` bunu [`safe_add_positive`](generic_tx_message_writer.md#yapılandırma-ve-entity-arayüzü) ile 5 + C_MAX_TX_PAYLOAD_BYTES olarak hesaplar. Profil sahibinde seçilen daha büyük bank derinliği bu tavanı değiştirmez.|
|RX PSB derinliği|Aynı kapasite kısıtlarına bağlıdır.|
|Controller byte akışı maliyetleri|`READ`: 3, `WRITE`: 1 cycle/byte.|
|REG kaynağı ile `GENERIC_TX_MESSAGE_WRITER` birleşimi|2 clock/byte varsayılabilir; gerçek sonlu hazırlık gecikmesi ayrıca hesaba katılır.|
|Native okuma tavanları|Kaynağa göre helper kullanılır: RAM controller'da 16 bit ile en çok 65535; REG native sınırı en çok GET_REG maksimumu.|
|Scheduler değerleri|Cycle ve byte sayısı genişlikleri; periyot, deadline ve guard; Q, J ve W katsayıları.|
|ACCESS_COST(0..8), LIMIT(0..8)|Compile-time tablolarıdır.|
|Geniş ara değerler|[Telemetry admission'ında](scheduler.md#dinamik-admission) birlikte aranan `1+J_TLM+R_exec+window_guard` ve `1+J_TLM+W_TLM+R_exec+R_tx+window_guard` toplamlarını, ayrıca 13+payload ve 3*payload maksimumlarını taşır.|

Aritmetik kuralları:

- Bütün türetmeler denetimli elaboration kullanır.
- [COMM_ENGINE_CONFIG_PKG ve Scheduler profil bağlarındaki](#comm_engine_config_pkg-ve-scheduler-profil-bağları) R_exec bileşen toplamları ve aynı GET_RAM W'sinden R_tx hesabı dahil bütün operandlar toplama veya kaydırmadan önce genişletilir.
- Guard dahil ara toplamlar profil maksimumlarında taşmaz.
- Bileşen toplamları ve W türetimi dahil [Scheduler aritmetik kısıtları](scheduler.md#q-j-w-ve-statik-limitk) uygulanır.
- Çıkarma önkoşulları işlemden önce doğrulanır.
- Runtime'da değişkenle çarpma ve bölme yerine shift-add veya sabit tablo kullanılır.

Seçili 512 byte'lık profilde fixed(8) için 98464 clock'luk ve tam boy rezerv toplamı için 700000 clock'luk sınırlar [Scheduler'ın tek production profil kabulü satırında](scheduler.md#zamanlama-ve-fiziksel-kısıtlar) tanımlıdır. İki şarttan biri ihlal edilirse COMM_SCHEDULER_CONFIG_PKG elaboration'ı üretim profilinde `severity failure` ile durur; fonksiyon profilinde aynı kapının `severity warning` kuralı uygulanır. 64 byte'lık SET_REG sınırı için ikinci bir hesap veya sabit kaynağı oluşturulmaz.

- İşlem kapasitesi kontrolü fiziksel adres geçerliliği kontrolünün yerine geçmez.
- Üretim profilinde karşı tarafın sonlu sınırları bilinmeden maliyet sabitlerine 0 veya tahmini değer atanmaz; fonksiyon profilinde [zamanlama profili kuralı](scheduler.md#yapılandırma-ve-entity-arayüzü) uygulanır.
- İlk PREPARE taraması JOB'dan önce yapılır ve maliyeti bir kez sayılır. İkinci dispatch taramasının maliyeti ve bütün slot'ların sabit ek maliyeti Q ve J'nin içindedir.

## Üretim ve bağımlılık sırası

Derleme sırası:

1. Generated COMM_ADDRESS_CONFIG_PKG.
2. Generated MEM_LAYOUT_PKG, ardından RAM_ADDRESS_MAP_PKG.
3. Generated REG_ADDRESS_MAP_PKG.
4. COMM_PKG, COMM_ENGINE_PKG, REG_MAP_PKG ve COMM_CONFIG_PKG. COMM_PKG diğer üçünden bağımsızdır. COMM_ENGINE_PKG, COMM_CONFIG_PKG'deki selected-name header alias'ı nedeniyle ondan önce derlenir. REG_MAP_PKG generated REG_ADDRESS_MAP_PKG'ye bağlıdır.
5. COMM_ENGINE_CONFIG_PKG, COMM_SCHEDULER_PKG, COMM_SCHEDULER_CONFIG_PKG.
6. Uç modüller (UART, controller, PSB, `GENERIC_TX_MESSAGE_WRITER`, Guard); ardından RX_TRANSACTION_DISPATCHER ile PTF, REG_MAP, parser'lar, Telemetry, Engine ve Scheduler; en son üst seviye. RX_TRANSACTION_DISPATCHER, kendi alt modülü Guard'dan sonra derlenir; aynı adımdaki diğer modüllerle sıra bağı yoktur.

- Ortak tip bağımlılıkları tek yönlüdür: her package yalnız kendinden önce derlenen package'ları import eder.
- Package spec ve body sırası korunur; döngüsel veya ileriye dönük döngüsel package bağı kurulmaz.
- UART_TX_DRIVER_PKG'nin sahibi [TX_DRIVER](tx_driver.md#package-sahipliği-ve-bağımlılıklar)'dır. Uç UART adımında COMM_PKG'den sonra, UART_TX_DRIVER'dan önce derlenir; [communication derleme sırası](communication.md#uygulama-ve-derleme-sırası) uygulanır.
- Uygulama tek dosyada toplanabilir; mantıksal tip sahipliği yine korunur.
- Her modülün FSM’i, 02_RTL_MODULES altındaki kendi modül sözleşmesinin durum makinesini, geçişlerini ve kontrol akışını tanımlayan bölüm veya bölümlerinden üretilir.

## Değişmezler ve kabul kontrolleri

- Gerçek bağlantı hedefleri mevcut olmalı; genişlik ve sınır bağları tutarlı olmalıdır.
- Her package'ın başlığı, package'ın generated mı yoksa elle yazılmış mı olduğunu belirtir.
