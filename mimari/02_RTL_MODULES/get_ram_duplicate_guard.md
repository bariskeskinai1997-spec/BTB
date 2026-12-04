# GET_RAM_DUPLICATE_GUARD — Alias bazlı epoch koruması

GET_RAM_DUPLICATE_GUARD, WINDOWED modda aynı region ve alias içindeki aynı RAM_BLOCK_BASE key'i bir duplicate epoch içinde tekrar gelirse o GET_RAM isteğini reddeder. [Dispatcher](rx_transaction_dispatcher.md) query'yi (`i_DUPLICATE_KEY`, `i_WINDOWED_MODE`) `i_CHECK_VALID`/`o_CHECK_READY` handshake'iyle gönderir; Guard key'i bu epoch'ta ACCEPT almış key'lerin seen listesinde arar, sonucu `o_RESULT_VALID` pulse'ıyla `o_RESULT_CODE` üzerinde verir. `i_EPOCH_CLEAR_P` listeyi mantıksal olarak boşaltır.

## Amaç ve sistem konumu

- Guard yalnız GET_RAM isteklerini alias bazında denetler; SET ve GET_REG istekleri denetlenmez.
- Guard lookup, range veya permission kontrolü yapmaz; key'in legal bir block base olduğunu [Parser](rx_parser.md) garanti eder.
- Guard diagnostic vektörü, fatal veya reset_request ağı sürmez; diagnostic'i Guard'ın sonucundan [Dispatcher](rx_transaction_dispatcher.md) üretir.

## Yapılandırma ve entity arayüzü

| Parametre veya sabit | Değer |
|---|---|
| DEPTH | RAM_ADDRESS_MAP_PKG.C_RAM_BLOCK_COUNT; 3×8 config için 24 kayıt |
| Sonuç enum'u | Yalnız RESULT_ACCEPT ve RESULT_DUPLICATE |

Liste kapasitesi sabit bir 16 kotası veya bir generic ile belirlenmez.

```vhdl
entity GET_RAM_DUPLICATE_GUARD is
    port (
        i_CLK           : in  std_logic;
        i_RST_N         : in  std_logic;

        i_CHECK_VALID   : in  std_logic;
        o_CHECK_READY   : out std_logic;
        i_DUPLICATE_KEY : in  t_duplicate_key;
        i_WINDOWED_MODE : in  std_logic;

        i_EPOCH_CLEAR_P : in  std_logic;

        o_RESULT_VALID  : out std_logic;
        o_RESULT_CODE   : out t_duplicate_result
    );
end entity GET_RAM_DUPLICATE_GUARD;
```

| Port | Sözleşme |
|---|---|
| i_CLK, i_RST_N | Clock ve reset. |
| i_CHECK_VALID, o_CHECK_READY | Query, CHECK_FIRE = CHECK_VALID AND CHECK_READY ile kabul edilir; Guard query işlerken (meşgulken) CHECK_READY=0'dır. |
| i_DUPLICATE_KEY, i_WINDOWED_MODE | CHECK_FIRE kenarında (clock kenarı) kopyalanır (snapshot) ve query bu kopyayla işlenir; query sırasında mod değişimi sonucu etkilemez. i_WINDOWED_MODE değer kodlaması [REG_MAP `o_WINDOWED_MODE` satırındadır](reg_map.md#yapılandırma-ve-entity-arayüzü). |
| o_RESULT_VALID, o_RESULT_CODE | Register çıkışı; RESULT_VALID bir clock'luk pulse'tır, READY girişi yoktur. Reset dışında kabul edilen her query tam bir sonuç üretir; sonuç kaybolmaz, iptal edilmez. |
| i_EPOCH_CLEAR_P | [Scheduler](scheduler.md)'ın register çıkışı EPOCH_CLEAR_P. |

[Dispatcher](rx_transaction_dispatcher.md#get_ram-duplicate-kontrolü), sonucu almadan yeni query göndermez.

### GET_RAM key'i

Key, 16-bit RAM_BLOCK_BASE değeridir. Aynı region ve alias içinde farklı `OFFSET` veya `LENGTH` taşıyan istekler aynı key'i, aynı alias'ın başka region'daki kopyası farklı key'i kullanır. İsim veya ASCII değeri normal bir key değildir.

## Seen listesi ve query register'ları

| Register | Sözleşme |
|---|---|
| r_SEEN_LIST(0..DEPTH-1) | t_duplicate_key tipinde; her key listede en çok bir kez bulunur. İlk r_SEEN_COUNT kaydın dışındaki içerik anlamsızdır. |
| r_SEEN_COUNT | 0..DEPTH |
| scan_index | Yalnız ilk r_SEEN_COUNT kaydı tarar. |
| r_QUERY_KEY | CHECK_FIRE'da alınan key kopyası. |
| r_QUERY_WINDOWED_MODE | CHECK_FIRE'da alınan mod kopyası. |
| r_CLEAR_PENDING | Query işlenirken gelen clear'ı saklar. |

Mantıksal temizleme yalnız count=0 yapar; r_SEEN_LIST dizisinin resetlenmesi gerekmez.

## Query işleme

Durumlar: IDLE (işlenen query yok), CHECK ve SCAN (query işlenir).

| Koşul | İşlem ve sonuç |
|---|---|
| FREE | ACCEPT; liste değişmez. |
| WINDOWED, liste boş | Key Slot0'a yazılır, count=1 olur; ACCEPT. |
| WINDOWED, liste dolu | Tarama yapılmadan DUPLICATE. |
| WINDOWED, liste kısmen dolu | Tek comparator her clock'ta bir geçerli kaydı key ile karşılaştırır: eşleşmede DUPLICATE; son kayıt da eşleşmezse key sona eklenir, count bir artar, ACCEPT. |

Taranan kaydın son kayıt olup olmadığı `index+1=count` ile denetlenir; count=0 iken count-1 hesaplanmaz.

Liste doluyken taramasız DUPLICATE kararı yalnız legal key sayısı DEPTH'e eşitse ve key'i üreten modül key'in legal olduğunu garanti ediyorsa doğrudur. Bozuk (corrupt) key'e ACCEPT veya normal LIST_FULL sonucu üretilmez; bozuk key simulation'da assertion ile yakalanan bir değişmez ihlalidir.

## Epoch temizleme ve eşzamanlı olaylar

- Sonuç karar kenarında RESULT_VALID=1, CHECK_READY=1 ve IDLE birlikte oluşabilir; CHECK_READY önceki meşgul durumda 0 olduğundan bu kenarda query alınmaz, yeni query sonraki handshake'te alınır.
- IDLE'da gelen clear count=0 yapar. Aynı kenarda kabul edilen query, açıkça yazılmış sonraki durum seçimiyle yeni ve boş epoch'u kullanır.
- Query işlenirken gelen clear r_CLEAR_PENDING'e kaydedilir; query, kabul anındaki eski listeyle tamamlanır.
- Sonuç karar kenarında r_CLEAR_PENDING veya `current_clear` 1 ise mantıksal count=0 seçilir. Bu durumda query'nin listeye fiziksel olarak eklediği key yeni epoch'a taşınmaz. Karar kenarında gelen clear, r_CLEAR_PENDING o kenarda henüz eski 0 değerini taşıdığı için kaçırılmaz.
- FREE modda bir query işlenirken, ondan bağımsız gelen clear listeyi temizleyebilir.
- Mod değişimi listeyi temizlemez; yeni mod sonraki CHECK_FIRE'da alınır.

## Modül geneli reset

| Reset alanı | Değer |
|---|---|
| r_count | 0 |
| pending | 0 |
| valid | 0 |
| FSM durumu | IDLE; reset anında işlenen (kabul edilmiş) query için sonuç üretilmez. Bu, "Reset dışında kabul edilen her query tam bir sonuç üretir; sonuç kaybolmaz, iptal edilmez." ifadesinin istisnasıdır. |
| o_CHECK_READY | Reset sonrası query kabulü IDLE kuralına ve ortak reset sınırına bağlıdır: READY ilk normal cycle'da açılmayabilir; üretici VALID/READY handshake'iyle bekler ([reset ve fallback](communication.md#modül-geneli-reset-ve-fallback)). |

Reset, ortak senkron aktif-low resettir. Snapshot ve tarama indeksi için sabit reset değeri tanımlanmaz; bunlar `CHECK_FIRE`'da yüklenir. Guard'a yeni illegal-state fallback eklenmez.

## Zamanlama ve fiziksel kısıtlar

Duplicate epoch, [Scheduler](scheduler.md)'ın resetten başlayan bağımsız sayacının bir periyodudur; production periyodu [Scheduler profilinde](scheduler.md#yapılandırma-ve-entity-arayüzü) 1000000 clock (10 ms)'dir. Sayacın fazı telemetry periyoduna, window başlangıcına, window açılıp kapanmasına, moda veya trafiğe bağlı değildir.

Guard tek bir 16-bit eşitlik comparator'ı, sınırlı index ve count register'ları ve bir kayıt bankası kullanır. Tarama süresi geçerli kayıt sayısıyla sınırlıdır; query gecikmesine ayrıca kopyalama, sonuç ve ready çevrimleri eklenir. `24clock`, 24 kaydın karşılaştırma süresine örnektir, toplam query gecikmesi değildir.

Yasak uygulamalar:

- Çalışma anında key doğrulamak için map, bitmap veya index eklenmez.
- Açılmış (unrolled) comparator ağacı veya priority encoder kullanılmaz.

## Doğrulama

| Senaryo | Doğrulanacak sonuç |
|---|---|
| İlk tekil key | ACCEPT |
| Aynı alias, farklı offset | DUPLICATE |
| Başka region, aynı alias | Tekil key (ACCEPT) |
| Bütün legal key'ler listeye girdikten sonra | DUPLICATE |
| Clear | Meşgul durumda, sonuç kenarında ve IDLE'da query kabulüyle aynı kenarda gelen clear ayrı sınanır. Ortak reset dışında sonuç iptal edilmeden tam bir kez üretilmelidir. Meşgul query kabul anındaki eski listeyle tamamlanmalıdır. Karar kenarındaki clear kaçırılmamalı; o query'nin eklediği key yeni epoch'a taşınmamalıdır. IDLE'da clear ile aynı kenarda kabul edilen query yeni boş epoch'u kullanmalıdır. Karar kenarında yükselen READY aynı kenarda yeni query kabulü oluşturmamalıdır. |
| Mod | `i_WINDOWED_MODE`'un iki değeri, [REG_MAP kodlama satırına](reg_map.md#yapılandırma-ve-entity-arayüzü) göre beklenen modla ayrı ayrı sınanır: WINDOWED değerinde [query işleme](#query-işleme) tablosunun WINDOWED satırları, FREE değerinde FREE satırı uygulanmalıdır. Query işlenirken giriş değeri değiştirildiğinde sonuç, CHECK_FIRE kenarında kopyalanan değerin yorumuyla üretilmelidir. |
| Sonuç | CHECK_FIRE ile kabul edilen her query, işlenirken ortak resetle iptal edilme istisnası dışında, tam bir registered, bir clock'luk RESULT_VALID pulse'u üretmelidir. Sonuç READY beklememeli, kaybolmamalı ve iptal edilmemelidir; ikinci sonuç üretilmemelidir. |
| Reset | Ortak senkron reset anında işlenen kabul edilmiş query için sonuç üretilmemeli; FSM IDLE'a dönmelidir. Reset sonrası yeni query kabulü mevcut VALID/READY handshake'iyle yapılmalıdır. READY'nin ilk normal cycle'da açılması şart koşulmaz. |
