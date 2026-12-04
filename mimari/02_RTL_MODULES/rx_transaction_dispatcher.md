# RX_TRANSACTION_DISPATCHER — Route ve duplicate kontrolü

RX_TRANSACTION_DISPATCHER, RX PSB'deki committed paketleri (`LAST` ile ve taşma olmadan bitip okunmak üzere kuyruğa alınmış paketler) `i_STAGING_*` handshake'iyle sırayla okur. İlk byte olan TYPE'a göre paketi SET_RAM, GET_RAM veya GET_REG PTF'sine (`o_FIFO_DATA`, `o_FIFO_LAST` ve route başına `o_*_VALID`) ya da REG_MAP SET yoluna (`o_SET_REG_*`) yönlendirir. GET_RAM paketleri için duplicate kontrolünü Dispatcher'ın içinde instance edilen alt entity (child) Guard yapar; Dispatcher duplicate ya da geçersiz paketin kalanını `o_STAGING_DROP_P` ile düşürür ve hataları `o_INVALID_TYPE_P`, `o_MALFORMED_HEADER_P`, `o_GET_RAM_DUPLICATE_P` pulse'larıyla bildirir.

## Sorumluluk sınırı

- Parser'ın statik adres ve CRC kabulünü Dispatcher tekrarlamaz.
- FIFO kapasite kontrolü PTF'ye aittir. Dispatcher FIFO'ların iç reserve ve free sayısını tahmin etmez.
- addr ve size alanlarının dört byte'lık yapısına ait retler PTF'ye aittir; aynı hata Dispatcher'da ikinci kez sayılmaz.
- REG_MAP içerik retleri Dispatcher'a result veya ACK sideband'i olarak dönmez; bunların yerel diagnostic'i REG_MAP'e aittir.
- List-full sonucu, sayacı veya hat üzerinde NACK yoktur.

## Yapılandırma ve entity arayüzü

```vhdl
entity RX_TRANSACTION_DISPATCHER is
    port (
        i_CLK   : in std_logic;
        i_RST_N : in std_logic;

        i_WINDOWED_MODE : in std_logic;
        i_EPOCH_CLEAR_P : in std_logic;

        i_STAGING_VALID  : in  std_logic;
        o_STAGING_READY  : out std_logic;
        i_STAGING_DATA   : in  std_logic_vector(7 downto 0);
        i_STAGING_LAST   : in  std_logic;
        o_STAGING_DROP_P : out std_logic;

        o_FIFO_DATA      : out std_logic_vector(7 downto 0);
        o_FIFO_LAST      : out std_logic;
        o_SET_RAM_VALID  : out std_logic;
        i_SET_RAM_READY  : in  std_logic;
        o_GET_RAM_VALID  : out std_logic;
        i_GET_RAM_READY  : in  std_logic;
        o_GET_REG_VALID  : out std_logic;
        i_GET_REG_READY  : in  std_logic;

        o_SET_REG_META_VALID    : out std_logic;
        i_SET_REG_META_READY    : in  std_logic;
        o_SET_REG_INTERNAL_ADDR : out std_logic_vector(15 downto 0);
        o_SET_REG_SERVICE_SIZE  : out std_logic_vector(15 downto 0);
        o_SET_REG_DATA_VALID    : out std_logic;
        i_SET_REG_DATA_READY    : in  std_logic;
        o_SET_REG_DATA          : out std_logic_vector(7 downto 0);
        o_SET_REG_DATA_LAST     : out std_logic;

        o_INVALID_TYPE_P         : out std_logic;
        o_MALFORMED_HEADER_P     : out std_logic;
        o_GET_RAM_DUPLICATE_P    : out std_logic
    );
end entity RX_TRANSACTION_DISPATCHER;
```

`i_CLK` clock, `i_RST_N` ortak resettir. `i_WINDOWED_MODE` ve `i_EPOCH_CLEAR_P` child Guard'a aynı clock'ta doğrudan fanout ile verilir; mode bilgisi RX paketine sonradan eklenmez. `i_WINDOWED_MODE` değer kodlaması [REG_MAP `o_WINDOWED_MODE` satırındadır](reg_map.md#yapılandırma-ve-entity-arayüzü). Üç PTF'ye giden byte akışı `o_FIFO_DATA` ve `o_FIFO_LAST` ile taşınır; her route'un kendi VALID ve READY'si vardır. `o_SET_REG_*` ve `i_SET_REG_*`, REG_MAP SET yolunun metadata ve payload akışını taşır.

Seen derinliği için generic ve list-full diagnostic portu yoktur. Child [Guard](get_ram_duplicate_guard.md)'ın derinliği, üretilen yasal block sayısından gelir.

## RX paket biçimi ve aktarım kuralları

| RX paket alanı | TYPE | key | addr | size | SET payload |
|---|---|---|---|---|---|
| Byte offset'i | 0 | 1..2 | 3..4 | 5..6 | 7+ |

| Paket | Uzunluk | LAST konumu |
|---|---|---|
| GET | 7 byte | Byte 6 |
| SET | 7+size byte | Son payload byte'ı |

Dispatcher TYPE ve key byte'larını tüketir. PTF route'larına offset 3'ten başlayarak addr, size ve SET payload'ını değiştirmeden iletir.

| Sinyal grubu | Kural |
|---|---|
| `o_SET_RAM_VALID`, `o_GET_RAM_VALID`, `o_GET_REG_VALID` | Bir cycle'da en fazla biri 1 olur. |
| Upstream READY | Yalnız seçili route'a ve holding kapasitesine göre registered üretilir. |
| Downstream VALID, DATA, LAST | Stall boyunca sabit kalır. |
| SET_REG_META_VALID, ADDR, SIZE | Hedef READY verene kadar sabit kalır. |

Paket payload'ı yerel olarak kopyalanmaz; bir byte'lık registered skid holding kullanılır (çıkışta byte'ı tüketici alana kadar tutan register katmanı). Gelen byte yalnız RX PSB handshake'inde capture edilir. Aynı payload için girişten çıkışa combinational doğrudan geçiş yoktur. Downstream'in kabul ettiği byte, aynı cycle'da yeniden capture edilmiş gibi ilerletilmez.

### RX upstream DROP

| Sinyal | Kural |
|---|---|
| `o_STAGING_DROP_P` | Normal handshake'ten ayrı, yalnız Dispatcher'ın sahip olduğu mevcut RX PSB paketine uygulanan bir clock'luk pulse'tur. Aktif olduğu her clock PSB'de bir kuyruk başı paketini düşürür. |
| `o_STAGING_READY` | DROP verilen çevrimde `'0'` olur; PSB'de bu, normal protokoldeki `i_RD_READY='0'` durumudur. READY=1 iken DROP verilmesi normal protokol ihlalidir. PSB'de [DROP önceliklidir](packet_staging_buffer.md#öncelik-ve-paket-sonu). |

`o_STAGING_DROP_P` aşağıdaki durumlarda verilmez:

- [Paket başlamamışsa veya terminali gerçekleşmişse](communication.md#rx-yolu-ve-dispatcher); terminal, paketi bitiren olaydır.
- [Elde committed veya okunmakta olan paket yoksa](packet_staging_buffer.md#okuma-tarafında-paket-atma).
- Erken LAST mevcut bank'i sonlandırmışsa, çünkü bu durumda DROP sonraki paketi silebilir.

## Route seçimi ve durum makinesi

```text
IDLE/TYPE -> KEY_H -> KEY_L -> ROUTE_SELECT
 GET_RAM: WAIT_QUERY -> WAIT_RESULT -> ACCEPT_FORWARD / DROP
 PTF: FORWARD -> LAST_DRAIN -> IDLE
 SET_REG: CAPTURE_ADDR_SIZE -> OFFER_META -> FORWARD_SET_DATA -> LAST_DRAIN -> IDLE
 Valid TYPE, normalized offset0..2 accepted LAST: current capture -> IDLE (MALFORMED_HEADER)
 SET_REG, metadata offset3..6 accepted LAST: CAPTURE_ADDR_SIZE -> IDLE (MALFORMED_HEADER; OFFER_META yok)
```

PTF route seçimi transaction sonuna kadar kilitlidir. GET route'u ve holding, terminal byte PTF tarafından kabul edilene kadar tutulur. Upstream LAST'in tüketilmesi, downstream holding'deki son byte'ın tüketildiği anlamına gelmez. Yeni TYPE, önceki route'un terminali bittikten sonra alınır.

### GET_RAM duplicate kontrolü

1. TYPE ve key olmak üzere üç byte capture edilir. Bu sırada kabul edilmiş erken LAST gelirse [MALFORMED önceliği](#diagnostic-olaylar-ve-öncelikler) uygulanır.
2. Erken LAST ile kapanmayan yolda, seçili GET_RAM PTF'sinin yazma tarafı hazırken ve Guard CHECK_READY görüldüğünde tek query handshake'i (Guard'a tek duplicate kontrol isteği) yapılır.
3. Dispatcher, query handshake'inde key'i ve o andaki canlı mode değerini Guard'a verir; sonuç bu handshake'teki değerlere aittir.
4. Dispatcher WAIT_RESULT'ta bekler. Guard sonucu tek pulse'tur; result-ready sinyali yoktur.
5. Sonuç ACCEPT ise offset 3'ten sona kadar olan byte'lar PTF'ye iletilir.
6. Sonuç DUPLICATE ise mevcut RX PSB paketinin kalanı [RX upstream DROP](#rx-upstream-drop) kurallarıyla düşürülür ve downstream'e hiç byte gitmez.

| Child mode | Davranış |
|---|---|
| FREE | Guard ACCEPT verir; seen listesi değişmez. |
| WINDOWED | Key olarak block base kullanılır; seen listesinde ilk gelen kazanır, epoch içinde aynı key yeniden gelirse DUPLICATE döner. Epoch, resetten başlayan bağımsız 1000000 clock (10 ms) periyotlu sayacın bir periyodudur; her periyottaki `i_EPOCH_CLEAR_P` pulse'ı seen listesini mantıksal olarak boşaltır. |

Query ile PTF'ye giden ilk byte arasında başka üretici bulunmadığından, görülen boş staging bank'ı başkası tarafından alınmaz. Query kabulü PTF'de payload veya metadata kaydı oluşturmaz; sahiplik aşamaları ayrıdır.

### SET_REG metadata ve payload iletimi

SET_REG yolunda Dispatcher offset 3..6'daki dört addr ve size byte'ını metadata olarak capture eder. Metadata handshake'i bir kez yapılır; ardından offset 7 ve sonrasındaki payload skid üzerinden hedef akışa iletilir. Metadata ve transfer sahipliğinin bitmesi ve normal FORWARD_SET_DATA→LAST_DRAIN→IDLE ilerlemesi, downstream'in terminal LAST'i gerçekten kabul etmesine bağlıdır. REG_MAP'in [geçici sahiplik yaşam döngüsü](reg_map.md#set-alımı-ve-candidate-uygulama) bundan ayrıdır.

### Teklif ve borçların korunması

Yerel context temizliği; daha önce sunulmuş veya kabul edilmiş query ve result, metadata, route ve skid ya da downstream holding borcunu silmez. Borç, sunulmuş veya kabul edilmiş bir aktarımın kendi gerçek handshake'i ya da terminali gelene kadar açık kalan kapatma yükümlülüğüdür. VALID ile sunulmuş bir teklif, hedef READY ile kabul edene kadar geri çekilmez ve stall boyunca kararlı tutulur. Kabul edilmiş bir query'nin tek result pulse'ı kaybolmaz. Kabul edilmiş bir downstream paketi reset dışında yarıda bırakılmaz.

## Diagnostic olaylar ve öncelikler

Üç diagnostic de bir clock'luk registered olaydır.

| Diagnostic sinyali | Üretim koşulu ve davranış |
|---|---|
| INVALID_TYPE (`o_INVALID_TYPE_P`) | IDLE/TYPE adımında TYPE 01..04 dışındaysa üretilir. Mevcut upstream paketinin kalanı [RX upstream DROP](#rx-upstream-drop) kurallarıyla düşürülür; hiçbir PTF'ye byte gitmez. Aynı byte LAST ise INVALID_TYPE önceliklidir ve mevcut bank sonlandığından DROP verilmez. MALFORMED aynı sebebi tekrar saymaz. |
| MALFORMED_HEADER (`o_MALFORMED_HEADER_P`) | LAST, RX PSB handshake'iyle şu offset'lerden birinde kabul edilirse header eksik sayılır: geçerli TYPE'ta normalize offset 0..2'de veya yalnız SET_REG'de metadata offset 3..6'da. Pulse, kabul edilmiş LAST'in kenarında (clock kenarı) bir kez üretilir. |
| GET_RAM_DUPLICATE (`o_GET_RAM_DUPLICATE_P`) | Guard DUPLICATE sonucu verdiğinde üretilir. |

MALFORMED, normal capture, route, query ve OFFER_META ilerlemesine göre önceliklidir:

- Yeni Guard query'si, PTF byte teklifi veya SET_REG metadata teklifi oluşmaz; OFFER_META'ya geçilmez.
- Kısmi TYPE, key, adres ve size context'i aynı kenarda kapanır ve sonraki pakete sızmaz.
- Dispatcher IDLE'a döner; sonraki TYPE, sonraki paketin ilk byte'ında kabul edilir.
- Stall'da görünen fakat kabul edilmemiş LAST, pulse veya kapanış üretmez.

## SET-stream fault davranışı

[SET-stream invariant fault](reg_map.md#set-stream-fault) kenarından sonra hedefin DATA_READY ve META_READY sinyalleri ortak resete kadar 0 olur.

REG_MAP'in geçici context'i ve sahipliği ortak reseti bekler. [REG_MAP normal SET alımı](reg_map.md#set-alımı-ve-candidate-uygulama) bu fault istisnasıyla sınırlıdır.

Dispatcher result, ACK veya fault sideband'i almaz. Metadata sonrasında kabul edilmiş SET-stream fault yolunda otomatik drain ve IDLE'a dönüş, timeout veya kabul edilmiş transfer borcunun bırakılması yoktur. Route ve metadata öncesindeki [MALFORMED yerel kapanışı](#diagnostic-olaylar-ve-öncelikler), bu fault'u veya metadata sonrası REG_MAP geçici sahipliğini temizlemez.

| Fault sırasında olay veya teklif | Davranış |
|---|---|
| Kabul edilmemiş metadata, payload ve LAST | Registered skid ve route ile [stall kurallarına](#rx-paket-biçimi-ve-aktarım-kuralları) göre korunur. |
| Bildirilen byte sayısına ulaşılması; stall'da bekleyen veya geç gelen terminal | LAST kabul edilmedikçe route ve skid sahipliği ile transfer borcu bitmez. |
| Hata kenarında kabul edilmiş byte veya LAST | Geri alınmaz. |
| Kabul edilmiş erken LAST | Dispatcher transferini bitirebilir, ancak REG_MAP geçici sahipliğini bitirmez. Sonraki metadata hedefin READY'sini bekler. |

Bu davranış yeni bir fault latch'i, state veya zorunlu state kodlaması gerektirmez.

## Modül geneli reset ve fallback

Reset, bütün VALID, READY ve kontrol state'ini ortak reset sınırında temizler. Illegal state de ortak reset sınırıyla ele alınır: yerel cleanup, dış sahipliğin veya kabul edilmiş transfer borcunun bırakıldığını garanti etmez; garantili çıkış ortak resettir.

## Doğrulama

| Doğrulama koşulu | Kabul ölçütü |
|---|---|
| Her geçerli TYPE için normalize offset 0, 1 ve 2'de kabul edilmiş LAST | [MALFORMED önceliği ve yerel kapanış](#diagnostic-olaylar-ve-öncelikler) doğrulanır. Offset 2'de Guard ve PTF yazma tarafı hazırken de query ve route ilerlemesi başlamaz. |
| SET_REG metadata offset 3, 4, 5 ve 6'da kabul edilmiş LAST | MALFORMED kuralları doğrulanır. Offset 6'da META_READY yüksekken de META_FIRE, yeni REG_MAP geçici sahipliği veya yerel SET-stream fault oluşmaz. |
| Kısa paketin ardından yasal ikinci committed paket | Context ayrımı ve terminal sonrası DROP yasağı doğrulanır. [PSB'nin terminal sonrası okuma sınırı](packet_staging_buffer.md#öncelik-ve-paket-sonu), geçersiz çevrim ve bağımsız yazma tarafı olayları korunur. |
| Görünen fakat stall'da bekleyen LAST; geçersiz TYPE ile LAST | Diagnostic tablosundaki kabul kuralı ve INVALID_TYPE önceliği doğrulanır. |
| Erken LAST'ten önce sunulmuş veya kabul edilmiş query ya da metadata | [Önceki teklif ve borçların korunması](#teklif-ve-borçların-korunması) doğrulanır. |
| GET_RAM erken retinden sonra aynı key'li yasal paket; clear ile READY çakışması | Erken ret, clear ile READY çakışmasında da query açmaz ve seen etkisi oluşturmaz; sonraki yasal paket mevcut mode ve epoch durumuna göre normal sonucunu alır. Önceki kabul edilmiş query'nin key ve mode değeri değişmez, tek result pulse'ı kaybolmaz. |
| Metadata öncesi ret ile metadata sonrası kabul edilmiş SET-stream fault ayrımı | [Fault kuralları](#set-stream-fault-davranışı) doğrulanır; fault ve reset regresyonları ile PTF girişine doğrudan uygulanan kısa header testleri korunur. |
| Üç PTF ve REG_MAP backpressure'ı; aynı kenarda gerçekleşen handshake'ler | Köprü kararlı kalır; handshake'ler korunur. |
| GET_RAM result'u | Result pulse'u kaçırılmaz. |
| [REG_MAP erken ve geç LAST ile size uyuşmazlığı fault enjeksiyonları](reg_map.md#doğrulama) | İki hedef SET READY'si düşükken [fault ve sahiplik kuralları](#set-stream-fault-davranışı) sağlanır; sonraki metadata ve payload handshake'i oluşmaz. |
| Kabul edilmemiş, stall'da bekleyen veya geç gelen terminal ve hata kenarı | [Fault sırasındaki olay kuralları](#set-stream-fault-davranışı) sağlanır. |
| Ortak reset | REG_MAP geçici context'i ile karşı taraftaki holding ve sahiplikler birlikte temizlenir; sahte terminal üretilmez. |
| RX upstream DROP ve READY | `o_STAGING_DROP_P` verilen çevrimde `o_STAGING_READY='0'` olmalıdır ([RX upstream DROP](#rx-upstream-drop)); PSB'de bu, normal protokoldeki `i_RD_READY='0'` durumudur. |
| [Entegrasyon kabulü](communication.md#uçtan-uca-kabul-koşulları) | Yerel slot24 sahipliği denetlenir. Yeni ACK, result, drain, timeout veya sonlu cleanup beklentisi bulunmadığı doğrulanır. |
