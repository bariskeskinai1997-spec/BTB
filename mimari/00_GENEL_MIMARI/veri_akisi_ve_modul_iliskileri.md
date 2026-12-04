# Veri akışı ve modüller arası sınırlar

`communication` alt sisteminde host paketi UART RX pininden RX_PARSER ve RX PSB üzerinden Dispatcher'a ulaşır; Dispatcher SET_REG metadata ve payload'unu REG_MAP'e, diğer paketleri üç PTF üzerinden Engine'e yönlendirir. Yanıt ve telemetry mesajları Engine, mesaj yazıcısı (`Writer`), TX PSB ve TX_PARSER üzerinden UART TX pinine çıkar. Scheduler işleri Engine'e verir ve telemetry hazırlığını Telemetry ile yürütür; Telemetry descriptor'ları REG_MAP'ten okur.

## Sistem sınırı ve bileşenler

Dış arayüzler: clock ve reset, UART RX ve TX pinleri, Algorithm kontrolü (`ACTIVE`, `OUTPUT_VALID`) ve mevcut Algorithm TDP RAM'in haberleşmeye ayrılmış Port-B'si (COMM RAM portu: `o_RAM_EN/WE/ADDR/DIN` ve `i_RAM_DOUT`; 8-bit veri, 16-bit COMM byte adresi, 1 adres = 1 byte; [communication entity](../02_RTL_MODULES/communication.md#entity-ve-portlar)). 64-bit ve adres başına 8 byte olan Port-A, algoritmanın mevcut RAM bağlantısı olarak kalır ve communication sınırına ait değildir ([RAM denetleyicisi](../02_RTL_MODULES/algorithm_bram_access_controller.md#amaç-ve-sistem-konumu)).

`ACTIVE` ve `OUTPUT_VALID`'in reset ve başlangıç davranışı için [Reset ve başlangıç](../02_RTL_MODULES/communication.md#modül-geneli-reset-ve-fallback) ile [uçtan uca kabul koşullarının “Startup” satırı](../02_RTL_MODULES/communication.md#uçtan-uca-kabul-koşulları) geçerlidir.

Hedef karttan şu girdiler gelmelidir: Pinout/IOSTANDARD, memory primitive, gerçek clock profili ve sonlu gecikme sınırları. Bu girdiler olmadan fiziksel timing ve güvenli lane eşlemesi kanıtlanamaz.

`communication` top entity'si 12 doğrudan instance içerir. İki parser, içlerinde instance edilen alt entity'leri (child) içerir:

- RX_PARSER ⊃ RX_CONTROLLER ⊃ UART_RX_DRIVER
- TX_PARSER ⊃ UART_TX_DRIVER

Parser ile child'ları arasındaki bağlantılar parser'ın içinde yereldir. Ayrıntılar için [hiyerarşi](../02_RTL_MODULES/communication.md#hiyerarşi-ve-instancelar) ve [parser sınırları](../02_RTL_MODULES/communication.md#nested-child-bağlantıları) geçerlidir.

## Handshake kuralları ve iç paket biçimleri

- Bir aktarım yalnız reset pasifken ve yükselen clock kenarında VALID=1 ve READY=1 olduğunda gerçekleşir.
- Teklif (VALID ile sunulmuş, henüz READY ile kabul edilmemiş aktarım) bekletildiğinde (stall), üretici VALID, DATA, LAST ve ilgili context'i (aktarıma eşlik eden durum bilgisi) sabit tutar.
- Aynı kenarda gerçekleşen bir handshake, sonraki durum ataması ile yok sayılamaz.

| Biçim | Byte offset ve alan |
|---|---|
| RX başlığı | 0 TYPE; 1..2 DUPLICATE_KEY; 3..4 INTERNAL_ADDR; 5..6 SERVICE_SIZE |
| PTF | 0..1 INTERNAL_ADDR; 2..3 SERVICE_SIZE; 4+ SET payload |
| TX | 0 MESSAGE_TYPE; 1..2 MESSAGE_CONTEXT; 3..4 PAYLOAD_LENGTH; 5+ payload |

| Alan veya paket | Kural |
|---|---|
| RX `LAST` | GET'te offset 6'daki byte, SET'te son payload byte'ı taşır. |
| Son normalize byte | CRC kararından önce commit edilmez (commit: paketin `LAST` ile ve taşma olmadan bitip okunmak üzere kuyruğa alınması). |
| PTF TYPE | Paketin yönlendirildiği PTF instance'ından bilinir; pakette taşınmaz. |
| DUPLICATE_KEY | Dispatcher'da tüketilir. |
| GET paketi (PTF'ye aktarılan) | PTF'ye aktarılan GET paketi 4 byte'tır; GET FIFO payload RAM'i gerektirmez. |
| TX MESSAGE_CONTEXT | Host GET'te özgün internal address, telemetry'de 0000 |

Başka bir wire context alanı, region veya alias buffer'ı ya da 11 byte'lık RX biçimi kullanılmaz.

## Modüller arası aktarımlar ve borcun kapanması

Borç, sunulmuş veya kabul edilmiş bir aktarımın kendi gerçek handshake'i ya da terminali gelene kadar açık kalan kapatma yükümlülüğüdür; terminal, işin, isteğin veya mesajın sonucunu kesinleştiren gerçek son olaydır.

| Üretici → Tüketici | İçerik | Borcun kapanması ve koşulları |
|---|---|---|
| UART_RX_DRIVER → RX_CONTROLLER (RX_PARSER içinde) | `BYTE_VALID` pulse ve DATA | Controller byte'ı alır veya FIFO'nun dolu olduğunu kaydeder. Child backpressure almaz. |
| RX_CONTROLLER → RX_PARSER çekirdeği | Yerel `s_RX_VALID/READY/DATA` | `RX_FIRE` |
| RX_PARSER → RX PSB | 7 byte'lık normalize başlık ve SET payload'u, `LAST`, `DROP` | Yazma tarafının `LAST` ile commit'i veya yazma tarafında paketin iptali |
| RX PSB → Dispatcher | Aynı paket, içeriği yorumlanmadan | `RD_LAST` handshake'i veya okunmakta olan paketin kalanının atılması (`DROP`); yerel ret için [RX PSB → Dispatcher yerel ret](#rx-psb--dispatcher-yerel-ret) geçerlidir. |
| Dispatcher → Guard | GET_RAM blok tabanı (key) ve query anındaki mode | Her query için tek `RESULT_VALID` pulse |
| Dispatcher → üç PTF | 4 byte metadata; payload yalnız SET_RAM'de | PTF'nin `LAST` işaretli byte'ı kabul ettiği handshake |
| Dispatcher → REG_MAP | SET metadata handshake'i, ardından payload ve `LAST` | [Dispatcher → REG_MAP SET alımı](#dispatcher--reg_map-set-alımı) |
| PTF → Engine | Metadata handshake'i; SET'te veri akışı | GET'te `META_FIRE`, SET'te payload `LAST`'ı kaynak borcunu bitirir. |
| Scheduler → Engine | `JOB_VALID/READY/TYPE` | `JOB_DONE_P` veya `JOB_ERROR_P` |
| Scheduler ↔ Telemetry | PREPARE, SUMMARY, CANCEL, RELEASED | Hazırlığın reddi veya boş çıkması ya da session sonrasında RELEASED; bkz. [Telemetry hazırlık ve yürütme akışı](#telemetry-hazırlık-ve-yürütme-akışı) |
| Engine ↔ Telemetry | START, SESSION toplam uzunluğu, ACCESS adres, uzunluk ve LAST, terminaller | Session terminali ve kalan descriptor borcunun tüketilmesi |
| Telemetry ↔ REG_MAP | İndeksli istek; enable, source ve uzunluk cevabı | `RSP_FIRE`; aynı anda en çok bir tamamlanmamış istek |
| Engine → REG_MAP native okuma | Context (HOST veya TELEMETRY), adres, uzunluk | [REG_MAP native okuma yaşam döngüsüne](../02_RTL_MODULES/reg_map.md#native-okuma-yaşam-döngüsü) göre başarılı son veri handshake'i veya native hata terminali izlenir. Native hata, stall'da bekleyen teklifin ve context'in borcunu kaldırmaz; bu borç [korunan teklif kuralına](../02_RTL_MODULES/comm_transaction_engine.md#korunan-teklif-ve-aynı-kenardaki-çakışmalar) göre kapanır. |
| Engine → RAM denetleyicisi | REQ türü, adres, uzunluk ve byte akışı | Gerçek child DONE |
| Engine ↔ mesaj yazıcısı | OPEN (context, toplam uzunluk), payload, COMMIT veya `ABORT` | [Engine ↔ mesaj yazıcısı kapanışı](#engine--mesaj-yazıcısı-kapanışı) |
| Mesaj yazıcısı → TX PSB | 5 byte metadata ve payload | Son `LAST` yazmasıyla commit |
| TX PSB → TX_PARSER | Commit edilmiş akış | `LAST` veya `DROP` ile bankın serbest bırakılması |
| TX_PARSER çekirdeği → UART_TX_DRIVER (child) | Yerel `s_UART_BYTE_*`: byte VALID/READY/DATA | `UART_FIRE` ile byte'ın sahipliği child'a geçer; `BYTE_DONE` fiziksel tamamlanmadır. |

Native, kaynağın (REG_MAP veya RAM denetleyicisi) kendi düzeyindeki adres ve erişimidir; native terminal bu erişimin bitiş olayıdır.

### RX PSB → Dispatcher yerel ret

Geçerli TYPE ile normalize offset 0..2'de veya SET_REG metadata'sının 3..6 offsetlerinde kabul edilmiş bir `LAST` için [Dispatcher yerel ret sınırı](../02_RTL_MODULES/rx_transaction_dispatcher.md#diagnostic-olaylar-ve-öncelikler) geçerlidir:

- `LAST` upstream bankı serbest bırakır.
- Yeni Guard query'si, PTF byte'ı veya SET_REG metadata teklifi açılmaz; `DROP` verilmez. Guard, GET_RAM_DUPLICATE_GUARD modülüdür; query, ona gönderilen tek duplicate kontrol isteğidir.
- Önceden sunulmuş veya kabul edilmiş query ve result, metadata ve downstream borçlar korunur.
- Metadata'dan sonra REG_MAP'in geçici sahipliği ayrı SET alımı ve fault sözleşmesine tabidir.

### Dispatcher → REG_MAP SET alımı

- Borç normalde gerçek veri terminaliyle veya yerel doğrulamanın sonuyla kapanır; [SET alımı ve candidate uygulama](../02_RTL_MODULES/reg_map.md#set-alımı-ve-candidate-uygulama) ve [değişmez fault istisnası](../02_RTL_MODULES/reg_map.md#set-stream-fault) geçerlidir.
- Fault sonrasında REG_MAP'in geçici sahipliği yalnız ortak reset ile bırakılır.
- Dispatcher'ın kabul edilmiş `LAST`'i Dispatcher'ın kendi aktarım borcunu bitirebilir, ama REG_MAP'in geçici context'ini serbest bırakmaz.
- Hedefin READY'si düşükken kabul edilmemiş holding byte'ı (çıkışta tüketici alana kadar tutulan byte) ve metadata korunur.

### Engine ↔ mesaj yazıcısı kapanışı

- Normal kapanış `COMMITTED_P` veya `ABORTED_P` ile olur.
- `MESSAGE_ERROR_P` kabul edilmiş mantıksal OPEN'u kapatmaz; yalnız iptali bildirir.
- Desteklenen COMMIT öncesi hata yolunda [Engine kapanış sırası](../02_RTL_MODULES/comm_transaction_engine.md#iptal-ve-hata-kapanışı) uygulanır:
  1. Telemetry `JOB_CANCEL` anında veya GET_REG ya da REG telemetry `RD_ERROR_P` anında stall'da bekleyen [korunan PAYLOAD teklifi](../02_RTL_MODULES/comm_transaction_engine.md#korunan-teklif-ve-aynı-kenardaki-çakışmalar), kaynak ve mesaj yazıcısı onu aynı kenarda birlikte kabul edene kadar korunur. Kabul edilen byte iptal edilecek mesaja dahildir.
  2. Native hata kaydı korunur; mesaj yazıcısına yeni kaynak byte'ı sunulmaz.
  3. Yalnız kalan gerçek native borç atılarak boşaltılır; kaydedilmiş hata terminali yeniden beklenmez.
  4. Ardından açık `ABORT` handshake'i ve gerçek `ABORTED_P` beklenir.
- Gerçek `MESSAGE_ERROR_P` teklifin kaldırılabildiği ayrı bir sınırdır; sıradan `JOB_CANCEL` veya `RD_ERROR_P` bu sınırı oluşturmaz.
- Fiziksel PSB bankı henüz oluşmamış kabul edilmiş OPEN da aynı kurala tabidir ([yazıcı cleanup kuralı](../02_RTL_MODULES/generic_tx_message_writer.md#mesaj-iptali-ve-temizleme), [mesaj iptali ve sınırları](../02_RTL_MODULES/generic_tx_message_writer.md#hata-bildirimi-ve-iptal-sınırları)). Cleanup, kalan bütün borçların gerçek handshake ve terminallerle kapatılmasıdır.
- `COMMIT_FIRE` ile fault aynı kenarda olursa, son `LAST` aşamasında yeni bir fault oluşursa ya da PSB taşması `abort_fire` ile aynı kenarda veya `MW_ABORT_DRAIN` sırasında gelirse güvenli iptal veya başarı garantisi yoktur.
- Ortak reset ayrı, sistem genelinde geçerli bir sınırdır.

## Telemetry hazırlık ve yürütme akışı

Telemetry WINDOWED modunda (MODE register'ının 0 değeri ve reset varsayılanı) çalışır. S seçilmeden kapanış olursa [Scheduler WINDOWED sırasının skip dalı](../02_RTL_MODULES/scheduler.md#windowed-sırası-ve-ssiz-skip) uygulanır. S seçildiğinde hazırlık şu adımlarla yürür:

1. Scheduler `DESC_COMMIT_ALLOWED`'ı 0 yapar: bu descriptor inhibit'i, REG_MAP'in bekleyen descriptor shadow değişikliklerini LIVE tabloya yayınlamasını engeller. İzin REG_MAP'te örneklendikten sonra Scheduler en az bir settle kenarı (izin değişikliğinin karşı uçta geçerli olması için beklenen kenar) bekler.
2. Scheduler `PREPARE_VALID/READY` handshake'iyle Telemetry hazırlığını başlatır. Hazırlık yalnız indeksli descriptor portundan yürütülür; bu hazırlık için Engine'e iş, mesaj yazıcısına OPEN veya RAM denetleyicisine REQ gönderilmez.
3. Telemetry `SUMMARY_VALID`'i ve K/L değerlerini READY gelene kadar tutar. PREPARE_ERROR yolunda SUMMARY sunulmaz. K/L'nin summary aktarımından Engine START'ı veya Scheduler CANCEL'ı gelene kadar saklandığı aralık prepared context'tir. START sonrasında K/L yürütme boyunca korunur ve 6. adımdaki `RELEASED_P` kuralıyla temizlenir. CANCEL yolunda K/L, CANCEL kabulünden sonra da 4. adımdaki gerçek `RELEASED_P`'ye kadar korunur.
4. K=0, statik başarısızlık veya çalışma anında ret durumunda Scheduler `CANCEL_VALID/READY` kullanır; Telemetry sunulmuş veya kabul edilmiş descriptor istek borcunu bitirir, yeni istek açmaz ve `RELEASED_P` üretir. PREPARE_ERROR kapanışında Scheduler CANCEL göndermez; Telemetry aynı borcu bitirir, sonucu atar ve `RELEASED_P`'yi kendiliğinden üretir. İki yolda da job terminali yoktur; Scheduler yalnız gerçek `RELEASED_P`'yi bekler.
5. Kabulde Scheduler Engine'e yalnız `JOB_TELEMETRY` job'unu (Engine'e verilen tek iş birimi) verir; Scheduler ikinci bir START üreticisi değildir. Engine, hazırlanmış session'ı (kabul edilmiş telemetry işinin yürütme oturumu) `TELEM_START_VALID/READY` handshake'iyle başlatır.
6. Engine'in SESSION_DONE veya SESSION_ERROR terminali Telemetry'ye gider. Telemetry, tamamlanmamış bir descriptor cevabı varsa onu atarak tüketir; yerel borçları kapanınca `RELEASED_P` üretir. Aktif, kabul edilmiş telemetry'de `RELEASED_P`, Engine'in JOB_DONE veya JOB_ERROR terminalinden önce, onunla aynı kenarda veya ondan sonra gelebilir. Bu yüzden Scheduler [iki terminal kuralına](../02_RTL_MODULES/scheduler.md#tx-ledger-ve-terminal-gözlemleri) göre iki olayı bağımsız saklar, tek clock'luk pulse'ları kaçırmaz ve ikisini de görmeden descriptor inhibit'ini kaldırmaz.

## Tutarlılık ve kapasite sınırları

| Sinyal veya olay | Kural |
|---|---|
| Dışa giden VALID, READY, DONE, ERROR | Handshake ve terminal kontrol çıkışları registered'dır. BRAM access controller'ın READY, okuma VALID'i, LAST ve DONE çıkışları registered state'in combinational decode'udur ve bunlar için ek çıkış register'ı yoktur ([çıkış denklemleri](../02_RTL_MODULES/algorithm_bram_access_controller.md#çıkış-denklemleri)). |
| Algorithm RAM Port-B strobe'ları | `o_ALGO_RAM_EN/WE/DIN` → `communication` `o_RAM_*`; [RAM denetleyicisi](../02_RTL_MODULES/algorithm_bram_access_controller.md) ve [Fiziksel RAM arayüzü](../02_RTL_MODULES/communication.md#algoritma-ram-erişimi-ve-ram-koruması) geçerlidir. |
| EN, WE | [Denetleyici çıkış denklemlerindeki](../02_RTL_MODULES/algorithm_bram_access_controller.md#çıkış-denklemleri) registered durum çözümünden, denetleyicinin `WR_VALID` girişinden (`s_WR_FIRE` üzerinden) ve senkron `RST_N`'den combinational türetilir; ayrıca register'lanmaz. |
| DIN, ADDR | Bu sinyallere `RST_N` etkisi atfedilmez. |
| MODE ve DESC commit izinleri | Ayrı domain'lerdir. Descriptor inhibit host shadow yazmasını engellemez. |
| LIVE descriptor tablosu | Tek kenarda atomik olarak yayınlanır. |
| Commit için yerel güvenlik koşulu | Aynı kenarda native okuma veya descriptor isteği, bekleyen candidate doğrulaması (doğrulanmış ama shadow'a henüz uygulanmamış SET_REG değer kümesi) ya da SET geçici sahipliği varsa, commit izninin yanında ilgili yerel güvenlik koşulu da sağlanmalıdır. |
| REG okuma snapshot'ı | Okuma isteği kabul edildiğinde alınır; işlemin bütün byte'ları bu kopyadan çıkar. |
| `READ_CLEAR` | Başarılı native okuma terminalinde uygulanır, `o_RD_ERROR_P` hata terminalinde uygulanmaz. Snapshot ile terminal arasında gelen yeni olaylar korunur. Host'a UART teslimi ile temizleme arasında handshake yoktur. |
| Scheduler referansları | RAM Q, Engine J ve fiziksel çıkış W ayrı referanslarla kullanılır. |

## Hata, reset ve tamamlanma

Yerel reset, karşı tarafta sunulmuş veya kabul edilmiş ancak sonucu henüz gelmemiş bir aktarım borcu bırakmaz. Ortak reset FPGA içindeki bağlantı, holding ve sahiplik durumlarını temizler; host veya bridge'de kalmış ya da gecikmeyle ulaşabilecek eski yanıtların dışlandığını kanıtlamaz. Host'ta yeni GET ve pending açılışı ile yanıt eşleştirmesi [paket toparlanma önkoşuluna](../03_PROTOCOL_ICD/packet_and_command_spec.md#hata-ret-timeout-ve-toparlanma) bağlıdır.

| TX tamamlanma olayı | Anlamı |
|---|---|
| Mesaj yazıcısı `COMMITTED` | Paket TX PSB'de görünür olur. |
| PSB `RD_LAST` veya `DROP` | Depolama bankı serbest bırakılır; UART'ta son byte hâlâ gönderiliyor olabilir. |
| TX `PACKET_TERMINAL_P` | Normalde CRC_LSB byte'ının fiziksel `BYTE_DONE`'ı; hata durumunda gerçek cleanup borçlarının bitmesi |
| Engine terminali | UART tamamlanması değildir. |
