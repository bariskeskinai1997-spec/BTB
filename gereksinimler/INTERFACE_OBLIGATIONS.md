# Arayüz ve dış taraf yükümlülükleri

## Nasıl okunur

- Bu dosya Arayüz ve dış taraf yükümlülükleri görünümüdür; kayıtlardan üretilir ve ayrı bir doğruluk kaynağı değildir.
- Teslim: RUN-20261129T183707Z-d67b-D01.
- Mimari fotoğrafı: SNAP-RUN-20261129T183707Z-d67b (27 belge; kaynak girdi).
- Önceki teslime göre: Önceki teslim RUN-20261129T071415Z-f4a8-D01; bu teslimin kayıtlarında 1 değişiklik talebi ve 609 aday veya uygulanmayan öneri var; ayrıntılar CHANGE_REPORT.md içindedir.
- Ana tablolar bu teslim yayımlandığında yürürlükte olacak aktif seti gösterir; adaylar ve uygulanmayan öneriler en sondaki “Adaylar ve uygulanmayan öneriler” bölümündedir.
- Satırlar önce güncel alana, alan içinde güncel seviyeye göre gruplanır; her grubun başındaki paragraf kayıt sayısını, durum dağılımını ve açık maddeleri özetler.
- Mimari referanslar `Belge › Bölüm` biçimindedir ve TECHNICAL_APPENDIX.md içindeki kaynak kaydına bağlanır; commit, içerik özeti ve satır aralığı yalnız teknik ektedir.
- Sütunlar:
  - **Alan**: Güncel alan kodu ve adı; satırlar önce buna göre gruplanır.
  - **Seviye**: Güncel seviye (sistem, alt sistem, modül).
  - **Gereksinim**: Satırın bağlı olduğu gereksinim kimliği.
  - **Revizyon**: Gereksinimin bu satırdaki revizyonu (R1, R2, ...).
  - **Kısaca**: Teknik olmayan okuyucu için tek cümlelik başlık; normatif değildir.
  - **Normatif ifade**: Bağlayıcı gereksinim cümlesi.
  - **Dış sorumlu**: Yükümlülüğün tahsis edildiği dış taraf.
  - **Arayüz**: Dış yükümlülüğün ilgili olduğu arayüz.
  - **Prosedür**: Dış tarafın uygulayacağı prosedür; boşsa açık maddedir.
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

## ALG — Algoritma BRAM erişimi

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 74.

### MOD — Modül

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 74.

| Alan | Seviye | Gereksinim | Revizyon | Kısaca | Normatif ifade | Dış sorumlu | Arayüz | Prosedür |
|---|---|---|---|---|---|---|---|---|
| ALG — Algoritma BRAM erişimi | MOD — Modül | MOD-ALG-001 | R1 | Denetleyicinin dış bağlantı noktaları belgede tanımlanan listeye birebir uyar. | ALGORITHM_BRAM_ACCESS_CONTROLLER entity'si generic içermez ve belgedeki port listesine (i_CLK, i_RST_N, i_REQ_VALID/o_REQ_READY/i_REQ_OP/i_REQ_ADDR/i_REQ_LENGTH komut kanalı, i_WR_VALID/o_WR_READY/i_WR_DATA yazma akışı, o_RD_VALID/i_RD_READY/o_RD_DATA/o_RD_LAST okuma akışı, o_DONE_P ve o_RAM_EN/o_RAM_WE/o_RAM_ADDR/o_RAM_DIN/i_RAM_DOUT Port-B bağlantısı) adları, yönleri ve genişlikleriyle uyar. i_CLK, Engine, controller ve TDP RAM Port-B için ortak, yükselen kenarda çalışan clock'tur ve CDC yoktur; i_RST_N senkron, aktif-low resettir ve Engine ile controller aynı sistem reset kapsamındadır. o_DONE_P işlemin tek terminalidir ve READY'si yoktur. Entity'de ERROR_P, TIMEOUT_P, WR_LAST, ABORT, BUSY ve DONE_READY portları yoktur; SET_RAM bağlantısındaki PTF RD_DATA_LAST portu için WR_LAST eklenmez ve kaynağın LAST'i ile beklenen byte sayısının uyumu entegrasyon testinde kontrol edilir. | Entegrasyon test akışı | SET_RAM bağlantısındaki PTF RD_DATA_LAST portu | Entegrasyon testi |

## CRC — CRC ve referans örnekler

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 10.

### SYS — Sistem

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 10.

| Alan | Seviye | Gereksinim | Revizyon | Kısaca | Normatif ifade | Dış sorumlu | Arayüz | Prosedür |
|---|---|---|---|---|---|---|---|---|
| CRC — CRC ve referans örnekler | SYS — Sistem | SYS-CRC-018 | R1 | Üst yazılım hatalı, reddedilen veya eksik çerçeveleri başarılı yanıt saymaz. | Üst katman semantic olarak geçersiz frame, OFFSET4 RAM reddi, CRC hatası ve eksik frame (truncation) durumlarının hiçbirini başarılı response olarak kabul etmemelidir. | Üst katman (host) | Haberleşme response frame'leri | Bölümlerde tanımlanmamıştır |

## ENG — Transaction engine

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 88.

### MOD — Modül

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 88.

| Alan | Seviye | Gereksinim | Revizyon | Kısaca | Normatif ifade | Dış sorumlu | Arayüz | Prosedür |
|---|---|---|---|---|---|---|---|---|
| ENG — Transaction engine | MOD — Modül | MOD-ENG-027 | R1 | Telemetri hatalarını motor değil zamanlayıcı kaydeder. | Aktif telemetry hatasında Engine diagnostic pulse üretmez; SOURCE_ERROR ve TIMEOUT kaydının sahibi Scheduler'dır ve Scheduler aktif telemetry işindeki Engine hatasını tek bir SOURCE_ERROR olarak kaydeder, daha önce timeout kaydedilmiş bir session yeniden sayılmaz; mesaj yazıcısının storage iptali aynı olay için ikinci bir sayaç kaynağı olamaz. Idle ihlalinde tek olay üretilir ve sahte terminal üretilmez. Diagnostic sayacını Engine güncellemez. | Scheduler | Engine JOB_ERROR ve SESSION_ERROR terminalleri | ilk sebep kuralıyla SOURCE_ERROR kaydı; önceden timeout sayılmışsa yeniden sayım yapılmaz |

## INT — communication entegrasyonu

3 kayıt; durum dağılımı: APPROVED — Onaylı 3; açık madde: 370.

### SYS — Sistem

3 kayıt; durum dağılımı: APPROVED — Onaylı 3; açık madde: 13.

| Alan | Seviye | Gereksinim | Revizyon | Kısaca | Normatif ifade | Dış sorumlu | Arayüz | Prosedür |
|---|---|---|---|---|---|---|---|---|
| INT — communication entegrasyonu | SYS — Sistem | SYS-INT-001 | R1 | Kart entegrasyonunda baytlar arası boşluk ölçülür ve gerekirse bekleme sınırı büyütülüp raporlanır. | Board ve bridge entegrasyonu paket içindeki azami host byte aralığını (gap: ardışık iki byte'ın start başlangıç kenarları arası süre) ölçmelidir; 100 MHz referansta gap 10 ms'nin altında olmalı, değilse C_RX_INTERBYTE_TIMEOUT_CYCLES aynı COMM_CONFIG_PKG profilinde ölçüme göre büyütülmelidir; ölçüm sonucu, kabul değerlendirmesi ve kullanılan watchdog değeri entegrasyon raporuna yazılmalıdır. | Board ve bridge entegrasyonu | COMM_CONFIG_PKG C_RX_INTERBYTE_TIMEOUT_CYCLES | Fiziksel gap ölçümü ve entegrasyon raporu |
| INT — communication entegrasyonu | SYS — Sistem | SYS-INT-003 | R1 | Cihazın sıfırlanması bilgisayar tarafındaki tamponların da temizlendiği anlamına gelmez. | Ortak reset, host ve bridge tamponlarının ya da host decoder, candidate ve yanıt eşleştirme bağlamının temizlendiğini kanıtlamaz. Host'ta yeni GET veya pending isteğin ve yanıt eşleştirmesinin açılması, paket toparlanma önkoşuluna ve dış entegrasyon kabulüne tabi olmalıdır. | host/bridge | UART host/bridge yolu | Paket toparlanma sözleşmesindeki dışlama sınırı ve Doğrulama tablosundaki 'Reset sonrası dış host/bridge alım sınırı' satırı |
| INT — communication entegrasyonu | SYS — Sistem | SYS-INT-006 | R1 | Gerçek saat ve seri hat ayarları referans profile uygun seçilip doğrulanır. | Referans profil 100 MHz / 921600 / 8N1'dir. Gerçek clock ve UART profil uyumu seçilmeli ve doğrulanmalıdır. RX watchdog, bütün fiziksel duraklamaları kapsayan bir duvar saati timeout'u olarak kullanılmamalıdır. | entegrasyon akışı | Gerçek pin, IOSTANDARD ve clock profili | Açık ölçüm ve entegrasyon işlerindeki fiziksel bağlantılar kabul koşulu |

## PSB — Paket hazırlama tamponu

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 19.

### SUB — Alt sistem

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 0.

| Alan | Seviye | Gereksinim | Revizyon | Kısaca | Normatif ifade | Dış sorumlu | Arayüz | Prosedür |
|---|---|---|---|---|---|---|---|---|
| PSB — Paket hazırlama tamponu | SUB — Alt sistem | SUB-PSB-001 | R1 | Üst tasarım, her kopyanın taşma bildirimini ayrı ve tek kez iletir. | Her PSB instance'ının taşma pulse'u ayrı bir olay hattıyla entegrasyon katmanına çıkarılmalıdır. Pulse'u registered bir tanı çıkışına aktaran parent, eklenen gecikmeyi ve olayın kimliğini tanımlamalıdır. Aynı fiziksel taşma ikinci bir üretici tarafından yeniden üretilmemelidir. Olayın tam bit indeksi ile sonraki katmanlardaki sayma, saklama ve temizleme politikası PSB'nin dışındadır. | Entegrasyon katmanı ve PSB'yi içeren parent | o_WR_OVERFLOW_ERROR_P | Pulse'u registered tanı çıkışına aktaran parent eklenen gecikmeyi ve olayın kimliğini tanımlar |

## TXD — UART verici sürücüsü

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 13.

### SUB — Alt sistem

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 3.

| Alan | Seviye | Gereksinim | Revizyon | Kısaca | Normatif ifade | Dış sorumlu | Arayüz | Prosedür |
|---|---|---|---|---|---|---|---|---|
| TXD — UART verici sürücüsü | SUB — Alt sistem | SUB-TXD-002 | R1 | Paket süresi hesaplanırken her byte'ın hat süresi ayrı ayrı sayılır. | Byte başına 10 hat biti kullanan 8N1 çerçevesinde, nominal 100 MHz ve 921600 baud'da dış bileşim paketin fiziksel karakter maliyetini byte sayısı × 1086 clock olarak almalıdır; paketin tamamına tek ceil uygulanarak daha kısa süre varsaymamalıdır. Scheduler W bütçesinde 1087 clock'luk byte slotu yalnız Parser ve PSB sonraki byte hazırlığını karakter süresi içinde bitiriyorsa kullanılabilir; 1087 clock'luk byte süresi kullanılırken registered sonraki byte kabulü ile refill bileşiminin bu sınıra uyduğu doğrulanmalı, refill daha yavaşsa süre büyütülmelidir. Byte sayısıyla artan boşluklar sabit terime katılmamalıdır. İlk byte başlangıcı, reverse-map taraması, paket temizliği ve paket terminali gözlemi yerel slota dahil değildir. | Dış bileşim (Scheduler W bütçesi) | Scheduler W bütçesi, C_UART_BYTE_SLOT | 1087 clock'luk byte süresi kullanılırken registered sonraki byte kabulü ile refill bileşiminin sınıra uyduğunun doğrulanması; refill daha yavaşsa sürenin büyütülmesi |

## TXW — TX mesaj yazıcısı

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 19.

### MOD — Modül

1 kayıt; durum dağılımı: APPROVED — Onaylı 1; açık madde: 19.

| Alan | Seviye | Gereksinim | Revizyon | Kısaca | Normatif ifade | Dış sorumlu | Arayüz | Prosedür |
|---|---|---|---|---|---|---|---|---|
| TXW — TX mesaj yazıcısı | MOD — Modül | MOD-TXW-015 | R1 | İptalden sonraki boşaltma normal durumda en çok bir byte'lık aktarım kadar sürer. | PSB'nin sahiplik boyunca READY'yi 1 tuttuğu normal bileşimde iptal sonrası boşaltma en çok tutulan tek byte'ın handshake süresi kadar sürer. | PSB (TX PACKET_STAGING_BUFFER) | i_PSB_WR_READY | Entegrasyon sözleşmesi; low olması sözleşme ihlalidir |

## URX — UART alıcı sürücüsü

3 kayıt; durum dağılımı: APPROVED — Onaylı 3; açık madde: 15.

### MOD — Modül

3 kayıt; durum dağılımı: APPROVED — Onaylı 3; açık madde: 15.

| Alan | Seviye | Gereksinim | Revizyon | Kısaca | Normatif ifade | Dış sorumlu | Arayüz | Prosedür |
|---|---|---|---|---|---|---|---|---|
| URX — UART alıcı sürücüsü | MOD — Modül | MOD-URX-005 | R1 | Sürücü alıcının hazır olmasını beklemez ve uyarıyı tekrarlamaz. | Sürücü tüketiciden ready veya backpressure almamalıdır; byte düzeyi arayüzde READY ve retry bulunmamalıdır. Sürücü pulse'u uzatmamalı, tekrarlamamalı ve tüketici tarafındaki kapasite hatasını algılamamalıdır; tüketici byte pulse'unu o clock'ta kabul eder ya da kendi kapasite ve kayıp politikasını uygular. | Doğrudan byte tüketicisi | o_BYTE_VALID_P / o_BYTE_DATA byte tüketici sınırı | Çıkış register'ları ve byte tüketici sınırı bölümündeki tüketici kabulü kuralı |
| URX — UART alıcı sürücüsü | MOD — Modül | MOD-URX-007 | R1 | Karakterin sonucu, karar verildikten sonraki saatte çıkışta görünür. | Doğrudan tüketici aynı i_CLK ve i_RST_N alanında olduğunda ve UART biçim generic'leriyle uyumlu olduğunda, karakter terminalini (karakterin sonucunu belirleyen clock kenarı) izleyen tam cycle boyunca BYTE_VALID/error pulse'ları ve BYTE_DATA tüketici sınırında görünmeli ve tüketici takip eden rising edge'de pulse'u örnekleyebilmelidir. | Sistem düzeyi entegrasyon (parent RX_CONTROLLER ve top-level) | Byte tüketici sınırı ve generic map | Generic'ler bölümündeki parent generic map zinciri |
| URX — UART alıcı sürücüsü | MOD — Modül | MOD-URX-014 | R1 | Asenkron UART girişinin zamanlama kısıtları yalnız ilk yakalama adımını analiz dışı bırakır. | Top-level XDC'de i_UART_RX → r_RX_META/D yolu false-path yapılmalı ve kısıtsız bırakılmamalıdır; r_RX_META -> r_RX_SYNC yolunda normal register'dan register'a timing analizi korunmalı ve false-path yapılmamalıdır; iki senkronizer kademesinde aynı clock altında normal yerleşim ve timing analizi korunmalıdır. Build script sentezlenmiş cell'in ve hiyerarşinin gerçek adını kendisi çözmeli; kısıta sabit bir hiyerarşi adı gömülmemelidir. False-path yalnız asenkron port ile ilk metastability yakalama FF'inin D pini arasındaki timing arc'ını analiz dışı bırakır; CDC ve yerleşim ayrıca denetlenir. | Top-level XDC ve build script (entegrasyon akışı) | Top-level XDC kısıtı | Asenkron sınır ve XDC kısıtları bölümündeki kavramsal set_false_path kısıtı |

## Prosedürü tanımlanmamış tahsisler

- Açık madde: SYS-SYS-008/R1 → Algorithm entegrasyonu

## Adaylar ve uygulanmayan öneriler

Bu bölümdeki satırlar adaylara ve bu teslimde bekleyen, reddedilen veya uygulanmayan revizyon önerilerine aittir; baseline'a kabul edilmiş sayılmazlar ve aktif revizyonların yerini almazlar.

| Alan | Seviye | Gereksinim | Revizyon | Kısaca | Normatif ifade | Dış sorumlu | Arayüz | Prosedür |
|---|---|---|---|---|---|---|---|---|
| ADR — Adresleme ve namespace | SYS — Sistem | SYS-ADR-020 | R1 | Host aynı sürüme ait eşleşen dosyaları birlikte kullanmalıdır. | Sabit ASCII kodlara rağmen RAM yerleşimi değişince telemetry fiziksel kaynak adresleri değişebileceğinden aynı sürüme ait eşleşen dosyalar birlikte kullanılmalıdır. | Host ve entegrasyon akışı | host JSON, ICD ve üretilen VHDL package dosyaları | mimaride tanımlı değil |
| GEN — Tek kaynak ve artifact üretimi | SYS — Sistem | SYS-GEN-010 | R1 | Zamanlama sınırları elle yazılan profilden gelir ve üretim kapısında denetlenir. | Q/J/W, guard (admission eşitsizliklerine eklenen negatif olmayan clock pay sınırları), observation, normal SET_REG süresi ve Engine/Scheduler timing watchdog sınırları elle yazılan Engine/Scheduler timing profilinden ilgili RTL config package'ına gelmelidir; normal SET_REG sınırı doğrudan REG_MAP yolundan ölçülmeli ve production yeterliliği `COMM_SCHEDULER_CONFIG_PKG` elaboration'ındaki aynı production profil kapısında zamanlama profiline göre denetlenmelidir. | entegrasyon akışı | Engine/Scheduler timing profili | açık ölçüm ve entegrasyon işleri |
| INT — communication entegrasyonu | SYS — Sistem | SYS-INT-010 | R1 | Kart üzerinde baytlar arası en büyük boşluk ölçülür ve gerekirse bekleme süresi büyütülür. | Board ve bridge entegrasyonunda paket içindeki en büyük host boşluğu fiziksel olarak ölçülmelidir. Ölçülen büyüklük, aynı paketteki ardışık iki byte'ın UART start bitlerinin başlangıç kenarları arasındaki süredir. Bu büyüklük 100 MHz referansta 10 ms'den küçük olmalıdır. Bu sağlanmazsa C_RX_INTERBYTE_TIMEOUT_CYCLES aynı COMM_CONFIG_PKG profilinde ölçüme göre büyütülmelidir. Ölçüm, değerlendirme ve kullanılan watchdog değeri entegrasyon raporuna yazılmalıdır. | board ve bridge entegrasyonu | UART RX hattı ve COMM_CONFIG_PKG profili | Ölçüm, değerlendirme ve kullanılan watchdog değerinin entegrasyon raporuna yazılması |
| INT — communication entegrasyonu | SYS — Sistem | SYS-INT-011 | R1 | Resetten sonra eski yanıtlar yeni istekleri başarılı göstermez. | Ortak reset tamamlansa bile, paket toparlanma sözleşmesindeki dışlama sınırı sağlanmadan yeni GET, pending ve yanıt eşleştirmesi açılmamalıdır. Bu kural, host/bridge yolunda reset öncesinden kalan şu durumlar için geçerlidir: aynı tuple'lı, tam ve CRC-geçerli yanıt; kısmi byte veya frame; decoder aday başlığı ve eşleştirme durumu; gecikmeli gelen eski veri. Sınırdan sonra aynı tuple yeniden kullanıldığında eski veri başarı üretmemelidir. Yeni geçerli yanıt normal header, direction, CMD, uzunluk, CRC ve tuple doğrulamasından geçmelidir. Yalnız pending temizlemek, reset veya yerel flush yeterli değildir. | host ve bridge | host/bridge UART yanıt yolu | Paket toparlanma önkoşulu ve fiziksel host/bridge entegrasyon kanıtı |
| INT — communication entegrasyonu | SUB — Alt sistem | SUB-INT-080 | R1 | 64 baytlık register yazma işinin normal süresi ölçülür ve zamanlayıcı ayarı bu ölçüme dayandırılır. | Production 64-byte SET_REG'in normal servis süresi ayrıca ölçülmelidir. Ölçüm, normal metadata/payload alımının başlangıcından doğrulama ve uygulamanın tamamlanmasına kadar yapılmalıdır. Profil, ölçülen bu sınıra izlenmelidir. Fonksiyon profilinde SET_REG sınırına zamanlama profili kuralı uygulanmalıdır. | entegrasyon akışı | COMM_SCHEDULER_CONFIG_PKG profil girdileri | Açık ölçüm ve entegrasyon işlerindeki Timing closure işi |
| INT — communication entegrasyonu | SUB — Alt sistem | SUB-INT-083 | R1 | Bilgisayar servis hedefi yalnız belirli koşullarda ve belirli işler için geçerlidir. | Host servis hedefi yalnız sayılan bir SET_REG, bir 8-byte SET_RAM ve bir 8-byte GET_RAM işini kapsamalıdır. Aynı WINDOWED window'undaki GET_REG, host servis hedefinin kapsadığı trafiğe dahil değildir. GET_REG bulunan window'da sayılan hedef garanti edilmez, koşullu kalır. SET_REG'in reset bekleyen SET-stream invariant fault'u normal servis süre sınırına sonlu bir kapanış olarak dahil edilmez. Hedef süre: TBD. | entegrasyon akışı | Scheduler production kapısı, rezerv ve host servis hedefi | Açık ölçüm ve entegrasyon işlerindeki Trafik ve peer koşulları işi |
| PKG — Ortak RTL package'ları | SUB — Alt sistem | SUB-PKG-018 | R1 | Kart üzerinde byte arası boşluk ölçülür ve gerekirse bekleme sınırı büyütülür. | Board ve bridge entegrasyonunda paket içindeki en büyük host boşluğu, aynı paketteki ardışık iki byte'ın UART start bitlerinin başlangıç kenarları arasındaki süre olarak fiziksel olarak ölçülmelidir. Bu büyüklük 100 MHz referansta 10 ms'den küçük olmalıdır. Bu sağlanmazsa `C_RX_INTERBYTE_TIMEOUT_CYCLES` aynı COMM_CONFIG_PKG profilinde ölçüme göre büyütülmelidir. | Board ve bridge entegrasyonu | UART RX hattı ve COMM_CONFIG_PKG profili | Ardışık start biti kenarları arası süre ölçülür; ölçüm, değerlendirme ve kullanılan watchdog değeri entegrasyon raporuna yazılır |
| PKG — Ortak RTL package'ları | SUB — Alt sistem | SUB-PKG-018 | R1 | Kart üzerinde byte arası boşluk ölçülür ve gerekirse bekleme sınırı büyütülür. | Board ve bridge entegrasyonunda paket içindeki en büyük host boşluğu, aynı paketteki ardışık iki byte'ın UART start bitlerinin başlangıç kenarları arasındaki süre olarak fiziksel olarak ölçülmelidir. Bu büyüklük 100 MHz referansta 10 ms'den küçük olmalıdır. Bu sağlanmazsa `C_RX_INTERBYTE_TIMEOUT_CYCLES` aynı COMM_CONFIG_PKG profilinde ölçüme göre büyütülmelidir. | board ve bridge entegrasyon akışı | host/bridge ile FPGA arasındaki UART RX hattı | ardışık iki byte'ın start biti başlangıç kenarları arası süre ölçülür; ölçüm, değerlendirme ve kullanılan watchdog değeri entegrasyon raporuna yazılır |
| PRT — Paket ve komut protokolü | SYS — Sistem | SYS-PRT-004 | R1 | İşlem yalnız sağlam ve tam bir yanıt alındığında başarılı sayılır. | Host, CRC'si geçerli tam bir frame almadan işlemi başarılı saymaz. | Host | UART üzerindeki FPGA→Host frame'leri | GET tam yanıt alınıp HEADER, DIRECTION, CRC ve beklenen CMD, REGION, ALIAS, OFFSET, LENGTH doğrulandıktan sonra başarılı sayılır; SET gerektiğinde normal GET ile geri okunarak doğrulanır |
| PRT — Paket ve komut protokolü | SUB — Alt sistem | SUB-PRT-001 | R1 | Bilgisayardaki paket çözücü gelen paketi belirli adımlarla güvenli biçimde denetler. | Host decoder'ı şu sırayla çalışmalıdır: 1. HEADER'ı bulur; 2. DIRECTION ve CMD ile payload'ın olup olmadığını çözer; 3. LENGTH'in profil tavanını (TBD) aşmadığını kontrol eder; 4. frame tamamlanınca CRC'yi doğrular. Decoder bozuk bir LENGTH için sınırsız buffer ayırmaz; CRC hatasında veya frame kesildiğinde aday paket başlığını (candidate header) yeniden arar. ABC tek başına güvenilir bir yeniden eşzamanlama kanıtı sayılmaz; yanlış kilitlenme olasılığı CRC ile ele alınır. | Host | UART üzerindeki FPGA→Host frame'leri | HEADER bulunur, DIRECTION ve CMD ile payload çözülür, LENGTH profil tavanına göre kontrol edilir, frame tamamlanınca CRC doğrulanır; CRC hatasında veya kesilmede aday başlık yeniden aranır |
| PTF — Paket transaction FIFO'su | SUB — Alt sistem | SUB-PTF-002 | R1 | Modülün hata darbeleri sistemde tek bir iç hata kaydına toplanır. | Production composition'da `OR(o_ERROR_FLAGS_P)`, top-level savunma hatası toplamına katılmalıdır. Bu toplam olay indeksi 24 / `INTERNAL_FAULT_COUNT` (`0x0360`) / `ERROR_STATUS.INTERNAL_FAULT` üretmelidir. Host'a beş ayrı yapısal sayaç yayınlanmamalıdır. PTF'nin beş pulse çıkışı ve testbench'in kök neden gözlemi korunmalıdır. | communication top-level bileşimi | o_ERROR_FLAGS_P(4 downto 0) | Production composition bağlantısında beş pulse bitinin OR'lanarak top-level savunma hatası toplamına bağlanması |
| RXP — RX parser | SYS — Sistem | SYS-RXP-001 | R1 | Bir paket içindeki byte'lar arası en uzun bekleme ölçülür ve bekleme sınırı buna göre ayarlanır. | Board ve bridge entegrasyonunda ölçülen azami paket içi host boşluğu (aynı paketteki ardışık iki byte'ın UART start bitlerinin başlangıç kenarları arasındaki süre) 100 MHz referansta 10 ms'nin altında olmalıdır; sağlanmazsa C_RX_INTERBYTE_TIMEOUT_CYCLES aynı COMM_CONFIG_PKG profilinde ölçüme göre büyütülür. Ölçüm, değerlendirme ve kullanılan watchdog değeri entegrasyon raporuna yazılır. Sayısal boşluk değeri generator girdisi veya ICD alanı yapılmaz. RTL testi veya statik bağlantı envanteri fiziksel ölçümün yerine geçmez. | Board ve bridge entegrasyonu | UART RX hattı ve COMM_CONFIG_PKG C_RX_INTERBYTE_TIMEOUT_CYCLES | Ardışık iki byte'ın start bitlerinin başlangıç kenarları arası süre fiziksel olarak ölçülür; ölçüm, değerlendirme ve kullanılan watchdog değeri entegrasyon raporuna yazılır |
| RXP — RX parser | SYS — Sistem | SYS-RXP-001 | R1 | Bir paket içindeki byte'lar arası en uzun bekleme ölçülür ve bekleme sınırı buna göre ayarlanır. | Board ve bridge entegrasyonunda ölçülen azami paket içi host boşluğu (aynı paketteki ardışık iki byte'ın UART start bitlerinin başlangıç kenarları arasındaki süre) 100 MHz referansta 10 ms'nin altında olmalıdır; sağlanmazsa C_RX_INTERBYTE_TIMEOUT_CYCLES aynı COMM_CONFIG_PKG profilinde ölçüme göre büyütülür. Ölçüm, değerlendirme ve kullanılan watchdog değeri entegrasyon raporuna yazılır. Sayısal boşluk değeri generator girdisi veya ICD alanı yapılmaz. RTL testi veya statik bağlantı envanteri fiziksel ölçümün yerine geçmez. | Board ve bridge entegrasyonu | COMM_CONFIG_PKG C_RX_INTERBYTE_TIMEOUT_CYCLES | Aynı paketteki ardışık iki byte'ın UART start bitlerinin başlangıç kenarları arasındaki süre ölçülür; sınır sağlanmazsa sabit aynı COMM_CONFIG_PKG profilinde ölçüme göre büyütülür; ölçüm, değerlendirme ve kullanılan watchdog değeri entegrasyon raporuna yazılır |
| SYS — Sistem mimarisi ve veri akışı | SYS — Sistem | SYS-SYS-007 | R1 | Gerçek zaman garantisi ancak sayılan koşullar doğrulandığında geçerlidir. | Nominal süreler koşulsuz bir host yanıt SLA'sı değildir. Gerçek zaman garantisi için tek bir payload limiti yeterli değildir; ayrıca şunlar doğrulanır: Engine, TX, guard ve gözlem sınırlarını içeren sayısal timing closure profili; garantili SET_REG işleminin normal metadata ve payload alımının başlangıcından doğrulama ve uygulamanın tamamlanmasına kadar sonlu süre sınırı; izinli RX trafiği (no-burst profilinin hostun uyması zorunlu üç trafik kuralı: (1) aynı SET sınıfının iki gönderiminin başlangıçları arasında en az 10 ms; (2) kural (1) sınıf başına uygulanır, farklı SET sınıfları arasında aralık şartı yoktur ve aynı 10 ms'lik başlangıç aralığında SET_RAM ve SET_REG'den birer işlem gönderilebilir; (3) sınıf başına en çok bir bekleyen GET; bu kuralların ötesinde bir trafik zarfı tanımlanmaz); paketlerin ve kuyruk başının zamanında hazır olması; kuyruk başı boyutu; RAM-safe aralığı; karşı tarafların sonlu servis sınırları; TX ilerleme koşulları. No-burst profilinin kurallarına uyulsa da bu sürümde RX FIFO taşmazlığı ve işlem kabul sınırları garanti edilmez ve sayısal timeout yayımlanmaz. | Host | Host UART | Aynı SET sınıfında başlangıçlar arası en az 10 ms ve sınıf başına en çok bir bekleyen GET |
| SYS — Sistem mimarisi ve veri akışı | SYS — Sistem | SYS-SYS-008 | R1 | Algoritmanın RAM kullanımı ile haberleşmenin RAM erişimleri aynı anda çakışmaz. | Algorithm ACTIVE durumundayken yapılan RAM işlemleri ile COMM RAM erişimleri çakışmamalıdır. | Algorithm entegrasyonu | ACTIVE ve COMM RAM Port-B |  |
| SYS — Sistem mimarisi ve veri akışı | SUB — Alt sistem | SUB-SYS-044 | R1 | Ortak reset FPGA içindeki durumu temizler ama host tarafındaki eski yanıtları temizlemez. | Ortak reset FPGA içindeki bağlantı, holding ve sahiplik durumlarını temizler; host veya bridge'de kalmış ya da gecikmeyle ulaşabilecek eski yanıtların dışlandığını kanıtlamaz; host'ta yeni GET ve pending açılışı ile yanıt eşleştirmesi paket toparlanma önkoşuluna (TBD) bağlıdır. | Host ve bridge entegrasyonu | Host ve bridge alım yolu, host decoder'ı | Ortak cihaz reseti tamamlanır ve gecikmeli eski veriyi de kapsayan dışlama sınırı sağlanır |
| TLM — Telemetry modülü | MOD — Modül | MOD-TLM-025 | R1 | Önceki hazırlık veya temizlik bitmeden yeni hazırlık başlatılmaz. | Eski hazırlık veya cleanup borcu kapanmadan yeni PREPARE sunulmamalıdır; yalnız o_PREPARE_READY'yi 0 tutmak bu koşulu sağlamaz. RELEASED Scheduler'ın son gerekli gözlemiyse due ile çakıştığı kenarda yeni seçim yapılmamalı; sonraki kenardan itibaren yalnız son window'un fırsatı Scheduler matrisindeki koşullarla değerlendirilmelidir. Bu kural Telemetry'nin serbest bırakma zamanına ek gecikme şartı veya kalıcı stall için sonlu kapanış garantisi eklemez. | Scheduler | o_RELEASED_P, i_PREPARE_VALID | Scheduler due/cleanup matrisi |
| TLM — Telemetry modülü | MOD — Modül | MOD-TLM-028 | R1 | Aktif oturum, motor temizliğini bitirip oturum sonucunu verdikten sonra kapanır. | Telemetry modülü aktif session kapanışını, Engine'in gerçek native ve Writer cleanup'ı sonrasında verdiği SESSION terminaliyle gerçekleştirmelidir. | COMM_TRANSACTION_ENGINE | i_TELEM_SESSION_DONE_P, i_TELEM_SESSION_ERROR_P | Engine iptal ve hata kapanışı kuralları |
