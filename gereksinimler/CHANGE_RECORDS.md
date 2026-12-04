# Değişiklik ve karar kayıtları

## Nasıl okunur

- Bu dosya değişiklik taleplerini, karar kayıtlarını ve inceleme kayıtlarını gösterir.
- Teslim: RUN-20261129T183707Z-d67b-D01.
- Mimari fotoğrafı: SNAP-RUN-20261129T183707Z-d67b (27 belge; kaynak girdi).
- Önceki teslime göre: Önceki teslim RUN-20261129T071415Z-f4a8-D01; bu teslimin kayıtlarında 1 değişiklik talebi ve 609 aday veya uygulanmayan öneri var; ayrıntılar CHANGE_REPORT.md içindedir.
- Durum kodları `KOD — Etiket` biçimindedir; bütün etiketler Sözlük bölümündedir.

## Sözlük

**Alan kodları**

- ADR — Adresleme ve namespace: Adres birimlerini, namespace yapısını, sabit telemetry penceresini, register görünümünü, byte düzenini ve RAM yerleşimini kapsar. Belgeler: 00_GENEL_MIMARI/adresleme_ve_namespace_mimarisi.md.
- ALG — Algoritma BRAM erişimi: ALGORITHM_BRAM_ACCESS_CONTROLLER modülünün komut kabulünü, RAM okuma ve yazma akışlarını, Engine bağlantısını ve RAM quiescence sınırını kapsar. Belgeler: 02_RTL_MODULES/algorithm_bram_access_controller.md.
- CRC — CRC ve referans örnekler: CRC parametrelerini ve kapsamını, bağımsız örnek algoritmasını ve ICD'de yer alması gereken byte düzeyindeki DEMO referans frame'lerini kapsar. Belgeler: 03_PROTOCOL_ICD/crc_and_examples_spec.md.
- DSP — RX transaction dispatcher: RX_TRANSACTION_DISPATCHER modülünün route seçimini, yerel reti, SET_REG iletimini, teklif ve borç korumasını ve SET-stream fault davranışını kapsar. Belgeler: 02_RTL_MODULES/rx_transaction_dispatcher.md.
- DUP — GET_RAM tekrar koruması: GET_RAM_DUPLICATE_GUARD modülünün alias bazlı GET_RAM key'ini, seen listesini, query işlemeyi ve epoch temizlemeyi kapsar. Belgeler: 02_RTL_MODULES/get_ram_duplicate_guard.md.
- ENG — Transaction engine: COMM_TRANSACTION_ENGINE modülünün iş kabulünü, SET_RAM, GET_RAM ve GET_REG yollarını, telemetry oturumunu, iptal, commit ve diagnostic sahipliğini kapsar. Belgeler: 02_RTL_MODULES/comm_transaction_engine.md.
- GEN — Tek kaynak ve artifact üretimi: Tek kaynaklı yapılandırmadan package, host JSON ve ICD çıktılarının deterministik üretimini, statik doğrulamasını ve yayın reddini kapsar. Belgeler: 00_GENEL_MIMARI/source_of_truth_ve_artifact_uretimi.md, 01_GENERATOR/communication_artifact_generator.md.
- INT — communication entegrasyonu: communication üst entity'sindeki instance'ları, bağlantıları, slot eşlemesini, entegrasyon kurallarını ve uçtan uca kabul koşullarını kapsar. Belgeler: 02_RTL_MODULES/communication.md.
- PKG — Ortak RTL package'ları: COMM_PKG, REG_MAP_PKG, COMM_ENGINE_PKG ve yapılandırma package'larının sahipliğini, adapter'larını, servis tavanı bağlarını ve bağımlılık sırasını kapsar. Belgeler: 02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md.
- PRT — Paket ve komut protokolü: Kullanıcıya yönelik paket biçimini, komut kataloğunu, geçerlilik kurallarını, yanıtları, host decoder'ını, timeout ve toparlanma prosedürlerini kapsar. Belgeler: 03_PROTOCOL_ICD/packet_and_command_spec.md.
- PSB — Paket hazırlama tamponu: PACKET_STAGING_BUFFER modülünün bank modelini, yazma ve okuma yollarını, commit kuyruğunu, taşma ve paket atma davranışını kapsar. Belgeler: 02_RTL_MODULES/packet_staging_buffer.md.
- PTF — Paket transaction FIFO'su: PACKET_TRANSACTION_FIFO modülünün header doğrulamasını, kaynak rezervasyonunu, SET payload aktarımı ve rollback'ini, metadata FIFO'sunu ve çıkış handshake'lerini kapsar. Belgeler: 02_RTL_MODULES/packet_transaction_fifo.md.
- REG — Register haritası: REG_MAP modülünün cell kataloğunu, SET alımı ve shadow'dan LIVE'a commit'i, native okuma yaşam döngüsünü, ERROR_STATUS temizlemeyi ve diagnostic snapshot'ını kapsar. Belgeler: 02_RTL_MODULES/reg_map.md.
- RGI — Register erişim arayüzü: Host açısından register haritasını, MODE ve ERROR_STATUS davranışını, descriptor tablosunu ve diagnostic sayaç snapshot'ını kapsar. Belgeler: 03_PROTOCOL_ICD/register_interface_spec.md.
- RMI — RAM erişim arayüzü: Host açısından region ve alias kataloglarını, GET_RAM ve SET_RAM işlemlerini, telemetry kaynak adresini ve veri sırasını kapsar. Belgeler: 03_PROTOCOL_ICD/ram_interface_spec.md.
- RXC — RX kontrolcüsü: RX_CONTROLLER modülünün alım FIFO'sunu, taşma davranışını, okuma yöneticisini ve parser'a yönelik VALID/READY/DATA arayüzünü kapsar. Belgeler: 02_RTL_MODULES/rx_controller.md.
- RXP — RX parser: RX_PARSER modülünün frame alımını, CRC kontrolünü, normalize çıkış üretimini, RAM ve REG istek kabulünü, ret sınıflarını ve timeout davranışını kapsar. Belgeler: 02_RTL_MODULES/rx_parser.md.
- SCH — Scheduler: COMM_SCHEDULER modülünün telemetry periyodu ve epoch sayaçlarını, PREPARE, SUMMARY ve CANCEL akışını, mode geçişlerini, RAM korumasını ve admission bütçesini kapsar. Belgeler: 02_RTL_MODULES/scheduler.md.
- SYS — Sistem mimarisi ve veri akışı: Haberleşme sisteminin sınırını, bileşenlerini, modül hiyerarşisini, modüller arası handshake ve aktarım kurallarını ve genel hata, reset ve tamamlanma davranışını kapsar. Belgeler: 00_GENEL_MIMARI/haberlesme_sistemi_genel_mimarisi.md, 00_GENEL_MIMARI/veri_akisi_ve_modul_iliskileri.md.
- TLM — Telemetry modülü: TELEMETRY_MODULE modülünün prepare, sıralı descriptor yürütme, tamamlanma yolları ve prepared CANCEL davranışını kapsar. Belgeler: 02_RTL_MODULES/telemetry_module.md.
- TMI — Telemetry arayüzü: Host açısından telemetry descriptor kurulumunu, yazma geçerliliğini, payload düzenini, profil değiştirme prosedürünü ve mesaj çözümlemeyi kapsar. Belgeler: 03_PROTOCOL_ICD/telemetry_interface_spec.md.
- TXD — UART verici sürücüsü: TX_DRIVER modülünün kesirli yarım-bit zaman tabanını, byte kabulünü, karakter FSM'ini, parity ve stop üretimini ve fiziksel çıkış kısıtlarını kapsar. Belgeler: 02_RTL_MODULES/tx_driver.md.
- TXP — TX parser: TX_PARSER modülünün commit edilmiş paketten wire frame üretimini, GET_RAM reverse scan'i, backpressure'ı, CRC'yi ve wire öncesi ve ortasında iptali kapsar. Belgeler: 02_RTL_MODULES/tx_parser.md.
- TXW — TX mesaj yazıcısı: GENERIC_TX_MESSAGE_WRITER modülünün mesaj açma, başlık serileştirme, payload kabulü, COMMIT ve mesaj iptali davranışını kapsar. Belgeler: 02_RTL_MODULES/generic_tx_message_writer.md.
- URX — UART alıcı sürücüsü: UART_RX_DRIVER modülünün senkronizer, kesirli 16× örnekleme, çoğunluk kararı, start, data, parity, stop ve framing kurtarma davranışını kapsar. Belgeler: 02_RTL_MODULES/uart_rx_driver.md.

**Kimlik önekleri**

- `SYS-<ALAN>-<NNN>`: Sistem seviyesi gereksinim.
- `SUB-<ALAN>-<NNN>`: Alt sistem seviyesi gereksinim.
- `MOD-<ALAN>-<NNN>`: Modül seviyesi gereksinim.
- `CR-`: Değişiklik talebi.
- `DEC-`: Karar.
- `VP-`: Doğrulama prosedürü veya faaliyeti.
- `EV-`: Kanıt.
- `FND-`: Diğer araçlara verilen bulgu.
- `REQ-`: Talep dosyası veya gereksinim belgesi.

**Seviyeler**

- SYS — Sistem
- SUB — Alt sistem
- MOD — Modül

**Kısaltmalar**

- RTM: Requirements Traceability Matrix — izlenebilirlik matrisi.
- RCM: Requirements Compliance Matrix — belgesel karşılama matrisi.
- RVM: Requirements Verification Matrix — doğrulama matrisi.

**Durum etiketleri**

- COVERED — Karşılanıyor
- PARTIALLY_COVERED — Kısmen karşılanıyor
- NOT_COVERED — Karşılanmıyor
- UNKNOWN — Belirlenemedi
- NOT_VERIFIED — Henüz doğrulanmadı
- PASS — Geçti
- FAIL — Kaldı
- BLOCKED — Engellendi
- CURRENT — Güncel
- STALE — Eskimiş
- REVIEW_REQUIRED — İnceleme gerekli
- INVALID — Geçersiz
- DRAFT — Taslak
- PROPOSED — Önerildi
- APPROVED — Onaylı
- REJECTED — Reddedildi
- WITHDRAWN — Geri çekildi
- RETIRED — Emekliye ayrıldı
- SUPERSEDED — Yerine başkası geçti
- NOT_REVIEWED — İncelenmedi
- ACCEPTABLE — Uygun
- ISSUES_FOUND — Sorun bulundu
- PROTECTED — Korunan
- TRACKING — İzleyen
- DOCUMENTED_SUPPORT — Belgesel dayanak var
- DOCUMENTED_GAP — Belgesel boşluk
- EXPLICIT_CONFLICT — Açık çelişki
- INSUFFICIENT_EVIDENCE — Yetersiz kanıt
- I — İnceleme
- A — Analiz
- D — Gösterim
- T — Sınama
- COMPLETED — Tamamlandı
- PAUSED — Duraklatıldı
- FAILED — Başarısız
- CANDIDATE — Aday
- APPROVED_CHANGE — Onaylı değişiklik
- ASSESSMENT_ONLY — Yalnız değerlendirme
- INTERIM — Kısmi teslim
- NOT_REQUESTED — Yayım istenmedi
- PREPARED — Hazırlandı
- PUBLISHED — Yayımlandı
- CONFLICT — Çakışma
- COMPLETE_IN_SCOPE — Kapsamda tam
- PARTIAL — Kısmi
- NOT_RUN — Çalıştırılmadı
- PENDING — Beklemede
- AREA_GROUP — Alan grubu
- AREA_CODE_TABLE — Alan kodu tablosu
- AREA_CODE_PROPOSAL — Yeni alan kodu önerisi
- PROTECTED_ALARM — Korunan gereksinim alarmı
- CHANGE_REQUEST — Değişiklik talebi
- IDENTITY_TRANSITION — Kimlik geçişi
- CLASS_PROMOTION — Sınıf yükseltme
- CONTENT_REVIEW — İçerik incelemesi
- INFORMATION — Bilgi sorusu
- ACCEPT — Kabul et
- CORRECT — Düzelt
- REJECT — Reddet
- APPROVE — Onayla
- MODIFY — Değiştir
- INTENTIONAL — Kasıtlı değişiklik
- REGRESSION — Gerileme
- ANSWER — Cevapla

## Değişiklik talepleri

### CR-0001 — SUB-PKG-024 R1 → R2

- Durum: APPROVED — Onaylı
- Kimlik kararı: SAME_ID
- Talep: —
- Karar: —
- Eski ifade: COMM_SCHEDULER_PKG ve COMM_SCHEDULER_CONFIG_PKG maliyet, guard (admission eşitsizliklerine eklenen negatif olmayan clock payı) ve rezerv sınırlarını Engine süre profilinden ve Scheduler'ın mevcut giderlerinden tek yönlü türetmelidir. Scheduler admission rezervleri bu profil bağıyla türetilmelidir.
- Yeni ifade: COMM_SCHEDULER_PKG yalnız Scheduler'a özgü tipleri ve saf yardımcı fonksiyonları (genişletilmiş ve denetimli aritmetik, ACCESS_COST ve LIMIT tablo üreticileri) içermelidir.
- Etki: —
- Yetki: CLASS_RULE
- Mimari fark: C177 (SNAP-RUN-20261129T183707Z-d67b)
- Değişikliği getiren teslim: bilinmiyor

## Kararlar

| Karar | Madde | Madde türü | Değer | Cevaplayan | Köken | Politika | Not |
|---|---|---|---|---|---|---|---|
| DEC-0001 | AREA_CODE_TABLE:TABLE | AREA_CODE_TABLE — Alan kodu tablosu | APPROVE — Onayla | proje-sahibi | human | default-24.1 |  |
| DEC-0002 | AREA_GROUP:SYS | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0003 | AREA_GROUP:ADR | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0004 | AREA_GROUP:GEN | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0005 | AREA_GROUP:PKG | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0006 | AREA_GROUP:INT | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0007 | AREA_GROUP:URX | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0008 | AREA_GROUP:RXC | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0009 | AREA_GROUP:RXP | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0010 | AREA_GROUP:DSP | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0011 | AREA_GROUP:DUP | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0012 | AREA_GROUP:PSB | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0013 | AREA_GROUP:PTF | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0014 | AREA_GROUP:REG | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0015 | AREA_GROUP:ENG | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0016 | AREA_GROUP:ALG | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0017 | AREA_GROUP:SCH | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0018 | AREA_GROUP:TLM | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0019 | AREA_GROUP:TXW | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0020 | AREA_GROUP:TXP | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0021 | AREA_GROUP:TXD | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0022 | AREA_GROUP:PRT | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0023 | AREA_GROUP:CRC | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0024 | AREA_GROUP:RMI | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0025 | AREA_GROUP:RGI | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0026 | AREA_GROUP:TMI | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0027 | AREA_GROUP:ADR | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0028 | AREA_GROUP:SYS | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0029 | AREA_GROUP:RGI | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0030 | AREA_GROUP:PRT | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0031 | AREA_GROUP:GEN | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0032 | AREA_GROUP:PKG | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0033 | AREA_GROUP:ENG | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0034 | AREA_GROUP:INT | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0035 | AREA_GROUP:TXW | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0036 | AREA_GROUP:DUP | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0037 | AREA_GROUP:PSB | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0038 | AREA_GROUP:PTF | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0039 | AREA_GROUP:REG | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0040 | AREA_GROUP:RXC | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0041 | AREA_GROUP:RXP | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0042 | AREA_GROUP:DSP | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0043 | AREA_GROUP:SCH | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0044 | AREA_GROUP:TLM | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0045 | AREA_GROUP:TXD | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0046 | AREA_GROUP:TXP | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0047 | AREA_GROUP:URX | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0048 | AREA_GROUP:CRC | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0049 | AREA_GROUP:RMI | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0050 | AREA_GROUP:TMI | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |
| DEC-0051 | AREA_GROUP:ALG | AREA_GROUP — Alan grubu | ACCEPT — Kabul et | proje-sahibi | human | default-24.1 |  |

## İnceleme ve bulgu kayıtları

- FND-0001 — Çelişki: Aynı tanımlayıcı (ASCII) aynı koşullarda farklı değerlerle geçiyor (G37-P16, G39-P2); DERIVA bu çelişkiyi çözmez.
- FND-0002 — Çelişki: Aynı tanımlayıcı (SET) aynı koşullarda farklı değerlerle geçiyor (G20-P6, G20-P7); DERIVA bu çelişkiyi çözmez.
