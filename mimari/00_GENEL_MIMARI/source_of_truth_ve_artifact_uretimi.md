# Tek kaynak ve çıktı üretimi

Haberleşme alt sisteminde yapılandırmaya bağlı her değerin tek bir giriş kaynağı vardır: tek Python programı olan `communication_artifact_generator.py`, USER CONFIG girişinden dört VHDL package'ını, `host_memory_map.json` dosyasını ve ICD.docx/xlsx belgelerini üretir. Generated çıktılar elle değiştirilmez; bir değer değişince yalnız tek giriş değiştirilir ve seçili çıktıların tümü yeniden üretilir.

## Amaç ve kapsam

Runtime sırasında GUI kodu üretmek zorunlu değildir: GUI'nin okuyabileceği sözleşmeyi `host_memory_map.json` taşır. Tam bir GUI veya seri port uygulaması ayrıca istenmedikçe eklenmez. PKG ve ICD üretimi UI framework kurulumunu kapsamaz.

## Sistem sınırı ve bileşenler

[Communication artifact generator](../01_GENERATOR/communication_artifact_generator.md) validator, model builder ve VHDL, JSON, Word ve Excel emitter fonksiyonlarını içerebilir; bu fonksiyonlar ayrı codegen script'leri olarak çalıştırılmaz.

Python programı MD okuyup kod yazmaz; tasarım MD'lerini veya RTL FSM'lerini üretmez.

```text
MD sözleşmeleri -> coding agent / geliştirici -> communication_artifact_generator.py
USER CONFIG -> aynı program -> 4 VHDL package + host_memory_map.json + ICD.docx/xlsx
RTL modül MD'leri -> coding agent / geliştirici -> modül VHDL'leri
```

## Kaynak ve yapılandırma sahipliği

| Bilgi | Tek giriş veya sözleşme | Çıktı ve bağlama |
|---|---|---|
| Region/alias adı, ASCII kodu, word_count | USER CONFIG RAM tanımı | RAM/MEM pkg, JSON, ICD |
| Native register (REG kaynağının kendi düzeyindeki) adres, shape, effect, reset ve field bilgisi | USER CONFIG register tanımı | REG pkg, JSON, ICD. `role=PROTOCOL_VERSION` cell'inin USER CONFIG reseti yalnız PROTOCOL_VERSION özel metni olabilir; bu cell'in reset değeri [tek metadata protocol_version girdisinden](../01_GENERATOR/communication_artifact_generator.md#system_config-servis-tavanları-ve-sürüm) türetilir. `role=PROTOCOL_VERSION` dışındaki cell'lerin resetleri [USER CONFIG register tanımındaki sayısal değerdir](../01_GENERATOR/communication_artifact_generator.md#izinli-değerler-ve-kombinasyonlar); MODE/DESCRIPTOR rollerinde bütün desteklenen normal ve DEMO profillerinde yalnız sayısal 0 kabul edilir. `role=PROTOCOL_VERSION` cell'ine verilen, genişliğe sığan sayısal reset [izinli değerler](../01_GENERATOR/communication_artifact_generator.md#izinli-değerler-ve-kombinasyonlar) ve statik doğrulama uyarınca exit 2 ile reddedilir. REG package bağımsız bir sürüm literal'i içermez. |
| CMD, yön, başlık, CRC, byte sırası | [Paket](../03_PROTOCOL_ICD/packet_and_command_spec.md) ve [CRC](../03_PROTOCOL_ICD/crc_and_examples_spec.md) sözleşmeleri; programda tek PROTOCOL_SPEC | COMM_ADDRESS_CONFIG pkg, JSON, ICD |
| UART link profili: baud, data bit, parity, stop | Seri bağlantı sözleşmesi; programda tek PROTOCOL_SPEC | COMM_ADDRESS_CONFIG pkg içindeki link referans sabitleri, ICD. COMM_CONFIG_PKG'deki RTL binding'leri hedef RTL profilinden gelir; [RX ve TX için ayrı elaboration assertion'ları](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) bu binding'lerin referansa eşit olduğunu denetler, bu yüzden ikinci kaynak oluşmaz. |
| Host servis tavanları | Tek yapısal SERVICE_LIMITS girişi | COMM_ADDRESS_CONFIG pkg, JSON, ICD |
| Telemetry REG base, register space | SYSTEM_CONFIG | COMM_ADDRESS_CONFIG pkg, source adresleri |
| Telemetry payload tavanı (`max_telemetry_payload_bytes`) | SYSTEM_CONFIG; açık ve düzenlenebilir compile-time varsayılanı 512 | COMM_ADDRESS_CONFIG pkg `C_MAX_TELEMETRY_PAYLOAD_BYTES`, JSON system bölümü, ICD telemetry bölümü |
| Gerçek protocol_version | [Tek metadata girişi](../01_GENERATOR/communication_artifact_generator.md#system_config-servis-tavanları-ve-sürüm). UK-02 kayıt değerlerinin kökeni ve onay kaydı [Metadata kaynak kaydında](#metadata) belirtilir. | Sürüm word'ü, JSON, ICD |
| K/L session özeti (session: kabul edilmiş tek telemetry işinin yürütme oturumu) | Canlı descriptor tablosunu tarayan Telemetry | RTL session state; config içinde önbelleklenmez. |
| Periyot, bütçe, deadline ve garantili SET_REG boyutu | [Scheduler production profilinde](../02_RTL_MODULES/scheduler.md#yapılandırma-ve-entity-arayüzü) seçilmiş gereksinimler; garantili SET_REG boyutu 64 byte | COMM_SCHEDULER_CONFIG_PKG taşır; ölçülen Engine sınırlarına göre sessizce değiştirilmez. |
| Q/J/W, guard (admission eşitsizliklerine eklenen negatif olmayan clock pay sınırları), observation, normal SET_REG süresi ve Engine/Scheduler timing watchdog sınırları | Elle yazılan Engine/Scheduler timing profili; normal SET_REG sınırı doğrudan REG_MAP yolundan ölçülür. | İlgili RTL config package'ı; [production yeterliliği](../02_RTL_MODULES/scheduler.md#zamanlama-ve-fiziksel-kısıtlar) aynı kapıda [zamanlama profiline](../02_RTL_MODULES/scheduler.md#yapılandırma-ve-entity-arayüzü) göre denetlenir. ICD'ye yalnız doğrulanmış dış sınır girer. |
| RX byte FIFO (`C_RX_FIFO_DEPTH_BYTES`, `C_RX_FIFO_RAM_STYLE`) | [Ortak adapter'daki seçilmiş COMM_CONFIG_PKG production profili](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) | COMM_CONFIG_PKG → RX_PARSER → RX_CONTROLLER; fiziksel mapping ve timing OOC kabulüyle doğrulanır. |
| RX byte'lar arası seçilebilir-cycle watchdog'u (`C_RX_INTERBYTE_TIMEOUT_CYCLES`) | [Ortak adapter'daki COMM_CONFIG_PKG production seçimi](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) kullanılır. | COMM_CONFIG_PKG → RX Parser ([canonical binding](../02_RTL_MODULES/communication.md#canonical-binding-adları)). ICD'ye SLA veya host yanıt timeout'u olarak girmez. |
| Word ve Excel yayın biçimi | [Word](../03_PROTOCOL_ICD/templates/word_icd_template_spec.md) ve [Excel](../03_PROTOCOL_ICD/templates/excel_icd_template_spec.md) şablon sözleşmeleri | Son kullanıcı ICD'si |

Bir değerin generated çıktılarda tekrar görünmesi ikinci kaynak değildir. Emitter'ların adresi bağımsız hesaplaması veya aynı değeri kullanıcıdan iki kez istemesi ikinci kaynak yaratır ve yasaktır.

Generated package'lar tüketici entity'ye veya scheduler config'ine geri bağımlı olmaz. Cycle hesabı ve admission hesabı (Scheduler'ın bir işi Engine'e teklif etmeden önceki kabul denetimi) generator'a verilmez.

### Metadata

| Metadata öğesi | Kural |
|---|---|
| schema_version | JSON şemasının sürümü. |
| map_revision | Ürün haritasının revizyonu. |
| protocol_version | Wire davranışının sürümü. |
| profile_name | Ürün adı. |
| config_hash | Normalize edilmiş effective config ile sabit protokol tanımının SHA-256 kimliğidir. Ortamın mutlak path'i ve değişken saat hash'e girmez. |
| Generator sürümü | Çıktı başlıklarına ayrıca yazılır. |
| Word kapak tarihi | Üretim anından alınır; metadata'ya, config_hash'e veya JSON'a girmez. |
| MAP_ID/CONFIG_HASH | V1'de FPGA'ya register veya wire alanı olarak eklenmez. |

V1'de harita, ICD ve bitstream eşleştirmesi kontrollü sürüm dağıtımıyla sağlanır. Dosyalarda aynı hash'in bulunması, yüklü bitstream'in o sürüm olduğunu tek başına kanıtlamaz.

Kaynak kaydı: `URUN_KARARLARI.md` içindeki “UK-02 — Protokol sürümü ve yayın kimliği” kaydı 2026-11-01 tarihlidir. Karar veren ajandır; kaynakta politika `corpus_result`, politika kökeni `runs/2026-11-02-corpus-0.4.0-run-20261102-102427-e0b0/metadata/decision-inputs/policy.md` olarak belirtilir. Kaydın onayı `URUN_KARARLARI.md` içindeki aynı kaydın Onay satırındadır (2026-11-29). Aşağıdaki metadata değerleri varsayılan USER CONFIG METADATA profilinin açıkça yazılan girdileridir ve düzenlenebilir; generator eksik METADATA değeri için varsayılan üretmez.

| Öğe | Kaynak değeri veya türetilen sonuç |
|---|---|
| `protocol_version` | 2.0.0 |
| `map_revision` | `HABM-MAP-2026-11-01` |
| `profile_name` | `HABM_100MHZ_921600_8N1` |
| `VERSION_WORD` | `0x02000000`, [sürüm türetme kuralıyla](../01_GENERATOR/communication_artifact_generator.md#system_config-servis-tavanları-ve-sürüm) aynı protocol_version girdisinden türetilir; bağımsız girdi veya RTL literal'i değildir. |

## Hata ve yayın reddi

Normal üretimde kod, protocol version veya açıklama eksikse ya da şema çelişkiliyse generator çıktıları yayınlamayı reddeder. Generator temel giriş kontrollerini, CRC ve vector karşılaştırmasını ve çıktıların açılabilirlik ve tutarlılık kontrollerini kendi içinde yapar; ayrı bir verification altyapısı kurmaz.

Golden vector'lar ICD örneklerinin iç model verisidir. Bağımsız bir verification klasörü zorunlu çıktı değildir.

## Tutarlılık ve kapasite sınırları

Board ve bridge entegrasyonu paket içindeki azami host byte aralığını (gap; [entegrasyon koşullarındaki](../02_RTL_MODULES/communication.md#ürün-entegrasyon-girdileri) tanımla ardışık iki byte'ın start başlangıç kenarları arası süre) ölçer: 100 MHz referansta gap 10 ms'nin altında olmalıdır, değilse `C_RX_INTERBYTE_TIMEOUT_CYCLES` aynı COMM_CONFIG_PKG profilinde ölçüme göre büyütülür.

Ölçüm sonucu, kabul değerlendirmesi ve kullanılan watchdog değeri [entegrasyon koşullarına](../02_RTL_MODULES/communication.md#ürün-entegrasyon-girdileri) göre entegrasyon raporuna yazılır. Ölçülmüş gap generator girdisi değildir ve ICD'ye sayısal değer olarak girmez.

## Üretim ve bağımlılık sırası

MD dizininde yalnız üretim ve RTL sözleşmeleri bulunur; Python programı ayrı bir çıktı kök dizini kullanır.

| Parametre | Davranış |
|---|---|
| `--demo` | Örnek ASCII kodları ve `0.0.0` protokol sentinel'iyle örnek üretime açıkça izin verebilir. Bütün demo çıktılarının başlıklarında ÜRETİM DIŞI / DEMO işareti bulunur. |

Ürün payload'unun sayısal anlamları bilinmiyorsa içeriği yorumlanmayan 64-bit bit deseni (bitpattern/opaque-64) erişimini anlatan bir belge üretilebilir. Bu durumda birim veya double formatı uydurulmaz.

Package bağımlılık sırası:

```text
COMM_ADDRESS_CONFIG_PKG -> MEM_LAYOUT_PKG -> RAM_ADDRESS_MAP_PKG
COMM_ADDRESS_CONFIG_PKG ------------------> REG_ADDRESS_MAP_PKG
Generated package'lar -------------------> ortak RTL type/adapter package'ları
Engine timing config -------------------> Scheduler timing config
```

## Değişmezler ve kabul kontrolleri

Üretim ve RTL sözleşmeleri aynı revizyondan birlikte kullanılır. Bir kural değişince etkilenen entity portu, package tüketicisi, serializer formatı ve ICD örneği aynı revizyonda güncellenir.

Aşağıdakiler uygulanmaz: WIRE_CONTEXT önerisi, dinamik telemetry REG base, sayısal otomatik kod atama ve eski LIST_FULL davranışı.
