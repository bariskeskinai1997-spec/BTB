# COMM_SCHEDULER — Prepare/admission, epoch ve zamanlama

COMM_SCHEDULER, Engine'e aynı anda tek bir iş başlatır: işi `o_JOB_VALID` ve `o_JOB_TYPE` ile teklif eder, Engine onu `i_JOB_READY` ile kabul eder, sonuç `i_JOB_DONE_P` veya `i_JOB_ERROR_P` ile gelir. WINDOWED modda 10 ms'lik telemetry periyodunun her uygun due'su bir window açar ve window içinde telemetry, descriptor yayını, SET_RAM, GET_REG ve GET_RAM sırayla işlenir. Telemetry için Scheduler `o_TELEM_PREPARE_VALID` ile hazırlık ister, summary değerlerini alır, başlatılmayacak hazırlığı `o_TELEM_CANCEL_VALID` ile iptal eder ve `i_TELEM_RELEASED_P` pulse'ını bekler; PREPARE_ERROR'da CANCEL göndermez, Telemetry'nin kendiliğinden ürettiği pulse'ı bekler. Bir iş Engine hazırken ve WINDOWED'da kalan window süresine, RAM işi ayrıca `i_ALGORITHM_ACTIVE` ile izlenen güvenli RAM aralığına sığıyorsa kabul edilir. Mesaj üreten iş, önceki mesajın Engine sonucu ve sonuç DONE ise ayrıca `i_TX_PSB_PACKET_RELEASE_P` ile `i_TX_PACKET_TERMINAL_P` görülmeden başlatılmaz. Scheduler ayrıca `o_DESC_COMMIT_ALLOWED` ve `o_MODE_COMMIT_ALLOWED` ile REG_MAP yayınlarına izin verir ve bağımsız 10 ms'lik sayaçla `o_EPOCH_CLEAR_P` üretir.

## Amaç ve sistem konumu

Admission, Scheduler'ın bir işi Engine'e teklif etmeden önce o anki koşullarla yaptığı kabul denetimidir. Terminal, bir işin veya mesajın sonucunu kesinleştiren ve borcunu kapatan gerçek son olaydır; Scheduler sahte terminal üretmez.

Scheduler PTF'leri pop etmez, payload veya backend adresi taşımaz, kaynak türünü veya descriptor adreslerini çözmez. Summary değerleri K ve L, Telemetry Module'ün session'a özel summary'sinden gelir; REG_MAP'in sürekli özeti değildir. Session, kabul edilmiş tek telemetry işinin yürütme oturumudur.

PREPARE'i ve yürütmesi başlamamış hazırlık context'inin CANCEL'ını Scheduler üretir; PREPARE_ERROR istisnası [PREPARE, SUMMARY ve CANCEL](#prepare-summary-ve-cancel) bölümündedir. Karşı uçlar [TELEMETRY_MODULE](telemetry_module.md) ve [COMM_TRANSACTION_ENGINE](comm_transaction_engine.md) pinlerine bağlanır.

| Arayüz kuralı | Sözleşme |
|---|---|
| `o_JOB_VALID` | Teklif sunulduktan sonra geri çekilmez. |
| Engine'in teklifi kabulü | Admission sırasında hazır görülen boştaki (idle) Engine teklifi kabul edebilmelidir. Engine'e iş teklif eden tek üreticili bileşime rakip üretici eklenemez. |
| PTF kuyruk başı | Yalnız Engine `META_FIRE` ile pop edilir. Scheduler'ın yakaladığı boy, aynı kuyruk başının boyuyla eşleşmelidir. |
| Boş veya admission'dan geçemeyen kuyruk başı | Pop edilmeden sonraki sınıfa geçilir. |

## Yapılandırma ve entity arayüzü

```vhdl
entity COMM_SCHEDULER is
    port (
        i_CLK   : in std_logic;
        i_RST_N : in std_logic;

        -- REG_MAP live fan-out
        i_WINDOWED_MODE            : in std_logic;
        -- Telemetry PREPARE and summary
        o_TELEM_PREPARE_VALID : out std_logic;
        i_TELEM_PREPARE_READY : in std_logic;
        i_TELEM_SUMMARY_VALID : in std_logic;
        o_TELEM_SUMMARY_READY : out std_logic;
        i_TELEM_SUMMARY_ENABLED_COUNT : in t_telemetry_enabled_count;
        i_TELEM_SUMMARY_TOTAL_LENGTH : in t_tx_payload_length;
        o_TELEM_CANCEL_VALID : out std_logic;
        i_TELEM_CANCEL_READY : in std_logic;
        i_TELEM_PREPARE_ERROR_P : in std_logic;
        i_TELEM_RELEASED_P : in std_logic;
        o_MODE_COMMIT_ALLOWED : out std_logic;
        o_DESC_COMMIT_ALLOWED : out std_logic;

        -- Kapalı çevrimden doğrudan registered fan-out; aynı clock
        i_ALGORITHM_OUTPUT_VALID_P : in std_logic;
        i_ALGORITHM_ACTIVE         : in std_logic;

        -- PTF registered peek fan-out; no META_READY output
        i_SET_RAM_META_VALID   : in std_logic;
        i_SET_RAM_SERVICE_SIZE : in std_logic_vector(15 downto 0);
        i_GET_REG_META_VALID   : in std_logic;
        i_GET_REG_SERVICE_SIZE : in std_logic_vector(15 downto 0);
        i_GET_RAM_META_VALID   : in std_logic;
        i_GET_RAM_SERVICE_SIZE : in std_logic_vector(15 downto 0);

        -- Engine existing interface
        o_JOB_VALID         : out std_logic;
        o_JOB_TYPE          : out t_engine_job_type;
        i_JOB_READY         : in std_logic;
        i_JOB_DONE_P  : in std_logic;
        i_JOB_ERROR_P : in std_logic;
        o_JOB_CANCEL_P : out std_logic;

        -- TX PSB and TX-path observation
        i_TX_PSB_WR_READY          : in std_logic;
        i_TX_PSB_PACKET_RELEASE_P  : in std_logic;
        i_TX_WIRE_BYTE_DONE_P      : in std_logic;
        i_TX_PACKET_TERMINAL_P     : in std_logic;

        o_EPOCH_CLEAR_P           : out std_logic;
        o_TELEM_CFG_OVER_BUDGET_P : out std_logic;
        o_TELEM_MISSED_P         : out std_logic;
        o_TELEM_TIMEOUT_P        : out std_logic;
        o_TELEM_SOURCE_ERROR_P   : out std_logic
    );
end entity COMM_SCHEDULER;
```

`i_WINDOWED_MODE`, REG_MAP'in canlı mode çıkışıdır; değer kodlaması [REG_MAP `o_WINDOWED_MODE` satırındadır](reg_map.md#yapılandırma-ve-entity-arayüzü).

| Yapılandırma | Değer veya sahiplik |
|---|---|
| Sistem clock'u | Production profilinde 100 MHz. |
| Algoritma periyodu | `P=C_ALGORITHM_PERIOD_CYCLES=100000` clock (1 ms); window değildir. |
| Telemetry periyodu | Production değeri 1000000 clock (10 ms). |
| WINDOWED window periyodu | Telemetry periyodundan gelir; ayrı sayısal window girdisi yoktur. |
| Duplicate epoch periyodu | Production değeri 1000000 clock (10 ms). |
| `LIMIT(K)` | Sahibi `COMM_SCHEDULER_CONFIG_PKG`'dir. |
| `execution_budget` | `COMM_SCHEDULER_CONFIG_PKG` sahipliğinde bağlayıcı production gereksinimi: 100000 clock. [Statik LIMIT(K)](#q-j-w-ve-statik-limitk) hesabında kullanılır. |
| `byte_cost` | `COMM_SCHEDULER_CONFIG_PKG` sahipliğinde 3 clock/byte; [telemetry J](#q-j-w-ve-statik-limitk) formülündeki katsayıdır. |
| `start_deadline` | `COMM_SCHEDULER_CONFIG_PKG` sahipliğinde bağlayıcı production gereksinimi: 300000 clock. [Dinamik admission](#dinamik-admission) sırasında due'dan ölçülen yaşa uygulanır. |
| Structural maximum | Generated varsayılan 512 byte. |
| Garantili RAM işlem boyu | Varsayılan 8 byte. En büyük alias'a veya servis maksimumuna otomatik bağlanmaz. Rezervdeki SET_RAM ve GET_RAM J değerleri ile GET_RAM W değeri bu boyda hesaplanır. |
| Garantili SET_REG boyu | Production rezervinde 64 byte. Tek descriptor tablo yazmasını kapsar; servis maksimumundan otomatik türetilmez. |
| Normal SET_REG alım, doğrulama ve uygulama süresi | Garantili boydaki işlemin metadata ve payload alımının başlangıcından normal yerel doğrulama ve uygulamanın tamamlanmasına kadar RTL'den ölçülen sonlu üst sınırdır. Sayısal değeri tasarımla belirlenecek bir timing closure girdisidir. Reset bekleyen SET-stream değişmez hatası (invariant fault) yolu bu sınırın kapsamı dışındadır. |
| Engine, TX, guard ve gözlem sınırları | `C_Q_*`, `C_J_*`, `C_ACCESS_FIXED`, `C_TX_FIXED`, kesin `C_UART_BYTE_SLOT` (bir UART byte'ının hat süresi), `window_guard`, `ram_guard` ve gözlem (observation) sınırları (`observation_delay` dahil) tasarımla belirlenecek değerlerdir: gerçek bileşimden ölçülür veya türetilir; yukarıdaki seçimler bunların sayısal değerlerini belirlemez. `window_guard` ve `ram_guard`, admission eşitsizliklerine eklenen negatif olmayan clock paylarıdır. |
| Zamanlama profili | `COMM_SCHEDULER_CONFIG_PKG.C_PRODUCTION_TIMING_PROFILE` boolean sabitiyle seçilir; sabitin tek sahibi `COMM_SCHEDULER_CONFIG_PKG`'dir, generic veya ikinci bir package sabiti olarak kopyalanmaz. Profil, önceki iki satırdaki tasarımla belirlenecek değerlerin (normal SET_REG süre sınırı; Engine, TX, guard ve gözlem sınırları) değer kuralını ve [production profil kapısının](#zamanlama-ve-fiziksel-kısıtlar) iki şartının ihlal sonucunu belirler. `true` üretim profilidir: bu değerlere ölçülmemiş, doğrulanmamış veya tahmini değer atanmaz. `false` fonksiyon profilidir: bu değerleri gerçekleme seçer veya doğrulanmış koddan ölçer; değerler, bulundukları package'ın başlığında ve teslim notunda ÜRETİM DIŞI ve onaysız olarak işaretlenir. Bu tablodaki diğer seçimler iki profilde aynıdır. |
| `R_exec`, `R_tx` | Matematiksel gösterimlerdir; port veya zorunlu package sabit adı değildir. |

Periyot, bütçe, deadline ve garantili işlem boyu ürün gereksinimleridir. Maliyet, guard ve gözlem sınırları ise Engine timing profili, normal SET_REG ölçümü ve Scheduler'ın registered teklif, sınıf geçişi ve settle giderleri üzerinden [dinamik admission rezervlerine](#dinamik-admission) bağlanır. Tek yönlü türetim ve değer sahipliği [ortak package adapter'larına](ortak_rtl_package_sozlesmesi.md#comm_pkg-ve-comm_config_pkg-adapterları) uyar. Production profilinin iki yeterlilik şartı kabul assertion'larıyla denetlenir; ihlalin sonucu zamanlama profiline bağlıdır ([Zamanlama ve fiziksel kısıtlar](#zamanlama-ve-fiziksel-kısıtlar)). Üretim profilinde ölçülmemiş veya doğrulanmamış timing sınırlarına sıfır ya da tahmini değer atanmaz; fonksiyon profilinde yukarıdaki Zamanlama profili satırı uygulanır.

## Telemetry periyodu, due, window ve epoch sayaçları

Telemetry periyodu sayacı, ortak reset bırakıldıktan sonraki ilk normal yükselen clock kenarı R'de başlar; R, resetin örneklendiği kenar veya ilk ACTIVE kenarı değildir. İlk due R+1000000'da, sonrakiler 1000000 clock arayla oluşur. Sayaç FREE boyunca da ilerler ve mode geçişleri fazını değiştirmez.

Telemetry periyodu sayacı her due kenarında 0'a dönen bir faz sayacıdır: due kenarında faz 0'dır ve sonraki due'ya kadar her clock 1 artar; faz 0..999999 aralığındadır ve en az 20 bit gerektirir. Due'da 0'a dönüş periyodik ilerlemedir, aritmetik wrap değildir. Duplicate epoch sayacı bu faz sayacıyla birleştirilmez.

Window durumu tek bitlik `win_open` bayrağıyla tutulur: bayrak resette 0'dır, her uygun due'da 1, uygun olmayan her due'da 0 olur. Uygun due, WINDOWED'da yeni telemetry fırsatını ve window'u açar: `win_open`'ı 1 yapar ve sınıf kotalarını yeni window için yükler. FREE due'ları ve izinli FREE→WINDOWED gözlemiyle aynı kenardaki veya ondan önceki due'lar uygun değildir; kotaları yüklemez ve `win_open`'ı 0 yapar.

`remaining_window` ve `selected_age` ayrı register değildir; faz ve `win_open`'dan türetilir. Telemetry periyodu sayacının iç gerçekleştirimindeki serbestlik, burada tanımlanan faz gösterimi, genişlik ve faz ile `win_open`'dan türetim hükümleri içinde geçerlidir; `remaining_window` ve `selected_age`'in ayrı register olmaması hükmünü kaldırmaz ([zamanlama kısıtı](#zamanlama-ve-fiziksel-kısıtlar)). `win_open`=1 iken `remaining_window = 1000000 − faz`, `win_open`=0 iken `remaining_window` 0'dır; böylece uygun due'da `remaining_window` telemetry periyodunun clock karşılığı olan 1000000 değerini alır. Türetilmiş `remaining_window` 0..1000000 aralığındadır ve en az 20 bit gerektirir. `win_open`=1 iken `selected_age = faz`, `win_open`=0 iken `selected_age` en az `start_deadline` olan doymuş bir değerdir; production kapısı `window_cycles >= start_deadline` koşulunu zorladığından bu değer `selected_age+1 <= start_deadline` karşılaştırmasında aynı sonucu verir. Yaş `start_deadline`'da doyurularak temsil edilirse 0..300000 aralığı en az 19 bit gerektirir. Admission, S seçimi, skip ve MISSED karşılaştırmaları bu türetilmiş değerlerle aynen yapılır.

Bu yüklemeler önceki WINDOWED hazırlık veya cleanup borcu sürerken de yapılır; borç due'yu kaydırmaz. Borç, önceki telemetry context'inin kapanmasının hâlâ beklendiğini anlatır. Yüklemeler hazırlık, serbest bırakma ve `JOB_WAIT` dahil bütün kontrol fazlarında uygulanır.

Türetilmiş `remaining_window` uygun due'da 1000000 değerini alır ve PREPARE, ret ve cleanup dahil her clock 1 azalır; uygun olmayan due kenarında 0'a iner ve sonraki uygun due'ya kadar 0'da kalır. 0 değeri window sınırıdır. Deadline sayaçları her clock ilerler. Temizlik süresi sayaçlara geri eklenmez. Yeni fırsat sayaçları eski prepared veya kabul edilmiş context'in sahipliğini, terminal gözlemlerini, completion deadline'larını ve ilk sebep kayıtlarını yenilemez ([TX ledger ve terminal gözlemleri](#tx-ledger-ve-terminal-gözlemleri)).

WINDOWED'da her sınıftan window başına en çok bir iş kabul edilir. Kota `JOB_FIRE`'da tüketilir; işin hatayla bitmesi kotayı geri vermez. Kota yenilemesi eski işi yeniden kabul etmez ve sahiplik koşullarını kaldırmaz. Algoritma periyodu ve duplicate epoch window'u etkilemez.

Duplicate epoch sayacı resetten başlayan bağımsız bir sayaçtır: her 1000000 clock'luk periyotta bir clock'luk `o_EPOCH_CLEAR_P` üretir; bu pulse [GET_RAM_DUPLICATE_GUARD](get_ram_duplicate_guard.md)'ın seen listesini boşaltır. Sayacın fazı telemetry periyoduna, window'a, due yüklemelerine, trafiğe, telemetry'ye ve mode geçişlerine bağlı değildir. Reset sonrası ilk `o_EPOCH_CLEAR_P` anı belirlenmemiştir ve R'ye bağlanmaz; kesin bir başlangıç waveform'u beklenmez.

## WINDOWED sırası ve S'siz skip

WINDOWED'da her uygun due bir window açar ve window içinde şu sıra izlenir:

```text
Telemetry PREPARE / admission / execution veya skip
→ descriptor / SET_REG live-apply fırsatı
→ SET_RAM
→ GET_REG
→ GET_RAM
→ window sınırına kadar bekleme
```

SET_REG verisi Dispatcher → REG_MAP yolundan geçer; Scheduler SET_REG için Engine işi üretmez. Live-apply adımında `o_DESC_COMMIT_ALLOWED` açılır ve REG_MAP tamamlanmış pending shadow güncellemesini LIVE tabloya yayınlayabilir; bu, o anda gelen host paketinin uygulandığı anlamına gelmez. [REG_MAP commit koşulları](reg_map.md#shadowdan-livea-commit) uygulanır.

| Koşul | Davranış |
|---|---|
| Due, izinli FREE→WINDOWED gözlemiyle aynı kenarda veya ondan öncedir | Yeni fırsat açılmaz; bu due ve aynı kenardaki output S seçemez ve S'siz deadline veya window skip'i oluşmaz. PREPARE, CANCEL, `RELEASED_P`, JOB veya ledger borcu oluşturulmaz. Önceki kabul edilmiş ledger ve aynı kenarda gelenler dahil gerçek terminal gözlemleri korunur. |
| Önceki WINDOWED hazırlık veya cleanup borcu sürerken uygun due gelir | Sayaç yüklemeleri ve [cleanup sonrası seçim](#telemetry-fırsatı-seçimi-s) koşulları uygulanır. Eski borçlar ve sunulmuş teklifler korunur. |
| Borç birden çok uygun due boyunca sürer | Yaş veya window sınırında kapanan ya da sonraki due tarafından geride bırakılan, henüz açık S'siz fırsat bir kez diagnostic üretmeden skip olur. Kapanmış fırsat tekrar sayılmaz; birikmiş fırsatlar yürütülmez. Skip eski prepared veya kabul edilmiş context'i iptal etmez; CANCEL, `RELEASED_P`, JOB, bank veya wire borçlarını kapatmaz ve hayali terminal üretmez. |
| Kenar öncesi durumda S seçilmemiştir | `selected_age+1 <= start_deadline` koşulunun ilk sağlanamadığı kenar ile `remaining_window=0` kenarından önce geleni fırsatı diagnostic üretmeden skip ile kapatır. Kapanış, aynı kenardaki `ram_safe` OUTPUT_VALID'e önceliklidir; o output S'yi seçemez. İki tetikleyici aynı kenardaysa tek skip oluşur. Bu kapanış MISSED veya kabul edilmiş işin TIMEOUT'u sayılmaz. |
| S'siz fırsat kapanmıştır | Bu fırsat için PREPARE, CANCEL, `RELEASED_P`, JOB veya ledger rezervasyonu üretilmez; cleanup veya Engine terminali beklenmez. Önceki kabul edilmiş ledger ve telemetry kapanış gözlemleri korunur. Aynı window'da descriptor / SET_REG adımına ve host sınıf sırasına geçilir. Yeni telemetry fırsatı sonraki due'da aranır. |
| Bir PTF sınıfı geçilmiştir | Aynı window'da önceki sınıfa dönülmez. |

[Dinamik admission](#dinamik-admission) içindeki `start_deadline`, kaynak bütçesi reddi dışındaki bekleme koşullarının (S sonrası admission'ın geçici koşulları dahil) beklenmesini sınırlar; kaynak bütçesi reddi bekletilmez. Borç sırasındaki S'siz skip de apply → SET_RAM → GET_REG → GET_RAM sırasını, mevcut apply izinlerini ve her sınıfın admission ve sahiplik koşullarını korur; bu nedenle diğer sınıflar belirsiz süre bloke edilmez. Süresi bitmiş window'da yeni iş kabulü garanti edilmez.

## Telemetry fırsatı seçimi (S)

S, açık fırsatta telemetry için seçilen Algorithm `i_ALGORITHM_OUTPUT_VALID_P` kenarıdır. S yokluğu kenar öncesi durumdan değerlendirilir. Açık fırsatta OUTPUT_VALID, yalnız geldiği kenarda S yoksa ve şu koşulların hepsi sağlanıyorsa S'yi seçer:

- cleanup koşulu (aşağıda),
- `ram_safe` ([Fiziksel RAM koruması](#fiziksel-ram-koruması)),
- `selected_age+1 <= start_deadline`,
- `remaining_window>0`.

`selected_age`'in referansı WINDOWED'daki en son uygun due sınırıdır; değeri [faz ve `win_open`'dan türetilir](#telemetry-periyodu-due-window-ve-epoch-sayaçları). Yaş, önceki hazırlık veya cleanup borcunu bekleme dahil S öncesindeki bütün beklemeyi kapsar; cleanup bitişi, S, PREPARE veya admission başlangıcı yaşı yeniden başlatmaz. Önceki borç bulunmayan bir uygun due ile aynı kenarda gelen OUTPUT_VALID bu koşullarla kabul edilir.

S'de `selected_ram_valid=1` ve `selected_ram_remaining=remaining_to_protection` yakalanır. Bu countdown ayrı azalır; sonraki output onu yenilemez. Q yeterliliği [dinamik admission](#dinamik-admission) sırasında denetlenir.

Önceki hazırlık veya cleanup borcu sürerken yeni S seçilmez ve PREPARE başlatılmaz. Cleanup, önceki telemetry context'inin kapanış gözlemlerinin tamamlanmasıdır; gerekli gözlemler [TX ledger ve terminal gözlemleri](#tx-ledger-ve-terminal-gözlemleri) bölümündedir. Son gerekli gerçek Scheduler gözlemi E kenarında kaydedilmişse seçim en erken E+1'de, o kenardaki OUTPUT_VALID ve yukarıdaki S koşullarıyla yapılır. E'nin due ile aynı kenar olması bu sınırı atlatmaz. Güvenli output yoksa fırsat S'siz bekleme ve kapanış kuralını izler. Birden çok due beklenmişse yalnız en son due'nun hâlâ açık fırsatı değerlendirilir; eski output'lar veya fırsatlar biriktirilmez.

## PREPARE, SUMMARY ve CANCEL

Settle ve PREPARE akışı yalnız S seçilmiş fırsata uygulanır: cleanup sonrası seçimden sonra DESC inhibit settle'ı ve yeni PREPARE ve SUMMARY akışı gelir. Eski summary veya seçilmiş RAM countdown'u yeni fırsata taşınmaz. [S'siz skip](#windowed-sırası-ve-ssiz-skip) aşağıdaki hazırlık sonuçlarından ayrıdır.

| Sinyal veya olay | Zamanlama ve davranış |
|---|---|
| `o_DESC_COMMIT_ALLOWED` | Scheduler önce 0 üretir. Registered çıkış F kenarında düşerse REG_MAP onu F+1'de örnekler; PREPARE en erken F+2'de sunulur. Bu bekleme settle'dır; eşdeğer belgelenmiş settle kullanılabilir. |
| PREPARE_FIRE | PREPARE_ERROR istisnası dışında SUMMARY beklenir. |
| SUMMARY_FIRE | K (`i_TELEM_SUMMARY_ENABLED_COUNT`) ve L (`i_TELEM_SUMMARY_TOTAL_LENGTH`) yakalanır. |
| JOB_FIRE | Telemetry işinin `o_JOB_VALID` ve `i_JOB_READY` ile kabulüdür; Scheduler bundan sonra prepared CANCEL kullanmaz. Telemetry yürütmesinin START'ını yalnız Engine üretir. |

Prepared context, PREPARE taraması ve SUMMARY kabulünden sonra Engine START'ı veya Scheduler CANCEL'ı gelene kadar saklanan hazırlık durumudur. Hazırlık sonucu şu tabloya göre işlenir:

| Summary veya hazırlık sonucu | İşlem |
|---|---|
| K=0 ve L=0 | Normal boş sonuç kabul edilir. Prepared context için CANCEL üretilir ve `RELEASED_P` beklenir. Diagnostic üretilmez. |
| K>0 ve L>LIMIT(K) | Bir CFG_OVER_BUDGET üretilir. CANCEL gönderilir ve `RELEASED_P` beklenir. |
| S seçilmiş, statik denetimden geçmiş ve boş olmayan hazırlanmış fırsatta JOB_FIRE olmadan `start_deadline` sınırı ilk aşılmıştır veya [kaynak bütçesi reddi](#dinamik-admission) (iki rezerv eşiği ya da Q eşitsizliği) oluşmuştur | İki tetikleyicide de bir MISSED üretilir. CANCEL gönderilir ve `RELEASED_P` beklenir. Kaynak bütçesi reddinde bu ret anında, `start_deadline` durumunda sınırın ilk aşıldığı kenarda olur. |
| Sonuç geçerli ve admission'dan geçiyor | Engine'e `JOB_TELEMETRY` teklif edilir. |
| PREPARE üreticisinin değişmez (invariant) hatası (`i_TELEM_PREPARE_ERROR_P`) | Yerel fırsat iptal edilir; CANCEL gönderilmez ve Telemetry SUMMARY sunmaz. Telemetry'nin kendiliğinden ürettiği `RELEASED_P` beklenir; bu pulse görülmeden DESC inhibit çözülmez. Kabul edilmiş Engine işi olmadığından job terminali beklenmez. PREPARE_ERROR top-level'da INTERNAL_FAULT sayılır. |

Yukarıdaki tablodaki bütün CANCEL tetikleyicileri SUMMARY'den yakalanan K/L'ye bağlıdır. [Genel CANCEL sahiplik sözleşmesine](telemetry_module.md#yapılandırma-ve-entity-arayüzü) göre Scheduler, FREE'deki eski prepared context kapanışı dahil CANCEL'ı yalnız tamamlanmış SUMMARY kabulünden sonra ve JOB_FIRE öncesinde üretir. [SUMMARY_FIRE VALID'i kapattığından](telemetry_module.md#handshake-sözleşmeleri) bu iptal izlerinde bekleyen SUMMARY aktarımı aranmaz. `o_TELEM_CANCEL_VALID` ve `i_TELEM_CANCEL_READY` handshake'inden sonra kalan descriptor request ve response borçlarını gerçek handshake ile kapatmak Scheduler'ın yükümlülüğü değildir: Scheduler bu borçların kapandığını [Telemetry](telemetry_module.md#prepared-cancel) tarafından üretilen `i_TELEM_RELEASED_P` pulse'ıyla gözler ve bu pulse'ı bekler. Scheduler iptal boyunca `o_TELEM_SUMMARY_READY`'yi 1 tutar; sunulmuş ve henüz kabul edilmemiş SUMMARY varsa handshake'ini tamamlar.

## Descriptor ve MODE commit izinleri

| İzin sinyali | Açılma koşulu ve zamanlama |
|---|---|
| `o_MODE_COMMIT_ALLOWED` | WINDOWED'da aktif window sonundaki bekleme adımında, FREE turunun MODE poll adımında veya WINDOWED'da window başlamamışsa güvenli noktada açılır. Güvenli nokta, prepared borcun gerçek `RELEASED_P` ile kapanmasından sonra ve ilk PREPARE veya `o_JOB_VALID` teklifinden öncedir. F kenarında registered olarak açılırsa REG_MAP F+1'de LIVE MODE'u commit eder; Scheduler canlı MODE'u en erken F+2'de izinli gözlem olarak kullanır. Eşdeğer belgelenmiş settle kullanılabilir. |
| `o_DESC_COMMIT_ALLOWED` | WINDOWED descriptor / SET_REG live-apply adımında veya FREE descriptor apply adımında açılır. DESC inhibit açılmayı engeller. REG_MAP'in izni örnekleyip commit etmesi için temel (baseline) durumda iki tam cycle'lık fırsat korunur. |

İzinler diğer kontrol fazlarında 0'dır ve ilgili noktadan sonraki ilk PREPARE veya `o_JOB_VALID` teklifinden önce düşer. Bu kurallar faz adlarına değil olay noktalarına bağlıdır.

DESC inhibit, Scheduler'ın `o_DESC_COMMIT_ALLOWED`'ı 0 tutarak REG_MAP'in bekleyen descriptor değişikliklerini LIVE tabloya yayınlamasını engellemesidir; böylece Telemetry hazırlık ve yürütme boyunca aynı canlı tabloyu okur. Aktif telemetry'de inhibit, Engine JOB terminali ve Telemetry `RELEASED_P`'nin ikisi de görülmeden çözülmez.

| Koşul | Davranış |
|---|---|
| Descriptor / SET_REG live-apply adımında DESC inhibit sürmektedir; Engine job terminali veya Telemetry `RELEASED_P` henüz görülmemiştir | Scheduler `o_DESC_COMMIT_ALLOWED`'ı açmadan SET_RAM'e geçer. SET_RAM, GET_REG ve GET_RAM bloke edilmez. |
| Descriptor yayını inhibit nedeniyle ertelenmiştir | Pending shadow → LIVE yayını, inhibit çözüldükten sonraki ilk uygun apply adımına (sonraki window veya FREE turu) kalır. |

DESC inhibit yalnız descriptor domain'ine uygulanır. DESC inhibit çözülmesini denetleyen assertion, Engine JOB terminali ile RELEASED gözlemleri arasında göreli sıra zorlamaz; iki gözlemin aynı kenarda gelmesi geçerlidir. Jobsız prepared CANCEL ve PREPARE_ERROR yollarında [gerçek RELEASED koşulu](#prepare-summary-ve-cancel), hazırlık başlatmayan S'siz dalda [WINDOWED skip kuralı](#windowed-sırası-ve-ssiz-skip) uygulanır.

## Mode geçişleri, FREE turları ve kontrol fazları

Scheduler MODE'u yalnız izinli poll ve settle noktasında, REG_MAP'in canlı çıkışından (`i_WINDOWED_MODE`) gözler.

| Geçiş veya tur | Davranış |
|---|---|
| WINDOWED→FREE | Aktif window sonunda yapılır. Window başlamamışsa prepared borç kapatılarak güvenli noktada geçilebilir. Güvenli nokta, prepared borcun gerçek `RELEASED_P` ile kapanmasından sonra ve ilk PREPARE veya `o_JOB_VALID` teklifinden öncedir; bu nokta [`o_MODE_COMMIT_ALLOWED` izin tablosunda](#descriptor-ve-mode-commit-izinleri) açılma koşulu olarak yer alır. |
| Mode değişikliği | Kabul edilmiş job'u kesmez. |
| FREE turu | Sınırlı sınıf kotasıyla descriptor apply → SET_RAM → GET_REG → GET_RAM → MODE poll sırasını izler. Sınıf kotası yalnız sınırlıdır; değeri gerçeklemeye bırakılmıştır. |
| FREE'de telemetry | Yeni telemetry başlatılmaz. Eski prepared context, [genel CANCEL sahiplik sözleşmesine](telemetry_module.md#yapılandırma-ve-entity-arayüzü) göre tamamlanmış SUMMARY kabulünden sonra ve JOB_FIRE öncesinde üretilen CANCEL ve gerçek `RELEASED_P` ile kapatılır. FREE geçişi PREP evresinde erken CANCEL yetkisi vermez. PREPARE_ERROR için SUMMARY ve CANCEL olmadan gerçek `RELEASED_P` beklenen [istisna yolu](#prepare-summary-ve-cancel) uygulanır. |
| FREE→WINDOWED | M, Scheduler'ın canlı MODE geçişini izin ve settle kuralıyla gözlediği kenardır; SET kabulü veya REG_MAP commit kenarı değildir. Fırsatı M'den kesinlikle sonraki ilk due açar. M ile aynı kenardaki due ve birikmiş eski due'lar kullanılmaz. |

Kontrol fazlarının adları uyarlanabilir. Prepared veya kabul edilmiş sahiplik faz değişiminde korunur.

| Faz grubu | Kontrol fazları ve geçişler |
|---|---|
| Mode ve fırsat | `MODE_OPEN/SETTLE`, `WAIT_DUE/OUTPUT`. İzinli FREE→WINDOWED gözleminden sonra `WAIT_DUE/OUTPUT` yalnız sonraki uygun due'yu kullanır. `MODE_OPEN/SETTLE` telemetry periyodunu başlatmaz ve fazını yeniden ayarlamaz. S'siz WINDOWED kapanışında doğrudan `APPLY` adımına ve host sınıf sırasına ilerlenir. |
| Hazırlık | `DESC_INHIBIT_SETTLE`, `PREPARE_OFFER/SUMMARY` |
| Telemetry | `TELEM_STATIC/ADMIT/CANCEL/RELEASE` |
| Host | `HOST_CAPTURE/COST/ADMIT/OFFER` |
| Yürütme ve tur sonu | `JOB_WAIT`, `APPLY`, `WINDOW_REST`, `FREE_NEXT` |

## Fiziksel RAM koruması

Algoritma fazı sayacı normal kenarda `current_phase=pre_phase+1` ile ilerler ve yeni ACTIVE yükselişinde `phase=0` olur; sayaç P'de saturate olur.

Beklenen ACTIVE yükselişi gelmezse faz geçersizleşir ve yeni RAM işi kabul edilmez. Sayaç P'de saturate olduğundan `remaining_to_protection` (aşağıdaki formül) sıfırda kalır; RAM işinin admission'ı `remaining_to_protection >= 1+Q+ram_guard` gerektirir ([Dinamik admission](#dinamik-admission)). `Q` ve `ram_guard` negatif olmayan sınırlar olduğundan sıfır kalan süreyle yeni RAM işi kabul edilmez.

Algoritma bütün RAM etkilerini `i_ALGORITHM_ACTIVE` aralığında tamamlar. `i_ALGORITHM_OUTPUT_VALID_P` yalnız sonucu bildirir; RAM ancak ACTIVE düştüğünde boş sayılır. Sabit 20 µs çalışma süresi varsayılmaz.

Scheduler sonraki korumalı ACTIVE başlangıcını gözlenen fazdan hesaplar. Fiziksel başlangıç B ile registered fan-out örneklemesi E arasında baseline bir clock gecikme varsa bu gecikme (`observation_delay`) faz hesabından düşülür:

```text
remaining_to_protection = max(0, P - current_phase - observation_delay)
ram_safe = phase_valid AND NOT ACTIVE
           AND remaining_to_protection > ram_guard
```

RAM koruması FREE modda da uygulanır. Normal RAM işi yalnız bütünüyle sığacaksa başlatılır; access'ler arasında pause/resume yapılmaz.

## Q, J, W ve statik LIMIT(K)

### Q, J ve W

| Bound | Başlangıç ve bitiş |
|---|---|
| Q | JOB_FIRE'dan son olası RAM etkisine ve bekleyen okuma dönüşüne kadar; bütün hazırlık ve beklemeleri içeren üst sınır. |
| J | JOB_FIRE'dan Scheduler'ın gerçek Engine terminalini gözlemesine kadar üst sınır. |
| W | Gerçek TX PSB commit'inden (TX paketinin `LAST` ile ve taşma olmadan bitip okunmak üzere PSB kuyruğuna alınmasından) bank serbest bırakma ve paket terminali gözlemlerinin tamamlanmasına kadar üst sınır. |

Host işlerinin (SET_RAM, GET_RAM, GET_REG) formüllerinde N, kuyruk başından yakalanan byte cinsinden servis boyudur (ilgili `*_SERVICE_SIZE` girişi); telemetry formüllerinde bunun yerine SUMMARY'den gelen L kullanılır. Her işte `0<=Q<=J` olmalıdır; GET_REG için `Q=0` ve `J>0`'dır. JOB_FIRE öncesindeki ilk PREPARE taramasının süresi countdown'dan düşer, Q ve J'ye eklenmez. START sonrasındaki ikinci descriptor taraması, access ve terminal maliyetleri Q ve J'ye dahildir.

```text
SET_RAM:   Q=C_Q_SET+N; J=C_J_SET+N
GET_RAM:   Q=C_Q_GRAM+3N; J=C_J_GRAM+3N
GET_REG:   Q=0; J=C_J_GREG+2N
TELEMETRY: Q=C_Q_TLM+ACCESS_COST(K)+3L
           J=C_J_TLM+ACCESS_COST(K)+3L
ACCESS_COST(K)=K*C_ACCESS_FIXED     -- compile-time tablo
```

| Parametre veya maliyet | Tanım |
|---|---|
| `byte_cost` | BRAM controller ISSUE/WAIT/HOLD üst sınırı: 3 clock/byte. UART byte süresini (`C_UART_BYTE_SLOT`) içermez. |
| Ortak worst-case profil | REG okuma hazırlığını ve `GENERIC_TX_MESSAGE_WRITER`'ın 2 clock'luk kabul temposunu kapsar. Daha yavaş backend için katsayı yeniden belirlenir. |
| Sabit terimler | Başlangıcı, ikinci taramanın bütün slotlarını, sonlu stall'ları ve başarı ile iptal kapanışlarını kapsar. |

### UART W bütçesi

```text
WIRE_BYTES = 13 + payload_length
W = C_TX_FIXED + WIRE_BYTES*C_UART_BYTE_SLOT
```

8N1 çerçevesi byte başına 10 hat biti kullanır. Nominal 100 MHz ve 921600 baud'da bir karakterin teorik süresi yukarı yuvarlanınca 1086 clock'tur. 1087 clock'luk byte süresi kullanılırken registered sonraki byte kabulü ile refill bileşiminin bu sınıra uyduğu doğrulanmalıdır; refill daha yavaşsa süre büyütülür. Byte sayısıyla artan boşluklar sabit terime katılmaz.

| Sabit | Kapsam |
|---|---|
| `C_TX_FIXED` | 5 byte'lık metadata yakalama, sınıflandırma, yalnız GET_RAM'de en uzun ters tarama, ilk byte hazırlığı, son BYTE_DONE'dan terminale ve gözleme kadar geçen süre ve izinli cleanup maksimumları. |

### Statik LIMIT(K)

```text
LIMIT(0)=0
fixed(K)=C_J_TLM+ACCESS_COST(K)
fixed(K)>=execution_budget → LIMIT(K)=0
aksi:
LIMIT(K)=min(structural_max,
             floor((execution_budget-fixed(K))/byte_cost))
```

| Parametre veya sınır | Sözleşme |
|---|---|
| `execution_budget` | Kabul edilmiş telemetry'nin J değeri için statik clock üst sınırıdır. RAM işinin zaman korumasından (`ram_safe`, `remaining_to_protection`, Q ve `ram_guard`), window uzunluğundan veya `window_guard`'dan türetilmez. |
| `LIMIT(K)` | K>0 ve `fixed(K)<execution_budget` için `C_J_TLM+ACCESS_COST(K)+byte_cost*L <= execution_budget` koşulunu sağlayan, `structural_max` ile sınırlı en büyük L'dir. `start_deadline` ve host rezervi hesaba girmez. |
| Production tam boy desteği | [Production profil kapısının](#zamanlama-ve-fiziksel-kısıtlar) (a) şartını sağlayan seçili 512 byte'lık profilde `LIMIT(8)=512` olur; K=1..8 için artmama değişmezi ve structural tavan nedeniyle `LIMIT(1..8)=512` olur. `LIMIT(0)=0` ayrı bir işaret değeridir (sentinel). Generated maksimum düzenlenebilir; 512 bütün profiller için sabit değildir. |

RAM işinin zaman koruması (`ram_safe`, `remaining_to_protection`, Q ve `ram_guard`), window uzunluğu ve `window_guard` [dinamik admission](#dinamik-admission) sırasında denetlenir. Statik kontrolden geçmek, işin o anda başlatılacağını garanti etmez.

RAM descriptor'ının SOURCE ve LENGTH hizası ile span'inin tek generated alias block içinde kalması [REG_MAP candidate kabulünde](reg_map.md#set-alımı-ve-candidate-uygulama) denetlenir; bu denetim Scheduler admission'ına ait değildir. Gerçek fiziksel RAM kapasitesine sığma, [Engine](comm_transaction_engine.md#zamanlama-ve-fiziksel-kısıtlar) ve [controller](algorithm_bram_access_controller.md#geçerli-komut) sözleşmelerindeki entegrasyon önkoşuludur.

## Dinamik admission

A admission kenarı, H iş kabul (JOB_FIRE) kenarıdır; registered teklif baseline'ı `H=A+1`'dir. Kuyruk başı hazır ve kararlı olmalıdır. Scheduler Engine READY, zaman ve faz, bank ve TX koşullarını birlikte değerlendirir:

```text
WINDOWED bütün işler: remaining_window >= 1+J+window_guard
RAM işi: ram_safe AND remaining_to_protection >= 1+Q+ram_guard
Telemetry: selected_ram_valid
           AND selected_ram_remaining >= 1+Q+ram_guard
           AND selected_age+1 <= start_deadline
Mesaj üreten iş: TX ledger boş AND TX PSB writer hazır
WINDOWED mesaj: remaining_window >= 1+J+W+window_guard
```

| Parametre | Tanım |
|---|---|
| `remaining_window` | En son uygun due'nun WINDOWED window'unda kalan clock sayısıdır; faz ve `win_open`'dan türetilir ve [sayaç kuralları](#telemetry-periyodu-due-window-ve-epoch-sayaçları) uygulanır. `win_open`=1 iken `remaining_window >= X` karşılaştırması genişletilmiş toplamla `faz + X <= 1000000` olarak da yazılabilir; `win_open`=0 iken pozitif X için sağlanmaz. |
| `start_deadline` | En son uygun due'dan ölçülen `selected_age` ile karşılaştırılan telemetry admission ve MISSED sınırıdır. Kabul edilmiş işin TIMEOUT deadline'ı değildir. Yalnız admission'ın geçici koşullarının beklenmesini sınırlar; kaynak bütçesi reddi bu sınırı beklemez. |
| `selected_ram_remaining` | S'de yakalanan RAM countdown'udur. Q eşitsizliği yalnız admission'da denetlenir; S seçim koşulu değildir. Eşitsizliğin sağlanamaması kaynak bütçesi reddidir. |
| `J_TLM`, `W_TLM` | Fırsatın S sonrasında tamamlanan PREPARE ve SUMMARY akışından gelen gerçek K ve L değerleriyle hesaplanan [J](#q-j-ve-w) ve [W](#uart-w-bütçesi) bound'larıdır: `J_TLM=C_J_TLM+ACCESS_COST(K)+3L`; `payload_length=L` için `W_TLM=C_TX_FIXED+(13+L)*C_UART_BYTE_SLOT`. S öncesinde değerlendirilmez. |
| `R_exec` | Şu sürelerin konservatif toplamıdır: production profilindeki bir 64 byte'lık SET_REG için [metadata ve payload alımının başlangıcından normal doğrulama ve uygulamanın tamamlanmasına](reg_map.md#set-alımı-ve-candidate-uygulama) kadar RTL'den ölçülen sonlu üst sınır, garantili RAM boyundaki bir SET_RAM ve bir GET_RAM işinin [J bound'ları](#q-j-ve-w), registered teklif, sınıf geçişi ve settle giderleri. Normal SET_REG bound'u bu toplam üzerinden [production profil kapısının](#zamanlama-ve-fiziksel-kısıtlar) (b) şartına girer. |
| `R_tx` | Aynı garantili RAM boyundaki GET_RAM cevabının [W bound'udur](#uart-w-bütçesi); COMMIT'ten gerçek bank serbest bırakma ve paket terminali gözlemlerine kadar geçen süreyi kapsar. |

Host işlerinin WINDOWED koşulları telemetry varken de geçerlidir. Cleanup sonrasındaki S seçimi admission değildir: yeni fırsatın SUMMARY değerleri, seçimde yakalanan RAM countdown'u, TX ledger ve bank koşulları ve registered teklif sınırı admission'da ayrıca uygulanır. Eski işin J ve W başlangıçları yenilenmez.

WINDOWED telemetry admission'ında iki ek koşulun ikisi de sağlanmalıdır:

| Denetim | Kabul koşulu |
|---|---|
| Telemetry yürütmesi ve gelecekteki host yürütme rezervi | `remaining_window >= 1+J_TLM+R_exec+window_guard` |
| Telemetry ile gelecekteki host yürütme ve TX rezervleri | `remaining_window >= 1+J_TLM+W_TLM+R_exec+R_tx+window_guard` |

Rezerv; o anki host trafiğine, READY'ye, pending durumuna veya kuyruk başı doluluğuna göre azaltılmaz. [Genel mimarideki host rezervi](../00_GENEL_MIMARI/haberlesme_sistemi_genel_mimarisi.md#tutarlılık-ve-kapasite-sınırları) bu koşullarla korunur. [Production profil kapısı](#zamanlama-ve-fiziksel-kısıtlar), her fırsatta yapılan admission'ın yerine geçmez.

Window, J, W ve `window_guard` eşitsizlikleri, iki telemetry rezerv eşiği ve Q yeterliliği yalnız admission'da uygulanır; `execution_budget` değerinden statik olarak türetilmez.

GET_REG [WINDOWED sırasındaki](#windowed-sırası-ve-ssiz-skip) yerini ve admission koşullarını korur; GET_REG için `ram_safe` aranmaz. FREE modda global window koşulu uygulanmaz; sonlu J ve W, TX kapasitesi ve RAM işinin Q koruması sürer, yeni telemetry işi başlatılmaz ve [genel mimarideki mod tablosu](../00_GENEL_MIMARI/haberlesme_sistemi_genel_mimarisi.md#tutarlılık-ve-kapasite-sınırları) uygulanır.

ADMIT mevcut countdown değerini kullanır; ilk PREPARE taramasında ve COST_CALC pipeline'ında geçen süre geri eklenmez. S sonrasında statik olarak geçerli, legal ve boş olmayan bir telemetry iki rezerv eşiğinden birini veya Q eşitsizliğini sağlayamazsa bu bir kaynak bütçesi reddidir: [tek MISSED ve prepared CANCEL→RELEASED yolu](#prepare-summary-ve-cancel) uygulanır; CFG_OVER_BUDGET veya kabul edilmiş iş TIMEOUT'u oluşmaz. Kaynak bütçesi reddi bekletilmez: seçilmiş RAM countdown'u ayrı azalır, sonraki output onu yenilemez ve window da azalır; bu koşullar zamanla düzelmez. Ret, saptandığı admission kenarından sonra `start_deadline` sınırı beklenmeden tek MISSED ve prepared CANCEL→RELEASED ile kapanır. Engine READY, TX ledger ve TX PSB yazıcısının (yazma tarafı) hazır olması gibi geçici koşullar ise `selected_age+1 <= start_deadline` sınırına kadar beklenir; sınır ilk aşıldığında MISSED kapanışı olur.

Yürütme ve UART TX rezervleri ayrıdır. Full-duplex bağlantıda host SET'in RX hat süresi `R_tx`'e eklenmez; RX FIFO taşmazlığı ve işlem kabul süreleri bu sürümde garanti edilmez ve `R_tx`'e eklenmez ([no-burst profili](../03_PROTOCOL_ICD/packet_and_command_spec.md#işlem-akışları-ve-kullanım-prosedürleri)). SET_REG'in reset bekleyen [SET-stream invariant fault yolu](reg_map.md#set-stream-fault) normal sonlu servis bound'una dahil değildir.

## TX ledger ve terminal gözlemleri

Aynı anda en fazla bir mesaj üreten job ve paket borcu bulunur; TX PSB iki banklıdır. Yeni GET veya telemetry işi, önceki mesajın Engine sonucu görülmeden başlatılmaz: `i_JOB_ERROR_P` rezervasyonu kapatır, `i_JOB_DONE_P` sonrasında ayrıca bank serbest bırakması ve fiziksel paket terminali beklenir. Engine boştayken ve `ram_safe` sağlanırken SET_RAM, eski UART paketi sürerken çalışabilir.

TX ledger, mesaj üreten tek açık işin (GET_RAM, GET_REG veya telemetry) kaydıdır ve en az şu alanları tutar: `outstanding`, `engine-terminal-seen`, `bank-release-seen`, `wire-terminal-seen`, completion bound, `is-telemetry` ve `diagnostic-reported`. `-seen` alanları ilgili gerçek terminal olayının gözlendiğini kaydeder. Host GET_RAM ve GET_REG işlerinde completion bound, ledger'ın ve admission'ın kullandığı JOB_FIRE referanslı `J+W` üst sınır kaydıdır; TIMEOUT, `o_JOB_CANCEL_P` ve deadline davranışı yalnız kabul edilmiş telemetry'ye aittir ([deadline'lar](#telemetry-diagnosticleri-ve-deadlinelar)). Host işinin diagnostic'i Engine'de JOB_ERROR terminaliyle kalır ([Diagnostic sahipliği](comm_transaction_engine.md#diagnostic-sahipliği)); `diagnostic-reported`, Scheduler'ın telemetry sebep latch'idir. Sonsuz peer stall'da sonlu kapanış varsayılmaz.

| Olay veya değer | Ledger davranışı |
|---|---|
| Mesaj işinin JOB_FIRE'ı | Rezervasyon açılır. |
| Başlangıç byte üst sınırı | Host mesaj işlerinde `13+N`; telemetry'de `payload_length=L` için `13+L`. |
| Tamamlanma üst sınırı | JOB_FIRE'dan ölçülen `J+W`, konservatif birleşik üst sınırdır. W'nin başlangıcı Engine DONE değildir. |
| Giriş pulse'ları | Ana FSM'in her durumunda kaydedilir. |
| `i_TX_WIRE_BYTE_DONE_P` | Byte ilerlemesi yalnız gözlem, doğrulama ve assertion amacıyla kaydedilir. Ledger kapanışını, JOB_FIRE referanslı J ve J+W deadline'larını, statik `C_UART_BYTE_SLOT` tabanlı W bütçesini veya admission durumunu güncellemez. Bu gözlem için port veya register eklenmez. |
| SET_RAM terminali | Eski TX ledger'ını etkilemez. |
| Mode değişikliği, window sonu veya yeni uygun due | Kabul edilmiş ledger'ı silmez. Yeni fırsat sayaçları eski Engine, Telemetry `RELEASED_P`, bank ve wire gözlemlerini, completion deadline'larını, `diagnostic-reported` alanını ve ilk terminal sebebini yenilemez. |
| Engine ERROR (`i_JOB_ERROR_P`) | Commit oluşmamıştır: mesaj iptal edilir ve bank yazıcı (yazma) tarafında bırakılır. Rezervasyon, gerçek Engine cleanup terminali olan ERROR ile kapanır. Okunacak commit edilmiş paket veya beklenecek PSB okuyucu ya da wire terminali yoktur. Telemetry'nin eksik `RELEASED_P` gözlemi ayrıca beklenir. |
| Engine DONE (`i_JOB_DONE_P`) | Mesaj commit edilmiştir; PSB bank serbest bırakması ve wire terminali beklenir. |
| Aktif telemetry'nin JOB terminali ve Telemetry `RELEASED_P` | İkisi bağımsız saklanır ve göreli sıraları garanti değildir: `RELEASED_P`, JOB_DONE veya JOB_ERROR'dan önce, aynı kenarda veya sonra gelebilir. Faz ve window geçişleri, yeni uygun due ve commit edilmemiş TX rezervasyonunun ERROR ile kapanması bu gözlemleri veya eksik `RELEASED_P` beklemesini silmez. Bu ikili, commit edilmiş mesajın bağımsız bank ve wire borçlarını kapatmaz. |
| Yeni S için son cleanup gözlemi | Jobsız prepared CANCEL ve PREPARE_ERROR yolunda gerçek `RELEASED_P`; kabul edilmiş telemetry'de bağımsız JOB terminali ve `RELEASED_P`; commit edilmiş mesajda ayrıca bank ve wire gözlemleri tamamlanmalıdır. Bank serbest bırakması için [registered PSB serbest bırakma gözlemi](communication.md#registered-psb-serbest-bırakma-gözlemcisi) kullanılır; ham PSB serbest bırakması yeterli değildir. Son gerekli Scheduler gözlemi, [cleanup sonrası seçimin](#telemetry-fırsatı-seçimi-s) E+1 sınırını belirler. |

Ayrı bir Engine commit durumu portu yoktur; ledger terminal kodlamasını kullanır. Commit ile CANCEL arasındaki sınır [`GENERIC_TX_MESSAGE_WRITER` COMMIT'i ile Scheduler CANCEL'ı arasındaki yarışın kapanış kuralına](communication.md#scheduler-cancel-ile-commit-yarışı) göre çözülür. Tam deadline kenarında gelen geçerli terminal deadline'dan önce değerlendirilir; deadline durumu sahipliği sıfırlamaz.

## Telemetry diagnostic'leri ve deadline'lar

| Diagnostic | Koşul |
|---|---|
| CFG_OVER_BUDGET | [Statik summary reddi](#prepare-summary-ve-cancel) (K>0 ve L>LIMIT(K)). |
| MISSED | [S seçilmiş, statik denetimden geçmiş ve boş olmayan fırsatın admission sınırlarıyla kapanması](#prepare-summary-ve-cancel). |
| TIMEOUT | Kabul edilmiş telemetry, JOB_FIRE'dan ölçülen J yürütme deadline'ını veya aynı paketin J+W wire deadline'ını ihlal eder. Bu sınırlar `start_deadline`'dan ayrıdır. J, [telemetry J](#q-j-w-ve-statik-limitk) ve admission'daki `J_TLM` ile aynıdır. `execution_budget` yalnız `LIMIT(K)` için statik üst sınırdır; deadline'ı tek başına belirlemez. |
| SOURCE_ERROR | Aktif telemetry'de Engine hatası gelir ve daha önce başka sebep kaydedilmemiştir. |

Her fırsat ve session için ilk terminal sebebi latch edilir; sonraki kaynak hatası, Engine hatası veya cleanup aynı timeout'u yeniden saydırmaz.

`o_JOB_CANCEL_P`, kabul edilmiş telemetry'nin yürütme deadline'ında JOB_DONE veya JOB_ERROR görülmemişse bir clock üretilir. JOB_DONE'dan sonraki wire deadline ihlali, `o_JOB_CANCEL_P` üretilmeden TIMEOUT sayılır. Scheduler, Engine'in REG_MAP veya BRAM controller'a doğrudan yaptığı erişimin (native erişim) ve `GENERIC_TX_MESSAGE_WRITER` işlemlerinin temizliği tamamlanıp gerçek JOB terminali gelene kadar bekler. Erken gelen Telemetry `RELEASED_P`, gerçek JOB terminaline bağlı yürütme deadline'ı ve `o_JOB_CANCEL_P` takibini kapatmaz.

Commit sonrasında verilen cancel JOB_DONE ile biter; cancel, commit edilmiş veya wire'a çıkmış mesajı geri alamaz. Scheduler diagnostic ve gerçek terminal takibini sürdürür.

## Modül geneli reset ve fallback

Ortak resetten çıkışta telemetry periyodu R referansıyla başlar; READY gecikmesi veya ilk güvenilir ACTIVE beklemesi bu başlangıcı ertelemez. Due oluşması RAM admission izni vermez: reset sonrası ilk gerçek ACTIVE yükselişi görülüp ACTIVE tamamlanana kadar RAM admission kapalıdır.

Sonsuz peer stall durumunda temiz kapanışın sonlu olduğu varsayılmaz. Algoritmanın erken yeniden başlaması veya süre sınırı ihlali entegrasyon kusurudur. Diagnostic veya cancel pulse'ı, başlamış bir RAM işleminin erken ACTIVE ile fiziksel çakışmasını tek başına önleyemez veya onaramaz.

## Zamanlama ve fiziksel kısıtlar

| Kısıt | Kural |
|---|---|
| Süre sayaçları | Unsigned ve saturating olmalıdır; wrap etmez. |
| Telemetry periyodu | R+1000000'daki ilk due ve ardışık 1000000 clock aralıkları denetlenir. Faz FREE boyunca ve mode geçişlerinde korunmalıdır. İzinli [MODE gözlemiyle aynı kenardaki due](#mode-geçişleri-free-turları-ve-kontrol-fazları) fırsat açmamalıdır; eski due birikimi kullanılmaz. Sayaçlar periyodik olarak ilerlemelidir; aritmetik wrap veya ilk periyottan sonra kalıcı durma kabul edilmez. Telemetry periyodu sayacının iç gerçekleştirimindeki serbestlik, [sayaç kurallarındaki](#telemetry-periyodu-due-window-ve-epoch-sayaçları) faz gösterimi, genişlik ve faz ile `win_open`'dan türetim hükümleri içinde geçerlidir; `remaining_window` ve `selected_age`'in ayrı register olmaması hükmünü kaldırmaz. Duplicate epoch sayacı bağımsız kalır. |
| Aritmetik genişlik | Operandlar her toplama ve kaydırma öncesinde genişletilir. Runtime 3L, genişletilmiş `L+(L<<1)` ile hesaplanır. Telemetry admission dahil bütün ara toplamlar, guard ile birlikte profil maksimumlarında taşmadan temsil edilir. |
| Rezerv elaboration kontrolü | `R_exec` bileşen toplamı ve aynı GET_RAM W'sinden `R_tx` türetimi [checked elaboration](ortak_rtl_package_sozlesmesi.md#tutarlılık-ve-kapasite-sınırları) ile denetlenir; dar ara toplam kullanılmaz. |
| Statik çıkarma | LIMIT koşulu önce değerlendirilir; negatif natural veya unsigned çıkarma yapılmaz. |
| LIMIT monotonluğu | K=1..8 için artmayan olmalıdır; K=0 sentinel'i bu kontrolden ayrılır. |
| K ve W hesabı | K çarpımı küçük bir compile-time tablo kullanır; sabit W katsayısı gerekirse shift-add ile hesaplanır. Dinamik çarpan veya bölen kullanılmaz, DSP ihtiyacı yaratılmaz. |

Production profil kapısı: `COMM_SCHEDULER_CONFIG_PKG` elaboration'ı seçili production profilinde iki şartı birlikte değerlendirir:

1. (a) `fixed(8)=C_J_TLM+ACCESS_COST(8) <= execution_budget−byte_cost×structural_max`. Seçili 512 byte'lık profilde sağ taraf `100000−3×512=98464` clock'tur.
2. (b) `L=512` tam boy telemetry için `1+J_TLM+W_TLM+R_exec+R_tx+window_guard <= window_cycles−start_deadline`. Telemetry periyodundan gelen window ile sağ taraf 700000 clock'tur. Hesap K=1..8 içindeki en büyük `ACCESS_COST(K)` değerini kullanır; mevcut negatif olmayan `K*C_ACCESS_FIXED` tablosunda bu K=8'dir. Hesapta `J_TLM=C_J_TLM+ACCESS_COST(K)+3L` ve `W_TLM=C_TX_FIXED+525*C_UART_BYTE_SLOT` kullanılır; `R_exec` ve `R_tx` [admission rezerv tanımlarından](#dinamik-admission) alınır.

Her iki şartta eşitlik kabul edilir. Sabit byte çarpımı ve guard dahil toplamlar güvenli genişlikte hesaplanır. Çıkarmalardan önce `execution_budget >= byte_cost×structural_max` ve `window_cycles >= start_deadline` doğrulanır. Önkoşullardan biri sağlanmazsa elaboration iki zamanlama profilinde de `severity failure` ile durur. Şartlardan biri sağlanmazsa [üretim profilinde](#yapılandırma-ve-entity-arayüzü) elaboration `severity failure` ile durur; fonksiyon profilinde elaboration durmaz, `severity warning` verir ve her şartın hesaplanan toplamını sınırıyla birlikte raporlar. İki profilde de bütçe, payload veya LIMIT sessizce küçültülmez; LIMIT(K) [statik formülün](#statik-limitk) sonucudur. Runtime MISSED, CFG_OVER_BUDGET veya TIMEOUT bu kapının yerine geçmez. Profil ayrımı yalnız bu iki şarta uygulanır; yapılandırma yasallığı, değişmez, geçersiz FSM durumu ve aritmetik önkoşul denetimlerindeki `severity failure` kullanımları iki profilde de durdurucudur.

## Doğrulama

WINDOWED [sınıf kotası](#telemetry-periyodu-due-window-ve-epoch-sayaçları), bir SET_REG, bir 8-byte SET_RAM ve bir 8-byte GET_RAM hedefini tek başına garanti etmez. Bu hedef şunlara bağlıdır: sayısal profil, izinli trafik, paketin ve kuyruk başının zamanında hazır olması, kuyruk başındaki işin boyu, bütün sonlu süre üst sınırları, karşı uçların sonlu önkoşulları ve hat koşulları. Hedef yalnız sayılan bir SET_REG, bir 8-byte SET_RAM ve bir 8-byte GET_RAM işini kapsar; host servis hedefinin kapsadığı trafik aynı WINDOWED window'undaki GET_REG'i içermez. WINDOWED GET_REG mevcut sıra ve admission koşullarıyla desteklenir; GET_REG bulunan window'da sayılan hedef için garanti aranmaz, hedef koşullu kalır. Bu destek aşağıdaki Admission ve sıra regresyonları kontrolünde doğrulanır. Her fırsata sığmayan büyük bir kuyruk başı bekleyebilir. Bu nedenle ICD'ye doğrulanmamış sabit bir yanıt süresi (SLA) yazılmaz.

Production elaboration kabulü, runtime admission senaryolarından ayrı sınanır.

| Profil denetimi | Kabul ölçütü |
|---|---|
| Statik tam boy sınırı | Diğer şartlar sağlandığında [production kapısının](#zamanlama-ve-fiziksel-kısıtlar) ilk karşılaştırması `fixed(8)=98464` değerini kabul etmelidir. 98465 clock, aritmetik taşma olmasa da üretim profilinde elaboration'ı `severity failure` ile durdurmalı, fonksiyon profilinde elaboration'ı durdurmadan `severity warning` ile raporlanmalıdır. |
| Tam boy rezerv sınırı | Diğer şartlar sağlandığında ikinci karşılaştırmadaki tam boy toplam 700000 clock ise kabul edilmeli, 700001 clock ise üretim profilinde elaboration `severity failure` ile durmalı, fonksiyon profilinde elaboration durmadan toplam `severity warning` ile raporlanmalıdır. Bu sonuç, ilk şartın ihlalinden bağımsız sınanır. |
| Profil kapsamı ve ret | İkinci hesap L=512'yi ve K=1..8 içindeki en büyük ACCESS_COST'u kapsamalıdır. Kabul edilen profilde LIMIT(1..8)=512 ve LIMIT(0)=0 olmalıdır. Bütçe, payload veya LIMIT küçültülmemelidir; üretim profilinde başarısız profil runtime diagnostic'e bırakılmamalıdır. |

Borç belirtilmeyen pozitif S seçimleri, önceki hazırlık veya cleanup borcu yokken sınanır. Borçlu izlere aşağıdaki due/cleanup matrisi uygulanır.

| Senaryo | Kabul ölçütü |
|---|---|
| Due/cleanup matrisi: yollar ve yüklemeler | Prepared CANCEL, PREPARE_ERROR ve kabul edilmiş telemetry işinin cleanup'ı için bir ve birden çok uygun due boyunca bekleyiş ayrı sınanır. Hazırlık, RELEASED bekleyişi ve JOB_WAIT sırasında her uygun due'daki window, yaş ve kota yüklemeleri [sayaç kurallarına](#telemetry-periyodu-due-window-ve-epoch-sayaçları) uymalıdır. Eski borçlar, sunulmuş teklifler, terminal gözlemleri, deadline'lar ve ilk diagnostic sebebi korunmalıdır. Kota yalnız JOB_FIRE'da tüketilmelidir. |
| Due/cleanup matrisi: son gözlem sınırı | Uygun due D ve son gerekli gerçek Scheduler gözlemi E için E<D, E=D ve E>D ayrı sınanır. E kenarında yeni S veya PREPARE oluşmamalıdır. E+1'den itibaren yalnız son due'nun açık fırsatı, o kenardaki OUTPUT_VALID ve mevcut seçim koşullarıyla değerlendirilmelidir. D gelmemişse fırsat açılmamalıdır. E=D izinde yükleme D'de, en erken seçim D+1'de olmalıdır. |
| Due/cleanup matrisi: seçim ve kapanış | Son gerekli gerçek Scheduler gözlemi E ise cleanup sonrasında seçim en erken E+1'de değerlendirilmelidir. Aşağıdaki S'siz kapanış satırının ulaşılabilir eşitlik ve ilk başarısızlık sınırları, ram_safe output, güvenli olmayan output ve output yokluğuyla sınanır. Yaş ve window değerleri [sayaç türetimine](#telemetry-periyodu-due-window-ve-epoch-sayaçları) uymalıdır. Koşulları sağlayan output seçilmelidir. Kapanış, aynı kenardaki output'a göre önceliklidir. Output yokluğu veya güvensiz output, yaş veya window dolmadan erken skip üretmemelidir. Yeni S'den sonra yeni PREPARE ve SUMMARY kullanılmalı; eski K/L veya RAM countdown'u taşınmamalıdır. S, PREPARE veya admission yaş başlangıcını yenilememelidir. Admission güncel kalan süreyle, Q ve iki host rezerv eşiği dahil sınanır. |
| Due/cleanup matrisi: çoklu due ve diagnostic ayrımı | Yalnız son window kullanılmalı; eski due'lar veya biriken output'lar yürütülmemelidir. Süresi dolan veya sonraki due'nun geride bıraktığı her açık S'siz fırsat tek skip üretmeli, kapanmış fırsat yeniden sayılmamalıdır. Dört Scheduler diagnostic çıkışı skip nedeniyle pulse üretmemelidir. Eski TIMEOUT ve ilk sebep, aynı kenardaki gerçek terminaller ve ilgisiz diagnostic olayları korunmalıdır. Skip eski context'i iptal etmemeli ve borcunu kapatmamalıdır. |
| Due/cleanup matrisi: gerçek kapanış uçları | JOB terminali önce, RELEASED önce ve ikisi aynı kenarda sıraları DONE ve ERROR ile sınanır. Jobsız prepared yollarda JOB terminali beklenmemelidir. Commit edilmemiş ERROR yolunda okuyucu ve wire terminali beklenmemelidir. [GENERIC_TX_MESSAGE_WRITER kabul kontrollerindeki](generic_tx_message_writer.md#doğrulama) son olmayan byte holding'i, FINAL_HOLD, tek payload kabulü ve gerçek cleanup sonrasında tek ABORTED beklentileri bir ve çoklu due boyunca korunmalıdır. Commit edilmiş mesajda bank serbest bırakmasının ve [gerçek fiziksel paket terminalinin](tx_parser.md) ayrı ayrı son gözlem olduğu izler sınanır. JOB ve RELEASED ikilisi bu borçların yerine geçmemelidir. |
| Due/cleanup matrisi: registered serbest bırakma ve regresyonlar | [Registered PSB serbest bırakma gözlemcisi](communication.md#registered-psb-serbest-bırakma-gözlemcisi) için ham serbest bırakma R kenarında ve son borçsa Scheduler gözlemi R+1'de, en erken yeni S seçimi R+2'de olmalıdır. Borçsuz uygun due ile output seçimi, FREE geçiş dışlaması, apply ve host sırası ile her sınıfın admission ve sahiplik koşulları korunmalıdır. Kalıcı stall için sahte terminal, yeni cleanup timeout'u veya sonlu kapanış beklenmemelidir. |
| Uygun due ve OUTPUT_VALID aynı kenarda | Borçsuz [uygun due](#telemetry-periyodu-due-window-ve-epoch-sayaçları) için [seçim koşulu](#telemetry-fırsatı-seçimi-s) sağlanınca S seçilmelidir. Geçersiz faz, ACTIVE veya guard sınırı nedeniyle ram_safe sağlamayan output S seçmemelidir. FREE→WINDOWED gözlemiyle aynı kenardaki due bu pozitif beklentinin dışındadır. |
| Reset ve telemetry periyodunun başlangıcı | [Profildeki](#yapılandırma-ve-entity-arayüzü) ilk normal yükselen kenar R alınır. İlk due R+1000000'da, sonrakiler 1000000 clock arayla oluşmalı; daha erken due oluşmamalıdır. READY ve ilk güvenilir ACTIVE ayrı ayrı geciktirilir: telemetry periyodunun referansı değişmemeli, RAM admission güvenlik koşulları sürmelidir. Bütün desteklenen profillerde REG_MAP'in [generated WINDOWED başlangıcı](reg_map.md#modül-geneli-reset) doğrulanır. Host descriptor yazması yapılmadığında ilk uygun PREPARE, K=L=0 üretmelidir; bu boş yol telemetry diagnostic'i, Engine JOB veya START oluşturmadan gerçek CANCEL→tek RELEASED ile kapanmalıdır. [Telemetry boş sonuç kontrolü](telemetry_module.md#doğrulama) uygulanır. |
| FREE boyunca telemetry periyodu ve geçiş sınırları | Mode stimulus'u `i_WINDOWED_MODE` girişinden verilir; beklenen mod [REG_MAP `o_WINDOWED_MODE` kodlama satırına](reg_map.md#yapılandırma-ve-entity-arayüzü) göre belirlenir. İki giriş değeri ayrı sınanır: izinli gözlemden sonra WINDOWED değeri WINDOWED fırsat davranışını, FREE değeri [FREE turunu](#mode-geçişleri-free-turları-ve-kontrol-fazları) seçmelidir. FREE'de birden çok periyot geçirilir. Due dizisi mode geçişleriyle durmamalı veya yeniden fazlanmamalıdır. Due kenarı D için izinli MODE gözlemi M=D−1, M=D ve M=D+1 ayrı sınanır; fırsat sırasıyla D, D+1000000 ve D+1000000'da açılmalıdır. Biriken eski due'lar yürütülmemelidir. Duplicate epoch fazı due, window ve mode'dan bağımsız kalmalıdır. FREE'deki eski prepared context kapanışının da [CANCEL üretici sınırına](#mode-geçişleri-free-turları-ve-kontrol-fazları) uyduğu, CANCEL'ın tamamlanmış SUMMARY kabulünden sonra ve JOB_FIRE öncesinde üretildiği doğrulanır. FREE geçişi PREP evresinde erken CANCEL üretmemeli; PREPARE_ERROR istisnası korunmalıdır. |
| MODE gözlemi, due ve güvenli output aynı kenarda | M ile aynı kenardaki due ve ram_safe OUTPUT_VALID fırsat, S, PREPARE veya JOB açmamalı; selected_age veya window başlangıcı, ledger ya da terminal borcu oluşturmamalıdır. M'den sonraki ilk uygun due ile aynı kenardaki güvenli output, diğer seçim koşulları sağlandığında S seçmelidir. selected_age ve remaining_window aynı uygun due'yu referans almalı; S, PREPARE veya admission yaş başlangıcını yenilememelidir. Bu dışlama [açılmış fırsatın S'siz skip'i](#windowed-sırası-ve-ssiz-skip) sayılmaz. |
| Window başlamamışken WINDOWED→FREE MODE izni | [`o_MODE_COMMIT_ALLOWED`](#descriptor-ve-mode-commit-izinleri) güvenli noktada, gerçek `RELEASED_P` gözleminden sonra ve ilk PREPARE veya `o_JOB_VALID` teklifinden önce açılmalıdır. İzin `RELEASED_P`'den önce açılmamalı ve teklif sonrasında 1 kalmamalıdır. CANCEL kabulü tek başına ve PREPARE_ERROR pulse'ı tek başına izni açmamalıdır. |
| REG native hata, deadline ve ledger | [Engine REG RD_ERROR_P-stall matrisi](comm_transaction_engine.md#doğrulama) GET_REG ve REG telemetry için uygulanır. Native hata ledger rezervasyonunu kapatmamalıdır. Korunan teklif ve `GENERIC_TX_MESSAGE_WRITER`'ın gerçek cleanup'ı bitmeden JOB_ERROR oluşmamalıdır. Gerçek JOB_ERROR commit edilmemiş rezervasyonu kapatmalı; commit edilmiş okuyucu terminali beklenmemelidir. Telemetry bekleyişinin JOB_FIRE referanslı J deadline'ını aşmadığı, aştığı ve gerçek JOB_ERROR'un tam deadline kenarında geldiği izler ayrı sınanır. Aşmayan izde önceki sebep yoksa tek SOURCE_ERROR, aşan ve henüz JOB terminali olmayan izde tek JOB_CANCEL ile TIMEOUT beklenir; sonraki cleanup ek SOURCE_ERROR üretmemelidir. Tam deadline kenarında geçerli terminal önceliği korunmalıdır. JOB ve RELEASED bağımsız gözlemleri ile descriptor inhibit matrisi uygulanır. Bekleyişteki faz, window, due ve mode geçişleri borçları, erken terminal gözlemlerini veya diagnostic sebebini silmemelidir. |
| S öncesi bekleme ve sonraki output | Due'dan ölçülen selected_age S öncesi beklemeyi içermelidir. S'de yakalanan selected_ram_valid ve selected_ram_remaining doğrulanır; sonraki output seçilmiş RAM countdown'unu yenilememelidir. |
| Seçim ve Q yeterliliği | Q yetersizliği tek başına S seçimini engellememeli; Q eşitsizliği [dinamik admission'da](#dinamik-admission) denetlenmelidir. [Q ve J başlangıçları](#q-j-ve-w) ile [W referansı](#uart-w-bütçesi) korunmalıdır. S sonrası legal ve boş olmayan context'te `selected_ram_remaining >= 1+Q+ram_guard` eşitlikte geçmeli, bir clock eksikte [kaynak bütçesi reddi](#dinamik-admission) olmalıdır. Ret durumunda JOB_FIRE ve START oluşmadan tek MISSED ve prepared CANCEL→RELEASED yolu, başarısızlığın saptandığı admission kenarından sonra ve `start_deadline` sınırı beklenmeden sınanmalıdır ([PREPARE, SUMMARY ve CANCEL](#prepare-summary-ve-cancel)). |
| S'siz kapanışın iki tetikleyicisi | [Sayaç türetiminde](#telemetry-periyodu-due-window-ve-epoch-sayaçları) faz 0..999999 aralığındadır. `win_open=1` iken `remaining_window = 1000000 − faz >= 1` olmalıdır. `remaining_window=0` yalnız `win_open=0` iken oluşmalı; bu durumda `selected_age>=start_deadline` olduğundan `selected_age+1 <= start_deadline` karşılaştırması da başarısız olmalıdır. Türetilmiş değerler bağımsız zorlanmamalıdır. İki koşulun birlikte doğru olması, kapanışı aynı kenarda ilk kez tetikledikleri anlamına gelmez; bağımsız window kapanışı ve birlikte ilk tetiklenme ayrı zorunlu izler değildir. Kenar öncesi state'te açık fırsat ve S yokken yaş karşılaştırması başarısızsa veya `remaining_window=0` ise S seçmeden tek, diagnostic'siz skip üretilmelidir. Kapanış aynı kenardaki output'a önceliklidir; kapanmış fırsat yeniden sayılmamalıdır. Production'da ilk başarısız yaş kenarı `selected_age=300000` iken oluşur ve 1000000-clock window sınırından önce gelir. Bu kenarda ram_safe OUTPUT_VALID bulunsa da S seçilmemelidir. Pozitif kontrolde `selected_age+1=start_deadline` ve `remaining_window>0` iken ram_safe OUTPUT_VALID S seçmelidir. Uygun due ile aynı kenardaki seçim ve ram_safe sağlamayan output kontrolleri korunur. Varsayımsal J veya W yetersizliği tek başına skip üretmemelidir. [Skip kuralına](#windowed-sırası-ve-ssiz-skip) göre bu fırsat yeni PREPARE veya descriptor trafiği, CANCEL veya RELEASED bekleyişi, JOB veya START, ledger veya terminal borcu oluşturmamalı; Scheduler mevcut apply ve host sırasına ilerlemelidir. Skip erken descriptor yayın izni vermemelidir. Önceki prepared ve kabul edilmiş borçlar ile aynı kenarda gelenler dahil gerçek terminal gözlemleri korunmalıdır. S sonrasındaki legal, boş olmayan MISSED+CANCEL→RELEASED yolu ayrı sınanır. Yeni fırsat sonraki due'da aranmalıdır; süresi bitmiş window için iş kabulü vaat edilmez. |
| S seçilmiş prepared kapanışlar | Legal ve boş olmayan fırsat JOB_FIRE olmadan [kaynak bütçesi reddi](#dinamik-admission) veya `start_deadline` sınırıyla kapanınca MISSED ve prepared CANCEL→RELEASED yolu doğrulanır. K=0 ve L=0 boş cleanup ile SUMMARY ve CANCEL olmadan PREPARE_ERROR'da gelen RELEASED [summary sonuç tablosuna](#prepare-summary-ve-cancel) göre ayrı sınanır. |
| RELEASED önce, execution deadline'a kadar JOB terminali yok | Erken RELEASED execution deadline takibini kapatmamalıdır. [TIMEOUT ve JOB_CANCEL kuralı](#telemetry-diagnosticleri-ve-deadlinelar), tek sebep sayımı ve gerçek cleanup bekleyişi doğrulanır. |
| İki WINDOWED telemetry eşiği | [İki eşik](#dinamik-admission), S sonrası fırsatın tamamlanmış SUMMARY K/L değerleriyle ayrı sınanır. Her karşılaştırma eşitlikte geçmeli, bir clock eksikte kalmalıdır. Kabul için diğer admission koşulları da sağlanmalıdır. Legal ve boş olmayan bir context [kaynak bütçesi reddi](#dinamik-admission) aldığında JOB_FIRE ve START oluşmadan [tek MISSED ve prepared CANCEL→RELEASED yolu](#prepare-summary-ve-cancel) doğrulanır. |
| Execution eşiği geçer, toplam TX eşiği kalır | Scheduler bileşiminde S sonrası tamamlanmış SUMMARY context'inde kabul yapılmamalıdır. Statik geçerli, legal ve boş olmayan bütçe reddinde JOB_FIRE ve START oluşmadan [tek MISSED ve prepared CANCEL→RELEASED yolu](#prepare-summary-ve-cancel) sınanır. SUMMARY kabulünden sonraki gerçek CANCEL handshake'i, iptal boyunca `o_TELEM_SUMMARY_READY`'nin 1 tutulması ve karşı uçların ilerlediği izde tek gerçek RELEASED gözlemi doğrulanır. Scheduler iptalinde mevcut olmayan descriptor veya bekleyen SUMMARY aktarımı aranmaz. Descriptor borçlarının gerçek handshake'lerle kapanması [Telemetry yerel kontrollerinde](telemetry_module.md#doğrulama), yalnız mevcut gerçek borçlar için [prepared CANCEL kurallarına](telemetry_module.md#prepared-cancel) göre sınanır. SUMMARY stall kararlılığı iptal birleşimlerinden ayrı sınanır. PREPARE sırasında erken CANCEL, son descriptor response kabulüyle aynı kenarda CANCEL ve SUMMARY_FIRE ile aynı kenarda CANCEL birleşimleri Telemetry yerel stimulus kontrolleridir; production Scheduler bileşiminde zorunlu iz değildir ve yerel stimulus production erişilebilirliğinin kanıtı sayılmaz. |
| Negatif olmayan bound tutarlılığı | İkinci eşik geçerken birincinin kalamayacağı doğrulanır. |
| Anlık host durumu | Aynı profil ve countdown ile trafik var veya yok, READY düşük veya yüksek, pending ve kuyruk başı boş veya dolu varyasyonlarında rezerv değişmemelidir. |
| Profil izlenebilirliği | R_exec bileşenleri ve aynı GET_RAM W'sinden R_tx türetimi [rezerv tanımlarına](#dinamik-admission) uymalıdır. SET_REG bileşeni, production 64-byte normal işlemin metadata ve payload alımı başlangıcından doğrulama ve uygulama tamamlanmasına kadar RTL'den ölçülen sonlu bound'a, fonksiyon profilinde [zamanlama profili kuralıyla](#yapılandırma-ve-entity-arayüzü) seçilen veya ölçülen değere izlenmelidir; SET RX seri süresi bu bound'un dışında tutulur. |
| Geçen süre ve aritmetik | İlk PREPARE taraması ve COST_CALC süresi güncel ADMIT countdown'undan düşmelidir. Profil maksimumlarında guard dahil ara toplamlar taşmamalıdır. |
| Admission ve sıra regresyonları | RAM-safe ve Q, seçilmiş fırsat, start_deadline, TX ledger ve gerçek terminaller, WINDOWED GET_REG'in mevcut sırası ve admission'ı, FREE ve LIMIT(K) ayrımı doğrulanır. [Engine TAKE öncesi GET yazıcı hatası senaryosunda](comm_transaction_engine.md#doğrulama) metadata ve `GENERIC_TX_MESSAGE_WRITER` borçları kapandıktan sonraki gerçek JOB_ERROR [commit edilmemiş rezervasyonu kapatmalıdır](#tx-ledger-ve-terminal-gözlemleri); commit edilmiş paket veya okuyucu terminali beklenmemelidir. Sonraki seçimde eski kuyruk başı yeniden yürütülmemelidir. |
| Descriptor apply | [İzin ve settle kuralları](#descriptor-ve-mode-commit-izinleri), inhibit sırasında ilerleme ve erteleme, descriptor tablosunun dondurulması ve [iki terminal kuralı](#tx-ledger-ve-terminal-gözlemleri) doğrulanır. JOB terminali önce, RELEASED önce ve aynı kenar sıraları JOB_DONE ve JOB_ERROR ile ayrı sınanır; ayrı kenarların arasına kontrol fazı ve window geçişleri konur. Erken gözlem korunmalıdır. ERROR TX rezervasyonunu kapatsa da eksik RELEASED bekleyişi silinmemelidir. Tek gözlemde inhibit sürmelidir. İkinci gözlemden sonraki ilk uygun apply adımında yayın, mevcut izin, settle ve yerel güvenlik koşullarıyla değerlendirilmelidir. Jobsız prepared CANCEL ve PREPARE_ERROR yollarında hayali JOB terminali beklenmemelidir. S'siz dal yeni RELEASED bekleyişi açmamalıdır. |
| Window sayacı ve production zaman tabanı | [Yükleme, azalma ve sınıf kotası kuralları](#telemetry-periyodu-due-window-ve-epoch-sayaçları) doğrulanır. [Production profilindeki](#yapılandırma-ve-entity-arayüzü) P=100000 clock ve telemetry periyodu ile window=1000000 clock değerleri denetlenir. Duplicate epoch'un reset referanslı bağımsız 1000000-clock sayacı due ve window yüklemesi, mode ve trafikten faz bağımsız kalmalıdır. Fırsatı açan uygun due'dan ölçülen 300000-clock start_deadline; seçim, yaş ve ilk başarısız kenar kontrolleriyle sınanır. Reset, FREE ve geçiş matrisi aynı production zaman tabanına uygulanır. |
| Execution deadline'ında START/SESSION başlangıç iptali | [Engine START/SESSION başlangıç iptal matrisi](comm_transaction_engine.md#doğrulama), JOB_FIRE referanslı J deadline'ında START_FIRE veya SESSION_FIRE henüz oluşmamış izlerle uygulanır. Geçerli JOB terminali yoksa tek TIMEOUT ve tek JOB_CANCEL beklenir; aynı kabul edilmiş context için prepared CANCEL oluşmamalıdır. Ledger rezervasyonu gerçek Engine cleanup'ı sonrasındaki JOB_ERROR'a kadar korunmalıdır. [Bağımsız JOB/RELEASED ve descriptor inhibit matrisi](#tx-ledger-ve-terminal-gözlemleri) uygulanır; iki gözlem tamamlanmadan inhibit kalkmamalıdır. Commit edilmemiş ERROR sonrasında bank veya wire terminali beklenmez. Tam deadline kenarındaki geçerli terminal önceliği korunur. Kalıcı stall'da sahte terminal, ek cleanup timeout'u veya sonlu kapanış beklenmez. |
| Execution ve wire deadline | [Deadline ve JOB_CANCEL davranışı](#telemetry-diagnosticleri-ve-deadlinelar), tek TIMEOUT sayımı ve [tam deadline kenarında terminal önceliği](#tx-ledger-ve-terminal-gözlemleri) doğrulanır. Aktif telemetry `READ` erişiminde PAYLOAD stall olmuşken execution deadline'ın tek JOB_CANCEL ürettiği iz sınanır. READY birkaç clock düşükken [korunan teklif](comm_transaction_engine.md#korunan-teklif-ve-aynı-kenardaki-çakışmalar) sabit kalmalı, sonraki ortak kabul bir kez gerçekleşmelidir. Bu hata senaryosunda Scheduler, gerçek Engine hata terminali `i_JOB_ERROR_P` görülene kadar commit edilmemiş rezervasyonu açık tutmalıdır; kalan native borcun boşaltılması ve `GENERIC_TX_MESSAGE_WRITER`'ın ABORTED_P'sinden önce JOB_ERROR oluşmaması [Engine doğrulamasında](comm_transaction_engine.md#doğrulama) sınanır. ERROR sonrasında commit edilmiş okuyucu terminali beklenmemelidir. TIMEOUT tek kez kaydedilmiş kalmalı, cleanup SOURCE_ERROR olarak yeniden sayılmamalıdır. JOB ve RELEASED gözlemleri, araya faz ve window geçişleri konarak descriptor inhibit matrisiyle sınanır. Erken RELEASED execution takibini kapatmamalı, tek gözlemde inhibit sürmelidir. Kalıcı karşı uç stall'ı için sahte terminal veya ek cleanup timeout'u beklenmemelidir. |
| TX byte gözlemi | Ana FSM'in herhangi bir state'inde gelen `i_TX_WIRE_BYTE_DONE_P` pulse'ları yalnız gözlem ve doğrulama için kaydedilmelidir. [TX ledger](#tx-ledger-ve-terminal-gözlemleri) kapanışı, JOB_FIRE referanslı J ve J+W deadline'ları, statik W bütçesi ve admission kararı bu pulse'larla değişmemelidir. |
| Garanti sınırı | Normal sonlu servis bound'undan, [reset bekleyen SET-stream değişmez ihlali (fault) yolu](reg_map.md#set-stream-fault) için sonlu kapanış çıkarılmamalıdır. |

Host profil değiştirirken FREE MODE readback'ini ve sıralı TX cevaplarını kullanır. FREE sıralı cevap kontrolü, [eski commit edilmiş paketlere ilişkin dış bariyeri](../03_PROTOCOL_ICD/telemetry_interface_spec.md#profil-değiştirme-prosedürü) sınar; JOB/RELEASED sıra matrisi ise bağımsız kapanış gözlemlerini sınar. Etkin MODE=FREE cevabı, bütün RELEASED gözlemlerinin önceden tamamlandığı anlamına gelmez. Port flush tek başına bariyer oluşturmaz. Sayısal üretim profili tamamlanmadan Fmax, alan veya host yanıt süresi garanti edilmez.
