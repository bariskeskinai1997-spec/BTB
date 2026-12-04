# GENERIC_TX_MESSAGE_WRITER — RTL Uygulama Sözleşmesi

`GENERIC_TX_MESSAGE_WRITER`, Engine içinde instance edilen alt entity'dir ve tek bir mantıksal mesajı (`MESSAGE_TYPE`, `MESSAGE_CONTEXT`, `TOTAL_PAYLOAD_LENGTH` ve payload) mevcut TX PACKET_STAGING_BUFFER'a (PSB) yazar. Mesaj `i_OPEN_VALID` handshake'iyle açılır; modül beş byte'lık başlığı ve `i_PAYLOAD_VALID` ile aldığı payload byte'larını `o_PSB_WR_VALID` ile PSB'ye yazar, son byte'ı ise yerel FINAL_HOLD register'ında bekletir. `i_COMMIT_VALID` kabul edilince son byte `o_PSB_WR_LAST=1` ile yazılır ve `o_COMMITTED_P` üretilir; `i_ABORT_VALID` ile iptalde temizleme sonunda `o_ABORTED_P`, hata durumunda `o_MESSAGE_ERROR_P` üretilir.

## Amaç ve sistem konumu

Modül paket tipinin anlamını ve `JOB_TYPE`'ı bilmez. Telemetry mesajında `i_MESSAGE_CONTEXT` girişinden alınan değer x"0000" olur; bu değer TX başlığının 2 byte'lık `MESSAGE_CONTEXT` alanıdır. Modül bu alanı özel olarak yorumlamaz.

Modülün kullandığı bilgiler:

```text
MESSAGE_TYPE byte
MESSAGE_CONTEXT[15:0]
TOTAL_PAYLOAD_LENGTH[15:0]
payload byte stream
commit veya abort kararı
PSB writer VALID/READY/DATA/LAST/DROP
```

Modülün bilmediği bilgiler:

```text
GET_RAM / GET_REG / TELEMETRY
PTF
Scheduler
source address
RAM job semantiği
Telemetry descriptor index
TX Parser wire formatı
UART CRC
PSB bank ID/pointer/count
```

Modül, Engine'in seçtiği native kaynağın (kendi düzeyindeki adresle erişilen REG_MAP veya BRAM controller) payload byte'larını kabul eder. Payload akışı LAST veya erişim düzeyinde `RD_LAST` taşımadığı için modül mesajın bitişini OPEN'da kaydedilen toplam payload uzunluğundan ve son byte'ı FINAL_HOLD'da tutarak çıkarır.

Mesaj terminali, mesajın sonucunu kesinleştiren gerçek son olaydır: başarıda `COMMITTED_P`, iptalde `ABORTED_P`.

## Yapılandırma ve entity arayüzü

Package ve sabit bağları [ortak RTL package sözleşmesine](ortak_rtl_package_sozlesmesi.md) ve [üst düzey entegrasyona](communication.md) uyar.

```text
COMM_ENGINE_PKG.C_TX_MESSAGE_HEADER_BYTES (= 5)
G_MAX_PAYLOAD_BYTES = C_MAX_TX_PAYLOAD_BYTES
C_MAX_MESSAGE_BYTES = safe_add_positive(COMM_ENGINE_PKG.C_TX_MESSAGE_HEADER_BYTES, G_MAX_PAYLOAD_BYTES)
C_TX_PSB_BANK_DEPTH_BYTES >= C_MAX_MESSAGE_BYTES
```

| Yapılandırma | Kural |
|---|---|
| Somut üst sınır | Ortak config'ten gelir. İkinci bir literal değer seçilmez. |
| Desteklenen mesaj tipleri | Engine ve `COMM_PKG` seçer. Modül uygulamaya özgü tip geçerliliği denetimi yapmaz. |
| `safe_add_positive` | Modüle yerel saf (pure) fonksiyondur; imzası (positive, positive) → positive. Yazıcının (yazma tarafı) kendi VHDL dosyasında, generic'e bağlı `C_MAX_MESSAGE_BYTES` sabitinin bildiriminden önce görünür olacak yerde bildirilir. Toplama, ortak sözleşmenin [denetimli elaboration kuralına](ortak_rtl_package_sozlesmesi.md#tutarlılık-ve-kapasite-sınırları) uyar; ret bu kural kapsamında elaboration'da kalır. Yeni dönüş değeri, hata state'i, port, generic veya diagnostic tanımlanmaz. Ortak package'a taşınmaz. |

```vhdl
entity GENERIC_TX_MESSAGE_WRITER is
    generic (
        G_MAX_PAYLOAD_BYTES : positive
    );
    port (
        i_CLK   : in std_logic;
        i_RST_N : in std_logic;

        i_OPEN_VALID           : in  std_logic;
        o_OPEN_READY           : out std_logic;
        i_MESSAGE_TYPE         : in  t_message_type;
        i_MESSAGE_CONTEXT      : in  t_message_context;
        i_TOTAL_PAYLOAD_LENGTH : in  t_tx_payload_length;
        o_MESSAGE_ARMED_P      : out std_logic;

        i_PAYLOAD_VALID : in  std_logic;
        o_PAYLOAD_READY : out std_logic;
        i_PAYLOAD_DATA  : in  std_logic_vector(7 downto 0);

        i_COMMIT_VALID : in  std_logic;
        o_COMMIT_READY : out std_logic;
        o_COMMITTED_P  : out std_logic;

        i_ABORT_VALID : in  std_logic;
        o_ABORT_READY : out std_logic;
        o_ABORTED_P   : out std_logic;

        o_MESSAGE_ERROR_P : out std_logic;

        o_PSB_WR_VALID  : out std_logic;
        i_PSB_WR_READY  : in  std_logic;
        o_PSB_WR_DATA   : out std_logic_vector(7 downto 0);
        o_PSB_WR_LAST   : out std_logic;
        o_PSB_WR_DROP_P : out std_logic;
        i_PSB_OVERFLOW_ERROR_P : in std_logic
    );
end entity GENERIC_TX_MESSAGE_WRITER;
```

## İç register'lar ve sayaçlar

Modülün en az şu register'ları vardır:

```text
r_STATE
r_MESSAGE_TYPE
r_MESSAGE_CONTEXT
r_TOTAL_PAYLOAD_LENGTH
r_HEADER_INDEX
r_PAYLOAD_ACCEPT_COUNT
r_PSB_STORED_COUNT
r_PSB_WRITER_ACTIVE

r_OUT_VALID
r_OUT_DATA
r_OUT_LAST

r_FINAL_VALID
r_FINAL_DATA

r_OPEN_READY
r_PAYLOAD_READY
r_COMMIT_READY
r_ABORT_READY

r_MESSAGE_ARMED_P
r_COMMITTED_P
r_ABORTED_P
r_MESSAGE_ERROR_P
r_PSB_DROP_P
r_ABORT_PENDING
```

| Register | Görev ve aralık |
|---|---|
| `r_OUT_VALID`, `r_OUT_DATA`, `r_OUT_LAST` | PSB çıkışını süren çıkış tutma register'larıdır. |
| `r_FINAL_VALID`, `r_FINAL_DATA` | Mesajın son byte'ını PSB'ye göndermeden tutan FINAL_HOLD register'larıdır. |
| `r_PAYLOAD_ACCEPT_COUNT` | Üst arayüzdeki payload handshake'lerini sayar. Ayrı 16-bit payload uzunluk alanıyla uyumludur. |
| `r_PSB_STORED_COUNT` | PSB'de gerçekleşen yazma handshake'lerini sayar. Modüle yerel `C_MAX_MESSAGE_BYTES`'tan türetilen ayrı bir aralık ve genişlik kullanır, 5+65535 değerini taşıyabilir. |

Paket boyunda dizi kullanılmaz. Modüle yerel derleme zamanı sınırı:

```vhdl
constant C_MAX_MESSAGE_BYTES : positive :=
    safe_add_positive(C_TX_MESSAGE_HEADER_BYTES, G_MAX_PAYLOAD_BYTES);

signal r_PSB_STORED_COUNT : natural range 0 to C_MAX_MESSAGE_BYTES;
```

`4 + payload_length`, `5 + payload_length` ve `count+1` karşılaştırmaları genişletilmiş bit genişliğinde yapılır. 16-bit sarma (wrap) yasaktır.

RTL organizasyonu için kurallar:

- FSM'i, kabul edilmiş OPEN için saklanan mesaj bilgilerini (type, context alanı, uzunluk, sayaçlar) ve çıkış register'larını yalnız clock'lu kontrol process'i yönetir.
- Portlar bu register'ların takma adlarıdır (alias).
- Ayrı bir combinational sonraki durum FSM'i kullanılmaz.
- Her register için tek ve açık bir sonraki değer seçilir. Metinde son atamanın kazanması önceliğine dayanılmaz.

## Durum makinesi

```vhdl
type t_tx_writer_state is (
    MW_IDLE,
    MW_HEADER,
    MW_PAYLOAD,
    MW_WAIT_DECISION,
    MW_COMMIT_LAST,
    MW_ERROR_HOLD,
    MW_ABORT_DRAIN,
    MW_ABORT_DROP
);
```

| Durum | Görev ve çıkış |
|---|---|
| `MW_IDLE` | OPEN bekler. OPEN handshake'inde `MW_HEADER`'a geçer. Geçersiz uzunlukta `MW_ERROR_HOLD`'a geçer. |
| `MW_HEADER` | Başlık byte'larını yazar. Payload > 0 ise `MW_PAYLOAD`'a, payload = 0 ise `MW_WAIT_DECISION`'a geçer. |
| `MW_PAYLOAD` | Payload byte'larını kabul eder. Son byte FINAL_HOLD'a alınınca `MW_WAIT_DECISION`'a geçer. |
| `MW_WAIT_DECISION` | Son byte FINAL_HOLD'dayken COMMIT veya iptal bekler. `commit_fire` ile `MW_COMMIT_LAST`'a geçer. |
| `MW_COMMIT_LAST` | Son byte'ı LAST ile yazar. Bu handshake'te `MW_IDLE`'a döner. |
| `MW_ERROR_HOLD` | Hatadan sonra kabul edilmiş mesajı tutar ve açık iptal isteğini bekler. |
| `MW_ABORT_DRAIN` | İptal sonrasında tutulan çıkış byte'ını boşaltır. |
| `MW_ABORT_DROP` | PSB'ye DROP pulse'ını verir ve `MW_IDLE`'a döner. |

`MW_HEADER`, `MW_PAYLOAD`, `MW_WAIT_DECISION` ve `MW_ERROR_HOLD` durumlarında `abort_fire` gelirse modül `MW_ABORT_DRAIN`'e geçer.

## Mesajın açılması (OPEN)

```text
open_fire = OPEN_VALID AND OPEN_READY
```

| Koşul veya olay | Davranış |
|---|---|
| `MW_IDLE` ve PSB'nin register çıkışlı boş bank bilgisi | `OPEN_READY=1` olabilir. Tek bir OPEN komutu kabul edilir. |
| Reset, `COMMITTED` veya `ABORTED` terminal kenarı | `OPEN_READY=0` olur. |
| `MW_IDLE`'a dönüş | Yazma sahipliği sürerken kenar öncesinde görülen `PSB_WR_READY=1` yeni OPEN için kullanılmaz; mevcut boş bank durumu en erken `MW_IDLE`'daki sonraki yükselen clock kenarında örneklenir, böylece iki commit edilmiş bank varken bir clock'luk eskimiş `OPEN_READY` üretilmez. |
| OPEN handshake'i | 1. Type, context ve uzunluk kaydedilir.<br>2. Başlık indeksi ve sayaçlar sıfırlanır.<br>3. Çıkış tutma register'ı ve FINAL_HOLD temizlenir.<br>4. Uzunluk ve aritmetik geçerliyse `MW_HEADER`'a geçilir; geçersizse doğrudan `MW_ERROR_HOLD`'a geçilir ve aşağıdaki OPEN denetim sonucu tablosu uygulanır (PSB'ye yazılmadan `MESSAGE_ERROR_P`). Her iki durumda da yeni OPEN kapatılır. |
| Modül boşta ve PSB READY high | Başka bir yazıcı bankı alamaz. Normal bileşimde READY, OPEN öncesinde high'dan low'a geçemez. |

OPEN'daki sınır denetimi yeni bir iç değişmez dedektörü değildir. Denetlenen koşullar şunlardır:

```text
TOTAL_PAYLOAD_LENGTH <= G_MAX_PAYLOAD_BYTES
5 + TOTAL_PAYLOAD_LENGTH integer/count aralığına sığar
```

| OPEN denetim sonucu | Davranış |
|---|---|
| Uzunluk veya aritmetik geçersiz | PSB'ye yazılmadan `MESSAGE_ERROR_P` üretilir. Kabul edilmiş mantıksal OPEN context'i `MW_ERROR_HOLD`'da açık `ABORT` isteğini bekler. |
| Bank derinliği uyumu | Runtime OPEN denetimi değildir, bir [kapasite koşuludur](#yapılandırma-ve-entity-arayüzü). |

## Başlık serileştirme

OPEN'da kaydedilen alanlar başlık byte'larına şöyle eşlenir:

```text
index 0 → MESSAGE_TYPE
index 1 → MESSAGE_CONTEXT[15:8]
index 2 → MESSAGE_CONTEXT[7:0]
index 3 → PAYLOAD_LENGTH[15:8]
index 4 → PAYLOAD_LENGTH[7:0]
```

Eşleme yardımcısı durum tutmaz. Üretilen byte çıkış tutma register'ına ya da FINAL_HOLD'a yüklenir. PSB çıkışına combinational bypass yapılmaz.

Payload uzunluğu > 0 ise beş başlık byte'ı sırayla şu değerlerle handshake edilir:

```text
PSB_WR_VALID=1
PSB_WR_LAST=0
```

| Payload uzunluğu | Başlığın tamamlanması |
|---|---|
| > 0 | Offset 4 handshake'inde PSB yazma sahipliği etkin olmalıdır. `MW_PAYLOAD`'a geçilir ve `MESSAGE_ARMED_P=1` üretilir. |
| = 0 | 1. Offset 0..3 PSB'ye `LAST=0` ile yazılır.<br>2. Offset 4 gönderilmeden FINAL_HOLD'a alınır.<br>3. `MW_WAIT_DECISION`'a geçilir ve `MESSAGE_ARMED_P=1` üretilir.<br><br>Payload handshake'i yapılmaz; paket, son başlık byte'ının handshake'indeki atomik commit'e (paketin `LAST` ile ve taşmasız bitip okunmak üzere kuyruğa alınması) kadar PSB'de doldurulan bankta kalır. |

Sıfır payload'da FINAL_HOLD değerleri:

```text
r_FINAL_DATA  = PAYLOAD_LENGTH[7:0] = x"00"
r_FINAL_VALID = 1
```

`MESSAGE_ARMED_P` açık bir FIFO rezervasyon terminali değildir. Şu koşulların birlikte sağlandığını bildirir:

```text
PSB filling bank allocation oluştu
AND bütün nonterminal header byte'ları PSB'ye yazıldı
AND Writer payload veya zero-payload commit kararına hazır
```

## Çıkış register'ları ve PSB yazma sahipliği

İlk yazma handshake'inin kenarında `r_PSB_WRITER_ACTIVE=1` olur. Yazma handshake'i şudur:

```text
PSB_WR_VALID AND PSB_WR_READY
```

| Sinyal veya koşul | Davranış |
|---|---|
| `r_PSB_WRITER_ACTIVE` | High kalır. LAST'lı son yazma handshake'inde ya da sahiplik etkinken örneklenen `WR_DROP_P` kenarında düşer. |
| Sahiplik boyunca `PSB_WR_READY` | PSB bu değeri 1 tutar; low olması entegrasyon sözleşmesi ihlalidir ve modül tutulan çıkışı kararlı tutar. Yerel zaman aşımı handshake veya serbest bırakma sayılmaz. |

Çıkışlar için register kuralları:

| Sinyal veya koşul | Davranış |
|---|---|
| PSB `VALID`, `DATA`, `LAST` | Yalnız çıkış tutma register'larından sürülür ve stall boyunca kararlı kalır. |
| Normal başlık byte'ı ve son olmayan payload byte'ı | `r_OUT_LAST=0`. |
| Commit durumu | `r_OUT_LAST=1`. |
| Çıkış tutma register'ı dolu | Yeni normal byte kabul edilmez. |
| Yalın profil | Çıkış aynı kenarda hem boşaltılıp hem yeniden doldurulmaz. |
| `OPEN_READY`, `PAYLOAD_READY`, `COMMIT_READY`, `ABORT_READY` | Register'daki durumdan veya tutma register'larından sürülür. |
| Girişten PSB'ye yol | Register'sız geçiş (fall-through) ve combinational VALID-READY döngüsü içermez. |

## Payload kabulü ve son byte'ın tutulması

```text
payload_fire    = PAYLOAD_VALID AND PAYLOAD_READY
payload_ordinal = r_PAYLOAD_ACCEPT_COUNT + 1
```

`PAYLOAD_READY=1` yalnız şu koşullarda olabilir:

```text
state = MW_PAYLOAD
AND output holding empty
AND final holding empty
AND accepted_count < TOTAL_PAYLOAD_LENGTH
```

Son olmayan payload byte'ı:

```text
payload_ordinal < TOTAL_PAYLOAD_LENGTH
→ data normal output holding'e
→ LAST=0
```

Son payload byte'ı:

```text
payload_ordinal = TOTAL_PAYLOAD_LENGTH
→ data final holding'e
→ PSB'ye henüz gönderilmez
→ state MW_WAIT_DECISION
```

| Koşul veya olay | Davranış |
|---|---|
| Toplam uzunluk kadar byte kabul edilmesi | READY kapanır. Normal handshake ile `payload_ordinal > total` olamaz. |
| Son payload byte'ının kabul kenarı | Controller DONE'u bu kenarda henüz örneklenmemiştir. |
| Başarılı native REG_MAP LAST handshake'i veya `RD_ERROR_P` | İkisi de native okumanın gerçek bitiş olayıdır ([native terminal ayrımı](comm_transaction_engine.md#native-terminal)): LAST handshake'i başarılı, `RD_ERROR_P` hatalı bitiştir. `RD_ERROR_P` modülün payload kabulünü kapatmaz; mesaj COMMIT ile değil, `ABORT` ve `ABORTED_P` ile kapanır. |
| `RD_ERROR_P` sırasında bekleyen korunan teklif | Korunan teklif, VALID ile sunulmuş ama READY ile henüz kabul edilmemiş PAYLOAD byte'ıdır. Kaynak ve modül onu aynı kenarda bir kez kabul edene kadar korunur.<br><br>Kabul normal `payload_fire` ve sayaç yoluyla olur. Son byte'ın kabulü kaydedilmiş native hatayı başarıya çevirmez ve Engine için COMMIT izni oluşturmaz. |

```text
nonfinal serialized bytes → PSB filling bank
final serialized byte     → local FINAL_HOLD
```

Son byte FINAL_HOLD'dayken PSB'nin okuma tarafı paketi commit edilmiş olarak göremez. Sıfır ve sıfırdan büyük payload için ortak commit öncesi koşullar:

```text
PSB_STORED_COUNT = TOTAL_SERIALIZED_BYTES - 1
PAYLOAD_ACCEPT_COUNT = TOTAL_PAYLOAD_LENGTH
FINAL_VALID = 1
OUT_VALID = 0
```

## COMMIT

`COMMIT_READY=1` yalnız şu koşullarda olabilir:

```text
state = MW_WAIT_DECISION
AND r_PSB_WRITER_ACTIVE = 1
AND r_FINAL_VALID = 1
AND r_OUT_VALID = 0
AND r_PAYLOAD_ACCEPT_COUNT = TOTAL_PAYLOAD_LENGTH
AND r_PSB_STORED_COUNT = 4 + TOTAL_PAYLOAD_LENGTH
```

```text
commit_fire = COMMIT_VALID AND COMMIT_READY
```

| Olay | Davranış |
|---|---|
| `commit_fire` | 1. Son byte çıkış tutma register'ına taşınır.<br>2. `OUT_LAST=1` yapılır ve `MW_COMMIT_LAST`'a geçilir.<br><br>Bu andan sonra byte geri alınamaz: `ABORT_READY=0` olur ve tutulan LAST geri çekilmez. |
| LAST'lı son PSB yazma handshake'i | 1. Yazılan byte sayısının `5 + TOTAL_PAYLOAD_LENGTH` olduğu doğrulanır.<br>2. Paket PSB'nin commit kuyruğuna push edilir.<br>3. `r_PSB_WRITER_ACTIVE=0` yapılır.<br>4. `COMMITTED_P=1` üretilir ve `MW_IDLE`'a dönülür. |

Son yazma handshake'i:

```text
PSB_WR_VALID AND PSB_WR_READY AND PSB_WR_LAST
```

`COMMIT_VALID` ve `COMMIT_READY` arasındaki komut handshake'i mesaj terminali değildir.

## Aynı kenardaki olaylar ve sonuç pulse'ları

Normal olayları yalnız reset ve geçersiz durum fallback'i (`when others`) genel olarak keser. Diğer bütün durumlarda kenar öncesinde gerçekleşmiş bir handshake yok sayılamaz.

| Aynı kenardaki olaylar | Davranış |
|---|---|
| `abort_fire` ve geçerli PSB çıkış handshake'i | Handshake sayaca dahil edilir, ardından `abort_fire` [iptal yolundaki](#mesaj-iptali-ve-temizleme) gibi işlenir. |
| `PSB_OVERFLOW_ERROR_P` ve geçerli PSB yazma handshake'i | Handshake sayaca dahil edilir. Ardından hata kaydedilir. |
| Taşma ve `payload_fire` | Byte yerel tutma register'ına ve sayaç context'ine dahil edilir. Sonraki kabuller kapanır ve paketin tamamı atılır. |
| `commit_fire` ve payload handshake'i | Çakışamaz, çünkü `commit_fire` yalnız `MW_WAIT_DECISION`'da olur. |
| `MW_ABORT_DROP` ve normal PSB yazma handshake'i | Bu durumda normal handshake yapısal olarak yoktur. |

Aşağıdaki çıkışlar register'dan sürülen bir clock'luk pulse'lardır:

```text
MESSAGE_ARMED_P
COMMITTED_P
ABORTED_P
MESSAGE_ERROR_P
```

`COMMITTED` ve `ABORTED` birbirini dışlar.

## Hata bildirimi ve iptal sınırları

Doğru boyutlandırılmış ve sözleşmeye uyan bir bileşimde PSB taşması beklenmez.

| Sinyal veya olay | Davranış |
|---|---|
| GET_REG veya REG telemetry okumasında `RD_ERROR_P` | Native hatadır, modülün `MESSAGE_ERROR_P`'si değildir; üst PAYLOAD teklifinin geri çekilmesi için sınır oluşturmaz. Modüle native hata portu, alias, diagnostic veya buffer eklenmez. |
| `i_PSB_OVERFLOW_ERROR_P` | 1. `MESSAGE_ERROR_P` üretilir.<br>2. Payload kabulü ve commit kapanır.<br>3. Kabul edilmiş mantıksal OPEN `MW_ERROR_HOLD`'da tutulur.<br><br>Çıkış tutma register'ındaki normal byte VALID-READY handshake'iyle boşalabilir. Yeni başlık veya payload byte'ı yüklenmez. |
| `MESSAGE_ERROR_P` | İptal bildirimidir. Aynı zamanda iptal sınırıdır: başarısız mesaj için artık kabul edilmeyecek üst PAYLOAD ve COMMIT teklifleri bu sınırdan sonra geri çekilebilir. |
| Aktif telemetry okumasında sıradan Scheduler `JOB_CANCEL`'ı | `MESSAGE_ERROR_P` iptal sınırı oluşturmaz; [korunan stall'daki PAYLOAD teklifi](comm_transaction_engine.md#korunan-teklif-ve-aynı-kenardaki-çakışmalar) modül kabul edene kadar sürer ve mesaj [iptal ve temizleme](#mesaj-iptali-ve-temizleme) ile kapanır. |
| Stall sırasında erken gelen OPEN, COMMIT veya `ABORT` VALID'i | Tek başına hata değildir. |
| Native kaynağın VALID, DATA ve LAST'ı | Handshake'e kadar korunur. |

Normal depolama kapasitesi ve OPEN koşullarında COMMIT_FIRE'dan sonra yeni hata beklenmez. COMMIT_FIRE ile aynı anda gelen hata bildirimi, `MW_COMMIT_LAST`'ta oluşan yeni hata ve `i_PSB_OVERFLOW_ERROR_P`'nin `abort_fire` ile aynı kenarda veya `MW_ABORT_DRAIN` sırasında gelmesi sınırlı iptal sözleşmesinin dışındadır: başarı veya güvenli atma garantisi yoktur ve bu durumların değişmez ve fault-injection incelemesi açıktır.

PSB son commit'inden sonra geri alma yoktur. Aynı mesaj için hem `COMMITTED_P` hem `MESSAGE_ERROR_P` üretilmesi değişmez ihlalidir.

`MESSAGE_ERROR_P` ve PSB taşması kontrol amaçlı iptal için Engine'e bağlanır, REG_MAP diagnostic girişine bağlanmaz. Modüle ait diagnostic sayaç veya olay eklenmez.

## Mesaj iptali ve temizleme

Açık `ABORT` isteği, [kaynak ve yazıcı (yazma tarafı) yükümlülüklerinin kapatılma sırasına](comm_transaction_engine.md#iptal-ve-hata-kapanışı) göre ancak şu üç koşul sağlandıktan sonra gelir:

1. Varsa korunan bekleyen teklif kapanmıştır.
2. Aktif native erişim gerçek terminaline ulaşmıştır.
3. Modüle yeni payload üretimi durmuştur.

Temizleme şu adımlardan oluşur:

1. Kalan native byte'lar modüle verilmeden atılır veya boşaltılır.
2. Açık `ABORT` handshake'i yapılır.
3. Gerçek `ABORTED_P` üretilir. Modülün context'i ve FINAL_HOLD bu sırada temizlenir.

| Durum: telemetry `JOB_CANCEL`'ı, ya da GET_REG veya REG telemetry okumasında `RD_ERROR_P` | İptal öncesi ve temizleme |
|---|---|
| Daha önce sunulmuş, stall'daki PAYLOAD | [Korunan teklifi](comm_transaction_engine.md#korunan-teklif-ve-aynı-kenardaki-çakışmalar) kaynak ve modül birlikte kabul eder. Ortak reset ve gerçek `MESSAGE_ERROR_P` sınırları geçerlidir. |
| Kaydedilmiş REG `RD_ERROR_P` | Native hata terminali kapanmıştır. Açık teklif birlikte kabul edildikten sonra ikinci bir LAST veya hata terminali beklenmez. |
| Kabul edilmiş son olmayan byte veya son byte | İptal edilecek mesajın context'ine dahildir ve temizlemede silinir. |

Kabul edilmiş bir mantıksal OPEN context'i için `ABORT_READY=1` şu durumlarda olabilir:

```text
MW_HEADER
MW_PAYLOAD
MW_WAIT_DECISION
MW_ERROR_HOLD
```

| Koşul | Davranış |
|---|---|
| `MW_ERROR_HOLD` | PSB bankı ayrılmamış olabilir. |
| Normal Engine akışı | Açık `ABORT`, `MESSAGE_ARMED_P`'den sonra gelir. |
| Başlık yazılırken `ABORT` | Yalnız modüle yerel ya da PSB kaynaklı savunma amaçlı hata yolunda olur. |

```text
abort_fire = ABORT_VALID AND ABORT_READY
```

| Durum veya olay | Davranış |
|---|---|
| `abort_fire` | 1. İptal beklemesi (`r_ABORT_PENDING`) set edilir.<br>2. Yeni başlık byte'ı, payload byte'ı ve commit kabulü kapanır.<br>3. `MW_ABORT_DRAIN`'e geçilir. |
| `MW_ABORT_DRAIN`, `r_OUT_VALID=1` | Tutulan byte standart PSB handshake'iyle boşaltılır. Stall'daki VALID, DATA ve LAST handshake olmadan düşürülmez. Yeni çıkış veya payload byte'ı yüklenmez. |
| `MW_ABORT_DRAIN`, çıkış boş ve PSB yazma sahipliği etkin | `MW_ABORT_DROP`'a geçilir. |
| `MW_ABORT_DRAIN`, çıkış boş ve bank hiç sahiplenilmemiş | DROP sürülmez. Yerel context kapanır, `ABORTED_P` üretilir ve `MW_IDLE`'a dönülür. |

PSB sahiplik boyunca READY'yi 1 tuttuğu için normal bileşimde boşaltma en çok tutulan tek byte'ın handshake süresi kadar sürer.

`MW_ABORT_DROP` durumunun bütün clock periyodu boyunca çıkışlar şöyledir:

```text
PSB_WR_DROP_P = 1
PSB_WR_VALID  = 0
PSB_WR_LAST   = 0
```

`WR_DROP`, yazılmakta olan paketin iptalidir. Sonraki yükselen clock kenarında:

1. DROP düşürülür.
2. Sahiplik, FINAL_HOLD, sayaçlar ve context temizlenir.
3. `ABORTED_P=1` üretilir ve `MW_IDLE`'a dönülür.

PSB yazma sahipliği kurulmadan oluşan hata da açık `ABORT` gerektirir. Hata bildirimi mesaj terminali değildir; modül, doldurulan bankın serbest bırakıldığını `o_ABORTED_P` ile bildirir.

## Modül geneli reset ve fallback

Engine, bu modül ve PSB aynı clock'u ve senkron aktif-low reset'i (`i_RST_N`) kullanır.

| Reset etkisi | Davranış |
|---|---|
| FSM | `MW_IDLE`'a döner. |
| READY register'ları | OPEN, PAYLOAD, COMMIT ve `ABORT` READY'leri temizlenir. |
| PSB çıkışları | VALID, LAST ve DROP temizlenir. |
| İç durum | Tutma register'larının valid bitleri, sayaçlar ve sonuç pulse'ları temizlenir. |
| PSB RAM dizisi | Bitleri sıfırlanmaz. |
| Terminaller | Sahte `COMMITTED`, `ABORTED` veya hata üretilmez. |

`when others`, reset eşdeğeri yerel temizleme yapan fallback'tir. Ortak reset olmadan bütün karşı modüllerin sahipliklerinin kurtarılması ve keyfi iç durum bozulmasında paket atomikliği garanti değildir; keyfi iç durum bozulmasında garantili kurtarma yoktur. Ortak reset sistem genelinde yeniden başlangıçtır.

Sayaç ve durum korunumu, SEU veya beklenmeyen FSM durumu için sentezlenen bir dedektör ya da diagnostic ağı yoktur. Bu denetimler assertion ve fault-injection kapsamındadır.

## Zamanlama ve fiziksel kısıtlar

TX PSB mevcut iki banklı entity'dir.

| Parametre veya kısıt | Değer ve davranış |
|---|---|
| COMM_ENGINE_CONFIG_PKG'de daha büyük `C_TX_PSB_BANK_DEPTH_BYTES` | Ek bank alanı kullanılmaz. Mesaj tavanı değişmez. |
| Güvenli toplama ve elaboration denetimleri | Runtime bölücü, çarpıcı veya DSP gerektirmez. |
| Kesintisiz PSB READY altında serileştirilmiş normal akışın hızı | İki clock'ta bir byte. Deterministik boşluklar (bubble) WCEC sabitlerinde yer alır. |

## Doğrulama

Ayrı bir doğrulama altyapısı gerekmez.

| Senaryo grubu | Kabul kapsamı |
|---|---|
| Engine ile REG native hata ve aktif telemetry iptal bileşimleri | GET_REG ve REG telemetry için [Engine `RD_ERROR_P` byte ve READY matrisi](comm_transaction_engine.md#doğrulama) uygulanır; aktif telemetry için sıradan `JOB_CANCEL` sınanır (`JOB_CANCEL` modüle yeni port olarak verilmez). Beklenenler:<br>- Native hata payload kabulünü kapatmaz.<br>- [Korunan üst PAYLOAD teklifi](comm_transaction_engine.md#korunan-teklif-ve-aynı-kenardaki-çakışmalar) READY yeniden açılana kadar sabit kalır; sonra tek `payload_fire` ve kabul sayacında tek artış olur.<br>- Kabul edilen byte dahil commit edilmemiş mesajın tamamı `ABORT` ile kapanır; son byte'ın kabulü COMMIT veya `COMMITTED` oluşturmaz.<br>- Tek `ABORTED_P` yalnız gerçek temizlemeden sonra gelir.<br><br>İki bileşimde de aynı kenardaki hata ve kabul, gerçek `MESSAGE_ERROR_P` ve taşma, PSB stall'ı, tutulan çıkışın boşaltılması ve `COMMITTED` ile `ABORTED`'ın birbirini dışlaması sınanır; son olmayan byte'ın tutma register'ı ve son byte'ın FINAL_HOLD'u ayrı izlenir. Telemetry iptalinde ayrıca register çıkışlı READY ile boşaltma ve yeniden doldurma boşlukları sınanır. |
| Pozitif | - Sıfır ve sıfırdan büyük payload<br>- En küçük ve en büyük boy<br>- OPEN stall'ı<br>- Başlık serileştirme<br>- Bütün byte'larda payload ve PSB stall'ı<br>- Son byte tutma<br>- COMMIT ile `COMMITTED` ayrımı<br>- Bank sahiplenilmişken `ABORT`<br>- Bank ayrılmadan geçersiz OPEN ve `ABORT`<br>- Terminalden sonra taze `OPEN_READY`<br>- Telemetry ve GET context'inde bit düzeyinde doğru başlık |
| İptal | - Kabul edilmiş geçerli aktarımla aynı kenarda modülün `MESSAGE_ERROR_P`'si<br>- `MESSAGE_ERROR_P` sonrasında payload READY'nin ve commit'in kapalı olması<br>- Native kaynak boşaltılırken modülün beklemesi<br>- Tutulan çıkışın boşaltılması<br>- `MW_ABORT_DROP` çevriminde DROP=1 iken `WR_VALID=0` olması<br>- `ABORTED`'ın yalnız temizlemeden sonra gelmesi |
