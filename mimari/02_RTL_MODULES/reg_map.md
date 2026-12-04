# REG_MAP — Cell, shadow/live ve diagnostic uygulaması

REG_MAP register cell'lerini ve MODE ile descriptor tablosunun shadow ve LIVE kopyalarını tutar. SET_REG akışını (`i_SET_REG_*`) doğrulayıp uygular; Engine'in native REG okumalarını (`i_RD_REQ_VALID`, `o_RD_DATA`, `o_RD_ERROR_P`) ve Telemetry'nin indexed descriptor isteklerini (`i_DESC_REQ_VALID`) yanıtlar. Bekleyen shadow değişikliklerini `i_MODE_COMMIT_ALLOWED` ve `i_DESC_COMMIT_ALLOWED` izinleriyle LIVE'a yayınlar, etkin modu `o_WINDOWED_MODE` ile verir ve yerel olaylar ile `i_DIAG_EVENT_P` olaylarını diagnostic sayaçlarında ve `ERROR_STATUS`'ta toplar.

## Amaç ve sistem konumu

REG_MAP wire biçimini ve CRC'yi çözmez, host'un sembolik alias'larını çözmez ve Scheduler deadline hesabı yapmaz.

Native adres, REG penceresi içindeki adrestir: SOURCE−0xFC00, yani 1 KiB REG penceresinde alt 10 bit. Native okuma, Engine'in REG_MAP'e doğrudan verdiği okuma isteğidir.

Cell, field, adres ve semantik tanımları `REG_ADDRESS_MAP_PKG`'den alınır. [Generator](../01_GENERATOR/communication_artifact_generator.md), [register kullanıcı sözleşmesi](../03_PROTOCOL_ICD/register_interface_spec.md), [Telemetry](telemetry_module.md) ve [Scheduler](scheduler.md) aynı üretilmiş cell ve field tanımlarını kullanır.

## Yapılandırma ve entity arayüzü

```vhdl
entity REG_MAP is
    generic (
        G_MAX_SET_LENGTH_BYTES  : positive := 512;
        G_MAX_READ_LENGTH_BYTES : positive := 512;
        G_SET_TEMP_RAM_STYLE     : string   := "auto"
    );
    port (
        i_CLK   : in std_logic;
        i_RST_N : in std_logic;

        -- RX_TRANSACTION_DISPATCHER -> REG_MAP SET_REG target
        i_SET_REG_META_VALID    : in  std_logic;
        o_SET_REG_META_READY    : out std_logic;
        i_SET_REG_INTERNAL_ADDR : in  std_logic_vector(15 downto 0);
        i_SET_REG_SERVICE_SIZE  : in  std_logic_vector(15 downto 0);

        i_SET_REG_DATA_VALID : in  std_logic;
        o_SET_REG_DATA_READY : out std_logic;
        i_SET_REG_DATA       : in  std_logic_vector(7 downto 0);
        i_SET_REG_DATA_LAST  : in  std_logic;

        -- Transaction Engine -> REG_MAP read backend
        i_RD_REQ_VALID       : in  std_logic;
        o_RD_REQ_READY       : out std_logic;
        i_RD_CONTEXT         : in  t_reg_read_context;
        i_RD_INTERNAL_ADDR   : in  std_logic_vector(15 downto 0);
        i_RD_LENGTH          : in  std_logic_vector(15 downto 0);

        o_RD_DATA_VALID : out std_logic;
        i_RD_DATA_READY : in  std_logic;
        o_RD_DATA       : out std_logic_vector(7 downto 0);
        o_RD_DATA_LAST  : out std_logic;
        o_RD_ERROR_P    : out std_logic;

        -- Scheduler commit permissions
        i_MODE_COMMIT_ALLOWED : in std_logic;
        i_DESC_COMMIT_ALLOWED : in std_logic;

        -- Telemetry Module indexed live-descriptor port
        i_DESC_REQ_VALID : in  std_logic;
        o_DESC_REQ_READY : out std_logic;
        i_DESC_REQ_INDEX : in  t_telemetry_descriptor_index;

        o_DESC_RSP_VALID            : out std_logic;
        i_DESC_RSP_READY            : in  std_logic;
        o_DESC_ENABLE               : out std_logic;
        o_DESC_SOURCE_INTERNAL_ADDR : out std_logic_vector(15 downto 0);
        o_DESC_LENGTH               : out std_logic_vector(15 downto 0);


        -- External diagnostic event pulses
        i_DIAG_EVENT_P : in t_diag_event_vector;

        -- Always-present live mode output
        o_WINDOWED_MODE : out std_logic
    );
end entity REG_MAP;
```

| Generic | Bağlama ve kısıt |
|---|---|
| `G_MAX_SET_LENGTH_BYTES` | Üretilmiş SET servis limitine bağlanır (default 512); bağımsız production yapılandırması değildir. |
| `G_MAX_READ_LENGTH_BYTES` | Üretilmiş okuma servis limitine bağlanır (default 512); bağımsız production yapılandırması değildir. |
| `G_SET_TEMP_RAM_STYLE` | SET geçici RAM'i için `ram_style` tercihidir. Yalnız "auto", "block" ve "distributed" geçerlidir. [PSB G_RAM_STYLE](packet_staging_buffer.md#yapılandırma-ve-entity-arayüzü) ve [RX Controller FIFO belleği](rx_controller.md#fifo-belleği-pointer-ve-count) ile aynı biçimi kullanır. Başka bir string, statik elaboration assertion'ıyla severity failure üretir. |

| Tip veya değer | Sözleşme |
|---|---|
| `t_reg_read_context` | Okuma context'i: okumanın `HOST` mu `INTERNAL_TELEMETRY` mi olduğunu belirtir. |
| `INTERNAL_TELEMETRY` | Yalnız yan etkisiz okunabilir cell'leri okur ve okuma ile temizleme yapmaz. |
| `o_WINDOWED_MODE` | LIVE MODE [kapalı enum'undan](#cell-kataloğu-ve-veri-biçimleri) türetilen tek bitlik etkin mod çıkışıdır: `'1'` ⇔ LIVE MODE=0 (WINDOWED), `'0'` ⇔ LIVE MODE=1 (FREE). MODE bit0'ın ham kopyası değildir. Reset sonrasındaki değeri, LIVE MODE'un [generated WINDOWED reseti](#modül-geneli-reset) sonucudur; ayrı literal tanımlanmaz. Tüketicilerdeki `i_WINDOWED_MODE` kutbu yalnız bu satırda tanımlıdır. |

## Cell kataloğu ve veri biçimleri

| Cell niteliği | Tanım |
|---|---|
| Taşınan nitelikler | `address`, `size`, `host_access`, okuma ve yazma biçimi (shape), okuma ve yazma etkisi (effect), `commit_domain` |
| Concrete V1 biçimi | Bütün cell'ler `FULL_CELL_ONLY`'dir; production yapılandırması kısmi erişim açmaz. |
| Okunabilir | `RO`, `RW` |
| Yazılabilir | `RW`, `WO` |

Host isteğinin statik span kontrolünü RX Parser yapar. REG_MAP normal host yolunda bu kontrolü ("generic admission taraması") tekrarlamaz; aynı tabloyla yalnız veri ve etki çözümlemesi (decode) yapar.

| Cell veya register | Native aralık | Davranış |
|---|---|---|
| MODE | 0000..0003 | 32-bit kapalı enum: 0=WINDOWED, 1=FREE. Diğer değerler `REG_SET_SEMANTIC_REJECT` ile reddedilir; üst bitler maskelenerek örneğin 2, 0'a çevrilmez. Geçerli bir SET shadow MODE'u ve pending'i günceller. GET ve telemetry etkin LIVE değeri okur. |
| DIAG_CONTROL | 0004..0007 | bit0 `SNAPSHOT_CLEAR`'dır; üst 31 bit yazmada yok sayılır. Başarılı SET transaction'ının sonunda bit0=1 bir iç komut pulse'ı üretir; bit0=0 yasal bir etkisiz yazmadır. Kalıcı command=1 saklanmaz. Bu yan etkili cell başka bir cell ile aynı SET transaction'ında birleştirilmez. |
| PROTOCOL_VERSION | 0008..000B | 0008 adresindeki `RO` sabittir; tek sürüm girdisinden türetilir. Yeni protokolün sayısal sürümü belirlenmeden eski production değeri 01000000 otomatik olarak korunmaz. |
| DESC_0..7 | 0100..013F | Sekiz descriptor slotu; her slotun shadow ve LIVE kopyası vardır. Kalıcı SHADOW veya LIVE `total_length` ya da `enabled_count` önbelleği ve bunlar için çıkış portu yoktur. Candidate doğrulamasındaki toplam geçici olarak hesaplanabilir, canlı metadata olarak saklanmaz. |
| ERROR_STATUS | 0200..0203 | Sticky OR'dur: set olan bir bit temizleme dışında kendiliğinden düşmez. |
| 26 diagnostic snapshot slotu | 0300..0367 | `SNAPSHOT_CLEAR` komutuyla LIVE sayaçlardan kopyalanan sayaç alanıdır. GET ve telemetry okumaları yan etkisizdir. |
| Reserved-zero diagnostic cell | 031C..031F | Sıfır okunan ayrılmış cell'dir. |

Tanımlanmamış byte'lar hole'dur (boşluk).

| Diğer register veya durum | Davranış |
|---|---|
| W1C | Yeni bir cell W1C olarak tanımlanırsa full-cell, tek cell ve `WRITE_MASK` kuralları uygulanır. Mevcut kataloğa W1C register eklenmez. |
| LIVE diagnostic sayaçları | unsigned32 doyumludur (saturating): FFFFFFFF değerine ulaşınca orada kalır. |

| 8-byte descriptor alanı | Byte yerleşimi | 64-bit sayısal karşılığı |
|---|---|---|
| ENABLE | byte0 bit0 | bit56 |
| SOURCE | byte2/3 | [47:32] |
| LENGTH | byte4/5 | [31:16] |
| Reserved | byte0'ın kalan bitleri, byte1, byte6/7 | Geri okumada sıfırdır; SET'te yok sayılır. |

## SET alımı ve candidate uygulama

Candidate, SET_REG akışı tamamen alınıp içerik doğrulandıktan sonra hazırlanan ve shadow tabloya henüz uygulanmamış aday değer kümesidir. Geçerliyse atomik olarak shadow ve pending'e uygulanır, geçersizse bütünüyle reddedilir.

1. `META_FIRE` (metadata handshake'i) başlangıç adresini ve uzunluğu kaydeder ve geçici belleğin sahipliğini başlatır. Metadata kabul edilmeden payload alınmaz.
2. Payload yalnız `DATA_VALID` AND `DATA_READY` olan clock kenarlarında geçici RAM'e yazılır. Alınan byte sayısı bildirilen uzunluğa eşit olmalı ve `DATA_LAST` tam son byte'ta gelmelidir. Alım sırasında shadow ve LIVE güncellenmez, komut pulse'ı üretilmez.
3. İçerik yalnız akış geçerli olarak tamamlandığında doğrulanır ve candidate hazırlanır.
4. Yerel alım, doğrulama ve uygulama tamamlanınca `META_READY` yeniden 1 olur. Semantic ve descriptor retleri atomiktir. Dispatcher'a SET ACK veya sonuç portu yoktur.

| SET kapasitesi | Sözleşme |
|---|---|
| `SERVICE_SIZE` üst sınırı | `G_MAX_SET_LENGTH_BYTES`'tır; production'da `C_MAX_SERVICE_SIZE_SET_REG`'e eşittir. Normal host yolunda bu sınırı Parser'ın servis tavanı sağlar. |
| Geçici bellek | Desteklenen sınıra kadar bildirilen her payload'ı tutmalıdır. Desteklenen sınır `G_MAX_SET_LENGTH_BYTES`'tır (production'da `C_MAX_SERVICE_SIZE_SET_REG`; `SERVICE_SIZE` üst sınırı satırı). Tam derinlik veya uygulama biçimi dayatılmaz. [COMM_ENGINE_CONFIG_PKG](ortak_rtl_package_sozlesmesi.md#comm_engine_config_pkg-ve-scheduler-profil-bağları) bu bellek için yalnız style sabitinin (`C_REG_SET_TEMP_RAM_STYLE`) sahibidir. |
| Sınır üstü | Desteklenen kapsam dışıdır. Ek bir çalışma zamanı kontrolü veya SET-stream fault tetikleyicisi tanımlanmaz. |

Descriptor candidate'ı, shadow tabloda yazılan slotları yeni full-cell değerlerle değiştirir ve yazılmayan slotları korur. Disabled bir slotun `SOURCE` ve `LENGTH` alanları saklanabilir.

| Enabled descriptor denetimi | Koşul |
|---|---|
| Genel | `LENGTH` pozitif ve native işlem kapasitesine uygun olmalıdır. Pozitif `LENGTH` ihlali, `REG_WRITE_REJECT` grubunda descriptor geçersizliğidir. |
| RAM sınıfı | `SOURCE` < FC00 karşılaştırması yalnız türü seçer. `SOURCE` ve `LENGTH` 8-byte hizalı olmalıdır. Bütün span `C_RAM_MAP`'teki tek bir kaydın (region/alias çifti, yani tek alias block) içinde olmalıdır; alias veya region sınırını aşamaz; toplam RAM kapasitesine sığmak yeterli değildir. |
| REG sınıfı | native_addr = `SOURCE` − FC00 olur; genişletilmiş bitiş (widened end) <= 0400 olmalıdır. Kapsanan bütün cell'ler tam, okunabilir ve `READ_NORMAL` olmalıdır. Hole, `WO` veya `READ_CLEAR` kaynağı reddedilir. |
| REG native kapasitesi | `LENGTH`, `G_MAX_READ_LENGTH_BYTES` (= `C_MAX_SERVICE_SIZE_GET_REG`) değerini aşamaz ([communication kapasite kısıtları](communication.md#kapasite-ve-boyutlandırma), [ortak RTL package kapasite sınırları](ortak_rtl_package_sozlesmesi.md#tutarlılık-ve-kapasite-sınırları)). Disabled slota uygulanmaz. İhlal, `REG_WRITE_REJECT` grubunda descriptor geçersizliğidir. |
| Kaynak paylaşımı | Aynı kaynağı seçmek veya span'lerin çakışması tek başına hata değildir. |
| Toplam | Bütün enabled `LENGTH`'ler en az 19-bit genişlikle veya güvenli bir toplama öncesi taşma kontrolüyle toplanır. Toplam `C_MAX_TELEMETRY_PAYLOAD_BYTES` sınırını aşamaz. |

Önce her enabled descriptor tek başına denetlenir, ardından Toplam denetimi uygulanır.

| Candidate sonucu | Uygulama ve diagnostic |
|---|---|
| En az bir enabled descriptor tek başına geçersiz | Transaction atomik reddedilir; eski shadow ve LIVE korunur. Toplam da sınırı aşsa yalnız slot16 bir kez sayılır. |
| Bütün enabled descriptor'lar tek başına geçerli, toplam sınırı aşılmış | Transaction atomik reddedilir; eski shadow ve LIVE korunur. Yalnız slot17 bir kez sayılır. |
| Bütünüyle geçerli | Shadow tablo atomik güncellenir ve pending=1 olur. |

slot15, slot16 ve slot17, 26 elemanlı diagnostic olay vektöründeki sayaç konumlarıdır. Candidate'ı sonlandıran ilk sebep bir kez üretilir. 19-bit veya güvenli toplama öncesi kontrol yalnız aritmetik yöntemdir: hangi diagnostic'in sayılacağı tarama sırasına veya toplamın sınırı ilk aştığı slota bırakılmaz.

Standart 64-byte tablo SET'i bütün profili tek candidate olarak değiştirir. Ayrı SET transaction'ları tek atomik host işlemi oluşturmaz.

Semantic ret eski shadow ve LIVE değerlerini korur; yalnız ilgili diagnostic değişir. REG_MAP, Dispatcher'dan doğrudan aldığı SET_REG akışını anlamsal nedenle reddettiğinde slot15'te, descriptor nedeniyle reddettiğinde candidate sonuç tablosuna göre slot16 veya slot17'de sayım yapar.

### SET-stream fault

SET akışında erken veya geç LAST ya da bildirilen uzunluk uyuşmazlığı, normal parser zincirinde oluşmaması gereken bir iç invariant ihlalidir. Bu durumda doğrulama, candidate hazırlığı ve normal `META_READY` açılışı yapılmaz.

| Etki | Davranış |
|---|---|
| Kabul | Hata kenarından sonra `o_SET_REG_DATA_READY`=0 ve `o_SET_REG_META_READY`=0 ortak resete kadar tutulur; sonraki metadata ve payload kabul edilmez. |
| Transaction uygulaması | Başarısız transaction candidate, shadow, pending, LIVE ve komut uygulamaz. |
| Geçici bellek sahipliği | Yalnız ortak resetle temizlenir. |
| Kabul edilmiş aktarım | Hata kenarındaki gerçek `DATA_FIRE` ve kabul edilmiş LAST geri alınmaz. |
| Diagnostic | REG_MAP INTERNAL_FAULT kaydeder ve slot24'te sayar. Yerel "Invariant → INTERNAL_FAULT" kuralı yalnız SET akışı için geçerlidir. |
| Kapanış | Boşaltma (drain), ACK veya sonuç, timeout ya da sonlu bir fault kapanışı yoktur. Normal servisteki SET_REG süre sınırı bu yol için sonlu kapanış vaat etmez. |
| Bağımsız yollar | Native okuma ve diagnostic yolları ile önceden bekleyen işlemler kilitlenmez. Normal semantic ve descriptor retleri ile native okuma hataları bu fault istisnasına girmez. |

## Shadow'dan LIVE'a commit

Commit, tamamlanmış ve bekleyen (pending) shadow değişikliğinin LIVE değere yayınlanmasıdır. MODE ve DESCRIPTOR domain'lerinin ayrı pending ve izin durumları vardır.

`COMMIT_ALLOWED` erişimi kilitlemez: izin 0 iken LIVE değişmeden tutulur, shadow alımı ve diagnostic olaylar sürer. Telemetry hazırlığı ve yürütme oturumu sırasında da shadow yazması kabul edilebilir; LIVE tabloyu `i_DESC_COMMIT_ALLOWED`=0 korur. Telemetry'nin descriptor tablosunu dondurması bütün register'lara global bir kilit eklemez.

Commit için ilgili SET'in doğrulaması ve geçici uygulaması tamamlanmış, candidate tutarlı ve ilgili izin 1 olmalı; okuma ve descriptor yanıtlarının tutma sözleşmesi korunmalıdır.

Aynı kenarda kabul edilen okuma veya descriptor isteği, ilgili LIVE commit'ten önceliklidir ve kenar öncesi canlı değerin kopyasını alır.

Descriptor yayını sekiz slotu tek generation ve tek mantıksal commit ile değiştirir; başarıda pending temizlenir. Etkin MODE izin verilen yerel güvenli noktada değişir. Commit zamanı [Scheduler MODE commit izni ve settle kuralına](scheduler.md#descriptor-ve-mode-commit-izinleri) bağlıdır: izin F kenarında değişirse REG_MAP onu F+1'de örnekler.

## Native okuma yaşam döngüsü

`RD_REQ_FIRE` (istek handshake'i) özgün adresi, uzunluğu ve context'i kaydeder. İstenen span, canlı değerlerden veya diagnostic snapshot bankından tutarlı bir transaction snapshot'ına alınır; bütün byte'lar bu kopyadan çıkar. Diagnostic snapshot bankından alınan kopyanın aynı kenardaki SNAPSHOT_CLEAR karşısındaki bank kuşağını [Diagnostic olaylar ve snapshot-clear](#diagnostic-olaylar-ve-snapshot-clear) belirler. Shadow okunmaz.

Terminal, okumayı bitiren son olaydır:

| Terminal | Koşul ve davranış |
|---|---|
| Native başarı | Hata kaydı olmayan ve aynı kenarda hata oluşmayan okumada son `DATA_VALID` AND `DATA_READY` AND `DATA_LAST` handshake'i başarı terminalidir. |
| Hata | [Native okuma invariant hatasında](#native-okuma-hataları) `o_RD_ERROR_P` native hata terminalidir. Teklif, VALID ile sunulmuş ama henüz READY ile kabul edilmemiş aktarımdır. Hatadan önce görünür olan ve stall'da bekleyen DATA veya PAYLOAD teklifi ile context'i, [Engine korunan teklif kuralına](comm_transaction_engine.md#korunan-teklif-ve-aynı-kenardaki-çakışmalar) göre ortak kabule kadar korunur. Hatayla aynı kenarda veya sonra gelen kabul, son byte olsa bile ikinci ya da başarılı native terminal sayılmaz ve temizleme üretmez. |

Ayrı bir DONE sinyali yoktur. Önceki isteğin veri veya hata terminali gelmeden ya da eski teklif ve context borcu kapanmadan yeni okuma isteği kabul edilmez. Borç, sunulmuş bir aktarımın kendi gerçek handshake'i veya terminali gelene kadar açık kalan kapatma yükümlülüğüdür. Hata terminali, açık teklifin yeni bir istek tarafından ezilmesine izin vermez.

### ERROR_STATUS okuma ile temizleme

ERROR_STATUS istek kabulünde snapshot'a alınır. Temizleme yalnız başarılı native terminalde uygulanır, UART teslimi beklenmez. Engine byte'ları atsa bile native başarı terminali temizleme üretebilir; temizleme host'a teslim onayı değildir.

| Okuma durumu | İşlev |
|---|---|
| `post_snapshot_events` | Aktif okuma boyunca olay maskesini biriktirir. İstek kenarında snapshot kenar öncesi status'tur; o kenardaki yeni olaylar da maskeye girer. Yeni 0→1 ve tekrar 1→1 olaylarını korur. |

Temizleme denklemi:

```text
returned_data = captured_status_snapshot
next_status = post_snapshot_events
              OR current_edge_events
```

### Native okuma hataları

`HOST` ve `INTERNAL_TELEMETRY` context'lerinde REG_MAP, veri ve etki çözümlemesi sırasında şu ihlalleri saptar:

- hole veya `WO` cell,
- kısmi cell,
- 1 KiB pencere dışına taşan bitiş (widened end > 0400),
- `LENGTH` > `G_MAX_READ_LENGTH_BYTES`,
- yalnız `INTERNAL_TELEMETRY` için: `READ_CLEAR` isteği.

Her iki context'te native hata terminali ve korunan teklif kuralları uygulanır ve simulation assertion tetiklenir. Adres kırpılmaz ve yeni normal veri üretimi durur. `o_RD_ERROR_P`, `Writer` modülünün `MESSAGE_ERROR_P` sinyali değildir.

| Hata | Diagnostic sahipliği |
|---|---|
| `o_RD_ERROR_P` ile Engine'e bildirilen sebep | REG_MAP yerel slot24 sayımı üretmez. |
| Host native okuma hatası | Sahip Engine ve Scheduler zinciridir: Engine `o_INTERNAL_FAULT_P` → [communication aggregate](communication.md#slot24-birleşimi-ve-sayım-politikası) → slot24. |
| Aktif telemetry native okuma hatası | Scheduler SOURCE_ERROR → slot14; [Engine fault semantiği](communication.md#engine-sınırı) uygulanır. |

## Indexed descriptor erişimi

Telemetry'nin PREPARE taraması ve yürütme taraması aynı portu kullanır; port aynı anda en çok bir tamamlanmamış index isteği kabul eder. `REQ_FIRE` istenen canlı slotun değerini kaydeder; `RSP_FIRE` isteğin borcunu kapatır. Registered `o_DESC_RSP_VALID`, `o_DESC_ENABLE`, `o_DESC_SOURCE_INTERNAL_ADDR` ve `o_DESC_LENGTH`, `i_DESC_RSP_READY` gelene kadar sabit tutulur.

`i_DESC_REQ_INDEX` aralığı 0..7'dir; aralık dışı doğrudan stimulus invariant ihlalidir.

## Diagnostic olaylar ve snapshot-clear

Yerel semantic olaylar ve `i_DIAG_EVENT_P` dış olayları canonical 26-slot olay vektöründe birleştirilir. Yerel bir olay dışarı çıkarılıp REG_MAP'e geri döndürülmez.

| Diagnostic tanımı | Kural |
|---|---|
| Slot7 | Ayrılmıştır; olay değeri 0'dır. |
| Olay → slot → ERROR_STATUS | Bağlantılar üretilmiş tanımdan alınır. |
| `SNAPSHOT_CLEAR` | Bütün snapshot bankı kenar öncesi LIVE değerleri alır ve LIVE sıfırlanır. Aynı kenardaki bir olay, yeni dönemin değerini 1 yapar. Diagnostic snapshot sayaçlarını hedefleyen bir native okuma isteği SNAPSHOT_CLEAR ile aynı clock kenarında kabul edilirse (`RD_REQ_FIRE`), okuma için o kenarda kenar öncesi LIVE değerlerle oluşan yeni snapshot bankı kuşağı seçilir. Aynı kenar kuralı yalnız `RD_REQ_FIRE`'da alınacak kuşağı belirler; bütün byte'lar [Native okuma yaşam döngüsü](#native-okuma-yaşam-döngüsü) uyarınca bu kabulde alınan zorunlu transaction snapshot'ından çıkar. Sonraki SNAPSHOT_CLEAR bankı yenilese de kabul edilmiş yanıtın seçilmiş kuşağı, tutulan teklifi ve kalan byte'ları değişmez. Bu aynı kenar seçimi, mevcut zorunlu transaction snapshot'ının ötesinde ek kopya, depolama veya buffer gerektirmez; fiziksel gerçekleştirme biçimini belirlemez. Kural `REG_READ_HOST` ve `REG_READ_INTERNAL_TELEMETRY` context'leri için aynıdır. |

Aynı kenardaki farklı olaylar ilgili ERROR_STATUS bitlerini birlikte set eder. Diagnostic snapshot-clear ile ERROR_STATUS okuma ile temizleme birbirini etkilemez.

## RTL organizasyonu ve yasaklanan uygulamalar

SET alımı ve doğrulama, LIVE commit, native okuma, indexed descriptor yanıtı ve diagnostic depolama ayrı clocked process'lerde olabilir. Her register'ın tek sahibi olmalıdır. Aynı kenardaki güncelleme, temizleme ve olay öncelikleri tek bir sonraki değer kararıyla uygulanır.

- Adres, field ve diagnostic indeks literal'leri RTL içinde yeniden yazılmaz.
- Paralel sekiz descriptor okuma, ayrı enable-mask portu ve tam tablonun yerel kopyası eklenmez. Bu yasak, [native okuma yaşam döngüsündeki](#native-okuma-yaşam-döngüsü) zorunlu transaction snapshot'ına uygulanmaz; istenen span'in snapshot'a alınması ve bütün byte'ların bu kopyadan çıkması korunur ve bunun için yeni depolama, buffer veya port tanımlanmaz.
- Sentezlenebilir shared variable ve aynı belleği süren iki process kullanılmaz.
- Mevcut diagnostic olay akışı ve entity imzası korunur.

## Modül geneli reset

| Resetlenen durum | Reset değeri veya işlemi |
|---|---|
| MODE shadow ve LIVE | Bütün desteklenen profillerde WINDOWED. Değer doğrulanmış generated reset modelinden, [ortak package sahipliğine](ortak_rtl_package_sozlesmesi.md#reg_map_pkg-ve-comm_engine_pkg) göre tüketilir. |
| Descriptor shadow ve LIVE | Bütün desteklenen profillerde tamamı sıfır. Değerler aynı doğrulanmış generated reset modelinden tüketilir. |
| LIVE diagnostic sayaçları, SNAPSHOT bankı, ERROR_STATUS | Sıfır |
| Pending, SET geçici bellek sahipliği, okuma snapshot'ı, descriptor yanıt geçerliliği | Temizlenir |
| PROTOCOL_VERSION | Resetle değişen bir sayaç değil, sabittir. |
| `o_SET_REG_META_READY`, `o_SET_REG_DATA_READY` | Reset sırasında aktarım gerçekleşmez ([handshake kuralı](../00_GENEL_MIMARI/veri_akisi_ve_modul_iliskileri.md#handshake-kuralları-ve-iç-paket-biçimleri)). Reset bırakıldıktan sonra ilk metadata kabulü `META_VALID` ve `META_READY` handshake'iyle olur; metadata kabul edilmeden payload alınmaz ([SET alımı](#set-alımı-ve-candidate-uygulama)). READY ilk normal cycle'da açılmayabilir; üretici VALID/READY handshake'iyle bekler ([communication](communication.md#modül-geneli-reset-ve-fallback)). Ortak reset, [SET-stream fault](#set-stream-fault) kilidini (iki READY=0) sona erdirir. |

## Zamanlama ve fiziksel kısıtlar

| Aktarım | Sözleşme |
|---|---|
| Native okuma hazırlığı | Gecikme, sonlu timing profilinde üstten sınırlandırılır. |
| Native okuma akışı | Byte'lar artan adres sırasında ve big-endian verilir. Hazırlıktan sonra 1 byte/clock üretim hedeflenir. |
| Backpressure | `DATA_VALID`, `DATA` ve `LAST` kararlı tutulur. |

## Doğrulama

| Doğrulama | Kapsam |
|---|---|
| Ortak reset ve generated başlangıç | Özelleştirilmiş desteklenen kataloglar dahil, çalışma zamanında legal MODE=FREE ve enabled descriptor yazmalarıyla shadow/LIVE değerleri değiştirilir; pending ve geçici sahiplik durumları da oluşturulur. Ortak resetin her iki kopyayı [doğrulanmış generated WINDOWED ve sıfır reset değerlerine](#modül-geneli-reset) döndürdüğü, pending ve geçici sahiplikleri temizlediği doğrulanır. Runtime FREE ve legal sıfır dışı descriptor yazmalarının kabulü pozitif regresyon olarak korunur. Generator'ın reset girdisi reddi bu RTL reset testinin yerine geçmez. Reset sonrasında ve her iki legal LIVE MODE değerinde `o_WINDOWED_MODE`'un [kodlama satırına](#yapılandırma-ve-entity-arayüzü) uyduğu, commit izni 0 iken bekleyen shadow MODE değişikliğinin çıkışı değiştirmediği de gözlenir. |
| SET-stream fault | Erken LAST, geç LAST ve bildirilen uzunluk uyuşmazlığı enjekte edilerek [fault davranışı](#set-stream-fault) denetlenir; transaction uygulaması ve geçici bellek sahipliği kuralları ayrı ayrı doğrulanır. |
| Normal SET ve `WRITE_MASK` | Normal başarı ve semantic ret senaryoları korunur. İçeriği yorumlanmayan yazılabilir cell destekleniyorsa üretilmiş `WRITE_MASK` kullanımı, düşük ve yüksek bitleri ayıran yasal full-cell değerlerle sınanır. Etkinin yalnız tamamlanmış geçerli akış ve normal candidate kabulünden sonra oluştuğu doğrulanır. Sonuç mevcut `write_effect` semantiğine göre değerlendirilir; `WO` için geri okuma zorunluluğu çıkarılmaz. [Generator Field modeli](../01_GENERATOR/communication_artifact_generator.md#field-modeli) ve [maske kabul kontrolleri](../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri) esas alınır. Concrete MODE kapalı enum ve ayrılmış alanların yazmada yok sayılması regresyonları korunur. |
| SET kapasitesi ve normal süre | [Desteklenen `SERVICE_SIZE` kapsamında](#set-alımı-ve-candidate-uygulama) bellek yeterliliği semantic kabul garantisi değildir. Production'daki garantili 64-byte işlemin sonlu süre sınırı, profil varsayımları altında metadata ve payload alımının başlangıcından normal doğrulama ve uygulamanın tamamlanmasına kadar RTL'den ölçülür ve [Scheduler R_exec girdisine](scheduler.md#dinamik-admission) izlenir. Üretim profilinde tahmini süre atanmaz, fonksiyon profilinde [zamanlama profili kuralı](scheduler.md#yapılandırma-ve-entity-arayüzü) uygulanır; sınır yalnız payload taşımasından veya native okuma temposundan çıkarılmaz. Reset bekleyen SET-stream fault testleri ayrı tutulur. |
| Descriptor diagnostic önceliği | Candidate sonuç tablosundaki iki ret durumu sınanır; slot16 ve slot17 sayımları ve eski shadow ile LIVE'ın korunması doğrulanır. |
| Yerel diagnostic sahipliği | Yerel INTERNAL_FAULT ve slot24 sahipliği ile yerel olayın REG_MAP'e geri döndürülmemesi denetlenir. |
| Native hata ile Engine ve `Writer` birleşimi | `HOST` ve `INTERNAL_TELEMETRY` için [Engine REG hata-stall byte ve READY matrisi](comm_transaction_engine.md#doğrulama) uygulanır. Mevcut arayüzlerle TB ve simulation monitor'ları [korunan teklifin](comm_transaction_engine.md#korunan-teklif-ve-aynı-kenardaki-çakışmalar) `DATA_VALID`, `DATA`, `LAST` ve context kararlılığını, ortak kabule kadar korunmasını, tek ortak kabulünü, hata kaydının kaybolmamasını, [native terminal kurallarını](#native-okuma-yaşam-döngüsü) ve REG_MAP'in yerel slot24 sayımı üretmemesini denetler. Hatadan önce teklif bulunmayan izler de sınanır. Desteklenen hata ile teklif çakışması ihlal sayılmaz; doğrudan yasa dışı native stimulus ayrı bir sınır invariant ihlalidir ve [native okuma hata davranışına](#native-okuma-hataları) tabidir. |
| Başarılı `READ_CLEAR` | Engine byte'ları atsa bile temizlemenin oluşması ve snapshot sonrasındaki yeni ve tekrar olayların korunması ayrı pozitif regresyonlarla sınanır. |
| Snapshot-clear ile aynı kenardaki okuma | Diagnostic snapshot sayaçlarını (varsayılan profilde 0300..0367) hedefleyen native okuma, `HOST` ve `INTERNAL_TELEMETRY` context'lerinde ayrı ayrı, SNAPSHOT_CLEAR pulse'ıyla aynı kenarda kabul edilir. Dönen bütün byte'ların [Diagnostic olaylar ve snapshot-clear](#diagnostic-olaylar-ve-snapshot-clear) kuralına göre o kenarda kenar öncesi LIVE değerlerden oluşan yeni bank kuşağından geldiği ve eski bank kuşağından byte dönmediği doğrulanır. |
| Sonraki snapshot bankı yenilemesi ve stall | `HOST` ve `INTERNAL_TELEMETRY` context'lerinde diagnostic native okuma ayrı ayrı kabul edilir. Veri teklifi stall'dayken ilk kuşaktan farklı LIVE değerleriyle sonraki SNAPSHOT_CLEAR uygulanır. Stall boyunca `DATA_VALID`, `DATA`, `LAST` ve context kararlılığı; READY açıldığında her byte'ın tek ortak kabulü ve artan byte adres sırası doğrulanır. Tutulan teklif, kalan bütün byte'lar ve önceden kabul edilmiş byte'lar dahil bütün yanıt, ilk `RD_REQ_FIRE`'da seçilen [transaction snapshot'ına](#native-okuma-yaşam-döngüsü) eşit olmalıdır. Okuma normal başarıyla tamamlanmalı ve sonraki native istek güncel bankı görmelidir. Bu yerel native stimulus, production HOST yolunda örtüşmenin erişilebilirliğini kanıtlamaz. |
| Native okuma invariant'ı | [Native okuma hataları](#native-okuma-hataları) listesindeki her ihlal ayrı doğrudan stimulus ile uygulanır; `INTERNAL_TELEMETRY` context'inde hole ve `WO` ayrıca uygulanır. Her koşulda o bölümdeki hata davranışının tamamı ve temizleme uygulanmaması doğrulanır. |
