# Register erişimi ve diagnostic katalog

Host, cihaz register'larına GET_REG ve SET_REG komutlarıyla REGION00 ve ALIAS00 üzerinden erişir; register'ın OFFSET değeri onun native register adresidir. Host canlı diagnostic sayaçlarını doğrudan okumaz: onları `DIAG_CONTROL` komutuyla snapshot bankına kopyalatır ve bankı GET_REG ile veya telemetry kaynağı olarak okur.

## Bağlantı, adresleme ve veri biçimleri

| Özellik | Kural |
|---|---|
| GET_REG ve SET_REG adreslemesi | REGION00 ve ALIAS00 zorunludur. Native adres (kaynağın kendi düzeyindeki adres) REG için REG penceresi içindeki OFFSET'tir. |
| Birden çok byte'lık register'ların veri sırası | Big-endian |
| V1 cell erişimi | Bütün cell'lere yalnız tam cell olarak erişilir (full-cell). |
| REG erişim boyutu | RAM'e özgü global 8 byte'lık erişim kuralı REG erişiminde uygulanmaz. |

## Register haritası ve erişim kuralları

Access değeri izin verilen erişimi belirler: RO yalnız GET, RW GET ve SET, WO yalnız SET.

Aşağıdaki register tablosunun adres ve yerleşim değerleri ile boşluk aralıkları varsayılan profile aittir. MODE ve PROTOCOL_VERSION rollerinin [4-byte genişlikleri](../01_GENERATOR/communication_artifact_generator.md#izinli-değerler-ve-kombinasyonlar) bütün desteklenen profillerde zorunludur. MODE ve DESCRIPTOR rollerinin sıfır resetleri ise bütün desteklenen profillerde zorunludur: [ortak resette](packet_and_command_spec.md#reset-ve-toparlanma-önkoşulu) MODE WINDOWED, descriptor'lar tüm bitleri 0 ve disabled başlar.

| Register | OFFSET | Byte | Access | Reset değeri | İşlev |
|---|---:|---:|---|---|---|
| MODE | 0000 | 4 | RW | 00000000 | `MODE_VALUE` kapalı enum'u |
| DIAG_CONTROL | 0004 | 4 | WO | Kalıcı saklama alanı yok | bit0=1: eski canlı sayaçları atomik olarak snapshot bankına kopyalar ve canlı sayaçları yeni dönem için sıfırlar. bit0=0: işlem yapılmaz. |
| PROTOCOL_VERSION | 0008 | 4 | RO | Yayın sürümünden türetilir | MAJOR.MINOR.PATCH |
| DESC_0..7 | 0100+i*8 | 8 | RW | 64 bitin tamamı 0 | 8 telemetry descriptor slot'u (base 0100, stride 8) |
| ERROR_STATUS | 0200 | 4 | RO | 00000000 | Kalıcı (sticky) hata grupları; okunduğunda temizlenir (`READ_CLEAR`) |
| DIAGNOSTIC_SNAPSHOT | 0300+i*4 | 4 | RO | 00000000 | 26 snapshot slot'u, toplam 104 byte |

000C..00FF, 0140..01FF, 0204..02FF ve 0368..03FF adres aralıkları boşluktur (hole). Bu adresler geçersizdir; okunduğunda sıfır döndüren register değildir.

| Alan | Değer ve yerleşim |
|---|---|
| MODE_VALUE | 00000000: WINDOWED. 00000001: FREE. Diğer bütün 32-bit değerler reddedilir. |
| MODE_VALUE üst 31 bit | Yok sayılan reserved alan değildir. |
| PROTOCOL_VERSION | [31:24] MAJOR, [23:16] MINOR, [15:8] PATCH, [7:0] 0 |

Bir istek aşağıdaki kurallara uymalıdır:

- Bir boşluğu kapsayan erişim geçersizdir. Bir cell'in ortasından başlayan erişim de geçersizdir.
- Descriptor cell'leri arasında boşluk bulunan özelleştirilmiş katalogda DESC_0..7 tek istekle yazılamaz veya okunamaz; varsayılan profilde cell'ler bitişiktir. Ayrıntı için [profil değiştirme prosedürüne](telemetry_interface_spec.md#profil-değiştirme-prosedürü) bakılır.
- Yan yana duran, tam ve birbiriyle uyumlu cell'ler aynı istekte okunabilir veya yazılabilir.
- Yan etkili okuma ve yazma işlemleri yalnız tek cell'lik istekte kullanılır.
- Bir SET isteği, farklı uygulama (apply/commit) sınıflarına ait cell'leri aynı istekte karıştırmaz.

## MODE

SET, istenen mode'u yazar. GET, o anda etkin olan mode'u döndürür. Yeni mode güvenli bir sınırda etkinleşir ve devam eden işi kesmez.

| Mode | Davranış |
|---|---|
| WINDOWED | Telemetry üretilir. FREE'den WINDOWED'a dönüş, telemetry periyodunun fazını sıfırlamaz ve hemen yeni frame başlatmaz. Bu dönüşte [yeniden açılma prosedürü](telemetry_interface_spec.md) uygulanır. |
| FREE | Yeni telemetry frame'i başlatılmaz; telemetry periyodu ilerlemeye devam eder. FREE, RAM korumasını kaldırmaz ve bütün işlerin hemen tamamlanacağını garanti etmez. |

Bu sürümde sayısal timeout değeri yayımlanmaz. Ayrıntılar: [Garanti sınırları](packet_and_command_spec.md#garanti-sınırları-içerik-kaynakları-ve-yayın-koşulları).

## Telemetry descriptor tablosu

Descriptor içindeki reserved bitler GET'te 0 döner; SET'te yazılan değerleri yok sayılır.

Ardışık slot'lar tek bir SET_REG ile yazılabilir. SET_REG verisi tamamen alınıp doğrulandıktan sonra hazırlanan, henüz uygulanmamış değer kümesi (candidate transaction) semantik olarak geçersiz bir enabled descriptor içerirse bütünüyle reddedilir.

Enabled descriptor'lar şu sınırlara uymalıdır:

| Sınır | Enabled descriptor kuralı |
|---|---|
| LENGTH | Pozitif olmalıdır. |
| REG descriptor'ının LENGTH değeri | [ICD'de](icd_content_spec.md) yayımlanan GET_REG servis maksimumunu aşamaz. |
| LENGTH toplamı | [ICD'deki](icd_content_spec.md) max_telemetry_payload_bytes değerini aşamaz. |
| C_MAX_TELEMETRY_PAYLOAD_BYTES | max_telemetry_payload_bytes ile aynı model değeridir. |

Bir sınır ihlali REG_WRITE_REJECT olarak sayılır; bu durumda eski shadow ve live değerler korunur. Disabled descriptor, LENGTH sınırlarına ve LENGTH toplamına dahil edilmez. Bir descriptor ihlalinin hangi slot'ta sayıldığı ve atomik ret önceliği [Telemetry arayüzünde](telemetry_interface_spec.md#descriptor-yazmasının-geçerliliği-ve-yayını) tanımlıdır.

Descriptor tablosu live tabloya tek bir mantıksal commit ile geçer. Ayrı SET host transaction'ları otomatik olarak birlikte uygulanan atomik bir grup oluşturmaz.

Varsayılan profilde tam profil değişimi için OFFSET 0100, LENGTH 0040 ve DESC0..7 payload'ı ile yazma önerilir; kapasite önkoşulları:

| İşlem | Kapasite önkoşulu |
|---|---|
| Tek SET_REG ile 64 byte'lık tablonun tamamını yazma | `max_set_reg_bytes >= 64` |
| Tam kurulum ve etkin tablonun geri okunması | `max_set_reg_bytes >= 64` ve `max_get_reg_bytes >= 64`. [Profil kurma ve etkin tabloyu geri okuma prosedürü](telemetry_interface_spec.md#profil-değiştirme-prosedürü) uygulanır. |

## ERROR_STATUS

Bit eşlemesi varsayılan profilin DIAGNOSTIC_BINDINGS değerlerine göredir; özelleştirilmiş katalogda etkin model geçerlidir.

| Bit | Ad | Biti set eden olay |
|---:|---|---|
| 0 | RX_LINK_ERROR | UART parity hatası, framing hatası veya RX FIFO taşması |
| 1 | RX_REQUEST_REJECT | CMD, yön, kimlik, adres, access veya boyut nedeniyle ret |
| 2 | RX_FRAME_ERROR | RX CRC hatası veya byte'lar arası timeout |
| 3 | GET_RAM_GUARD_REJECT | GET_RAM tekrarı (duplicate) |
| 4 | REG_WRITE_REJECT | MODE veya descriptor içeriğinin reddi |
| 5 | TELEMETRY_ERROR | Yapılandırmanın zamanlama bütçesini aşması, kaçırılan fırsat, timeout veya kaynak hatası |
| 6 | TX_ERROR | Tip hatası, uzunluk hatası, RAM reverse-map hatası veya iç paket hatası |
| 7 | INTERNAL_FAULT | Olağan akışta oluşmaması gereken iç sözleşme ihlali |
| 31:8 | RESERVED | 0 |

### Okunduğunda temizleme

Varsayılan profilde OFFSET 0200'den, özelleştirilmiş katalogda etkin `ERROR_STATUS` adresinden 4 byte'lık GET, önce `ERROR_STATUS` değerinin o andaki kopyasını (snapshot) döndürür; temizleme şu kurallara uyar:

- Temizleme yalnız FPGA'daki native okumanın başarılı bitiş olayına (terminal) bağlıdır. Native okuma terminali, REG'de son DATA_LAST handshake'idir. Temizleme, yanıtın host'a fiziksel olarak teslim edildiğini onaylamaz: başarılı bir okumanın yanıtı kaybolsa bile temizleme gerçekleşmiş olabilir.
- Okuma hatayla biterse (RD_ERROR_P) temizleme yapılmaz. Hatadan sonra kalan byte'ların kabul edilmesi bu başarısız sonucu değiştirmez.
- Okuma sırasında veya temizlemenin yapıldığı clock kenarında oluşan yeni olaylar silinmez; bir sonraki okumada görünür.

## Diagnostic sayaçları ve snapshot

Varsayılan profilde slot i'nin native adresi 0300+i*4'tür. Slot adları ve sayısı RTL diagnostic kataloğunda sabittir; generator bu uyumu denetlemez ([Statik doğrulama ve hata davranışı](../01_GENERATOR/communication_artifact_generator.md#statik-doğrulama-ve-hata-davranışı)). Tablodaki ERROR_STATUS bit sütunu da varsayılan profilin eşlemesidir; slot adlarının ve sayısının sabit olması bit değerlerini bütün config'lerde sabit yapmaz. Özelleştirilmiş katalogdaki bit eşlemesi için [ERROR_STATUS](#error_status) bölümündeki kural geçerlidir. Slot 7 (`RESERVED_RAM_ACCESS`) sayaç değil, değeri sabit sıfır olan reserved cell'dir; diğer slot'lar diagnostic sayacıdır.

| Slot | Ad | ERROR_STATUS bit (varsayılan profil) |
|---:|---|---:|
| 0 | UART_PARITY_ERROR_COUNT | 0 |
| 1 | UART_FRAMING_ERROR_COUNT | 0 |
| 2 | RX_FIFO_OVERFLOW_COUNT | 0 |
| 3 | DIRECTION_ERROR_COUNT | 1 |
| 4 | CMD_ERROR_COUNT | 1 |
| 5 | REGION_ERROR_COUNT | 1 |
| 6 | ALIAS_ERROR_COUNT | 1 |
| 7 | RESERVED_RAM_ACCESS | — |
| 8 | REG_ACCESS_ERROR_COUNT | 1 |
| 9 | OFFSET_ERROR_COUNT | 1 |
| 10 | LENGTH_ERROR_COUNT | 1 |
| 11 | CRC_ERROR_COUNT | 2 |
| 12 | TIMEOUT_ERROR_COUNT | 2 |
| 13 | GET_RAM_DUPLICATE_COUNT | 3 |
| 14 | TELEM_SOURCE_ERROR_COUNT | 5 |
| 15 | REG_SET_SEMANTIC_REJECT_COUNT | 4 |
| 16 | TELEM_DESCRIPTOR_INVALID_COUNT | 4 |
| 17 | TELEM_DESCRIPTOR_TOTAL_OVERFLOW_COUNT | 4 |
| 18 | TELEM_CFG_OVER_BUDGET_COUNT | 5 |
| 19 | TELEM_TIMEOUT_COUNT | 5 |
| 20 | TX_MESSAGE_TYPE_ERROR_COUNT | 6 |
| 21 | TX_REVERSE_MAP_ERROR_COUNT | 6 |
| 22 | TX_LENGTH_ERROR_COUNT | 6 |
| 23 | TX_INTERNAL_PACKET_ERROR_COUNT | 6 |
| 24 | INTERNAL_FAULT_COUNT | 7 |
| 25 | TELEM_MISSED_COUNT | 5 |

`TX_REVERSE_MAP_ERROR_COUNT` yalnız GET_RAM yanıtlarında sayılır, çünkü GET_REG ve telemetry reverse-map yapmaz.

### Snapshot alma ve okuma

Reset hem canlı sayaçları hem snapshot bankını 0 yapar. Snapshot'ı `DIAG_CONTROL=00000001` SET komutu alır; komut ACK üretmez. SNAPSHOT_VALID register'ı yoktur.

- Snapshot'ın alındığı clock kenarında oluşan yeni bir olay, yeni dönemin canlı sayacına 1 olarak yazılır.
- Canlı sayaçlar 32-bit doymalı (saturating) sayaçlardır: FFFFFFFF değerine ulaşınca sıfıra dönmez, bu değerde kalır.
- GET ve telemetry okumaları snapshot bankını değiştirmez. Snapshot'ı yeniden okumak için snapshot komutu tekrarlanmaz.
- Bir sonraki snapshot komutu snapshot bankını yenileyerek önceki snapshot'ın yerine geçer. Kabul edilmiş ve devam eden bir GET veya REG telemetry okuması, okuma kabulünde seçilen tutarlı veriyi kullanmayı sürdürür; bankın yenilenmesi bu yanıtın tutulan veya kalan byte'larını değiştirmez.
- Sıfır değerli bir snapshot, reset'ten sonra henüz snapshot alınmamış durumu hatasız geçen bir dönemden ayırt etmez.
- Komuttan sonraki bir GET, yeni snapshot'ı ancak cihaz komutu uyguladıktan sonra görür. Protokol bir generation counter sağlamaz. Bu nedenle eski ve yeni snapshot'ı eşleştirmek için doğrulanmış bir akış ya da yerel olarak denetlenen bir geri okuma gerekir.

## Telemetry kaynakları

Okunabilir olan ve `read_effect` değeri NORMAL olan cell'ler telemetry kaynağı olabilir. Native REG adresi ile telemetry kaynak adresi ayrı kavramlardır; kaynak olamayan cell'in kaynak adresi null veya tiredir (—).

| Register | Telemetry kaynak adresi | Uygunluk |
|---|---|---|
| PROTOCOL_VERSION | FC08 | Uygun |
| MODE | FC00 | Uygun |
| DESC_0..7 | FD00+i*8 | Uygun |
| Diagnostic snapshot | FF00+slot*4 | Uygun |
| ERROR_STATUS | — | Okunduğunda temizlendiği (`READ_CLEAR`) için uygun değil |
| DIAG_CONTROL | — | WO olduğu için uygun değil |

Bu telemetry kaynak adresleri varsayılan profilin native adreslerinden türetilir; özelleştirilmiş katalogda etkin model adresleri geçerlidir.

## Hata, ret, timeout ve toparlanma

Telemetry hataları dört nedene ayrılır:

| Neden | Anlam |
|---|---|
| CFG_OVER_BUDGET | Yapılandırma geçerlidir ancak seçili statik zamanlama sınırına sığmaz. |
| MISSED | Seçilmiş, geçerli, boş olmayan ve hazırlanmış bir telemetry fırsatı JOB_FIRE olmadan kapanmıştır. Fırsatı, `start_deadline` dahil kabul denetiminin (admission: Scheduler'ın işi Engine'e teklif etmeden önce o anki koşullarla yaptığı denetim) sınırları kapatır; JOB_FIRE, işin Engine'e kabul anıdır. |
| TIMEOUT | Kabul edilmiş bir telemetry işinin yürütme deadline'ı veya aynı paketin fiziksel gönderim deadline'ı ihlal edilmiştir. |
| SOURCE_ERROR | Aktif kaynak erişimi veya Engine erişimi başarısız olmuştur; yalnız aynı fırsat veya session için daha önce başka terminal sebebi kaydedilmemişse sayılır. |

Sayma kuralları:

- Seçilmeden kapanan bir fırsat diagnostic üretmeden atlanır ve MISSED olarak sayılmaz.
- Başarılı bir live profil, telemetry sayaçlarında sayılmaz.
- Her fırsat ve session için yalnız ilk terminal sebebi bir kez bir oluşum olarak sayılır; beklenen her clock'ta yeniden sayılmaz. Session, kabul edilmiş telemetry işinin Engine START'ından SESSION_DONE veya SESSION_ERROR'a kadarki yürütmesidir.
- TIMEOUT sonrasında aynı fırsat veya session'a ait kaynak veya Engine hataları ve aynı işin kalan borçlarının gerçek handshake ve terminallerle kapatılması (cleanup) ek SOURCE_ERROR, INTERNAL_FAULT veya ikinci TIMEOUT sayımı üretmez.
- JOB_DONE sonrasında aynı paketin fiziksel gönderim (wire) deadline'ı ihlal edilirse ve daha önce terminal sebebi kaydedilmemişse tek TIMEOUT sayılır; bu durumda JOB_CANCEL üretilmez. Aynı işin yürütme ve fiziksel gönderim deadline ihlalleri ikinci TIMEOUT üretmez.

## Garanti sınırları ve içerik kaynakları

| Register veya değer | Yayın kuralı |
|---|---|
| PROTOCOL_VERSION | Sayısal sürüm değeri bir yayın girdisidir. |
| 1.0.0 | 1.0.0 sürümünün eski bağlaması, yeni 00/00 REG kuralı (REGION00 ve ALIAS00) ile sessizce eşdeğer sayılmaz. |
| 0.0.0 | Demo sürümü olabilir; production sürümü değildir. |

Register haritası, build kimliğini kanıtlamaz. Bu nedenle JSON ve [ICD](icd_content_spec.md) doğru firmware paketiyle birlikte dağıtılır.

0338, 034C ve 0364 slot'larının anlamı değişmiştir. Bu yüzden bu slot'lar, eski protokol revizyonu veya tablo revizyonuyla aynıymış gibi yayımlanmaz. Diğer adresler kaymaz; 0354'teki `TX_REVERSE_MAP_ERROR_COUNT` yerinde korunur.
