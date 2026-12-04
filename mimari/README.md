# Haberleşme mimarisi — Uygulama paketi

Bu paket üç çıktının uygulanması için sözleşmeleri içerir: tek Python generator'ı `communication_artifact_generator.py`, VHDL RTL modülleri ve son kullanıcıya yönelik Word ve Excel ICD. Her çıktı ortak mimari ve arayüz sözleşmelerine göre uygulanır. Generator, `USER CONFIG`'i doğrulayıp tek bir normalized model kurar. Dört VHDL package'ı, host JSON'u ve seçilen ICD bu modelden üretilir.

## Paketin amacı ve kapsamı

Üretim zinciri `MD → agent/geliştirici → Python kodu → gerçek PKG/JSON/Office artifact` biçimindedir. Tasarım MD'lerini Python'ın üretmesi gerekmez.

### Tek Python generator'ı

[Generator sözleşmesi](01_GENERATOR/communication_artifact_generator.md) uygulanmadan önce belgeler [okuma sırasıyla](#okuma-ve-uygulama-sırası) okunur. Generator sözleşmesinin atıf yaptığı ICD içerik sözleşmeleri ve şablonlar da okunur.

Program `USER CONFIG`'i doğrular ve tek bir normalized model oluşturur. Seçilen bütün çıktılar bu modelden üretilir. Program MD dosyalarını çalışma zamanı config'i olarak parse etmez. Markdown tablolarının sayısal source-of-truth olarak parse edilmesi gerekmez.

```text
generated/
├── rtl/
│   ├── comm_address_config_pkg.vhd
│   ├── mem_layout_pkg.vhd
│   ├── ram_address_map_pkg.vhd
│   └── reg_address_map_pkg.vhd
├── host/
│   └── host_memory_map.json
└── icd/
    ├── Host_FPGA_ICD.docx    # seçildiyse
    └── Host_FPGA_ICD.xlsx    # seçildiyse
```

Program emitter fonksiyonları içerebilir. Çıktı dosyasını yazan fonksiyon modelden bağımsız adres veya kod üretemez. Ayrı codegen veya verification uygulamaları ya da GUI framework'ü kurulmaz. Tam GUI programı üretim hedefi değildir: JSON, GUI'nin kullanacağı veri sözleşmesini sağlar.

### RTL modülü

Bir RTL modülü uygulanırken önce [ortak package sahipliği](02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md) ve [top-level entegrasyon sözleşmesi](02_RTL_MODULES/communication.md), ardından hedef modülün sözleşmesi ve doğrudan komşu modüllerin arayüzleri kullanılır.

[RX_PARSER](02_RTL_MODULES/rx_parser.md) VHDL uygulaması şu kurallara uyar:

| Öğe | Kural |
|---|---|
| RX metadata | 7-byte format kullanılır. 11-byte metadata önerisi uygulanmaz. |
| REG | 00/00 encoding kullanılır. |
| Adres eşleme | Generated RAM ve REG map'leri kullanılır. |
| Commit | CRC ve yapısal kabul tamamlanmadan final normalize byte LAST=1 ile sunulmaz. Başarılı, taşmasız paketin commit'i, bu byte'ın PSB tarafından kabul edildiği final LAST_FIRE olayında tamamlanır; bkz. [Normalize çıkış ve PSB yazma](02_RTL_MODULES/rx_parser.md#normalize-çıkış-ve-psb-yazma). |
| Arayüz | Portlar komşu modüllerin portlarıyla eşleşir; arayüze wire context (durum bilgisi) eklenmez. |

### Son kullanıcı ICD'si

ICD şu kaynaklardan üretilir: [içerik sözleşmesi](03_PROTOCOL_ICD/icd_content_spec.md), ona bağlı beş arayüz ve CRC belgesi, generated modeldeki gerçek değerler ve seçilen [Word](03_PROTOCOL_ICD/templates/word_icd_template_spec.md) veya [Excel](03_PROTOCOL_ICD/templates/excel_icd_template_spec.md) şablonu.

ICD UART ayarlarını, frame alanlarını, CRC'yi, gerçek komut örneklerini, RAM ve REG seçimlerini, telemetry profilinin kurulmasını, payload çözmeyi ve timeout ile hata davranışlarını içerir. Kullanıcı başka bir RTL veya genel mimari dosyası okumadan haberleşebilmelidir. FPGA'nın iç FSM, handshake ve bank mimarisi ICD'ye taşınmaz.

## Dosya envanteri ve okuma sırası

Paket 32 Markdown dosyası içerir. Ayrı bir `04_VERIFICATION` klasörü veya verification platformu yoktur.

| Klasör | İçerik | Hedef |
|---|---|---|
| `00_GENEL_MIMARI` | Dört sistem sözleşmesi | Sistem, namespace, modül bağlantıları ve bilgi sahipliğine göre RTL ve generator entegrasyonu |
| `01_GENERATOR` | Tek Python implementasyon sözleşmesi | `communication_artifact_generator.py`; dört VHDL package, host JSON ve seçilen Word veya Excel ICD |
| `02_RTL_MODULES` | 15 modül sözleşmesi, [top-level entegrasyonu](02_RTL_MODULES/communication.md) ve [ortak package sözleşmesi](02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md) | VHDL modülleri, top-level ve package bağları |
| `03_PROTOCOL_ICD` | Altı kullanıcı arayüzü içerik sözleşmesi ve iki yayın şablonu | Paket yazmak ve çözmek için Word ve Excel ICD; genel tasarım ve FSM anlatımı içermez |

```text
NIHAI_HABERLESME_MIMARISI/
├── README.md
├── TESLIM_NOTLARI.md
├── 00_GENEL_MIMARI/
│   ├── haberlesme_sistemi_genel_mimarisi.md
│   ├── adresleme_ve_namespace_mimarisi.md
│   ├── veri_akisi_ve_modul_iliskileri.md
│   └── source_of_truth_ve_artifact_uretimi.md
├── 01_GENERATOR/
│   └── communication_artifact_generator.md
├── 02_RTL_MODULES/
│   ├── uart_rx_driver.md
│   ├── rx_controller.md
│   ├── rx_parser.md
│   ├── packet_staging_buffer.md
│   ├── rx_transaction_dispatcher.md
│   ├── packet_transaction_fifo.md
│   ├── get_ram_duplicate_guard.md
│   ├── scheduler.md
│   ├── telemetry_module.md
│   ├── comm_transaction_engine.md
│   ├── algorithm_bram_access_controller.md
│   ├── reg_map.md
│   ├── generic_tx_message_writer.md
│   ├── tx_parser.md
│   ├── tx_driver.md
│   ├── ortak_rtl_package_sozlesmesi.md
│   └── communication.md
└── 03_PROTOCOL_ICD/
    ├── icd_content_spec.md
    ├── packet_and_command_spec.md
    ├── ram_interface_spec.md
    ├── register_interface_spec.md
    ├── telemetry_interface_spec.md
    ├── crc_and_examples_spec.md
    └── templates/
        ├── word_icd_template_spec.md
        └── excel_icd_template_spec.md
```

### Okuma ve uygulama sırası

1. [Teslim notları](TESLIM_NOTLARI.md) okunur.
2. [Genel mimari](00_GENEL_MIMARI/haberlesme_sistemi_genel_mimarisi.md), [adresleme](00_GENEL_MIMARI/adresleme_ve_namespace_mimarisi.md), [veri akışı](00_GENEL_MIMARI/veri_akisi_ve_modul_iliskileri.md) ve [tek kaynak](00_GENEL_MIMARI/source_of_truth_ve_artifact_uretimi.md) belgeleri okunur.
3. Uygulanacak çıktının kendi sözleşmesine geçilir.

Sözleşmeler top-level entegrasyon sözleşmesiyle birlikte uygulanır. Bu paketin yerine geçtiği eski konuşma veya ZIP hükümleri uygulanmaz.

## Korunan kararlar

- [TX driver](02_RTL_MODULES/tx_driver.md) sözleşmesi mevcut `UART_TX_DRIVER` entity'sini tanımlar; ikinci bir TX driver tasarlanmaz.
- [Ortak package sözleşmesi](02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md) ek bir runtime modülü tanımlamaz.
- [Top-level entegrasyon sözleşmesi](02_RTL_MODULES/communication.md), `communication` entity'si için tek bağlayıcı sözleşmedir.

## Açık kullanıcı ve ürün girdileri

| Üretim girdisi | Karar kaynağı |
|---|---|
| Üretim ASCII eşlemesi | [RAM kod kataloğu](03_PROTOCOL_ICD/ram_interface_spec.md#region-ve-alias-katalogları) |
| Sayısal protokol sürümü, `map_revision`, `profile_name` | [Teslim notlarındaki seçilmiş production girdileri](TESLIM_NOTLARI.md#seçilmiş-production-girdileri) |

Kararlaştırılan değerler `USER CONFIG`'e açıkça girilmelidir; bunlar generator'ın varsayılan değerleri değildir. Eksik üretim değerleri örnek değerlerle doldurulmaz. Zorunlu girdiler gerçek `USER CONFIG`'te eksikse çıktı yalnız açıkça seçilmiş DEMO modunda yayımlanabilir.

Algoritma RAM'inin byte-lane düzeni, fiziksel kapasitesi ve sonlu zamanlama sınırları hedef tasarımla eşleştirilir ve entegrasyonda doğrulanır. Doğrulanmamış bir SLA veya sabit timeout için üretim garantisi verilmez.

Reset sonrasında host yeniden açılırken [paket toparlanma sözleşmesindeki](03_PROTOCOL_ICD/packet_and_command_spec.md#hata-ret-timeout-ve-toparlanma) ortak reset koşulu ile host ve bridge tarafında eski yanıtların dışlanması koşulu birlikte sağlanmalıdır. Bu koşullar tamamlanmadan yeni GET, pending ve yanıt eşleştirme açılmaz. Bu dış alım sınırı [communication entegrasyon koşullarına](02_RTL_MODULES/communication.md#ürün-entegrasyon-girdileri) ve [uçtan uca kabul koşullarına](02_RTL_MODULES/communication.md#uçtan-uca-kabul-koşulları) göre doğrulanır.

RX için yapılan üretim seçimleri genel generic varsayılanları değildir. Fiziksel kabul ile board ve bridge kabulü ayrıca doğrulanır. Ayrıntılar [teslim notlarındadır](TESLIM_NOTLARI.md#seçilmiş-production-girdileri).

| Sabit | Üretim profili ve kabul koşulu |
|---|---|
| `C_RX_FIFO_DEPTH_BYTES` | [COMM_CONFIG_PKG kaynak profilindeki](02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) 1024-byte seçimi uygulanır. Fiziksel mapping ve timing için OOC kabulü gerekir. |
| `C_RX_FIFO_RAM_STYLE` | Aynı kaynak profilindeki `"block"` seçimi uygulanır. Sonlu derinlikli FIFO mutlak taşmama garantisi vermez. |
| `C_RX_INTERBYTE_TIMEOUT_CYCLES` | Aynı COMM_CONFIG_PKG tanımındaki 1000000 seçilebilir clock'luk seçim uygulanır. [Board ve bridge gap ölçümü ile kabul koşulu](02_RTL_MODULES/communication.md#ürün-entegrasyon-girdileri) doğrulanmalıdır. Gerekirse sabit ölçüme göre büyütülmeli ve kullanılan değer raporlanmalıdır. |

## Referans modeller ve kanıt sınırı

Generator'ın girdi, model ve çıktı kontrolleri [generator sözleşmesine](01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri) göre uygulanır. Modüllerin yerel kabul kuralları implementation review'de uygulanır ve bağımsız bir otomasyon projesi gerektirmez. Testbench veya verification altyapısı ayrıca istenmedikçe yeni bir proje olarak kurulmaz. Kabul maddeleri çalıştırılmış bir RTL test raporu yerine geçmez.
