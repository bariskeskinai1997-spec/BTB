# COMM_TRANSACTION_ENGINE — Native erişim ve mesaj bütünlüğü

COMM_TRANSACTION_ENGINE, Scheduler'dan `i_JOB_VALID` ve `o_JOB_READY` handshake'iyle aldığı tek işi yürütür: `JOB_SET_RAM` PTF byte'larını BRAM access controller üzerinden Algorithm RAM Port-B'ye (`o_ALGO_RAM_EN`, `o_ALGO_RAM_WE`, `o_ALGO_RAM_ADDR`, `o_ALGO_RAM_DIN`) yazar; `JOB_GET_RAM`, `JOB_GET_REG` ve `JOB_TELEMETRY` RAM'den veya REG_MAP'ten native okumayla (`o_REG_RD_REQ_VALID`, `i_REG_RD_DATA`) aldığı byte'ları mesaj yazıcısı (`GENERIC_TX_MESSAGE_WRITER`) üzerinden TX PSB'ye (`o_TX_PSB_WR_VALID`, `o_TX_PSB_WR_LAST`) tek mesaj olarak yazar. Mesaj üreten iş, son byte LAST ile kabul edilip mesaj yazıcısı COMMITTED bildirdiğinde `o_JOB_DONE_P` ile biter; COMMIT teklifinden önce görülen native okuma hatası, mesaj yazıcısı hatası, adres sınırı ihlali veya yalnız aktif telemetry için geçerli `i_JOB_CANCEL_P`, açık handshake'ler gerçek kapanış olaylarıyla kapatıldıktan sonra `o_JOB_ERROR_P` üretir. Sunulmuş COMMIT teklifi iptal nedeniyle geri çekilmez (istisna: mesaj yazıcısının MESSAGE_ERROR iptal sınırı); COMMIT_FIRE'da veya sonra görülen `i_JOB_CANCEL_P` iptal istemez, Engine gerçek COMMITTED'dan sonra `o_JOB_DONE_P` üretir; COMMIT_FIRE ile çakışan veya final `LAST` sırasındaki mesaj yazıcısı fault'u garanti dışıdır ve ortak reset veya harici recovery gerektirir.

## Amaç ve sistem konumu

`SET_REG` bir Engine işi değildir. Bu işlem Dispatcher'dan REG_MAP'e giden doğrudan yolda işlenir.

Engine içinde iki child entity instance edilir: [ALGORITHM_BRAM_ACCESS_CONTROLLER](algorithm_bram_access_controller.md) ve mesaj yazıcısı [`GENERIC_TX_MESSAGE_WRITER`](generic_tx_message_writer.md). Başarı sıralarındaki "child `WRITE` isteği", "child stream" ve "child DONE" ifadeleri yalnız BRAM access controller'ı kasteder; mesaj yazıcısı her yerde ayrıca adıyla anılır. Fiziksel RAM [communication dışındadır](communication.md#algoritma-ram-erişimi-ve-ram-koruması). TX PSB ise `communication` içindeki doğrudan [`u_tx_psb`](communication.md#hiyerarşi-ve-instancelar) instance'ıdır.

Engine şu işleri yapmaz: paket boyutunda payload kopyası tutmak, CRC hesaplamak, UART framing, reverse-map ve zaman bütçesi hesabı. Engine dört kapatma yükümlülüğünü (borcu) ayrı ayrı izler:

- iş; kabul edilmiş telemetry işinin Engine–Telemetry START, SESSION ve sunulmuş veya kabul edilmiş ACCESS alışverişlerinin gerçek kapanışını da kapsar ([İptal ve hata kapanışı](#iptal-ve-hata-kapanışı), [Telemetry oturumu](#telemetry-oturumu)),
- PTF metadata,
- native istek,
- mesaj yazıcısının mesajı.

Native istek, Engine'in kaynağa (REG_MAP veya BRAM controller) o kaynağın kendi adres düzeyinde doğrudan verdiği istektir. Borç, sunulmuş veya kabul edilmiş bir aktarımın kendi gerçek handshake'i ya da terminali gelene kadar açık kalan kapatma yükümlülüğüdür.

## Yapılandırma ve entity arayüzü

Engine şu sözleşmelere uyar: [BRAM access controller](algorithm_bram_access_controller.md), [mesaj yazıcısı](generic_tx_message_writer.md), [Telemetry](telemetry_module.md), [Scheduler](scheduler.md), [ortak package sözleşmesi](ortak_rtl_package_sozlesmesi.md) ve [mesaj yazıcısı COMMIT ile Scheduler CANCEL yarışının kapanış kuralı](communication.md#scheduler-cancel-ile-commit-yarışı).

```vhdl
entity COMM_TRANSACTION_ENGINE is
    port (
        i_CLK   : in std_logic;
        i_RST_N : in std_logic;

        -- Scheduler
        i_JOB_VALID         : in std_logic;
        o_JOB_READY         : out std_logic;
        i_JOB_TYPE          : in t_engine_job_type;
        o_JOB_DONE_P  : out std_logic;
        o_JOB_ERROR_P : out std_logic;
        i_JOB_CANCEL_P : in std_logic; -- yalnız aktif telemetry için iptal isteği

        -- SET_RAM PTF
        i_SET_RAM_META_VALID : in std_logic;
        o_SET_RAM_META_READY : out std_logic;
        i_SET_RAM_ADDR       : in std_logic_vector(15 downto 0);
        i_SET_RAM_LENGTH     : in std_logic_vector(15 downto 0);
        i_SET_RAM_DATA_VALID : in std_logic;
        o_SET_RAM_DATA_READY : out std_logic;
        i_SET_RAM_DATA       : in std_logic_vector(7 downto 0);
        i_SET_RAM_DATA_LAST  : in std_logic;

        -- GET_RAM PTF
        i_GET_RAM_META_VALID : in std_logic;
        o_GET_RAM_META_READY : out std_logic;
        i_GET_RAM_ADDR       : in std_logic_vector(15 downto 0);
        i_GET_RAM_LENGTH     : in std_logic_vector(15 downto 0);

        -- GET_REG PTF
        i_GET_REG_META_VALID : in std_logic;
        o_GET_REG_META_READY : out std_logic;
        i_GET_REG_ADDR       : in std_logic_vector(15 downto 0);
        i_GET_REG_LENGTH     : in std_logic_vector(15 downto 0);

        -- Telemetry sequencer
        o_TELEM_START_VALID   : out std_logic;
        i_TELEM_START_READY   : in std_logic;
        i_TELEM_SESSION_VALID: in std_logic;
        o_TELEM_SESSION_READY: out std_logic;
        i_TELEM_TOTAL_LENGTH : in t_tx_payload_length;
        i_TELEM_ACCESS_VALID : in std_logic;
        o_TELEM_ACCESS_READY : out std_logic;
        i_TELEM_ACCESS_ADDR  : in std_logic_vector(15 downto 0);
        i_TELEM_ACCESS_LENGTH: in std_logic_vector(15 downto 0);
        i_TELEM_ACCESS_LAST  : in std_logic;
        o_TELEM_ACCESS_DONE_P  : out std_logic;
        o_TELEM_ACCESS_ERROR_P : out std_logic;
        o_TELEM_SESSION_DONE_P : out std_logic;
        o_TELEM_SESSION_ERROR_P: out std_logic;

        -- REG_MAP native read
        o_REG_RD_REQ_VALID : out std_logic;
        i_REG_RD_REQ_READY : in std_logic;
        o_REG_RD_CONTEXT   : out t_reg_read_context;
        o_REG_RD_ADDR      : out std_logic_vector(15 downto 0);
        o_REG_RD_LENGTH    : out std_logic_vector(15 downto 0);
        i_REG_RD_DATA_VALID: in std_logic;
        o_REG_RD_DATA_READY: out std_logic;
        i_REG_RD_DATA      : in std_logic_vector(7 downto 0);
        i_REG_RD_DATA_LAST : in std_logic;
        i_REG_RD_ERROR_P   : in std_logic;

        -- Existing Algorithm TDP RAM Port-B; controller aliases, no extra stage
        o_ALGO_RAM_EN   : out std_logic;
        o_ALGO_RAM_WE   : out std_logic;
        o_ALGO_RAM_ADDR : out std_logic_vector(15 downto 0);
        o_ALGO_RAM_DIN  : out std_logic_vector(7 downto 0);
        i_ALGO_RAM_DOUT : in std_logic_vector(7 downto 0);

        -- Existing TX PSB; Writer drives this channel
        o_TX_PSB_WR_VALID : out std_logic;
        i_TX_PSB_WR_READY : in std_logic;
        o_TX_PSB_WR_DATA  : out std_logic_vector(7 downto 0);
        o_TX_PSB_WR_LAST  : out std_logic;
        o_TX_PSB_WR_DROP_P: out std_logic;
        i_TX_PSB_OVERFLOW_ERROR_P : in std_logic;

        -- Diagnostic (bkz. bu belgede `o_INTERNAL_FAULT_P` semantiği)
        o_INTERNAL_FAULT_P : out std_logic
    );
end entity COMM_TRANSACTION_ENGINE;
```

| Giriş | Sözleşme |
|---|---|
| `i_JOB_CANCEL_P` | Scheduler bu girişle kabul edilmiş aktif telemetry işinin iptalini ister. Giriş, kaynak erişiminin tamamlandığını bildirmez. Bu giriş bir host SET veya GET işini kaybettirmek ya da yarım kalmış bir RAM yazmasını başarı saymak için kullanılamaz. |

## Adresler ve telemetry kaynak seçimi

| Alan | Anlamı |
|---|---|
| `JOB_TYPE` | Host işinin backend'ini belirler. |
| RAM adresi | 16-bit fiziksel COMM byte adresi |
| REG adresi | 16-bit native register byte adresi |
| Uzunluk | 16-bit byte sayısı |

Engine adrese region base eklemez. Adresi Algorithm word birimine de çevirmez.

Telemetry kaynak seçimi:

```text
SOURCE < 0xFC00  → RAM, native_addr = SOURCE
SOURCE >= 0xFC00 → REG, native_addr = SOURCE - 0xFC00
```

REG penceresi sabit 1 KiB'tır; geçerli bir adreste native adres, adresin alt 10 bitidir. Bu nedenle hesap karşılaştırma ve sabit bit bağlantısıyla yapılabilir. `INTERNAL_ADDRESS_MAP_PKG` yoktur; ortak sınırlar `COMM_ADDRESS_CONFIG_PKG`'den gelir. Descriptor'ın alias, cell ve okuma etkisi (`read-effect`) uygunluğunu REG_MAP doğrular. Engine bunları yeniden taramaz.

## İş kabulü ve PTF metadata alımı

| Olay | Kabul ve sahiplik |
|---|---|
| `JOB_FIRE = i_JOB_VALID AND o_JOB_READY` | Engine iş türünü ve ilgili PTF kuyruk başının adres ve uzunluk değerlerinin kopyasını alır. PTF'den pop yapılmaz. |
| `PTF_META_FIRE` | Sonraki TAKE fazında ilgili `META_VALID AND META_READY` handshake'iyle oluşur. `JOB_FIRE` ile bu olay arasında başka bir tüketici kuyruk başını değiştiremez. GET ve SET metadata yerleri bu kenarda serbest bırakılır. |

PTF, native ve mesaj yazıcısı teklifleri, yani VALID ile sunulmuş ama henüz READY ile kabul edilmemiş aktarımlar, kabul edilene kadar kararlı tutulur ve geri çekilmez. Kabul edilmiş telemetry işinin START, SESSION ve görünür ACCESS teklifleri de bu kararlılık kuralına tabidir. `o_JOB_READY` terminal çevriminde pasiftir ve en erken sonraki idle çevriminde açılabilir. İş altındaki Telemetry başlangıç ve aktarım yükümlülükleri dahil [bütün gerçek Engine borçları](#iptal-ve-hata-kapanışı) kapanmadan yeni iş kabul edilmez.

### İş ve access context register'ları

Context, kabul edilen iş veya access için tamamlanana kadar saklanan bilgidir. Alanların tamamı [Kontrol fazları ve RTL organizasyonu](#kontrol-fazları-ve-rtl-organizasyonu) bölümündeki tabloda verilir. `job_addr` ile `access_addr` ve `job_length` ile `access_length` alanları iş türüne göre ortak tutulabilir: tek bir 16-bit adres register'ı ve tek bir 16-bit uzunluk register'ı yeterlidir.

- **Host SET_RAM, GET_RAM ve GET_REG işleri:** Çift, `JOB_FIRE`'da alınan PTF kuyruk başı kopyasından bir kez yüklenir ve sonra ilerletilmez. GET işlerinde çift, iş kapanana kadar korunur, çünkü mesaj yazıcısının OPEN context'i ve tek native istek bu değerleri kullanır.
- **TELEMETRY işi:** Çift `job_addr` ve `job_length` olarak kullanılmaz. Çift her `ACCESS_FIRE`'da ACCESS teklifinden yüklenir. Yeni yükleme yalnız native terminal kaydedildikten ve korunan teklif kapandıktan sonra yapılır. Bu yeniden yüklemeler boyunca mesaj yazıcısının context değeri sabit 0000, total değeri `session_total` olarak kalır.

GET yanıtının context'indeki özgün `job_addr`, ilerleyen backend byte adresiyle değiştirilmez. Engine'de ayrı bir RAM byte adres sayacı yoktur.

## SET_RAM yazma yolu

Başarı sırası şöyledir:

JOB capture → PTF TAKE → child `WRITE` isteği → PTF'den child'a stream → child DONE → JOB_DONE

Normal yolda PTF'nin VALID ve DATA çıkışları controller'ın WR girişine bağlanır; controller'ın WR_READY çıkışı da PTF'ye bağlanır. [Yerel ret](#iptal-ve-hata-kapanışı) yolunda bu bağlantı kapalıdır ve PTF `DATA_READY`'yi Engine'in byte atma mantığı sürer.

SET payload kanalı son `DATA_FIRE AND DATA_LAST` olayına kadar aynı işlemi taşır. PTF `DATA_LAST` bilgisi controller'a verilmez, çünkü controller yazmayı `LENGTH` değerine göre tamamlar. Engine son PTF payload kabulünden sonra child DONE'u bekler. Üretici iki taraftaki byte sayılarını eşit tutmalıdır. SET_RAM işinde mesaj yazıcısı açılmaz.

## GET_RAM ve GET_REG okuma yolu

| İş | Başarı sırası |
|---|---|
| GET_RAM | JOB capture → mesaj yazıcısı OPEN ve ARMED → PTF TAKE → child `READ` isteği → child'dan mesaj yazıcısına stream → child DONE → mesaj yazıcısı COMMIT ve COMMITTED → JOB_DONE |
| GET_REG | JOB capture → mesaj yazıcısı OPEN ve ARMED → PTF TAKE → native REG isteği → REG'den mesaj yazıcısına stream → native son byte → mesaj yazıcısı COMMIT ve COMMITTED → JOB_DONE |

Mesaj yazıcısı OPEN teklifini kabul ettikten sonra Engine, payload'u hazırlamak için `MESSAGE_ARMED_P`'yi bekler. Engine OPEN teklifinde aşağıdaki değerleri verir:

| İş | MESSAGE_TYPE | MESSAGE_CONTEXT | TOTAL_PAYLOAD_LENGTH |
|---|---|---|---|
| GET_RAM | GET_RAM_RESPONSE | Özgün job_addr | job_length |
| GET_REG | GET_REG_RESPONSE | Özgün job_addr | job_length |
| TELEMETRY | TELEMETRY | 0000 | session_total |
| SET_RAM | Mesaj yazıcısı açılmaz | — | — |

| TX mantıksal başlık alanı | Boyut |
|---|---|
| TYPE | 1 byte |
| CONTEXT | 2 byte |
| TOTAL | 2 byte |
| Toplam | 5 byte |

`WIRE_CONTEXT` ve özgün ASCII alanları saklanmaz.

Okuma stream'inde seçili kaynağın VALID ve DATA çıkışları mesaj yazıcısının PAYLOAD girişine bağlanır. Mesaj yazıcısının READY çıkışı da seçili kaynağa bağlanır. Bu bağlantı iki durumda açıktır: aktif STREAM fazında ve [korunan bekleyen teklif](#korunan-teklif-ve-aynı-kenardaki-çakışmalar) için. `o_REG_RD_CONTEXT`, host işinde `REG_READ_HOST`, telemetry işinde `REG_READ_INTERNAL_TELEMETRY` değerini alır. SHADOW okunmaz.

İki uç aynı byte'ı aynı kenarda kabul eder. Gecikmesi açıklanmamış bir ara register tek taraflı kabul oluşturamaz. Combinational READY döngüsü kurulmaz.

### Native terminal

Native terminal, native isteği bitiren gerçek son olaydır:

| Kaynak | Native terminal |
|---|---|
| BRAM controller | Son data handshake'i ile Engine'in child DONE'u örneklemesi ayrı olaylardır. Engine COMPLETE ve DONE çevrimini bekler. |
| REG okuma | Ayrı bir DONE yoktur. Hatasız okumada başarı terminali son `DATA_VALID AND DATA_READY AND DATA_LAST` handshake'idir. Hata terminali `i_REG_RD_ERROR_P`'dir. Korunan byte hata ile aynı kenarda veya hata kaydından sonra kabul edilirse bu kabul başarı terminali oluşturmaz, final byte olsa bile. İkinci bir native terminal de oluşturmaz. |

## Telemetry oturumu

Session, kabul edilmiş telemetry işinin yürütme oturumudur. Engine START'ıyla başlar, SESSION_DONE veya SESSION_ERROR ile biter. Engine telemetry oturumuna yalnız Scheduler'ın kabul edilmiş JOB_TELEMETRY teklifiyle girer; telemetry işi kabul edilmemişse Engine START veya mesaj yazıcısı OPEN üretmez. Başarı sırası şöyledir:

JOB capture → hazırlanmış (prepared) Telemetry START → SESSION total → mesaj yazıcısı OPEN ve ARMED → sıralı ACCESS, native istek ve sonuç döngüsü → mesaj yazıcısı COMMIT ve COMMITTED → SESSION_DONE ve JOB_DONE

Engine her telemetry ACCESS kabulünde, native isteği sunmadan önce şu koşulları denetler:

```text
next_total = widened(telem_bytes_done) + widened(access_length)
access_length > 0
ACCESS_LAST=0 → next_total < session_total
ACCESS_LAST=1 → next_total = session_total
```

Bu koşullardan birinin ihlali hata yoluna gider ([İptal ve hata kapanışı](#iptal-ve-hata-kapanışı)). Telemetry ACCESS kabulünde FC00 RAM ve 0400 REG defensive pencere karşılaştırması uygulanmaz; bu pencere sınırı ve yerel ret yolu yalnız host GET_RAM, GET_REG ve SET_RAM işlerine aittir ([Zamanlama ve fiziksel kısıtlar](#zamanlama-ve-fiziksel-kısıtlar), [İptal ve hata kapanışı](#iptal-ve-hata-kapanışı)). Telemetry ACCESS için yalnız yukarıda sayılan toplam, uzunluk ve LAST koşulları denetlenir.

| Alan veya olay | Anlamı |
|---|---|
| `telem_bytes_done` | Yalnız başarıyla bitmiş access'lerin byte toplamıdır. |
| ACCESS_DONE | Bir clock süren pulse'tır. |
| İptal edilmiş access | ACCESS_DONE üretmez ve başarı toplamına katılmaz. İptal sırasında bekleyen bir byte'ın veya native terminalin kabul edilmesi bu sonucu değiştirmez. |
| SESSION_DONE | Son access başarıyla bitse bile mesaj yazıcısı commit tamamlanmadan üretilmez. |
| Descriptor sınırı | TX PSB paketinin `LAST` işareti değildir. |

Kabul edilmiş aktif telemetry işinde şu kurallar geçerlidir:

| Konu | Kural |
|---|---|
| SESSION ve JOB sonucu | SESSION_DONE sonucu JOB_DONE ile, SESSION_ERROR sonucu JOB_ERROR ile eşleşmelidir. Karışık bir DONE ve ERROR çifti geçersizdir. |
| SESSION ve JOB üretim koşulu | İkisi de [bütün gerçek Engine yükümlülüklerinin kapanışına](#iptal-ve-hata-kapanışı) tabidir. Mesaj yazıcısının COMMITTED bildirmesi ya da, varsa, OPEN ve `ABORT` borcunun kapanması şartı korunur. Erken iptalde START ve SESSION başlangıç alışverişlerinin gerçek kabulü de tamamlanmalıdır; OPEN bulunmaması tek başına erken ERROR izni değildir. |
| SESSION ve JOB sırası | İkisi arasında kenar veya sıra garantisi yoktur. Hiçbir tüketici bu sıraya dayanamaz. |
| Engine iş terminali ve Telemetry `RELEASED_P` | [Sistem kuralına](../00_GENEL_MIMARI/veri_akisi_ve_modul_iliskileri.md#telemetry-hazırlık-ve-yürütme-akışı) göre `RELEASED_P` iş terminalinden önce, onunla aynı kenarda veya ondan sonra gelebilir. |
| `RELEASED_P` üretimi | Telemetry modülü bu pulse'ı üretmeden önce kalan descriptor REQ ve RSP alışverişini kapatır. |
| Scheduler kapanışı | Scheduler [iş terminalini ve `RELEASED_P`'yi birbirinden bağımsız kaydeder](scheduler.md#tx-ledger-ve-terminal-gözlemleri). İkisini görmeden descriptor commit engelini kaldırmaz; yani REG_MAP'in descriptor değişikliklerini LIVE tabloya yayınlamasını engelleyen `o_DESC_COMMIT_ALLOWED`=0 durumunu sürdürür. |
| Kapsam dışı olaylar | Bu kurallar iki olaya uygulanmaz: PREPARE_ERROR ve prepared CANCEL. Prepared CANCEL, yürütmesi başlamamış hazırlık context'inin Scheduler tarafından iptalidir. |

## Korunan teklif ve aynı kenardaki çakışmalar

| Koşul | Teklif sözleşmesi |
|---|---|
| Backpressure | Kaynak VALID, DATA ve LAST değerlerini kararlı tutar. |
| İki tetikleyici durum: aktif telemetry `READ`'inde JOB_CANCEL ya da GET_REG veya REG telemetry'sinde RD_ERROR_P. Her ikisinde `PAYLOAD_VALID=1`, `PAYLOAD_READY=0` | Bu çakışma desteklenir. Bekleyen teklif kaynak ve mesaj yazıcısı onu birlikte kabul edene kadar aynı VALID, DATA ve LAST ile korunur. Faz değişse veya native hata terminali kaydedilse bile koruma sürer. Bu teklife "korunan teklif" denir. |
| Korunan byte | Native READY, mesaj yazıcısının READY'sini izler. Byte atma READY'si byte'ı erken ilerletemez. Ortak kabul tam bir kez gerçekleşir. Byte, iptal edilecek mesaja dahildir. |
| İptal veya native hata sonrası | Mesaj yazıcısına korunan teklif dışında yeni kaynak byte'ı sunulmaz. Kalan gerçek native borç, byte'lar atılarak boşaltılır. |
| Seçili kaynak ve access context'i | İki koşul da sağlanana kadar değişmez: native terminal kaydedilmiş olmalı ve varsa korunan teklif kapanmış olmalıdır. Hata terminalinin önce kaydedilmesi context'i serbest bırakmaz. |
| RD_ERROR_P | MESSAGE_ERROR_P değildir. Teklifin kaldırılabileceği bir sınır oluşturmaz. |

Bunlarla birlikte [ortak reset kuralı](#modül-geneli-reset-ve-fallback), mesaj yazıcısının [MESSAGE_ERROR_P teklif kaldırma sınırı](generic_tx_message_writer.md#hata-bildirimi-ve-iptal-sınırları) ve [kaynak ve mesaj yazıcısı kapanış sırası](#iptal-ve-hata-kapanışı) uygulanır.

| Faz geçişi | Korunacak bilgi ve sıra |
|---|---|
| `STREAM` → `CANCEL_DRAIN` | Bu geçiş telemetry JOB_CANCEL kolunda ve GET_REG veya REG telemetry'sinin RD_ERROR_P kolunda geçerlidir. İki kolda da korunan teklifin sahipliği ve varsa native hata kaydı korunur. Ortak kabul kuralı uygulanır. |
| `CANCEL_DRAIN` → `WRITER_ABORT` | [Kapanış sırasında](#iptal-ve-hata-kapanışı) bekleyen teklif ile gerçek native borç ayrı değerlendirilir. RD_ERROR_P kaydedilmişse native terminal borcu kapalıdır: açık teklif kapanınca ikinci bir terminal beklenmeden iptal uygulanır. |

Bu ilişkiler yeni bir state adı veya buffer mimarisi gerektirmez.

Aynı kenarda gelen DATA_FIRE, hata ve cancel olayları kenar öncesi sinyallerden değerlendirilir. Kabul edilmiş bir byte ikinci kez tüketilmez. Cancel, gerçekleşmiş bir handshake'i geçersiz kılmaz.

| Çakışma | Kabul ve tamamlanma |
|---|---|
| Aktif telemetry `READ`'inde JOB_CANCEL; kenar öncesi `PAYLOAD_VALID=1` ve `PAYLOAD_READY=1` | Gerçek kaynak ve PAYLOAD kabulü bir kez kaydedilir. |
| Aktif telemetry `READ`'inde JOB_CANCEL; kenar öncesi `PAYLOAD_VALID=1` ve `PAYLOAD_READY=0` | Kabul oluşmaz. Korunan teklifin sonraki ortak kabulü, aynı byte'ın tek native tüketimidir. Yeni bir normal payload üretimi değildir. |
| GET_REG veya REG telemetry'sinde RD_ERROR_P; kenar öncesi `PAYLOAD_VALID=1` ve `PAYLOAD_READY=1` | Gerçek kaynak ve PAYLOAD kabulü bir kez kaydedilir. RD_ERROR_P'nin hata sonucu korunur. |
| GET_REG veya REG telemetry'sinde RD_ERROR_P; kenar öncesi `PAYLOAD_VALID=1` ve `PAYLOAD_READY=0` | Kabul oluşmaz. Korunan teklifin sonraki ortak kabulü native hata kaydını silmez. |
| RD_ERROR_P ile aynı kenarda veya sonra final byte kabulü | [Native terminal kuralı](#native-terminal) geçerlidir. Ayrıca bu kabul ACCESS_DONE, `telem_bytes_done` başarı artışı veya COMMIT oluşturmaz. |
| COMMIT öncesinde iptal edilmiş iş veya RD_ERROR_P sonrası hata sonucu | JOB_ERROR ve telemetry'de SESSION_ERROR, [gerçek cleanup](#iptal-ve-hata-kapanışı) bittikten sonra [terminal kodlamasına](#commit-ve-iş-sonucu) göre üretilir. Cleanup, kalan bütün borçların gerçek handshake ve terminallerle kapatılmasıdır. |

## İptal ve hata kapanışı

`cancel_pending` bayrağını şu olaylar kurar:

- native okuma hatası,
- mesaj yazıcısı hatası,
- telemetry session veya access değişmezinin ihlali,
- host GET_RAM, GET_REG veya SET_RAM işinde [defensive pencere sınırının](#zamanlama-ve-fiziksel-kısıtlar) ihlali,
- aktif telemetry için JOB_CANCEL isteği.

| Koşul | Yükümlülük |
|---|---|
| `cancel_pending` | Yeni native access başlatılmaz. PAYLOAD, [korunan teklif sözleşmesine](#korunan-teklif-ve-aynı-kenardaki-çakışmalar) göre kapatılır. |
| Kabul edilmiş veya VALID ile sunulmuş native istek | Geri çekilmez. Engine isteğin kabulünü bekler. Henüz kaydedilmemiş gerçek DATA_LAST, DONE veya hata terminalini de bekler. |
| Sunulmamış istek | Borç oluşturmaz. |
| Mesaj yazıcısının OPEN ve COMMIT teklifleri | VALID ve READY yükümlülüğü taşır. |

Desteklenen COMMIT öncesi hata yolunda kabul edilmiş mantıksal OPEN şu sırayla kapatılır:

1. Korunan bekleyen bir PAYLOAD varsa Engine, kaynağın ve mesaj yazıcısının onu birlikte kabul etmesini bekler. Gerçek bir MESSAGE_ERROR_P geldiğinde aşağıdaki teklif kaldırma sınırı uygulanır.
2. Engine kalan sunulmuş veya kabul edilmiş native borcu, henüz kaydedilmemiş terminaline kadar mesaj yazıcısına vermeden, uygun READY ile atarak boşaltır. Kaydedilmiş bir hata terminali yeniden beklenmez.
3. Bekleyen teklif ve native borç kapandıktan sonra mesaj yazıcısıyla açık `ABORT` handshake'i yapılır.
4. Engine gerçek `ABORTED_P`'yi bekler ([mesaj yazıcısı cleanup'ı](generic_tx_message_writer.md#mesaj-iptali-ve-temizleme)).

| Native kapanış | İptal edilmiş access'in kapanışı |
|---|---|
| BRAM son byte kabulü | Engine ayrıca gerçek child DONE'u bekler. |
| REG son DATA_LAST handshake'i | Hatasız okumada native borç, ayrı bir DONE beklenmeden kapanır. |
| REG RD_ERROR_P | Native hata terminali kaydedilir, ancak korunan PAYLOAD borcu kapanmaz. Teklif kapandıktan sonra ikinci bir DATA_LAST veya hata terminali beklenmez. |

| Durum veya olay | Kapanış kuralı |
|---|---|
| MESSAGE_ERROR_P | Yalnız iptal sınırıdır: üstteki PAYLOAD veya COMMIT teklifi bu noktada izinli olarak kaldırılabilir. Bu kaldırma, kabul edilmiş OPEN'un ve cleanup'ın borcunu bitirmez. |
| Mantıksal OPEN, fiziksel PSB bankı oluşmadan hata verir | Açık `ABORT` handshake'i ve `ABORTED_P` gerekir. Engine bankın var olup olmadığını tahmin etmez ve ARMED'ı beklemez. |
| OPEN hiç kabul edilmemiş | Mevcut OPEN teklifi önce kapatılır. Var olmayan mesaj için `ABORT` gönderilmez. |
| Kabul edilmiş telemetry işinde START_FIRE öncesi JOB_CANCEL | JOB_FIRE ile kabul edilen işe ait prepared context terk edilmez ve Scheduler prepared CANCEL yoluna dönülmez. Engine START alışverişini gerçek kabulüne kadar tamamlar, ardından SESSION metadata'sını kabul ederek gerçek session hata kapanışına ilerler. Sunulmuş START teklifi ve context'i kabule kadar korunur. |
| START_FIRE sonrası SESSION_FIRE öncesi JOB_CANCEL | SESSION teklifi ve metadata kabule kadar korunur. Engine gerçek SESSION metadata kabulünü tamamlayarak hata kapanışına ilerler; teklif sessizce silinmez. |
| Başlangıç iptalinde terminal ve yeni iş | START ve SESSION başlangıç yükümlülükleri kapanmadan SESSION_ERROR, JOB_ERROR veya yeni iş kabulü oluşmaz. Bu Engine kapanışı, Telemetry'nin kalan yerel descriptor borçlarının önceden kapanmış olmasına bağlanmaz. |
| Başlangıç iptalinde sunulmamış mesaj yazıcısı veya native işi | Yeni mesaj yazıcısı OPEN'u veya native istek sunulmaz. Var olmayan OPEN için ABORT gönderilmez veya ABORTED beklenmez. Önceden sunulmuş ya da kabul edilmiş yükümlülükler kendi kapanış kurallarını izler. |
| Görünür telemetry ACCESS teklifi | Teklif açık bırakılamaz. Bir kez kabul edilip backend işi açılmadan ACCESS_ERROR ile kapatılabilir. |
| Cancel ile `START_FIRE`, `SESSION_FIRE` veya `ACCESS_FIRE` aynı kenarda | Her gerçek handshake kaydedilir. Cancel ile `ACCESS_FIRE` aynı kenardaysa sonraki durum native istek üretmez. |

Host işinde defensive pencere sınırı ihlal edilirse iş yerel retle kapanır:

| Yükümlülük | Yerel ret davranışı |
|---|---|
| Native ve child | İstek sunulmaz, bu yüzden native borç oluşmaz. İhlal `i_JOB_CANCEL_P` üzerinden yönlendirilmez. |
| PTF metadata | İlgili kuyruk başı TAKE fazında `PTF_META_FIRE` ile serbest bırakılır. |
| SET_RAM payload | Byte'lar controller'a verilmez. Engine `o_SET_RAM_DATA_READY` ile her byte'ı bir kez kabul eder ve kabul edilen DATA_LAST'e kadar byte'ları atar. |
| GET_RAM ve GET_REG mesaj yazıcısı | Kabul edilmiş OPEN için COMMIT öncesi kapanış sırası uygulanır. Bekleyen PAYLOAD ve native borç olmadığından ilk iki adım boştur. OPEN kabul edilmiş ancak `MESSAGE_ARMED_P` henüz gelmemişse (Engine `WRITER_ARMED_WAIT`, mesaj yazıcısı `MW_HEADER`), Engine önce ARMED'ı bekler, ardından `WRITER_ABORT` fazında açık `ABORT` handshake'ini yapar ve gerçek `ABORTED_P`'yi bekler ([mesaj yazıcısı `ABORT`](generic_tx_message_writer.md#mesaj-iptali-ve-temizleme)). ARMED beklemeyen kapanış yalnız TAKE öncesi mesaj yazıcısı hatası yoluna aittir. Kabul edilmemiş OPEN için mevcut teklifin kapanış kuralı uygulanır. |
| Terminal | Bütün borçlar kapanınca JOB_ERROR üretilir. |
| PTF `DATA_VALID` kalıcı olarak düşük kalırsa | [Peer stall sınırı](#zamanlama-ve-fiziksel-kısıtlar) geçerlidir. |

Mesaj yazıcısı başlığı yazarken iptal oluşursa:

| Durum | Davranış |
|---|---|
| Telemetry'de JOB_CANCEL `cancel_pending` kurar. `WRITER_OPEN` kabul edilmiştir, `MESSAGE_ARMED_P` henüz gelmemiştir. Engine `WRITER_ARMED_WAIT` fazında, mesaj yazıcısı `MW_HEADER` durumundadır. | Engine ARMED'ı bekler, ardından `WRITER_ABORT` fazına geçer. `ABORTED_P` geldikten sonra JOB_ERROR ve SESSION_ERROR üretilir. |
| Başlık yazılırken `ABORT` uygulanması | Başlık sırasında `ABORT` yalnız mesaj yazıcısının yerel hatası veya PSB defensive fault yolunda uygulanır ([mesaj yazıcısı `ABORT`](generic_tx_message_writer.md#mesaj-iptali-ve-temizleme)). |
| Mesaj yazıcısı MESSAGE_ERROR_P | ARMED bekleme kuralına tabi değildir. Geçersiz OPEN veya PSB taşması durumunda mesaj yazıcısı `MW_ERROR_HOLD` durumunda `ABORT_READY=1` verir. Bu durumda ARMED gelmeyebilir ([OPEN ve kapasite](generic_tx_message_writer.md#mesajın-açılması-open), [sessiz mesaj iptali](generic_tx_message_writer.md#mesaj-iptali-ve-temizleme)). |
| PSB READY'nin kalıcı kaybı | [Peer stall sınırı](#zamanlama-ve-fiziksel-kısıtlar) geçerlidir. |

GET_RAM veya GET_REG işinde mesaj yazıcısı hatası PTF TAKE öncesinde oluşursa:

| Yükümlülük veya olay | Kapanış |
|---|---|
| Mesaj yazıcısı MESSAGE_ERROR_P ve PTF metadata | `JOB_FIRE` ile alınan kuyruk başı, mevcut TAKE fazında tam bir kez `PTF_META_FIRE` ile serbest bırakılır. |
| Native ve child | İstek sunulmaz, bu yüzden native borç oluşmaz. |
| Mesaj yazıcısı OPEN | Teklif ve kabul durumu korunur. Kabul edilmiş mantıksal OPEN, ARMED beklenmeden kapatılır: önce açık `ABORT` handshake'i yapılır, sonra gerçek `ABORTED_P` beklenir. Kabul edilmemiş OPEN, mevcut teklifin kapanış kuralını izler. |
| Metadata tüketimi ve `ABORT` | Bu ikisi arasında ek sıra şartı yoktur. Her borç kendi gerçek handshake'i ve terminaliyle kapanır. |
| JOB_ERROR ve yeni iş kabulü | Metadata ve mesaj yazıcısı borçlarının tamamı kapanmadan gerçekleşmez. |

## Commit ve iş sonucu

Mesaj üreten işlerin terminal kodlaması:

```text
JOB_DONE  -> Writer COMMITTED görüldü.
JOB_ERROR -> Writer hiç commit etmedi; varsa OPEN/ABORT borcu kapandı.
```

Terminal kodlaması, kabul edilmiş telemetry işinin START ve SESSION başlangıç yükümlülükleri dahil [gerçek Engine cleanup'ına](#iptal-ve-hata-kapanışı) tabidir. Henüz OPEN oluşmamış olsa da başlangıç alışverişleri kapanmadan ERROR üretilmez. DONE ve ERROR aynı iş için birlikte üretilmez. Normal bitiş ile hata arasındaki yarışı mesaj yazıcısının commit'i ve gerçek kaynak terminali belirler. "Bir clock sonra olmuş sayılır" varsayımı yapılmaz.

| Cancel'ın görüldüğü nokta | Engine sonucu |
|---|---|
| COMMIT teklifi sunulmadan önce | Yeni COMMIT sunulmaz. Telemetry START ve SESSION başlangıç yükümlülükleri dahil [gerçek Engine kapanışı](#iptal-ve-hata-kapanışı) tamamlanır. Korunan teklif ve gerçek native borç kapatılır; kabul edilmiş bir OPEN varsa ardından `ABORT` handshake'i yapılır ve gerçek `ABORTED_P` beklenir ([COMMIT öncesi kapanış sırası](#iptal-ve-hata-kapanışı)). Bundan sonra JOB_ERROR ve SESSION_ERROR üretilir. OPEN hiç kabul edilmemişse `ABORT` gönderilmez; OPEN yokluğu başlangıç alışverişleri kapanmadan ERROR üretme izni vermez. |
| COMMIT_VALID sunulmuş, kabul edilmemiş | Teklif yalnız cancel nedeniyle geri çekilmez. Tek istisna mesaj yazıcısının açık MESSAGE_ERROR iptal sınırıdır. |
| COMMIT_FIRE'da veya sonrasında | `ABORT` istenmez. Engine gerçek COMMITTED'ı bekler. |
| COMMITTED_P'de veya sonrasında | JOB_DONE ve SESSION_DONE üretilir. |
| JOB terminal çevriminde veya sonrasında (idle dahil) | Kaybedilmiş yarışta gelen cancel yeni iş bağlamına taşınmaz (`o_JOB_READY` terminal çevriminde pasiftir ve en erken sonraki idle çevriminde açılabilir). Yeni bir SOURCE_ERROR veya INTERNAL_FAULT sayılmaz; kaydedilmiş Scheduler TIMEOUT silinmez. |
| Commit'in kazandığı cancel yarışı | Yeni bir SOURCE_ERROR veya INTERNAL_FAULT sayılmaz. |

Kaydedilmiş bir Scheduler TIMEOUT silinmez.

Final byte TX PSB'ye `LAST` ile kabul edildiğinde mesaj commit edilmiş olur. Commit edilmiş mesaj artık okunmak üzere kuyruktadır. Engine commit edilmiş bir mesajı veya hatta gönderilmiş byte'ları geri alamaz. Scheduler gerçek TX terminalini izler ve ilgili deadline olayını kaydeder.

| Recovery sınırı | Davranış |
|---|---|
| COMMIT_FIRE ile mesaj yazıcısı fault'unun çakışması, final `LAST` sırasında fault veya PSB taşma bildiriminin (`i_PSB_OVERFLOW_ERROR_P`) `abort_fire` ile aynı kenarda ya da `MW_ABORT_DRAIN` sırasında gelmesi | Bu durumlar cancel garantisinin dışındadır. Uydurma bir başarı terminali üretilmez, COMMIT öncesi hata terminali de üretilmez. [Ortak reset veya harici recovery hata sınırı](generic_tx_message_writer.md#hata-bildirimi-ve-iptal-sınırları) geçerlidir. |

JOB_DONE, verinin UART üzerinden hosta ulaştığını göstermez. Scheduler'ın TX ledger'ı üç olayı ayrı izler: Engine terminali, PSB bankının serbest bırakılması ve fiziksel paket terminali. TX ledger, mesaj üreten tek açık işin kayıt defteridir. SET_RAM terminali, önceki GET veya telemetry paketinin TX borcunu kapatmaz.

## Diagnostic sahipliği

Scheduler, aktif telemetry işindeki Engine hatasını tek bir SOURCE_ERROR olarak kaydeder; daha önce timeout kaydedilmiş bir session yeniden sayılmaz. Diagnostic sayacını top aggregate ve REG_MAP günceller, Engine güncellemez. Mesaj yazıcısının storage iptali aynı olay için ikinci bir sayaç kaynağı olamaz.

| Diagnostic çıkışı veya bağlam | Davranış |
|---|---|
| `o_INTERNAL_FAULT_P` | [Kesin semantiğine](#o_internal_fault_p-semantiği) göre registered, bir clock'luk diagnostic olaydır. JOB_ERROR ile eşanlamlı değildir ve `o_JOB_ERROR_P`'ye alias edilmez. Cancel veya reset kanalı değildir. |
| Host GET_RAM, GET_REG ve SET_RAM işleri | Engine'in saptadığı yürütme, mesaj yazıcısı veya native değişmez hatası, defensive pencere ihlali ya da host işindeki TX PSB overflow veya mesaj yazıcısı storage hatası için, bütün yükümlülükler kapandığında JOB_ERROR ile aynı kenarda hata olayı başına bir pulse üretilir. Ham TX PSB overflow ayrıca sayılmaz ([Slot24 aggregate](communication.md#slot24-birleşimi-ve-sayım-politikası)). |
| Aktif telemetry hatası | Pulse üretilmez. SOURCE_ERROR ve TIMEOUT kaydının sahibi Scheduler'dır. |
| Idle ihlali | Tek olay üretilir; sahte terminal üretilmez. |
| Peer stall | Sonlu sürede pulse üretileceği garanti edilmez. |
| BRAM access controller | Hata çıkışı yoktur; backend hata pini eklenmez. |

### `o_INTERNAL_FAULT_P` semantiği

`o_INTERNAL_FAULT_P` Engine'in tek yeni dış pinidir.

| Durum / sebep | Terminal | Diagnostic sahibi ve yönlendirme |
|---|---|---|
| Host GET_RAM, GET_REG veya SET_RAM işinde Engine'in saptadığı yürütme, `Writer` veya native invariant başarısızlığı | Borçlar kapanınca JOB_ERROR | Engine `o_INTERNAL_FAULT_P` → slot24 |
| Host işinde TX PSB overflow veya `Writer` storage arızası | Gerçek iptal ve cleanup ardından JOB_ERROR | Aynı Engine olayının parçasıdır; ham overflow ayrıca sayılmaz. |
| Aktif telemetry'de native, `Writer` veya PSB yürütme arızası | Gerçek cleanup ardından JOB_ERROR ve SESSION_ERROR | Scheduler ilk sebep kuralıyla SOURCE_ERROR → slot14; önceden timeout sayılmışsa yeniden saymaz. Engine INTERNAL_FAULT pulse'u üretmez. |
| Scheduler telemetry timeout'u veya iptal isteği | COMMIT sunulmadan iptal edilirse cleanup sonrası ERROR; commit kazanırsa gerçek COMMITTED sonrası DONE | Scheduler TIMEOUT → slot19; cleanup için slot14 veya slot24'te yeniden sayım yoktur. [Scheduler CANCEL ile COMMIT yarışı](communication.md#scheduler-cancel-ile-commit-yarışı) uygulanır. |
| Prepared durumda PREPARE invariant arızası | Prepared cleanup ve RELEASED | Telemetry PREPARE_ERROR → slot24; kabul edilmiş Engine işi yoktur. |
| TX Parser'ın wire öncesi veya wire ortası hata yolu | Parser cleanup'ı ardından PACKET_TERMINAL | Parser'ın sebebe özgü slot20–23'ü |
| Engine boştayken yeni invariant ihlali | Var olmayan job için terminal üretilmez. | Engine slot24'e bir olay üretir; fiziksel arıza kapsamı garantisi vermez. |

TELEMETRY_SOURCE_ERROR yalnız RAM hücresi arızasını değil, kaynak toplama veya `Writer` yürütme yolunda Scheduler'ın sınıfladığı hata terminalini de kapsar.

Engine host işinin diagnostic context'ini tutar ve pulse'u normalde JOB_ERROR terminaliyle aynı kenarda, her hata dönemi için bir kez üretir. Karşı taraf sonsuza kadar stall eder ve gerçek hata terminali oluşmazsa pulse'un sonlu sürede üretileceği garanti edilmez.

Yalnız mevcut sinyallerden saptanabilen BRAM controller ihlalleri raporlanır; fiziksel RAM arızası algılaması veya anlamı belirsiz backend hata pinleri eklenmez. Native REG okuma hatasında host ile telemetry ayrımını Engine ve Scheduler yapar.

Dispatcher'dan doğrudan SET_REG alımındaki yerel bozuk biçim, anlam ve descriptor retleri Engine'e gitmez; REG_MAP bunları sayar ve REG_MAP entity portları değişmez. [Native okuma yaşam döngüsü](reg_map.md#native-okuma-yaşam-döngüsü) ve [diagnostic sayaç](reg_map.md#diagnostic-olaylar-ve-snapshot-clear) kuralları bu sahipliği uygular.

Top, hata sınıflaması için job tipi latch'i veya “JOB_ERROR AND mevcut JOB_TYPE” kapısı eklemez: terminal anında teklif edilen JOB_TYPE'ın aktif context olduğu varsayılmaz.

## Kontrol fazları ve RTL organizasyonu

Kontrol fazları:

1. `IDLE`
2. `HOST_TAKE`
3. `TELEM_START`
4. `TELEM_SESSION`
5. `WRITER_OPEN`
6. `WRITER_ARMED_WAIT`
7. `ACCESS_WAIT`
8. `NATIVE_REQUEST`
9. `STREAM`
10. `NATIVE_TERMINAL_WAIT`
11. `ACCESS_RESULT`
12. `WRITER_COMMIT`
13. `CANCEL_DRAIN`
14. `WRITER_ABORT`
15. `JOB_TERMINAL`

State adları uyarlanabilir. Teklif, kabul ve kapanış bekleme durumları bilgi kaybettirecek şekilde birleştirilemez.

| Asgari context | Alanlar ve korunma koşulları |
|---|---|
| İş | `job_type`, `job_addr`, `job_length` |
| Telemetry | `telem_total`, `telem_bytes_done` |
| Access | `access_source`, `access_addr`, `access_length`, `last_access` |
| İptal ve işlemler | `cancel_pending`; sunulmuş ve kabul edilmiş işlem bayrakları. Ayrıca korunan, görünür ama kabul edilmemiş PAYLOAD'u sonraki atılacak byte'lardan ayıran bilgi. |
| Native hata ve açık teklif | Bu kayıtlar birbirini silmez. `cancel_pending` bu sahiplikleri kaldırmaz. |
| Kaynak ve access context'i | [Terminal boyunca kararlılık kuralına](#korunan-teklif-ve-aynı-kenardaki-çakışmalar) göre korunur. |
| Host diagnostic context'i | [Diagnostic sahipliğinin](#diagnostic-sahipliği) gerektirdiği gerçek iş kapanışına kadar korunur. |

Bu bilgiler mevcut state ve bayraklarla temsil edilebilir. Belirli yeni bir register adı, register ailesi veya payload RAM'i gerekmez. State, context ve kontrol register'larını tek bir clocked process yönetir. Saf karşılaştırma, mux ve shift-add yardımcıları state sahibi değildir.

## Modül geneli reset ve fallback

Ortak reset önceliklidir. Reset'in örneklendiği kenarda child DONE veya mesaj yazıcısı COMMITTED görülse bile JOB_DONE ve JOB_ERROR üretilmez. Reset sahte terminal pulse üretmez ([Reset ve başlangıç](communication.md#modül-geneli-reset-ve-fallback)).

## Zamanlama ve fiziksel kısıtlar

| Çıkış | Zamanlama |
|---|---|
| Kontrol uçları, handshake çıkışları ve terminal kontrol çıkışları (`o_JOB_READY`, `o_JOB_DONE_P`, `o_JOB_ERROR_P`) | Registered |
| Algorithm RAM Port-B strobe'ları | Üç kaynaktan combinational olarak türetilir: [controller çıkış denklemlerindeki](algorithm_bram_access_controller.md#çıkış-denklemleri) registered state decode, controller'ın WR_VALID girişi (`s_WR_FIRE` üzerinden) ve senkron RST_N. [Fiziksel RAM sözleşmesine](communication.md#algoritma-ram-erişimi-ve-ram-koruması) göre bu strobe'lar register'lanmaz. |

Engine sınırında bağlantıyla seçilip iletilen iki READY çıkışının zamanlama sınıfı kaynak modülün çıkış tanımından gelir:

- SET_RAM normal yolunda PTF'ye giden `o_SET_RAM_DATA_READY`, controller'ın WR_READY çıkışıdır ([SET_RAM yazma yolu](#set_ram-yazma-yolu)). Zamanlama sınıfı [controller çıkış denklemlerinde](algorithm_bram_access_controller.md#çıkış-denklemleri) ve [ortak tutarlılık kurallarının 'Dışa giden VALID, READY, DONE, ERROR' satırında](../00_GENEL_MIMARI/veri_akisi_ve_modul_iliskileri.md#tutarlılık-ve-kapasite-sınırları) tanımlıdır: registered state'in combinational decode'udur ve ek çıkış register'ı yoktur.
- GET okuma yolunda, STREAM fazında ve korunan teklifte seçili kaynağa giden READY, mesaj yazıcısının READY'sidir; REG kaynağı için bu çıkış `o_REG_RD_DATA_READY`'dir ([GET_RAM ve GET_REG okuma yolu](#get_ram-ve-get_reg-okuma-yolu), [korunan teklif](#korunan-teklif-ve-aynı-kenardaki-çakışmalar)). Zamanlaması mesaj yazıcısının [payload kabulü](generic_tx_message_writer.md#payload-kabulü-ve-son-byteın-tutulması) tanımına aittir.

Gecikmesi açıklanmamış bir ara register tek taraflı kabul oluşturamaz; Engine bu bağlantılara açıklanmamış gecikme register'ı eklemez. Yerel ret ve CANCEL_DRAIN yollarında byte atan READY Engine'in kendi mantığıdır ve yukarıdaki Registered satırına tabidir.

RAM güvenliğini, Scheduler'ın işi Engine'e teklif etmeden önce o anki koşullarla yaptığı kabul denetimi sağlar; iptal, zamanlama kanıtının yerine geçmez. Kaynak sınıfının (RAM veya REG) seçilmesi erişimin bütün aralığını doğrulamaz: Engine'in host GET_RAM, GET_REG ve SET_RAM işlerindeki defensive sınır kontrolü taşmayı önlemek için genişletilmiş (widened) aritmetik kullanır. Telemetry ACCESS bu karşılaştırmaya tabi değildir; telemetry kaynak span geçerliliği descriptor kabulünde ([REG_MAP](reg_map.md#set-alımı-ve-candidate-uygulama)) ve entegrasyon doğrulamasında sağlanır.

| Sınır veya kapasite | Koşul |
|---|---|
| Host GET_RAM, GET_REG ve SET_RAM işlerinde RAM erişiminin sonu | FC00 RAM penceresini aşamaz. |
| Host GET_RAM, GET_REG ve SET_RAM işlerinde REG native erişiminin sonu | 0400 sınırını aşamaz. |
| `COMM_ADDRESS_CONFIG_PKG` | Yalnız FC00 RAM penceresini ve REG native 0400 sınırını sağlar. Engine RTL'inin host GET_RAM, GET_REG ve SET_RAM işlerindeki defensive kontrolü yalnız bu iki sınıra karşı yapılır. |
| Gerçek fiziksel RAM kapasitesi | Entegrasyon önkoşuludur. Engine RTL'inde kapasite karşılaştırması, ayrı sabit veya generic ya da yeni bağımlılık yoktur. Pencere içindeki kapasite ihlali [controller önkoşulu](algorithm_bram_access_controller.md#testbench-önkoşul-kontrolleri) ve assertion kapsamındadır; bu ihlal için hosta garantili ERROR verilmez. |
| `C_ADDRESS_SPACE_BYTES` (structural capacity) | Fiziksel RAM kapasitesi değildir. |
| `COMM_ENGINE_CONFIG_PKG` operation capacity | Fiziksel RAM kapasitesi değildir. |
| Backend'in tek işlem uzunluğu | [Operation capacity](ortak_rtl_package_sozlesmesi.md#tutarlılık-ve-kapasite-sınırları) sağlanmalıdır. RAM controller'ın 16-bit uzunluğu en çok 65535'tir; REG native erişiminin tek işlem uzunluğu, GET_REG için tanımlanan operation capacity sınırını aşamaz. REG'in tek işlem sınırı gizlenmez. |
| TX PSB bank derinliği | En az `5 + max(GET_RAM_MAX, GET_REG_MAX, TELEMETRY_MAX)` byte olmalıdır; 512-byte profilinde 517 byte'tır. |
| Sayaçlar | Başlık dahil toplam byte sayısını temsil edecek genişlikte olmalıdır. |

Karşı uç READY'yi kalıcı olarak düşük tutarsa veya kabul ettiği erişim için terminal üretmezse, sonlu sürede temiz kapanış yalnız sayaçla kanıtlanamaz; ortak reset veya harici kurtarma gerekebilir. Engine bu durumda otomatik başarı veya sahte DONE üretmez.

## Doğrulama

Aşağıdaki kontroller TB ve simulation monitor'larında uygulanır. Bu kontroller için işlevsel RTL'e sentezlenen bir dedektör veya yeni bir hata durumu eklenmez.

| Kontrol | Beklenti |
|---|---|
| JOB, META ve native kabulü | Her kabul tam bir kez gerçekleşir. |
| Normal REG snapshot yenilemesi ve stall | [REG_MAP'in sonraki snapshot bankı yenilemesi ve stall kontrolü](reg_map.md#doğrulama), GET_REG (`HOST`) ve REG telemetry (`INTERNAL_TELEMETRY`) yollarında uygulanır. Seçili context ile byte teklifinin `DATA_VALID`, `DATA` ve `LAST` değerleri stall boyunca kararlı kalmalıdır. READY açıldığında her byte kaynakta ve mesaj yazıcısında aynı kenarda tam bir kez kabul edilmeli; bütün native yanıt ilk istekte seçilmiş transaction snapshot'ına eşit olmalıdır. Bank yenilemesi hata veya cancel değildir; ilgili normal başarı terminalleri doğrulanır. Sonraki native istek güncel bankı okumalıdır. Kontrol TB ve simulation monitor'ları kapsamında uygulanır; mevcut native hata ve JOB_CANCEL matrisleri ayrı korunur. |
| Telemetry JOB_CANCEL veya GET_REG ya da REG kaynaklı telemetry RD_ERROR_P sırasında stall'da bekleyen PAYLOAD | [Korunan teklifin](#korunan-teklif-ve-aynı-kenardaki-çakışmalar) VALID, DATA ve LAST değerleri ile seçili kaynak ve access context'i stall ve faz geçişi boyunca sabit kalır. Tek kabul, sonraki byte'lar, `ABORT` önkoşulu ve negatif kontroller iki durum için de uygulanır. Native hatanın açık teklifle çakışması tek başına monitor ihlali değildir. |
| Kaydedilmiş REG native hatası | RD_ERROR_P kaydı teklifin beklemesi ve kabulü boyunca korunur. Kabul ikinci bir başarı terminali, ACCESS_DONE veya `telem_bytes_done` artışı oluşturmaz; ikinci bir native terminal beklenmez. |
| Bekleyen byte'ın kabulü | Kaynak ve mesaj yazıcısı byte'ı aynı kenarda tam bir kez kabul eder. Bu kabulden önce atma amaçlı READY ile native ilerleme olmaz; kabul edilmiş byte yeniden sunulmaz. |
| Sonraki byte'lar | Yalnız atılır; mesaj yazıcısında PAYLOAD kabulü oluşturmaz. |
| `ABORT` önkoşulu | [Bekleyen teklif ve gerçek native yükümlülük](#iptal-ve-hata-kapanışı) kapanmadan `ABORT` istenmez. |
| İstisnalar | [Ortak reset](#commit-ve-iş-sonucu) ve gerçek [MESSAGE_ERROR_P teklif kaldırma sınırı](generic_tx_message_writer.md#hata-bildirimi-ve-iptal-sınırları), sıradan JOB_CANCEL izninden ayrı değerlendirilir. |
| Negatif kontroller | VALID'in erken düşürülmesi, bekleyen byte'ın erken atılması ve erken `ABORT` enjeksiyonları ilgili monitor ihlalini üretir. |

Telemetry kaynak hatasında wire'a paket verilmemesi garantisi yalnız mesaj yazıcısı commit'inden önceki kaynak toplama hataları için geçerlidir. Fiziksel TX sırasındaki defensive stream ihlalleri [TX_PARSER](tx_parser.md) sözleşmesine tabidir.

| START/SESSION başlangıç iptali | Kabul ölçütü |
|---|---|
| Faz ve teklif matrisi | JOB_FIRE sonrası START_FIRE öncesi ve START_FIRE sonrası SESSION_FIRE öncesi JOB_CANCEL ayrı sınanır. Henüz sunulmamış ve VALID ile sunulup stall'da bekleyen teklifler, cancel ile aynı kenardaki START_FIRE ve SESSION_FIRE kabulleri ayrı kapsanır. [Başlangıç kapanışına](#iptal-ve-hata-kapanışı) göre teklif ve context korunumu ile her alışverişin tek gerçek kabulü doğrulanır. |
| Sonradan ilerleyen karşı uç | READY sonradan açılır. Gerçek START ve SESSION kabulleri tamamlanmadan SESSION_ERROR, JOB_ERROR veya yeni iş kabulü oluşmamalıdır. Sunulmamış mesaj yazıcısı veya native işi açılmamalı; var olmayan OPEN için ABORT veya ABORTED beklenmemelidir. Görünür ACCESS varsa mevcut kabul ve ACCESS_ERROR kuralıyla kapanmalıdır. |
| Sonuç ve paket yokluğu | Gerçek başlangıç kapanışı ve varsa diğer Engine borçlarının cleanup'ından sonra SESSION_ERROR ve JOB_ERROR sonuç eşliği doğrulanır; iki terminal arasında kenar veya sıra şartı aranmaz. COMMIT, COMMITTED ve işe ait wire paketi oluşmamalıdır. |
| Kalıcı START veya SESSION stall'ı | Teklif, context ve sahiplik korunmalıdır. Sahte terminal, yeni iş kabulü veya sonlu cleanup beklenmez. |

| Cancel-stall senaryosu | Kabul ölçütü |
|---|---|
| Kaynak ve byte matrisi | BRAM ve REG telemetry kaynaklarında son olmayan byte, access'in son byte'ı ve mesajın son byte'ı ayrı sınanır. PAYLOAD_VALID=1 ve PAYLOAD_READY=0 iken JOB_CANCEL verilir ve READY birkaç clock düşük tutulur. Teklif ve context kararlılığı, erken native handshake olmaması ve READY açıldığında kaynakta ve PAYLOAD'da birer kabul denetlenir. |
| Kalan kaynak ve cleanup | Ortak kabulden sonra kalan native byte'ların mesaj yazıcısına sunulmadan atıldığı doğrulanır. [Kapanış sırası](#iptal-ve-hata-kapanışı) gerçek native terminal → `ABORT` handshake'i → ABORTED_P → ERROR olay sırasını korumalıdır. Mesaj yazıcısının byte'ı çıkışta tutan normal yolu ve son byte için FINAL_HOLD yolu izlenir. İptal edilmiş mesaj COMMIT, COMMITTED veya wire paketi oluşturmamalıdır. |
| Native terminal ve başarı muhasebesi | [REG'de son DATA_LAST, BRAM'de child DONE ayrımı](#native-terminal), başarı muhasebesi yapılmaması ve cleanup sonrasında JOB_ERROR ile SESSION_ERROR sonuç eşliği doğrulanır; bu ikisi arasına kenar veya sıra şartı konmaz. |
| Regresyonlar | READY=1 iken JOB_CANCEL ile aynı kenarda gerçekleşen kabulün geri alınmadığı sınanır. Gerçek MESSAGE_ERROR_P teklif kaldırma sınırı ve ortak reset ayrı koşumlarda denetlenir. |
| Terminal çevriminde ve sonrasında gelen JOB_CANCEL | JOB_TERMINAL çevriminde ve sonraki idle'da, kaybedilmiş yarışta gelen cancel yeni iş bağlamına taşınmaz; yeni SOURCE_ERROR veya INTERNAL_FAULT oluşmaz; kaydedilmiş TIMEOUT silinmez. |
| Sonlu servis profili | Teklifin kabulünü bekleme süresi [okuma stall maliyetine](algorithm_bram_access_controller.md#ram-quiescence-ve-scheduler-sınırı) ve [Q ve J'nin başarı ve iptal kapsamına](scheduler.md#q-j-ve-w) bağlanır. Registered READY, mesaj yazıcısının byte'ı çıkışta tuttuğu katmanın boşalması ve iptal kapanışı mevcut profilde doğrulanır. Sayısal profilin yeterliliği kanıtlanmadan süre garantisi verilmez. |
| Kalıcı peer stall | Sahte terminal veya yerel timeout ile sahipliğin bırakılmadığı denetlenir; sonlu cleanup varsayılmaz. |

| REG native hata-stall senaryosu | Kabul ölçütü |
|---|---|
| İş, byte ve READY matrisi | GET_REG ve REG kaynaklı telemetry için son olmayan byte, access'in son byte'ı ve mesajın son byte'ı ayrı sınanır; GET_REG'de çakışan iki son-byte sınırı birlikte kaydedilir. PAYLOAD_VALID=1 ve PAYLOAD_READY=0 iken RD_ERROR_P verilir ve READY birkaç clock düşük tutulur. Faz geçişinde teklif ve context kararlılığı ile erken native atma olmaması denetlenir. Sonraki READY=1'de tek ortak kabul doğrulanır. Hatayla aynı kenarda READY=1 ile gerçekleşen kabul ayrı bir izde tam bir kez sayılır. |
| Hata kaydı ve kapanış | [Native hata kapanışı](#iptal-ve-hata-kapanışı) ve kaydedilmiş RD_ERROR_P değişmezi doğrulanır. Mesaj yazıcısına yeni kaynak byte'ı sunulmamalıdır. Korunan teklif kapanmadan `ABORT` istenmemeli; gerçek ABORTED_P'den önce JOB_ERROR, SESSION_ERROR veya yeni iş kabulü oluşmamalıdır. COMMIT, COMMITTED ve işe ait wire paketi oluşmamalıdır. Telemetry sonuç eşliği ve terminal sıra serbestliği denetlenir. |
| Başarı ve clear olmaması | Aynı kenarda ve gecikmeli son byte kabulünde ACCESS_DONE, `telem_bytes_done` başarı artışı ve [REG_MAP clear](reg_map.md#error_status-okuma-ile-temizleme) oluşmadığı doğrulanır. [REG_MAP kabul kontrolleri](reg_map.md#doğrulama) ile [mesaj yazıcısının holding, FINAL_HOLD ve cleanup kontrolleri](generic_tx_message_writer.md#doğrulama) birlikte uygulanır. |
| Diagnostic ve Scheduler | [Diagnostic sahipliğine](#diagnostic-sahipliği) göre host hatasında gerçek JOB_ERROR ile tek INTERNAL_FAULT ve tek slot24 kaydı doğrulanır; REG_MAP veya mesaj yazıcısı ikinci kayıt üretmemelidir. Telemetry'de [Scheduler kabul matrisindeki](scheduler.md#doğrulama) SOURCE_ERROR veya önceden kaydedilmiş TIMEOUT için tek sebep politikası denetlenir. |
| Süre ve regresyon sınırları | Korunan teklifin beklemesi ve gerçek cleanup, [J profilinin sonlu stall ve iptal kapsamına](scheduler.md#q-j-ve-w) bağlanır. Üretim profilinde ölçülmemiş bir sınıra sayı atanmaz; fonksiyon profilinde [zamanlama profili kuralı](scheduler.md#yapılandırma-ve-entity-arayüzü) uygulanır. Kalıcı stall'da sahte terminal veya sonlu cleanup beklenmez. Gerçek MESSAGE_ERROR_P, ortak reset, JOB_CANCEL matrisi ve TAKE öncesi mesaj yazıcısı hata kontrolleri ayrı regresyonlardır. |

Aşağıdaki negatif senaryolar TB ve simulation monitor'larıyla denetlenir.

| TAKE öncesi GET mesaj yazıcısı hatası | Kabul ölçütü |
|---|---|
| İş ve hata matrisi | GET_RAM ve GET_REG ayrı koşumlarda sınanır. Her işte PTF TAKE fazından önce mesaj yazıcısında MESSAGE_ERROR_P oluşturulur. ARMED'ın gelmediği, fiziksel bank oluşmadan geçersiz OPEN yolu ile desteklenen başlık veya storage hata yolu ayrı kapsanır. [GET hata kapanışı](#iptal-ve-hata-kapanışı) ile native veya child isteğin ve native yükümlülüğün oluşmadığı doğrulanır. |
| Kopyası alınmış kuyruk başı ve sonraki kuyruk başı | Kopyası alınmış kuyruk başı için tam bir `PTF_META_FIRE` gerçekleştiği ve eski kuyruk başının yeniden seçilmediği doğrulanır. [PTF okuyucu (okuma tarafı)](packet_transaction_fifo.md#okuyucu) ve [registered metadata verme modeli](packet_transaction_fifo.md#registered-metadata-issue-modeli) uyarınca önceden var olan sonraki kuyruk başının kesintisiz sunulması ve tek commit edilmiş kuyruk başı tüketilirken aynı kenardaki commit'in geçersiz bir boşluk çevrimi (bubble) oluşturması ayrı sınanır. Sonraki kuyruk başı hata cleanup'ı sırasında tüketilmemelidir. |
| Mesaj yazıcısı yükümlülüğü | OPEN teklifinin kararlılığı ve kabul durumu denetlenir. Kabul edilmiş mantıksal OPEN, ARMED beklenmeden gerçek `ABORT` handshake'i ve ABORTED_P ile kapanmalıdır. ARMED beklenmeden kapanış yalnız bu hata yoluna aittir; host defensive yerel ret yolu ayrı matriste sınanır. Kabul edilmemiş OPEN mevcut teklif kapanış kuralını izlemelidir. [Mesaj yazıcısının geçersiz OPEN davranışı](generic_tx_message_writer.md#mesajın-açılması-open), [`ABORT` ve tutulan çıkışın boşaltılması](generic_tx_message_writer.md#mesaj-iptali-ve-temizleme) ve [mesaj yazıcısı hata regresyonları](generic_tx_message_writer.md#doğrulama) birlikte denetlenir. Metadata tüketimi ile `ABORT` arasında sabit bir göreli sıra aranmaz. |
| Terminal ve diagnostic | Metadata yükümlülüğü ve mesaj yazıcısının gerçek cleanup'ı kapanmadan JOB_ERROR veya yeni JOB kabulü oluşmadığı doğrulanır. Commit edilmiş paket veya wire paketi oluşmamalıdır. [Diagnostic sahipliğine](#diagnostic-sahipliği) göre JOB_ERROR ile aynı kenarda hata olayı başına tek `o_INTERNAL_FAULT_P` beklenir; mesaj yazıcısının storage hatası ayrıca sayılmamalıdır. Kalıcı peer stall için sonlu kapanış veya diagnostic pulse garantisi aranmaz. |

| Host defensive pencere yerel reti, OPEN kabul edilmiş ve ARMED öncesi | Kabul ölçütü |
|---|---|
| İş matrisi | GET_RAM ve GET_REG ayrı koşumlarda sınanır. İhlal, OPEN kabul edilmişken ve `MESSAGE_ARMED_P` gelmeden oluşturulur. Ayrıca kabul edilmemiş OPEN izi sınanır; bu iz mevcut teklif kapanış kuralını izlemelidir. |
| Sıra | `ABORT`, `MESSAGE_ARMED_P`'den önce istenmemelidir. Olay sırası `MESSAGE_ARMED_P` → `ABORT` handshake'i → gerçek ABORTED_P → JOB_ERROR olmalıdır ([yerel ret kapanışı](#iptal-ve-hata-kapanışı)). |
| Borçlar | Native veya child istek ve native borç oluşmaz. Kuyruk başı tam bir kez `PTF_META_FIRE` ile serbest bırakılır. Bütün borçlar kapanmadan JOB_ERROR veya yeni iş kabulü oluşmaz. COMMIT, COMMITTED ve wire paketi oluşmaz. |
| Ayrım | TAKE öncesi GET mesaj yazıcısı hatası matrisindeki ARMED beklenmeden kapanış beklentisi bu yola uygulanmaz. |
