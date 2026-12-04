# TELEMETRY_MODULE — Prepare ve sıralı descriptor yürütme

TELEMETRY_MODULE, [REG_MAP](reg_map.md)'in indexed live-descriptor portunu (`o_DESC_REQ_*`, `i_DESC_RSP_*`) iki fazda kullanır. PREPARE fazı, Scheduler'ın `i_PREPARE_VALID` isteğinin `o_PREPARE_READY` ile kabul edildiği PREPARE_FIRE kenarında başlar: modül sekiz descriptor slotunu tarar, enabled slot sayısı K'yı ve toplam payload uzunluğu L'yi hesaplar ve bunları `o_SUMMARY_*` ile Scheduler'a sunar. Execution fazı, Engine'in `i_TELEM_START_VALID` isteğinin `o_TELEM_START_READY` ile kabul edildiği START_FIRE kenarında başlar: modül session metadata'sını `o_TELEM_SESSION_*` ile, enabled descriptor'ları da slot sırasıyla `o_TELEM_ACCESS_*` ile [COMM_TRANSACTION_ENGINE](comm_transaction_engine.md)'e verir. Modül bir hazırlık veya session context'ini kapattığında bir clock'luk `o_RELEASED_P` üretir.

## Amaç ve sistem konumu

Slot, DESC_0..7 descriptor tablosundaki sekiz kayıttan biridir. Modül K ve L için [REG_MAP](reg_map.md)'ten kalıcı bir toplam veya sayı önbelleği almaz; ikisini her PREPARE taramasında kendisi hesaplar.

- Modül payload byte'ı, wire CRC, RAM veri akışı veya zaman bütçesi taşımaz.
- PREPARE; Engine işi, `Writer` işi veya native RAM işi başlatmaz. Native erişim, Engine'in kaynağa (REG_MAP veya BRAM controller) doğrudan verdiği okuma veya yazma isteğidir.
- `Writer`'ı Engine açar, kaynak erişimlerini de Engine yürütür. Telemetry, `Writer`'a veya RAM portuna doğrudan bağlanmaz.

## Yapılandırma ve entity arayüzü

Descriptor commit inhibit'inin sahibi [Scheduler](scheduler.md)'dır. Scheduler `o_DESC_COMMIT_ALLOWED`'ı 0 tutarak REG_MAP'in bekleyen descriptor shadow değişikliklerini LIVE tabloya yayınlamasını engeller; böylece Telemetry hazırlık ve yürütme boyunca aynı canlı tabloyu okur. Telemetry inhibit pinini görmez: canlı tablonun kararlı kalması modüller arası sözleşmeyle sağlanır.

| Kontrol | Yükümlülük |
|---|---|
| DESC_COMMIT_ALLOWED | Scheduler, PREPARE_FIRE öncesinde REG_MAP'teki değerin 0'a settle olmasını sağlamalıdır: izin F kenarında değişirse REG_MAP onu F+1'de örnekler ve Scheduler PREPARE'i en erken F+2'de verir. |

```vhdl
entity TELEMETRY_MODULE is
    port (
        i_CLK   : in std_logic;
        i_RST_N : in std_logic;

        -- Scheduler preparation lifecycle
        i_PREPARE_VALID : in std_logic;
        o_PREPARE_READY : out std_logic;
        o_SUMMARY_VALID : out std_logic;
        i_SUMMARY_READY : in std_logic;
        o_SUMMARY_ENABLED_COUNT : out t_telemetry_enabled_count;
        o_SUMMARY_TOTAL_LENGTH  : out t_tx_payload_length;
        i_CANCEL_VALID : in std_logic;
        o_CANCEL_READY : out std_logic;
        o_PREPARE_ERROR_P : out std_logic;
        o_RELEASED_P : out std_logic;

        -- REG_MAP indexed live-descriptor port
        o_DESC_REQ_VALID : out std_logic;
        i_DESC_REQ_READY : in  std_logic;
        o_DESC_REQ_INDEX : out t_telemetry_descriptor_index;

        i_DESC_RSP_VALID            : in  std_logic;
        o_DESC_RSP_READY            : out std_logic;
        i_DESC_ENABLE               : in  std_logic;
        i_DESC_SOURCE_INTERNAL_ADDR : in  std_logic_vector(15 downto 0);
        i_DESC_LENGTH               : in  std_logic_vector(15 downto 0);

        -- COMM_TRANSACTION_ENGINE start
        i_TELEM_START_VALID : in  std_logic;
        o_TELEM_START_READY : out std_logic;

        -- COMM_TRANSACTION_ENGINE session metadata
        o_TELEM_SESSION_VALID : out std_logic;
        i_TELEM_SESSION_READY : in  std_logic;
        o_TELEM_TOTAL_LENGTH  : out t_tx_payload_length;

        -- COMM_TRANSACTION_ENGINE ordered access stream
        o_TELEM_ACCESS_VALID  : out std_logic;
        i_TELEM_ACCESS_READY  : in  std_logic;
        o_TELEM_ACCESS_ADDR   : out std_logic_vector(15 downto 0);
        o_TELEM_ACCESS_LENGTH : out std_logic_vector(15 downto 0);
        o_TELEM_ACCESS_LAST   : out std_logic;

        -- COMM_TRANSACTION_ENGINE access/session terminals
        i_TELEM_ACCESS_DONE_P   : in std_logic;
        i_TELEM_ACCESS_ERROR_P  : in std_logic;
        i_TELEM_SESSION_DONE_P  : in std_logic;
        i_TELEM_SESSION_ERROR_P : in std_logic
    );
end entity TELEMETRY_MODULE;
```

| Kanal | Bağlantı ve sahiplik |
|---|---|
| Execution START | Tek üreticisi Engine'dir. |
| CANCEL | Scheduler'dan gelir. Scheduler CANCEL'ı yalnız SUMMARY sonrasında, execution'ı başlamamış prepared context için üretir ([Scheduler PREPARE, SUMMARY ve CANCEL](scheduler.md#prepare-summary-ve-cancel)). Telemetry'nin kabul penceresi [Prepared CANCEL](#prepared-cancel) bölümündeki `o_CANCEL_READY` koşuluyla tanımlıdır ve erken kolları da kapsar; bu pencere Scheduler'a SUMMARY öncesi CANCEL üretme yetkisi vermez. Aktif session'da kullanılmaz. |

### Handshake sözleşmeleri

Teklif, VALID ile sunulmuş ama READY ile henüz kabul edilmemiş aktarımdır; kabul edilene kadar kararlı tutulur ve geri çekilmez.

| Sinyal veya veri | Sözleşme |
|---|---|
| `o_DESC_REQ_VALID`, `o_DESC_REQ_INDEX` | Kabule kadar kararlıdır. REQ_FIRE'dan sonra tek response beklenir; aynı anda en çok bir tamamlanmamış istek açıktır. |
| `i_DESC_ENABLE`, `i_DESC_SOURCE_INTERNAL_ADDR`, `i_DESC_LENGTH` | Yalnız RSP_FIRE kenarında alınır. |
| `o_SUMMARY_VALID`, K, L | Son slot response'undan sonra tamamlanmış K ve L summary register'larına alınır. VALID ve veriler READY'ye kadar kararlıdır; SUMMARY_FIRE VALID'i kapatır. |
| `o_TELEM_SESSION_VALID`, `o_TELEM_TOTAL_LENGTH` | SESSION_READY'ye kadar kararlıdır. SESSION_FIRE'dan önce kaynak ACCESS sunulmaz. |
| `o_TELEM_ACCESS_VALID`, `o_TELEM_ACCESS_ADDR`, `o_TELEM_ACCESS_LENGTH`, `o_TELEM_ACCESS_LAST` | READY'ye kadar kararlıdır. Enabled descriptor'ın SOURCE ve LENGTH değerleri Engine'e değiştirilmeden sunulur. |

## İç state ve saklama

| State veya saklama | İçerik veya kısıt |
|---|---|
| State, index | Faz ve slot takibi. |
| Prepared K/L | Summary context'i. |
| Genişletilmiş toplayıcı | 19-bit accumulator veya taşmayı önleyen eşdeğer sınırlı mantık. |
| Kalan sayı | `remaining_enabled`. |
| Descriptor holding | Alınan tek slotun response'unu tutar; yalnız bir slotluk yer vardır. |
| `cancel_pending`; teklif, kabul ve terminal bayrakları | İptal ve borç takibi. |

Borç, sunulmuş veya kabul edilmiş bir aktarımın kendi gerçek handshake'i ya da terminali gelene kadar açık kalan kapatma yükümlülüğüdür. Terminal, bir işin sonucunu kesinleştiren ve borcunu kapatan gerçek son olaydır.

Modül descriptor tablosunun tam kopyasını, enable maskesi için priority encoder'ı ve payload RAM'i kullanmaz.

## Durum makinesi

```text
IDLE
PREP_REQ → PREP_RSP                 # slot tekrarları
SUMMARY_OFFER → PREPARED_WAIT
SESSION_OFFER
EXEC_REQ → EXEC_RSP
ACCESS_OFFER → ACCESS_RESULT
WAIT_SESSION_TERMINAL
CANCEL_DRAIN
RELEASE
```

PREPARE_ERROR, PREP_REQ veya PREP_RSP durumundan SUMMARY_OFFER'a girmeden, kalan borçlar tamamlanarak (drain) `RELEASE` ile kapanır. Execution taramasının slotları tüketmesi dahil [hata yolları](#hatalar) yeni durum eklemez.

## PREPARE ve SUMMARY

1. `o_PREPARE_READY` yalnız modül IDLE'dayken, descriptor REQ veya RSP borcu ve eski session state'i yokken 1 olur.
2. PREPARE_FIRE, K ve L toplayıcılarını sıfırlar ve index'i 0 yapar.
3. İlk tarama sekiz slotun tamamını artan index sırasıyla gezer.
4. `i_DESC_ENABLE`=1 olan slot için K bir artar ve genişletilmiş toplam `i_DESC_LENGTH` kadar ilerler. Disabled slot toplama katılmaz.
5. K=0, L=0 geçerli boş sonuçtur: `o_TELEM_START_READY` 0 kalır; hazırlık bilgisi `i_CANCEL_VALID` ve `o_CANCEL_READY` handshake'i kabul edilip yerel borçlar kapatıldıktan sonra temizlenir.

Prepared context, PREPARE taramasından ve SUMMARY kabulünden sonra Engine START'ı veya Scheduler CANCEL'ı gelene kadar `PREPARED_WAIT` durumunda saklanan hazırlık bilgisidir. SUMMARY kabulü, canlı descriptor tablosunun değiştirilmesine izin vermez.

## START ve execution

Session, kabul edilmiş tek telemetry işinin yürütme oturumudur: Engine START'ıyla başlar, SESSION metadata'sı ve sıralı ACCESS'lerle sürer, Engine'in SESSION_DONE veya SESSION_ERROR terminaliyle biter.

1. `o_TELEM_START_READY` yalnız summary kabul edilmiş, K ve L pozitif, prepared context geçerli ve `cancel_pending` 0 iken 1 olur.
2. START_FIRE execution sahipliğini Engine'e devreder; `o_PREPARE_READY` ve `o_CANCEL_READY` 0 olur. JOB_FIRE sonrası erken Engine iptalinde başlangıç alışverişleri [Engine'in gerçek cleanup kurallarıyla](comm_transaction_engine.md#iptal-ve-hata-kapanışı) tamamlanır; kabul edilmiş iş prepared CANCEL yoluna dönmez.
3. Modül önce SESSION metadata'sını sunar. [Handshake sözleşmesine](#handshake-sözleşmeleri) göre SESSION teklifi kabulüne kadar korunur ve SESSION_FIRE öncesinde ACCESS sunulmaz. SESSION_ERROR, kabul edilmemiş SESSION teklifini sessizce silme izni değildir.
4. Execution taraması index=0 ve `remaining_enabled`=prepared K ile başlar ve PREPARE'de okunan, dondurulmuş aynı canlı tabloyu okur.
5. Disabled slot atlanır; enabled slotun response'u tek slotluk descriptor holding register'ına alınır.
6. Descriptor'lar global kaynak adresine göre yeniden sıralanmaz. LAST koşulu:

```text
ACCESS_LAST = (remaining_enabled = 1)
```

7. ACCESS_FIRE'dan sonra Engine'in `i_TELEM_ACCESS_DONE_P` veya `i_TELEM_ACCESS_ERROR_P` terminali beklenir. Access bitmeden sonraki descriptor isteği açılmaz.
8. ACCESS_DONE, `remaining_enabled`'ı bir azaltır.
9. Biten access son access değilse sonraki index taranır; son access ise SESSION terminali beklenir. Son ACCESS_FIRE veya ACCESS_DONE tek başına session'ı tamamlamaz.
10. Index sekiz slot aralığının dışına çıkmaz.

## Tamamlanma yolları

Hazırlanmış context START_FIRE ile execution'a geçer veya CANCEL_FIRE ile kapanır. PREPARE_ERROR yalnız SUMMARY_OFFER öncesinde, PREP_REQ veya PREP_RSP durumunda oluşur; kalan yerel descriptor borçları tamamlandıktan sonra RELEASE ile kapanır. Ayrıntılar [Durum makinesi](#durum-makinesi) ve [Hatalar](#hatalar) bölümlerinde tanımlıdır. Scheduler, Engine'e JOB_TELEMETRY job'unu kabul ettirdikten (JOB_FIRE) sonra aynı context için prepared CANCEL göndermez. START ve CANCEL'ın aynı kenarda kabul edilmesi entegrasyon değişmezinin ihlalidir; bu durumda da gerçekleşmiş handshake'lerden hiçbiri yok sayılamaz.

`o_RELEASED_P`, modül bir hazırlık veya session context'inin bütün yerel descriptor REQ, RSP ve holding borçlarını kapatıp prepared veya session state'ini temizlediğinde üretilen bir clock'luk pulse'tır. Scheduler DESC inhibit'ini çözmek için onu bekler.

| Yol | Tamamlanma ve inhibit çözme |
|---|---|
| Aktif session | CANCEL kullanılmaz. `i_TELEM_SESSION_DONE_P` veya `i_TELEM_SESSION_ERROR_P` gözlendikten ve yerel borçlar kapandıktan sonra modül K, L, index, `remaining_enabled`, terminal ve cancel bayraklarını temizler ve `o_RELEASED_P` üretir. Karşı uçta JOB terminali ile `o_RELEASED_P` bağımsız ve sırasız gözlenir; DESC inhibit ancak ikisi de gözlendikten sonra kaldırılabilir. |
| PREPARE_ERROR | Engine job'u olmadığından job terminali veya SESSION beklenmez; DESC inhibit yalnız `o_RELEASED_P` ile çözülür. |

## Prepared CANCEL

`o_CANCEL_READY` şu durumlarda ve `cancel_pending` 0 iken 1'dir: PREP_REQ ve PREP_RSP (REQ teklifi ve son response ile aynı kenar kolları), SUMMARY_OFFER (SUMMARY_FIRE ile aynı kenar kolu) ve PREPARED_WAIT (K=0, L=0 boş sonuç dahil). IDLE'da, START_FIRE'dan sonra ve bütün execution durumlarında (SESSION_OFFER, EXEC_REQ, EXEC_RSP, ACCESS_OFFER, ACCESS_RESULT, WAIT_SESSION_TERMINAL) 0'dır. CANCEL kabul edilip `cancel_pending` 1 olduktan sonra CANCEL_DRAIN ve RELEASE boyunca 0'dır; böylece en çok bir `RELEASE` oluşur. [PREPARE_ERROR](#hatalar) yolu bu kabul sözleşmesinin dışındadır: Scheduler bu yolda CANCEL göndermez ve tek `o_RELEASED_P` CANCEL'dan bağımsız üretilir.

CANCEL kabulü yeni descriptor isteği üretimini durdurur; tamamlanmamış aktarımlar şöyle kapatılır:

| Tamamlanmamış işlem | Kapatma |
|---|---|
| Sunulmuş REQ | Teklifin kabulü tamamlanır. |
| Kabul edilmiş REQ | RSP aktarımı tamamlanır; sonuç atılır. |
| Sunulmuş `o_SUMMARY_VALID` | Handshake tamamlanır; Scheduler iptal sırasında `i_SUMMARY_READY`'yi 1 tutar. |

Bütün borçlar kapanınca prepared ve summary state temizlenir ve `o_RELEASED_P` bir clock üretilir. `o_PREPARE_READY` sonraki IDLE çevriminde 1 olabilir. START vermemek iptal değildir: tablonun dondurulmasının bitmesi CANCEL ve ardından `RELEASE` gerektirir.

PREPARE sırasında erken CANCEL, son response ile aynı kenarda CANCEL ve SUMMARY_FIRE ile aynı kenarda CANCEL birleşimlerinde gerçekleşmiş her kabul edilmiş aktarım bir kez kaydedilir. Yeni iş üretilmez ve en çok bir `RELEASE` oluşur. Karşı uç ilerlemesini sonsuza kadar durdurursa modül sahte response veya sahte serbest bırakma üretmez.

## Hatalar

| Olay | Davranış |
|---|---|
| Enabled bir slotta LENGTH=0 veya enabled LENGTH toplamının C_MAX_TELEMETRY_PAYLOAD_BYTES sınırını aşması ([REG_MAP](reg_map.md#set-alımı-ve-candidate-uygulama) candidate doğrulamasındaki Toplam kuralı) | Bu, REG_MAP'in geçerli canlı tablo önkoşulunun ihlalidir ve normal host profil reddi olarak gizlenmez. `o_PREPARE_ERROR_P` bir kez üretilir, SUMMARY sunulmaz. Sunulmuş veya kabul edilmiş descriptor REQ ve RSP borcu [Prepared CANCEL](#prepared-cancel) kapatma kuralıyla tamamlanır ve sonuç atılır. Prepared state temizlenir. Borçlar kapandıktan sonra Telemetry, CANCEL'dan bağımsız olarak kendiliğinden tek `o_RELEASED_P` üretir. Scheduler bu yolda CANCEL göndermez. |
| PREPARE_ERROR sınıflaması | Normal telemetry diagnostic sayacı değildir; üst modül onu dahili değişmez ihlali olayına bağlar. |
| Kaynak, admission ve deadline diagnostic sınıflaması | Scheduler'a ve ilgili REG_MAP içerik kontrolüne aittir. Admission, Scheduler'ın bir işi Engine'e teklif etmeden önce o anki koşullarla yaptığı kabul denetimidir. |
| ACCESS_ERROR | `i_TELEM_ACCESS_ERROR_P` görüldüğünde modül yeni descriptor isteği üretimini durdurur ve `i_TELEM_SESSION_ERROR_P`'yi bekler. |
| Yerel descriptor REQ veya RSP sürerken Engine SESSION_ERROR | Sunulmuş veya kabul edilmiş tek alışveriş tamamlanır ve sonucu atılır. Eski veri yeni session'a taşınmaz. |
| Hata sırasında sunulmuş ACCESS | Kabul ve sonuç borcu aynı karşı uç sözleşmesiyle kapatılır. SESSION metadata ve ACCESS holding register'ları kabul gerçekleşmeden sessizce değiştirilmez. Engine'in iptal yolu yeni kaynak işi açmadan teklifleri sonlandırabilir. |
| Execution taramasının sekiz slotu bitirip `remaining_enabled`>0 kalması | Desteklenmeyen bir descriptor dondurma değişmezi ihlalidir ve simülasyonda assertion üretir. PREPARE_ERROR veya ACCESS_ERROR üretilmez; bu ihlale özgü diagnostic sayacı veya slotu yoktur. Sahte ACCESS, ACCESS_LAST veya RELEASED üretilmez. Yeni descriptor isteği açılmaz; modül execution deadline'ındaki JOB_CANCEL sonrasında gelen gerçek SESSION terminalini bekler, ardından borçlarını kapatıp `o_RELEASED_P` üretir. |

## Modül geneli reset ve fallback

Bütün karşı uçları kapsayan ortak bir transaction reset'i varsayılır. Yalnız bu modülü resetleyip REG_MAP'te veya Engine'de tamamlanmamış işlem bırakmak desteklenmez. Reset normal `RELEASE` veya DONE taklidi yapmaz.

## Zamanlama ve fiziksel kısıtlar

İlk tarama, admission öncesinde geçen gerçek süredir. İkinci tarama ve access ek süresi [Q/J bütçesine](scheduler.md#q-j-ve-w) dahildir; ilk tarama bu bütçeye ikinci kez eklenmez. Sekiz slot, sekiz clock'luk tarama süresi anlamına gelmez: REQ, RSP ve READY gecikmeleri sonlu üst sınıra dahildir.

## Doğrulama

Due, Scheduler'ın 10 ms'lik telemetry periyodunun her vuruşudur. Cleanup, bir işin veya iptal edilmiş işin kalan bütün borçlarının gerçek handshake ve terminallerle kapatılmasıdır.

| Bileşim kontrolü | Kabul ölçütü |
|---|---|
| START/SESSION başlangıcında erken Engine iptali | [Engine başlangıç iptal matrisi](comm_transaction_engine.md#doğrulama), gecikmiş yerel descriptor cevabı, sonradan ilerleyen karşı uç ve kalıcı stall varyasyonlarıyla uygulanır. START ve SESSION holding/context korunumu, tek gerçek kabul ve SESSION_FIRE öncesi ACCESS yokluğu doğrulanır. [Aktif session kapanışı](#tamamlanma-yolları) gerçek SESSION_ERROR'u beklemeli; kalan yerel descriptor REQ, RSP ve holding borçları tamamlanıp sonuçları atılmadan RELEASED oluşmamalıdır. İlerleyen izde tek gerçek RELEASED beklenir. [Scheduler'ın bağımsız JOB/RELEASED ve descriptor inhibit matrisi](scheduler.md#doğrulama) bu izlere uygulanır. Kalıcı stall için sonlu serbest bırakma beklenmez. |
| REG native erişim hatası, session ve serbest bırakma ayrımı | [Engine REG RD_ERROR_P-stall matrisi](comm_transaction_engine.md#doğrulama), gecikmiş descriptor cevabı ve sunulmuş ACCESS varyasyonlarıyla uygulanır. Native hata kaydı SESSION terminali veya `o_RELEASED_P` sayılmaz. [Aktif session tamamlanması](#tamamlanma-yolları) gerçek Engine cleanup'ı ve SESSION_ERROR ile doğrulanır. [Scheduler'ın bağımsız JOB/RELEASED matrisi](scheduler.md#doğrulama) ve descriptor inhibit koşulları korunur. Native payload veya hata portu eklenmez. |
| Due boyunca hazırlık ve cleanup | [Scheduler due/cleanup matrisi](scheduler.md#doğrulama), prepared CANCEL, PREPARE_ERROR ve aktif session cleanup'ı için bir ve birden çok due boyunca uygulanır. REQ, RSP ve SUMMARY holding register'ları ve gerçek handshake borçları korunur. Üç kapanış yolunun farklı koşulları ve her birinin tek gerçek RELEASED üretmesi ayrı denetlenir. |
| Yeni PREPARE ve son gözlem | Eski hazırlık veya cleanup borcu kapanmadan yeni PREPARE sunulmaz; yalnız `o_PREPARE_READY`'yi 0 tutmak yeterli değildir. RELEASED Scheduler'ın son gerekli gözlemiyse due ile çakıştığı kenarda yeni seçim yapılmaz; sonraki kenardan itibaren yalnız son window'un fırsatı Scheduler matrisindeki koşullarla değerlendirilir. Telemetry'nin serbest bırakma zamanına ek gecikme veya kalıcı stall için sonlu kapanış beklentisi eklenmez. |

En az şu yerel kontroller yapılır:

- Boş sonuçta CANCEL ve serbest bırakma; tek `RELEASE`.
- Sekiz enabled slot, arada disabled slot ve aynı kaynağın tekrar okunması.
- Summary backpressure ve gecikmiş descriptor response.
- Telemetry yerel stimulus kontrolleri olarak PREPARE sırasında erken CANCEL (REQ teklifi sırasında CANCEL dahil), son descriptor response kabulüyle aynı kenarda CANCEL ve SUMMARY_FIRE ile aynı kenarda CANCEL ayrı sınanır. Her birleşimde [Prepared CANCEL](#prepared-cancel) ve [handshake sözleşmelerine](#handshake-sözleşmeleri) göre gerçekleşen her REQ, RSP ve SUMMARY kabulü bir kez kaydedilmelidir. Aynı kenarda kabul edilen son response veya SUMMARY iptalle silinmemeli ve ikinci kez sayılmamalıdır. Sunulmuş teklifler geri çekilmemeli; önceden sunulmuş veya kabul edilmiş borçlar gerçek handshake'lerle kapanmalı ve sonuçları gerektiğinde atılmalıdır. Sunulmuş REQ'nun tamamlanması korunurken iptal yeni descriptor işi açmamalıdır. SUMMARY hiç sunulmamışsa hayali SUMMARY aktarımı aranmamalıdır. En çok bir `RELEASE` oluşmalıdır; karşı uçların ilerlediği izde tek gerçek RELEASED beklenir. Kalıcı stall'da sahte response veya RELEASED üretilmemeli ve sonlu kapanış beklenmemelidir. Bu yerel kontroller Scheduler'a erken veya SUMMARY_FIRE ile aynı kenarda CANCEL üretme yetkisi vermez.
- Access sonucu sırasında hata.
- Son access ile session terminalinin ayrımı.
- [PREPARE_ERROR](#hatalar) yolu: job'suz, kendiliğinden serbest bırakma.
- `o_CANCEL_READY`'nin [Prepared CANCEL](#prepared-cancel) koşuluna uyması: PREP_REQ, PREP_RSP, SUMMARY_OFFER ve PREPARED_WAIT'te (boş sonuç dahil) `cancel_pending`=0 iken 1; IDLE'da, START_FIRE sonrasında ve execution durumlarında, `cancel_pending`=1 iken CANCEL_DRAIN ve RELEASE boyunca 0; tek `RELEASE`.

[Execution taramasının slotları tüketmesi](#hatalar) kontrolü assertion'ı ve yasaklanan çıktıları doğrular; önceden sunulmuş veya kabul edilmiş descriptor REQ ve RSP borçlarının tamamlanıp sonuçlarının atıldığı da denetlenir. Gerçek SESSION terminalini bekleme koşulu [Scheduler'ın execution deadline, JOB_CANCEL ve iki terminal kontrolleriyle](scheduler.md#doğrulama) sınanır: JOB_FIRE'a göre hesaplanan J deadline'ında JOB terminali yoksa tek JOB_CANCEL/TIMEOUT beklenir. Engine'in [gerçek native ve `Writer` cleanup'ı](comm_transaction_engine.md#iptal-ve-hata-kapanışı) sonrasında SESSION terminalini vermesi ve Telemetry'nin aktif session kapanışı doğrulanır.

JOB terminali ve `o_RELEASED_P`'den yalnız biri görüldüğünde [DESC inhibit'inin sürdüğü](scheduler.md#tx-ledger-ve-terminal-gözlemleri) denetlenir. Bu ihlale özgü diagnostic yasağı, Scheduler'ın slot19 TIMEOUT olayını engellemez; cleanup slot14 veya slot24 olarak tekrar sayılmaz. Kurallara uygun shadow yazması descriptor dondurma ihlali sayılmaz.
