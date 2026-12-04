# PACKET_TRANSACTION_FIFO — RTL Uygulama Sözleşmesi

`PACKET_TRANSACTION_FIFO`, `RX_TRANSACTION_DISPATCHER`'dan gelen paketleri `i_WR_VALID`, `o_WR_READY`, `i_WR_DATA` ve `i_WR_LAST` üzerinden child `PACKET_STAGING_BUFFER` içine alır. Her paket 4 byte'lık big-endian başlık (`INTERNAL_ADDR`, `SERVICE_SIZE`) taşır; yalnız SET modunda başlığı `SERVICE_SIZE` byte payload izler. Başlık okunduktan sonra modül `1 <= SERVICE_SIZE <= G_MAX_LENGTH` koşulunu ve `LAST`'ın beklenen byte'ta gelmesini denetler. Geçersiz paket metadata üretmeden çıkarılır ve `o_ERROR_FLAGS_P`'nin ilgili bitinde bir clock'luk pulse oluşur. Geçerli paket yalnız bir metadata yeri ve SET'te `SERVICE_SIZE` byte payload alanı birlikte ayrılabildiğinde ilerler; yer yoksa paket hata üretmeden bekler ve atılmaz. SET payload'ı main payload FIFO'da okuyucuya görünmeyen geçici bölgeye yazılır; paket `IN_COMMIT_METADATA` durumunda kuyruğa eklendiğinde metadata ve payload birlikte görünür olur. Kuyruk başındaki metadata `o_RD_META_VALID`, `o_RD_INTERNAL_ADDR` ve `o_RD_SERVICE_SIZE` register çıkışlarından sunulur: Scheduler onu tüketmeden inceleyebilir, Engine `i_RD_META_READY` ile kabul eder, SET'te ardından payload `o_RD_DATA_VALID`, `o_RD_DATA` ve `o_RD_DATA_LAST` ile backpressure altında byte byte verilir.

## Amaç ve sistem konumu

| Arayüz | Davranış |
|---|---|
| Scheduler | Kuyruk başındaki metadata'yı tüketmeden inceler. |
| Engine | `i_RD_META_READY` handshake'iyle metadata'nın sahipliğini alır. |
| SET payload | Backpressure altında byte byte akan çıkış. |

```mermaid
flowchart TD
    D["RX_TRANSACTION_DISPATCHER"] --> S["PACKET_STAGING_BUFFER<br/>child"]
    S --> I["Ingestion + validation"]
    I --> M["Metadata FIFO"]
    I --> P["Main payload FIFO<br/>yalnız SET"]
    M --> R["Reader engine"]
    P --> R
    R --> E["COMM_TRANSACTION_ENGINE<br/>ownership + payload"]
    M -. peek .-> Q["Scheduler<br/>admission observation"]
```

GET_RAM ile GET_REG arasındaki anlam farkını FIFO bilmez: bu farkı instance bağlantısı ile Scheduler ve Engine'in iş (job) seçimi belirler. Dispatcher, child'ın (bu entity içinde instance edilen alt entity `PACKET_STAGING_BUFFER`) bank'larını, pointer'larını, bekleyen kuyruğunu ve okuma durumunu görmez.

FIFO şunları yapmaz: CRC denetimi, TYPE çözümleme, duplicate kontrolü, `windowed_mode`'u yorumlama veya saklama, Dispatcher route seçimi, yürütme izni, budget hesabı, RAM veya register işlemi yürütme. Geçerli bir işlemi (transaction) timeout nedeniyle atmaz.

Genel bağları [ortak package sözleşmesi](ortak_rtl_package_sozlesmesi.md) ve [top-level entegrasyon](communication.md) belirler. `RXP`, [RX_PARSER](rx_parser.md) kısaltmasıdır.

### İç bloklar

| Blok | Görev ve saklanan içerik |
|---|---|
| Child staging | Paketi yakalar, iki bank'ta sırayı tutar, senkron okuma yapar. |
| Alım denetleyicisi | Başlık yakalama, doğrulama, kapasite bekleme, payload aktarımı |
| Rezervasyon yöneticisi | Metadata ve payload alanını atomik olarak ayırır ve rollback'te geri verir. |
| Metadata FIFO | Görünür işlem sırası; `internal_addr`, `service_size` |
| Main payload storage | Yalnız SET payload byte'ları; geçici (rezerve edilmiş) yazma bölgesi ve okuma tarafına görünür commit edilmiş bölge |
| Okuma motoru | Metadata'nın tüketilmeden incelenmesi ve SET payload çıkışı |
| Hata pulse mantığı | Beş bitlik, birbirinden bağımsız savunma amaçlı diagnostic pulse üretimi |

Başlık byte'ları main payload FIFO'ya kopyalanmaz. GET işlemi main payload kapasitesi kullanmaz.

## Yapılandırma ve entity arayüzü

| Özellik | Değer |
|---|---|
| Entity | `PACKET_TRANSACTION_FIFO` |
| RTL dosyası | `packet_transaction_fifo.vhd` |
| RTL standardı | VHDL-2002 |

### Generic'ler

```vhdl
type t_packet_mode is (GET, SET);
```

`t_packet_mode` tipini `COMM_PKG` tanımlar. Tip, entity generic bildirimi elaborate edilirken doğrudan görünür olmalıdır. Package sahipliğini Dispatcher belirlemez.

```vhdl
generic (
    G_PACKET_MODE        : t_packet_mode := GET;
    G_MAX_LENGTH         : positive      := 1;
    G_PAYLOAD_FIFO_DEPTH : positive      := 1;
    G_METADATA_DEPTH     : positive      := 1;
    G_STAGING_RAM_STYLE  : string        := "auto"
);
```

| Generic | Kural |
|---|---|
| `G_PACKET_MODE` | `GET` veya `SET` |
| `G_MAX_LENGTH` | `1 <= G_MAX_LENGTH <= 65535`; üst sınır 16-bit `SERVICE_SIZE` alanından gelir. Size her iki modda doğrulanır. |
| `G_PAYLOAD_FIFO_DEPTH` | SET'te `>= G_MAX_LENGTH`. Bu, SET generate'ında entity'nin elaboration kabul kuralıdır; ihlal yapılandırmayı `severity failure` ile reddeder. Denetim aynı entity'nin iki generic'i arasındaki yerel ilişkidir; generated maksimuma değer eşitliği assertion'ı değildir ve yazılı kuralın ötesinde kabul kümesini daraltmaz. Denetimsiz bir ihlalde `G_PAYLOAD_FIFO_DEPTH < SERVICE_SIZE <= G_MAX_LENGTH` olan yasal paket [kalıcı `IN_WAIT_RESERVATION` beklemesine](#mod-bazlı-erişilebilirlik-ve-kapasite-zinciri) düşer. GET'te main payload RAM generate edilmez; generic yalnız ortak entity sınırı için vardır. |
| `G_METADATA_DEPTH` | `>= 1`; production değeri açık top-level kapasite profili girdisidir. |
| `G_STAGING_RAM_STYLE` | Yalnız `"auto"`, `"block"` veya `"distributed"`. Bu entity'nin kabul kuralıdır ve moda bağlı değildir; production bağları [Zamanlama ve fiziksel kısıtlar](#zamanlama-ve-fiziksel-kısıtlar) bölümündedir. |

| Mod | `G_MAX_LENGTH` anlamı | Kaynak etkisi |
|---|---|---|
| SET | Payload uzunluğu tavanı | Child bank ve payload FIFO derinliğini belirler. |
| GET | Okuma uzunluğu tavanı | Artırılması FIFO'da bit harcamaz. Sınırı, okumayı yapan tarafın tek seferde kaldırabildiği iş belirler. |

Entity üç kez instance edilir. Production bileşiminde parser route maksimumu ile FIFO `G_MAX_LENGTH` aynı configuration sabitine bağlanmalıdır. Aşağıdaki child staging style değerleri production instance bağlarıdır; entity'nin kabul kuralı generic tablosundadır.

| Instance | `G_PACKET_MODE` | Giriş paketi | `G_MAX_LENGTH` | `G_PAYLOAD_FIFO_DEPTH` minimum | Child staging style |
|---|---|---|---|---|---|
| SET_RAM | `SET` | 4-byte başlık + payload | `C_MAX_SERVICE_SIZE_SET_RAM` | `>= C_MAX_SERVICE_SIZE_SET_RAM` | `"block"` |
| GET_RAM | `GET` | Yalnız 4-byte başlık | `C_MAX_SERVICE_SIZE_GET_RAM` | Generate edilmez, işlevsel değil | `"distributed"` |
| GET_REG | `GET` | Yalnız 4-byte başlık | `C_MAX_SERVICE_SIZE_GET_REG` | Generate edilmez, işlevsel değil | `"distributed"` |

### Metadata kapasitesi

`G_METADATA_DEPTH`, metadata FIFO'nun boş, rezerve edilmiş ve commit edilmiş (okunmak üzere kuyruğa alınmış) metadata yerleri (slot) arasında paylaşılan toplam mantıksal kapasitedir: `metadata_free + metadata_reserved + metadata_committed = G_METADATA_DEPTH`. Commit öncesi rezervasyon da bu kapasiteden yer tüketir. Scheduler'a sunulmayı bekleyen commit edilmiş kayıtlar bu kapasitenin bir parçasıdır. Değer, toplam yürütülmekte olan işlem sayısı değildir.

`COMM_ENGINE_CONFIG_PKG` production kapasite profili, `communication` top-level bileşimine şu bağlamaları sağlar:

| Instance | `G_METADATA_DEPTH` bağlaması |
|---|---|
| SET_RAM | `C_SET_RAM_PTF_METADATA_DEPTH` |
| GET_REG | `C_GET_REG_PTF_METADATA_DEPTH` |
| GET_RAM | `C_GET_RAM_PTF_METADATA_DEPTH` |

Bağlamaları [Değerlerin tek kaynağı](communication.md#package-değer-sahipliği), [Canonical binding adları](communication.md#canonical-binding-adları) ve [Tam `communication` bağlantı referansı](communication.md#tam-bağlantı-referansı-ve-child-entity-sınırları) belirler. Yukarıdaki üç canonical production metadata derinliği bu sürümde seçilmez; her biri tasarımla belirlenecek ≥1 pozitif tamsayı açık parametredir. Parametrelerin bu sürümde açık bırakılması bilinçli bir karardır; çözülmemiş tasarım kararı sayılmaz ve sayısal değer yazılmaz. Sahiplik ve değer kuralı [COMM_ENGINE_CONFIG_PKG sözleşmesinde](ortak_rtl_package_sozlesmesi.md#comm_engine_config_pkg-ve-scheduler-profil-bağları), entegrasyon kaydı [Açık ölçüm ve entegrasyon işleri](communication.md#açık-ölçüm-ve-entegrasyon-işleri) altında tanımlıdır. Bu paketin sabitleri veya alias'ları başka config paketine eklenmez. Geriye dönük ad gerekirse yalnız [Değerlerin tek kaynağı](communication.md) içindeki selected-name alias kullanılır.

| Kapasite koşulu | Sonuç |
|---|---|
| `G_METADATA_DEPTH = 1` | Yasaldır; `2` veya `4` zorunlu değildir. Kuyruk başındaki commit edilmiş metadata sunulurken sonraki paketin başlığı `IN_WAIT_RESERVATION`'da bekler. Kuyruk başı yerini tuttuğundan `metadata_free = 0` iken rezervasyon yalnız gerçek `meta_release_actual = r_META_VALID AND i_RD_META_READY` handshake'iyle aynı clock kenarında verilebilir; tek başına yüksek READY veya tahmini serbest bırakma yetmez. `metadata_free >= 1` ise `metadata_available` serbest bırakma olmadan da en az 1'dir; rezervasyonun diğer koşulları ayrıca aranır ([Kaynak rezervasyonu](#kaynak-rezervasyonu)). |
| Metadata derinliğinin artırılması | Yalnız commit edilmiş metadata birikimini artırır; çekirdek davranışı değiştirmez. |
| SET'te `G_METADATA_DEPTH > 1` | Birden fazla maksimum boyutlu işlemin birlikte kuyrukta durması için tek başına yeterli değildir. |
| SET payload kapasitesi | Metadata kapasitesinden bağımsızdır. `G_PAYLOAD_FIFO_DEPTH`, kuyruktaki ve commit edilmiş işlemlerin toplam rezerve payload ihtiyacını karşılamalıdır. Minimum derinlik bir maksimum boyutlu SET rezervasyonunu garanti eder. |

### Child staging boyutlandırması

Child bank derinliği korunmasız `4 + G_MAX_LENGTH` range ifadesiyle değil, dosya içindeki pure yardımcı fonksiyonla kurulur:

```vhdl
function safe_child_bank_depth(
    mode       : t_packet_mode;
    max_length : positive
) return positive is
begin
    if max_length > 65535 then
        assert false
            report "PACKET_TRANSACTION_FIFO G_MAX_LENGTH exceeds 16-bit SERVICE_SIZE"
            severity failure;
        return 4;
    elsif mode = SET then
        return max_length + 4;
    else
        return 4;
    end if;
end function;

constant C_CHILD_BANK_DEPTH : positive :=
    safe_child_bank_depth(G_PACKET_MODE, G_MAX_LENGTH);
```

| Sabit veya instance | Child bank derinliği |
|---|---|
| `C_CHILD_BANK_DEPTH`, yasal SET | `4 + G_MAX_LENGTH`; en fazla `65539` byte |
| `C_CHILD_BANK_DEPTH`, GET | `4` byte |
| SET_RAM | `4 + C_MAX_SERVICE_SIZE_SET_RAM` byte; mevcut varsayılan profilde `4 + 512 = 516` |

`G_MAX_LENGTH > 65535` olduğunda fonksiyon, array range'i kurulmadan önce `severity failure` assertion'ı verir ve güvenli yedek derinlik olarak 4 döndürür.

```text
G_BANK_DEPTH_BYTES = C_CHILD_BANK_DEPTH
G_RAM_STYLE        = G_STAGING_RAM_STYLE
```

### Dış entity

```vhdl
entity PACKET_TRANSACTION_FIFO is
    generic (
        G_PACKET_MODE        : t_packet_mode := GET;
        G_MAX_LENGTH         : positive      := 1;
        G_PAYLOAD_FIFO_DEPTH : positive      := 1;
        G_METADATA_DEPTH     : positive      := 1;
        G_STAGING_RAM_STYLE  : string        := "auto"
    );
    port (
        i_CLK   : in std_logic;
        i_RST_N : in std_logic;

        i_WR_VALID : in  std_logic;
        o_WR_READY : out std_logic;
        i_WR_DATA  : in  std_logic_vector(7 downto 0);
        i_WR_LAST  : in  std_logic;

        o_RD_META_VALID     : out std_logic;
        i_RD_META_READY     : in  std_logic;
        o_RD_INTERNAL_ADDR  : out std_logic_vector(15 downto 0);
        o_RD_SERVICE_SIZE   : out std_logic_vector(15 downto 0);

        o_RD_DATA_VALID : out std_logic;
        i_RD_DATA_READY : in  std_logic;
        o_RD_DATA       : out std_logic_vector(7 downto 0);
        o_RD_DATA_LAST  : out std_logic;

        o_ERROR_FLAGS_P : out std_logic_vector(4 downto 0)
    );
end entity PACKET_TRANSACTION_FIFO;
```

| Port | Yön, genişlik | İşlev |
|---|---|---|
| `i_CLK` | Giriş, 1 bit | Clock |
| `i_RST_N` | Giriş, 1 bit | Senkron active-low reset |
| `i_WR_VALID`, `o_WR_READY` | Giriş ve çıkış, 1 bit | Yazma tarafı handshake'i |
| `i_WR_DATA` | Giriş, 8 bit | Paket byte'ı |
| `i_WR_LAST` | Giriş, 1 bit | Paketin son byte'ı işareti |
| `o_RD_META_VALID`, `i_RD_META_READY` | Çıkış ve giriş, 1 bit | Metadata sahiplik handshake'i |
| `o_RD_INTERNAL_ADDR`, `o_RD_SERVICE_SIZE` | Çıkış, 16 bit | Metadata |
| `o_RD_DATA_VALID`, `i_RD_DATA_READY` | Çıkış ve giriş, 1 bit | SET payload handshake'i |
| `o_RD_DATA` | Çıkış, 8 bit | Payload byte'ı |
| `o_RD_DATA_LAST` | Çıkış, 1 bit | Payload'ın son byte'ı işareti |
| `o_ERROR_FLAGS_P` | Çıkış, 5 bit | Birbirinden bağımsız savunma amaçlı diagnostic pulse vektörü |

### Configuration ve composition

| Koşul | Assertion veya kısıt |
|---|---|
| Instance yapısı | Üç FIFO aynı generic entity'yi kullanır ve her FIFO tam bir child `PACKET_STAGING_BUFFER` içerir. İki bank, paket sırası ve overflow davranışını yalnız child uygular; child dışında bekleyen bank kuyruğu veya bank durumu uygulanmaz. |
| Paket biçimi | Başlık dört byte ve big-endian'dır. GET child paketi dört byte, SET child paketi `4 + SERVICE_SIZE` byte'tır. İkinci bir staging veya ping-pong katmanı, saklanan mod veya descriptor, `windowed_mode` metadata'sı, farklı bir hat başlığı ve GET payload storage'ı eklenmez; bunlar mimari değişikliktir. |
| Main payload storage | Yalnız SET payload'ını taşır; başlık yazılmaz. Geçici (rezerve edilmiş) bölge metadata commit'ine kadar okuyucudan gizlidir; okuyucu yalnız committed bölgeyi görür. |

## Child staging tamponu

```vhdl
u_PACKET_STAGING_BUFFER : entity work.PACKET_STAGING_BUFFER
    generic map (
        G_BANK_DEPTH_BYTES => C_CHILD_BANK_DEPTH,
        G_RAM_STYLE        => G_STAGING_RAM_STYLE
    )
    port map (
        i_CLK                   => i_CLK,
        i_RST_N                 => i_RST_N,
        i_WR_VALID              => i_WR_VALID,
        o_WR_READY              => o_WR_READY,
        i_WR_DATA               => i_WR_DATA,
        i_WR_LAST               => i_WR_LAST,
        i_WR_DROP_P             => '0',
        o_WR_OVERFLOW_ERROR_P   => s_STAGING_OVERFLOW_P,
        o_RD_VALID              => s_STAGE_RD_VALID,
        i_RD_READY              => s_STAGE_RD_READY,
        o_RD_DATA               => s_STAGE_RD_DATA,
        o_RD_LAST               => s_STAGE_RD_LAST,
        i_RD_DROP_P             => s_STAGE_RD_DROP_P
    );
```

| Child davranışı | Kural |
|---|---|
| Yazma ready | Giriş `o_WR_READY` doğrudan child staging tamponundan gelir. |
| Bank ayırma | Bank, paketin ilk yazma handshake'inde ayrılır. |
| Yazma akışı | Paket ortasında `WR_READY` sürekli high kalır. |
| Sıra | Child'daki paket commit sırası korunur. |
| Okuma akışı | Child keyfi okuma backpressure'ını kabul eder, stall sırasında çıkışını kararlı tutar ve okuma drop'unu (okunmakta olan paketin kalanının atılması) uygular. |
| Overflow | Paket okuma tarafına görünmeden iptal edilir. |

Yazma tarafında ayrı drop portu yoktur; bu nedenle `i_WR_DROP_P` sabit `'0'`'a bağlanır. Dispatcher, aşağı yönde kabul edilmiş paketi reset dışında yarıda bırakmaz. PTF bank durumunu, bank ID kuyruğunu, paket uzunluğu register'ını veya staging prefetch'ini kendi içinde yeniden kurmaz.

Child `o_WR_READY`, registered bank ve sahiplik durumundan üretilir; `i_WR_VALID`'e combinational olarak bağlı değildir.

### Child okuma kontrolü

Child okuma kontrol kaynakları register'dır: READY ayrı bir register'dan, DROP doğrudan alım durum vektörünün drop bitinden gelir.

```vhdl
signal r_STAGE_RD_READY : std_logic;
```

```text
s_STAGE_RD_READY  = r_STAGE_RD_READY
s_STAGE_RD_DROP_P = r_INGEST_STATE(IN_DROP_REMAINDER)
```

DROP yolunda combinational durum eşitliği çözümlemesi veya ek çıkış register'ı kullanılmaz.

| Register veya register biti | Görev |
|---|---|
| `r_STAGE_RD_READY` | Child okuma ready girişini sürer. |
| `r_INGEST_STATE(IN_DROP_REMAINDER)` | Child okuma drop girişini doğrudan register biti olarak sürer; ayrı bir drop register'ı yoktur. |
| `r_SERVICE_SIZE` | WAIT (`IN_WAIT_RESERVATION`) boyunca dondurulmuş başlık kopyasıdır (snapshot). |

Offset-3 handshake'inde `LAST=0` ise child PSB ilk SET payload byte'ını kendi registered holding katmanına (okuma çıkışındaki tek byte'lık register katmanı) önceden okuyabilir (prefetch). Prefetch payload tüketimi değildir: sonraki çevrimde `RD_READY=0` olduğundan byte rezervasyon verilene kadar kararlı kalır ve payload handshake'i oluşmaz. Tamamlanmış bir GET'ten sonra da sıradaki staging paketi erken tüketilmez.

### GET'te aşırı uzun paket

GET child bankının derinliği 4 byte'tır. Offset 3'teki byte `LAST='0'` ile kabul edilirse [PSB Overflow](packet_staging_buffer.md#taşma) kuralı uygulanır: paket commit edilmez, kalan byte'lar yutulur ve gelen `LAST` bankı iptal eder. Alım tarafı bu paketi ve GET offset 3'teki `LAST='0'` durumunu göremez. Aşırı uzun GET paketi `C_ERR_STAGING_OVERFLOW` bit 4'ü üretir ve `IN_DROP_REMAINDER` durumuna girilmez.

GET bankı, offset 3'teki `LAST` handshake'inde serbest kalır. Kontrolcü metadata register'larını commit'e kadar tutar ve bu sürede sonraki child paketini okumayarak paket sırasını korur.

## Alım durum makinesi

Alım durumu açık one-hot register vektöründe saklanır. Durum adları bit indeksi sabitleridir; her durumun ayrıca bir tam kod sabiti (`C_IN_*`) vardır:

```vhdl
subtype t_ingest_state is std_logic_vector(8 downto 0);

constant IN_HEADER_0             : natural := 0;
constant IN_HEADER_1             : natural := 1;
constant IN_HEADER_2             : natural := 2;
constant IN_HEADER_3             : natural := 3;
constant IN_VALIDATE             : natural := 4;
constant IN_WAIT_RESERVATION     : natural := 5;
constant IN_TRANSFER_SET_PAYLOAD : natural := 6;
constant IN_DROP_REMAINDER       : natural := 7;
constant IN_COMMIT_METADATA      : natural := 8;

constant C_IN_HEADER_0             : t_ingest_state := "000000001";
constant C_IN_HEADER_1             : t_ingest_state := "000000010";
constant C_IN_HEADER_2             : t_ingest_state := "000000100";
constant C_IN_HEADER_3             : t_ingest_state := "000001000";
constant C_IN_VALIDATE             : t_ingest_state := "000010000";
constant C_IN_WAIT_RESERVATION     : t_ingest_state := "000100000";
constant C_IN_TRANSFER_SET_PAYLOAD : t_ingest_state := "001000000";
constant C_IN_DROP_REMAINDER       : t_ingest_state := "010000000";
constant C_IN_COMMIT_METADATA      : t_ingest_state := "100000000";

signal r_INGEST_STATE : t_ingest_state;
```

`r_INGEST_STATE` 9-bit `8 downto 0` vektördür; unsigned temsil alanı `0..511`'dir. Yalnız yukarıdaki dokuz one-hot tam kod geçerlidir; sıfır, birden fazla biti bir olan ve diğer bütün kodlar geçersiz kod dalına (`when others`) gider.

Metinde ve tablolarda geçen durum adları mantıksal etiketlerdir. Register karşılaştırmaları ve geçiş atamaları ilgili `C_IN_*` tam kod sabitiyle yapılır; bit indeksi durum register'ına atanmaz. Her geçiş bütün vektörü yükler; tek tek durum biti set veya clear edilmez. Tek clocked `P_CONTROL` process'i, tam kodlu `case r_INGEST_STATE is` yapısında bütün geçişleri ve bekleme koşullarını uygular; ayrı bir combinational sonraki durum process'i kullanılmaz.

### Child PSB okuma kontrol çevrimleri

Kontrol değerleri, durumun gözlendiği çevrimin tamamı boyunca child porta sürülür:

| Durum kodu veya olay | `RD_READY` | `RD_DROP_P` | İşlem ve tam kod geçişi |
|---|:---:|:---:|---|
| Reset veya geçersiz kod fallback'i | 0 | 0 | `C_IN_HEADER_0` yüklenir ve reset eşdeğeri kontrol temizliği uygulanır. İlk normal başlık başlangıç kenarı, reset veya geçersiz kod fallback'inin uygulanmadığı ilk yükselen kenardır; bu kenarda `r_INGEST_STATE=C_IN_HEADER_0` iken `RD_READY<=1`, child VALID'den bağımsız olarak yüklenir. |
| `C_IN_HEADER_0`, normal yakalama | 1 | 0 | Offset 0, okuma handshake'inde yakalanır. `LAST=0` ile handshake `C_IN_HEADER_1` yükler; `LAST=1` ile handshake (kısa paket) `C_IN_HEADER_0` yükler. |
| `C_IN_HEADER_1` | 1 | 0 | Offset 1, okuma handshake'inde yakalanır. `LAST=0` ile handshake `C_IN_HEADER_2` yükler; `LAST=1` ile handshake `C_IN_HEADER_0` yükler. |
| `C_IN_HEADER_2` | 1 | 0 | Offset 2, okuma handshake'inde yakalanır. `LAST=0` ile handshake `C_IN_HEADER_3` yükler; `LAST=1` ile handshake `C_IN_HEADER_0` yükler. |
| `C_IN_HEADER_3`, handshake öncesi | 1 | 0 | Offset-3 handshake kenarı son başlık byte'ını ve `r_HEADER3_LAST` değerini yakalar; `C_IN_VALIDATE` ve `RD_READY<=0` yüklenir. |
| `C_IN_VALIDATE` | 0 | 0 | Yakalanan kopyadan mod, size ve `LAST` kontrolleri yapılır. Geçerli GET veya SET başlığı, kapasite baştan yeterli olsa da `C_IN_WAIT_RESERVATION` yükler; doğrulama kenarında rezervasyon için hızlı yol yoktur. Doğrulama reddinde, paket `LAST` byte'ı kabul edilerek child'dan serbest kalmışsa `C_IN_HEADER_0` ve `RD_READY<=1`, yalnız kalan byte'ları devam eden SET paketinde `C_IN_DROP_REMAINDER` ve `RD_READY<=0` yüklenir; diagnostic bitleri [Hata pulse vektörü](#hata-pulse-vektörü) uyarınca bağımsız üretilir ve ret sonuçları [Header ve size hataları](#header-ve-size-hataları) tablosuna göre oluşur. |
| `C_IN_WAIT_RESERVATION`, rezervasyon yok | 0 | 0 | Durum kodu ve başlık context'i (yakalanan başlık alanları ve `r_HEADER3_LAST`) korunur; child payload'ı tüketilmez. |
| `C_IN_WAIT_RESERVATION`, GET `reserve_fire` | 0 | 0 | Bir metadata yeri `free -> reserved` olur ve `C_IN_COMMIT_METADATA` yüklenir. GET payload durumuna geçmez. |
| `C_IN_WAIT_RESERVATION`, SET `reserve_fire` | 0 | 0 | Bir metadata yeri ve tam `SERVICE_SIZE` byte `free -> reserved` olur. `C_IN_TRANSFER_SET_PAYLOAD` ve sonraki çevrim için `RD_READY<=1` yüklenir. Rezervasyon kenarında payload handshake'i oluşmaz. |
| `C_IN_TRANSFER_SET_PAYLOAD` | 1 | 0 | SET payload'ı main FIFO'nun geçici alanına yazılır. Son olmayan normal byte aktarımında kod korunur. Başarılı son byte `C_IN_COMMIT_METADATA` ve `RD_READY<=0`; geç `LAST` veya fazla byte nedeniyle kalanı olan paket `C_IN_DROP_REMAINDER` ve `RD_READY<=0`; erken `LAST` rollback'i doğrudan `C_IN_HEADER_0` ve `RD_READY<=1` yükler. Diğer savunma amaçlı rollback yollarında `LAST` ile serbest kalma ve kalan byte koşulları aynı şekilde uygulanır. |
| `C_IN_DROP_REMAINDER` | 0 | 1 | Durum biti drop çevriminin tamamı boyunca doğrudan high'dır. Child'ın drop'u tükettiği çıkış kenarı `C_IN_HEADER_0` ve `RD_READY<=1` yükler. Drop çevrimleri ve sonraki paketi koruyan seçilebilirlik kuralları [Kalan byte'ların atılması](#kalan-byteların-atılması) bölümündedir. |
| `C_IN_COMMIT_METADATA` | 0 | 0 | Rezerve edilmiş işlem ayrı ve tek bir commit kenarında mantıksal metadata FIFO'da commit edilmiş olur. Bu çıkış (meta-commit) kenarı `C_IN_HEADER_0` ve `RD_READY<=1` yükler. |

Başlık veya payload handshake'i olmayan stall koşullarında durum kodu korunur.

Bir clock kenarında yüklenen `RD_READY`, o kenarda kenar öncesi değerlerle oluşan handshake'e katılmaz: SET'in ilk payload handshake'i rezervasyon kenarından en erken bir sonraki yükselen kenarda oluşur.

### Alım assertion'ları

| Koşul veya olay | Assertion veya kısıt |
|---|---|
| Header handshake | Header indeksi yalnız okuma handshake'inde ilerler. Stall sırasında veri, `LAST` ve yakalama bilgileri kararlı kalır. |
| Child okuma kontrolü | `IN_VALIDATE`, `IN_WAIT_RESERVATION` ve `IN_COMMIT_METADATA` boyunca `RD_READY=0` ve `RD_DROP_P=0` olur. SET payload ready yalnız başarılı rezervasyondan sonra açılır. |
| Paket sırası | Mevcut paket commit edilmeden veya düşürülmeden sonraki paket okunmaz. Kısa paket `LAST` ile serbest kaldıktan sonra sonraki paket kör bir `RD_DROP_P` ile düşürülmez. Paket ortasında yazıcı ready'si düşürülmez; geçerli paket kapasite beklediği için düşürülmez. |

## Header yakalama ve doğrulama

Başlık alanları big-endian'dır:

| Offset | Alan |
|---:|---|
| 0 | `INTERNAL_ADDR[15:8]` |
| 1 | `INTERNAL_ADDR[7:0]` |
| 2 | `SERVICE_SIZE[15:8]` |
| 3 | `SERVICE_SIZE[7:0]` |
| 4+ | Yalnız SET payload |

```text
offset 0 -> r_INTERNAL_ADDR[15:8]
offset 1 -> r_INTERNAL_ADDR[7:0]
offset 2 -> r_SERVICE_SIZE[15:8]
offset 3 -> r_SERVICE_SIZE[7:0]
           r_HEADER3_LAST <- s_STAGE_RD_LAST
```

| Register | Yakalama ve kullanım |
|---|---|
| `r_HEADER3_LAST` | Offset-3 handshake kenarında veriyle aynı başlık kopyasına alınır. `IN_VALIDATE` bu değeri kullanır; canlı child `LAST`'ı veya son handshake'ten sonra holding'in değişmesi kararı etkilemez. Reset ve fallback'te ve yeni başlık için temiz context kurulurken `0` yapılır. |

| Koşul | GET | SET |
|---|---|---|
| Başlık | Tam dört byte | Tam dört byte |
| Başlık offset 0–2 | `LAST=0` | `LAST=0` |
| Başlık offset 3 | `LAST=1` | `LAST=0` |
| Payload | Yok | Tam `SERVICE_SIZE` byte; yalnız son byte'ta `LAST=1` |
| Size | Yasal aralıkta | Yasal aralıkta |

```text
1 <= SERVICE_SIZE <= G_MAX_LENGTH
```

SET doğrulaması başlıktan sonra önce size aralığını, ardından payload aktarımında kabul edilen byte sayısı ile `LAST`'ın eşleşmesini denetler.

GET paketi:

```text
packet_bytes = 4
LAST = 1 only at offset 3
```

GET'te `SERVICE_SIZE`, Engine'in okuyacağı byte sayısıdır; paketin payload'ı değildir.

SET paketi:

```text
packet_bytes = 4 + SERVICE_SIZE
LAST = 1 only at final payload byte
```

SET'te `SERVICE_SIZE`, başlığı içermeyen payload byte sayısıdır.

### Header ve size hataları

| Koşul | Sonuç |
|---|---|
| Header offset 0–2'de kabul edilmiş `LAST` | Header kısadır. Paketi bitiren bu handshake child staging bankını serbest bırakır, `C_ERR_SHORT_HEADER` pulse'u oluşur, `RD_DROP_P` üretilmez ve alım `IN_HEADER_0`'a döner. |
| SET offset 3'te `LAST='1'` | Paket serbest kalır, uzunluk uyuşmazlığı raporlanır ve rezervasyon yapılmaz. |
| `SERVICE_SIZE=0` | `C_ERR_LENGTH_ZERO` |
| `SERVICE_SIZE>G_MAX_LENGTH` | `C_ERR_LENGTH_EXCEEDS_MAX` |
| GET size sınırı | `G_MAX_LENGTH < 65535` olan birim testte daha büyük bir size doğrudan enjekte edilirse bit 2 pulse'u üretilir. `G_MAX_LENGTH=65535` iken daha büyük bir değer 16-bit alanda temsil edilemez. Normal entegrasyonda bu yol erişilemez. |
| SET size doğrulaması başarısız, yakalanan `r_HEADER3_LAST='1'` | Rezervasyon yapılmaz, bank serbesttir ve `RD_DROP_P` üretilmez. |
| SET size doğrulaması başarısız, `r_HEADER3_LAST='0'` | Rezervasyon yapılmaz. Size hata pulse'undan sonra `IN_DROP_REMAINDER` yalnız devam etmekte olan paketi bırakır. |

`r_HEADER3_LAST` ile yapılan bu ayrım, kuyruk başındaki sonraki paketin düşürülmesini önler.

| Sıfır boy koşulu | Davranış |
|---|---|
| Birim testte doğrudan GET | Yalnız bit 1 pulse olur. |
| Birim testte doğrudan SET | Paket header offset 3'te `LAST='1'` ile biter; bit 1 ve `C_ERR_PACKET_LENGTH_MISMATCH` bit 3 birlikte pulse olur. |
| Production parser | Parser sıfır boylu paketi commit etmez. |

### Production entegrasyonunda erişilebilirlik

Doğru bağlanmış parser–dispatcher–FIFO entegrasyonunda parser, route'a uygun sıfırdan farklı bir size ve doğru normalize fiziksel uzunluk üretir. Production kapasite sabitleri de parser maksimumlarını FIFO generic'leriyle eşler. Bu koşullarda `IN_DROP_REMAINDER` ve hata bitleri 0–4 yolları erişilemez; bu yollar yine de RTL'de ve birim testte korunur. Bu bitlerden birinin pulse'u şu durumlardan birini gösterir: parser veya dispatcher sözleşme ihlali, composition sabiti uyumsuzluğu ya da doğrudan veya hatalı üretici uyarımı.

### Başlık assertion'ları

| Koşul veya olay | Assertion veya kısıt |
|---|---|
| Offset-3 handshake | `r_HEADER3_LAST` yakalanır; `IN_VALIDATE` canlı child `LAST`'ı yerine bu kopyayı kullanır. |
| Geçersiz paket | Metadata push edilmez. Boy doğrulamasından önce veya doğrulama sırasında reddedilen paket rezervasyon oluşturmaz ve rollback çalıştırmaz. |

### Mod bazlı erişilebilirlik ve kapasite zinciri

SET'te uzunluğu tutarlı ve `SERVICE_SIZE > G_MAX_LENGTH` olan bir paketin fiziksel boyu `4 + SERVICE_SIZE`, bank derinliği ise `4 + G_MAX_LENGTH`'tir. Bu yüzden child overflow iptali başlık okunmadan bit 4'ü üretir ve bit 2'ye ulaşılamaz. Bunun için [Generic'ler](#genericler) altındaki production generic bağı ile şu parser garantileri birlikte sağlanmalıdır:

| Parser sözleşmesi | Garanti |
|---|---|
| [RXP kabul kuralları](rx_parser.md#ram-ve-reg-istek-kabulü) | `LENGTH>0` ve servis tavanı |
| [RXP normalize aktarımı](rx_parser.md#normalize-çıkış-ve-psb-yazma) | Normalize biçim, fiziksel uzunluk `7+SERVICE_SIZE`, CRC olumluysa son byte'ın commit'i |
| [RXP iptal kuralları](rx_parser.md#timeout-ve-iptal) | Commit edilmemiş paketin iptali; sahte `LAST` yok |

Uzunluğu tutarsız enjeksiyonda büyük bir `SERVICE_SIZE` beyanına rağmen fiziksel boy bank içinde kalabilir: paket temiz commit edilir, başlık okunur ve bit 2 pulse üretir. Başlık ve doğrulama testlerindeki geçersiz paket stimulus'u parser sözleşmesini bypass eder.

SET generate'ında bit 2 kontrolü korunmalıdır, çünkü karşılanamayacak payload talebini `IN_WAIT_RESERVATION` öncesinde yakalayan tek katman odur. Kontrol kaldırılırsa `SERVICE_SIZE > G_PAYLOAD_FIFO_DEPTH` olan paket karşılanamaz `required_payload` talebiyle bu durumda bekler; geçerli işlem timeout veya kapasite beklemesi nedeniyle düşürülemez. Sonuçta alım kalıcı olarak durur, child staging dolar, `o_WR_READY` düşer ve dispatcher bloklanır; tek çıkış reset'tir.

Bank derinlikleri en büyük yasal paket boyuna eşittir. Bu yüzden uzunluğu tutarlı paketlerde yasadışı uzunluk ile banktan uzun olma koşulları çakışır ve overflow iptali, committed paketin okunmasını gerektiren yapısal kontrollerden önce oluşur. Uzunluğu tutarsız paketler ilgili kontrollere ulaşır. Kısa paket temiz commit edildiğinden bit 0 iki modda da erişilebilirdir.

Bu eşitlik production bağlamasının yerel kapasite zinciri kararıdır; generic storage davranışını [PSB Overflow](packet_staging_buffer.md#taşma) belirler. Composition eşitliği bozarsa kapasite zinciri kuralı geçersiz olur. [Child, diagnostic ve mod erişilebilirliği](#child-diagnostic-ve-mod-erişilebilirliği) altındaki mod bazlı assertion'lar ihlal durumunda kapasite zincirinin incelenmesi gerektiğini bildirir.

## Kaynak rezervasyonu

```text
meta_release_actual =
    r_META_VALID AND i_RD_META_READY

payload_release_actual =
    r_RD_DATA_VALID AND i_RD_DATA_READY

metadata_available =
    metadata_free + meta_release_actual

payload_available =
    payload_free + payload_release_actual

reserve_fire =
    (pre-edge r_INGEST_STATE = C_IN_WAIT_RESERVATION)
    AND (metadata_available >= 1)
    AND (
        G_PACKET_MODE = GET
        OR payload_available >= unsigned(r_SERVICE_SIZE)
    )
```

`meta_release_actual` ve `payload_release_actual` yalnız o clock kenarında registered çıkışlarda gerçekleşen handshake'leri sayar. Tek başına high `READY`, sonraki çevrimde beklenen son handshake veya tahmini serbest bırakma hesaba girmez.

Kapasite yetersizse durum, başlık context'i, pointer checkpoint'leri ve child okuma kontrolü değişmez. Normal kapasite beklemesi hata veya drop üretmez.

### Atomik rezervasyon

Paket görünür olmadan önce metadata yeri ve SET payload alanı atomik olarak, yani birlikte ayrılır.

GET gereksinimi:

```text
required_metadata = 1
required_payload  = 0
```

GET'te metadata yeri yoksa kontrolcü header register'larında bekler ve paketi atmaz.

SET gereksinimi:

```text
required_metadata = 1
required_payload  = SERVICE_SIZE
```

SET payload aktarımı, iki kaynak aynı karar noktasında uygun olduğunda başlar.

### Rezervasyon muhasebesi

Kaynak sınıfları:

```text
metadata_free
metadata_reserved
metadata_committed

payload_free
payload_reserved
payload_committed       -- yalnız SET generate'ı
```

Reserve, commit, rollback ve serbest bırakma olayları kenar öncesi durumdan, registered çıkış valid'lerinden ve aynı kenardaki handshake'lerden türetilir. `meta_reserve = reserve_fire` yalnız kenar öncesi durum `IN_WAIT_RESERVATION` iken oluşur. `IN_VALIDATE` kenarında rezervasyon veya kapasite için hızlı yol yoktur. Rezervasyon kararı, okuyucunun yalnız aynı kenarda gerçekten gerçekleşen serbest bırakmasını kullanabilir.

Metadata olaylarının her biri tek metadata yerlik bir pulse'tur:

```text
meta_reserve   -- free -> reserved
meta_commit    -- reserved -> committed
meta_rollback  -- reserved -> free
meta_release   -- r_META_VALID/i_RD_META_READY handshake'iyle committed -> free
```

Birleşik sonraki değer denklemleri:

```text
metadata_free_next =
    metadata_free + meta_release + meta_rollback - meta_reserve

metadata_reserved_next =
    metadata_reserved + meta_reserve - meta_commit - meta_rollback

metadata_committed_next =
    metadata_committed + meta_commit - meta_release
```

SET payload olayları byte adedi taşır:

```text
payload_reserve_amount   = SERVICE_SIZE on successful reservation, else 0
payload_commit_amount    = reserved SERVICE_SIZE on successful SET commit, else 0
payload_rollback_amount  = reserved SERVICE_SIZE on rollback, else 0
payload_release_amount   = accepted reader payload byte count on the edge, else 0
```

```text
payload_free_next =
    payload_free
    + payload_release_amount
    + payload_rollback_amount
    - payload_reserve_amount

payload_reserved_next =
    payload_reserved
    + payload_reserve_amount
    - payload_commit_amount
    - payload_rollback_amount

payload_committed_next =
    payload_committed
    + payload_commit_amount
    - payload_release_amount
```

Rezervasyon, commit ve rollback yalnız kaynak sınıfını değiştirir ve kapasite yaratmaz. Her olayın ilgili kaynak sınıflarına katkıları birer kez hesaba katılır; boş, rezerve edilmiş ve kuyruğa alınmış kaynakların toplamı değişmez.

SET rezervasyon kararı `payload_free + payload_release_amount` üzerinden verilir. Böylece kenar öncesi registered `VALID` ile aynı kenarda gerçekleşen okuyucu handshake'i eksik alanı tamamlayabilir. Bu denklemler, metadata commit kenarında bağımsız olarak oluşan Engine metadata ve payload serbest bırakma olaylarına da uygulanır.

### Rezervasyon assertion'ları

| Koşul veya olay | Assertion veya kısıt |
|---|---|
| Yasal başlık | `IN_VALIDATE -> IN_WAIT_RESERVATION` geçişi zorunludur. Doğrulama kenarında `meta_reserve` veya `payload_reserve_amount` oluşmaz; rezervasyon için hızlı yol yoktur. |
| `reserve_fire` | Yalnız kenar öncesi `r_INGEST_STATE=C_IN_WAIT_RESERVATION` iken oluşur. Ayırma kararı kenar öncesi boş değerlerle ve aynı kenarda gerçekleşen gerçek registered okuyucu handshake'lerinin serbest bıraktığı kapasiteyle hesaplanır. |
| GET ayırma | Metadata rezerve edilir ve `IN_COMMIT_METADATA`'ya geçilir. |
| SET ayırma | Metadata ve tam `SERVICE_SIZE` payload rezerve edilir ve `IN_TRANSFER_SET_PAYLOAD`'a geçilir. Ayırma kenarında kenar öncesi child `RD_READY=0` olduğundan payload handshake'i olmaz; ilk payload aktarımı en erken izleyen kenardadır. Rezervasyon olmadan payload aktarılmaz. |
| Alım tarafı olayları | `meta_reserve AND meta_commit = 0`, `meta_reserve AND meta_rollback = 0` ve `meta_commit AND meta_rollback = 0` ayrı runtime assertion'lardır. |

Sayaçlar kendi aralıklarında kalır ve her kenardan sonra şu korunum invariant'ları sağlanır:

```text
metadata_free + metadata_reserved + metadata_committed
    = G_METADATA_DEPTH

payload_free + payload_reserved + payload_committed
    = G_PAYLOAD_FIFO_DEPTH       -- yalnız SET
```

[Rezervasyon muhasebesi](#rezervasyon-muhasebesi) altındaki rezervasyon, commit, rollback ve serbest bırakma denklemleri pointer, sayaç ve sahiplik güncellemeleriyle birlikte her çevrim sonunda tek bir sonuç üretir; paylaşılan register'lar tek sahip process içinde güncellenir. Tahmini serbest bırakma ve aynı kaynağın iki kez sayılması yasaktır.

## SET payload aktarımı ve rollback

| Koşul veya olay | Assertion veya kısıt |
|---|---|
| Payload sayımı | `count+1` ve `SERVICE_SIZE` karşılaştırmaları 17 bit'e genişletilerek yapılır; 16-bit wrap yasaktır. |
| Rollback | Yalnız daha önce rezervasyon ve geçici durum oluşturmuş SET işleminin bütün geçici kaynaklarını geri verir. Erken `LAST`'ta son handshake bankı serbest bırakır ve ek drop üretilmez. Geç `LAST`'ta rollback'ten sonra `IN_DROP_REMAINDER`'a girilir ve yalnız mevcut bank serbest bırakılır. |

### Geçici payload ve main payload FIFO

| Özellik veya kaynak | Kural |
|---|---|
| Main payload FIFO | Yalnız SET generate'ında oluşur. |
| RAM | 8-bit, tek yazma portlu ve tek senkron okuma portlu simple-dual-port RAM |
| Yazıcı ve okuyucu | Yazıcı alım kontrolcüsü, okuyucu okuma motorudur. |
| Metadata commit öncesi | Payload, rezerve edilmiş geçici bölgeye yazılır; okuyucu bu byte'ları göremez. |
| Commit sonrası | Okuyucu yalnız committed bölgeyi görür. |
| Payload ayırma ve yazma pointer'ı | Geçici yazmalarla ilerler. |
| Committed tail | Yalnız işlem başarıyla tamamlandığında güncellenir. |
| Payload sayacı | Kabul edilmiş payload handshake'lerinde ilerler. |
| Kaynak muhasebesi | Payload free, reserved ve committed sınıfları |
| `SERVICE_SIZE`, `r_SERVICE_SIZE` ve 16-bit portlar | Tam 16 bit kalır. |

### Sayaç genişliği

Payload sayaç genişliği `C_COUNT_W = max(2, clog2(G_MAX_LENGTH+1))` ile tanımlanır. `C_COUNT_W`, dosya içindeki saf `safe_count_width` fonksiyonuyla elaboration zamanında hesaplanır. `r_INGEST_PAYLOAD_COUNT` ve `r_ACTIVE_REMAINING` bu genişliktedir. `G_MAX_LENGTH=65535` iken `C_COUNT_W=16`, SET_RAM varsayılan profilinde (`G_MAX_LENGTH=512`) `C_COUNT_W=10` olur.

```vhdl
function safe_count_width(max_length : positive) return positive is
begin
    if max_length < 4 then
        return 2;
    else
        return 1 + safe_count_width(max_length / 2);
    end if;
end function;

constant C_COUNT_W : positive := safe_count_width(G_MAX_LENGTH);

signal r_SET_READER_ACTIVE  : std_logic;
signal r_ACTIVE_INTERNAL_ADDR : std_logic_vector(15 downto 0);
signal r_ACTIVE_REMAINING     : unsigned(C_COUNT_W-1 downto 0);
```

`r_SERVICE_SIZE`, `s_SERVICE_SIZE_WIDE` ve 16-bit portlar tam genişlikte kalır. Doğrulama tam genişlikli `r_SERVICE_SIZE` ve `G_MAX_LENGTH` ile yapıldığından sayaçlar yalnız doğrulanmış `SERVICE_SIZE <= G_MAX_LENGTH` değerlerini taşır. `s_PAYLOAD_COUNT_PLUS_ONE` sayaçtan bir bit geniştir (`C_COUNT_W+1` bit). Karşılaştırmadan önce 17 bite sıfır-genişletilir ve `s_SERVICE_SIZE_WIDE` ile 17 bitte karşılaştırılır. `count+1`, wrap etmeyen genişletilmiş olay değeridir; aynı kenarda atanan yeni sayaç değeri geri okunmaz.

```vhdl
signal r_INGEST_PAYLOAD_COUNT : unsigned(C_COUNT_W-1 downto 0);
signal s_PAYLOAD_COUNT_PLUS_ONE : unsigned(C_COUNT_W downto 0);
signal s_SERVICE_SIZE_WIDE      : unsigned(16 downto 0);

s_PAYLOAD_COUNT_PLUS_ONE <= ('0' & r_INGEST_PAYLOAD_COUNT) + 1;
s_SERVICE_SIZE_WIDE      <= '0' & unsigned(r_SERVICE_SIZE);
```

### SET rollback

| Kabul edilmiş payload byte'ında koşul | Sonuç |
|---|---|
| `count+1 < size`, `LAST=0` | Aktarım normal devam eder. |
| `count+1 = size`, `LAST=1` | Paket başarıyla biter ve `IN_COMMIT_METADATA`'ya geçilir. |
| `count+1 < size`, `LAST=1` | `LAST` erken gelmiştir. Aynı kenarda metadata ve payload rollback'i ve hata oluşur. Paketi bitiren child handshake'i bankı serbest bırakır. Alım doğrudan `IN_HEADER_0`'a döner ve temiz header çevrimi için `r_STAGE_RD_READY<=1` yüklenir; `IN_DROP_REMAINDER` kullanılmaz. |
| `count+1 = size`, `LAST=0` | Paket geç biter veya fazla byte içerir: bank açıktır ve okunmamış kalan byte vardır. Aynı kenarda rollback, hata bit 3 pulse'u ve registered `IN_DROP_REMAINDER` penceresine giriş yapılır. |
| `count+1 > size` | Normal işletimde erişilemez; simülasyon assertion'ı ve güvenli drop uygulanır. Bank serbest değilse rollback ve registered drop yolu kullanılır. |

Rollback, geçici yazma pointer'ını işlem başlangıcındaki checkpoint değerine döndürür ve payload ile metadata rezervasyonlarını geri verir. Rollback metadata push üretmez. Child bank henüz serbest değilse `RD_DROP_P` ile bırakılır.

### SET savunma durumları

| SET savunma durumu | Koşul |
|---|---|
| Size doğrulama reddi | Header offset 3'te `LAST='0'` yakalanmıştır ve size doğrulaması `SERVICE_SIZE=0` veya `SERVICE_SIZE>G_MAX_LENGTH` nedeniyle reddedilmiştir; bu değerler doğrudan enjeksiyonla gelir. |
| Geç veya fazla payload | Beklenen payload sonuna kadar `LAST='1'` görülmez; beyan edilen byte sayısına ulaşıldığında paket devam etmektedir. |
| Diğer uzunluk ihlalleri | Kabul edilmiş payload sayısı beklenen size ile uyuşmaz ve child bankta byte kalır. |
| Sayaç taşması | Assertion ile yakalanan `count > expected_size` savunma yolu |

Tablonun ilk üç satırındaki yollar bank kapasitesi aşılmadan erişilebilir: büyük bir `SERVICE_SIZE` beyan eden ve bank içinde kalan kısa veya uyumsuz bir paketin doğrudan enjeksiyonu yeterlidir. İlgili koşullar [Header yakalama ve doğrulama](#header-yakalama-ve-doğrulama), [Header ve size hataları](#header-ve-size-hataları) ve [Production entegrasyonunda erişilebilirlik](#production-entegrasyonunda-erişilebilirlik) bölümlerinde yer alır. Doğrulama bölümündeki 19b testi size doğrulama reddini kapsar.

Sayaç taşması satırı, [SET rollback](#set-rollback) tablosundaki `count+1 > size` dalına karşılık gelir. `count+1 = size` halinde `LAST=1` COMMIT'e, `LAST=0` rollback/drop'a götürür; iki durumda da payload aktarımı sonlanır. Bu nedenle yalnız giriş paketi değiştirilerek sayaç dalına erişilemez.

## Kalan byte'ların atılması

### Giriş koşulları

`IN_DROP_REMAINDER`, kuyruk başındaki bankı yalnız iki koşul birlikte sağlandığında bırakır: mevcut SET child paketi kendisini bitiren handshake ile serbest bırakılmamıştır ve okunmamış kalan byte kesin olarak vardır. Child'ın `LAST` handshake'iyle serbest bıraktığı pakete drop verilmez, çünkü verilirse sıradaki paket düşürülebilir. [Alım durum makinesi](#alım-durum-makinesi) assertion'larındaki paket sırası kuralı, [SET rollback](#set-rollback) kuralları ve aşağıdaki çevrim sonu drop invariant'ları da uygulanır.

GET modunda `IN_DROP_REMAINDER` yapısal olarak erişilemez: dört byte'lık child bankta offset 3'teki `LAST='0'` fiziksel overflow iptaline dönüşür ve paket alım akışında görünmez.

Geçersiz paket metadata veya payload olarak görünmez. Mevcut child bank güvenli biçimde bırakılır ve alım sıradaki pakete döner.

### Drop çevrimi

Kalan byte'ları atma kararının verildiği yükselen kenarda şu değerler yüklenir:

```text
r_INGEST_STATE   <= C_IN_DROP_REMAINDER
r_STAGE_RD_READY <= 0
```

Tam durum kodunun yüklenmesi, doğrudan bağlı `r_INGEST_STATE(IN_DROP_REMAINDER)` bitini aynı karar kenarında `1` yapar; ayrı bir drop register'ı yüklenmez.

Sonraki tam çevrimde bu değerler birlikte gözlenir. Bir sonraki yükselen kenarda child PSB drop pulse'unu tüketir ve FIFO şu değerlere döner:

```text
r_INGEST_STATE   <= C_IN_HEADER_0
r_STAGE_RD_READY <= 1
```

Child, çıkış kenarında kenar öncesi `1` olan drop bitini tüketir. Kenardan sonra header başlangıcının tam kodu drop bitini `0` yapar ve READY `1` olur. Drop pulse'u duruma girişten bir çevrim geç veya çıkış kenarında üretilmez.

### Çevrim sonu drop invariant'ları

Normal çevrim sonu invariant'ları:

```text
s_STAGE_RD_DROP_P = r_INGEST_STATE(IN_DROP_REMAINDER)
s_STAGE_RD_DROP_P = 1 <-> r_INGEST_STATE = C_IN_DROP_REMAINDER
s_STAGE_RD_DROP_P = 1 -> r_STAGE_RD_READY = 0
```

İlk denklem doğrudan register biti bağlantısıdır. İkinci denklem geçerli durum kodları için bir davranış invariant'ıdır ve çıkışta eşitlik decode'u olarak uygulanmaz.

`PACKET_STAGING_BUFFER` [okuma drop protokolündeki](packet_staging_buffer.md#okuma-tarafında-paket-atma) `DROP` önceliği kullanılır: drop çevriminde normal okuma handshake'i oluşturulmaz.

### Drop assertion'ları

Geçerli kodlarda her normal çevrim sonunda `s_STAGE_RD_DROP_P='1' <-> r_INGEST_STATE=C_IN_DROP_REMAINDER` ve `s_STAGE_RD_DROP_P='1' -> r_STAGE_RD_READY='0'` sağlanır. Çıkış doğrudan `r_INGEST_STATE(IN_DROP_REMAINDER)` register bitidir. Drop ayrı ve tam bir çevrimdir; bu durumun dışında veya duruma bir çevrim geç girilerek üretilmez.

## Metadata commit ve metadata FIFO

| Olay | Etki |
|---|---|
| Staging paket commit'i | Child PSB, `LAST` işaretli son yazma handshake'iyle paketi kendi okuma kuyruğunda görünür yapar. |
| `meta_commit` | Doğrulanmış metadata'yı ve SET'in geçici payload'ını PTF'nin commit edilmiş mantıksal kuyruğuna geçirir. Engine ve Scheduler portlarında görünürlük [registered metadata sunum modeliyle](#metadata-sunumu-ve-kabul-handshakei) oluşur; commit kenarından çıkışa doğrudan geçiş (fall-through) yoktur. |

Child staging kuyruğunun sırası alım sırasıdır. Commit edilmiş metadata dizisi, staging commit sırasının doğrulamadan geçen paketlerinden oluşan ve sırası korunmuş alt dizisidir. Geçersiz paket metadata üretmeden çıkarılır; sonraki geçerli paket onun önüne geçirilmez. Alım denetleyicisi, mevcut paket `meta_commit` veya drop ile sonuçlanmadan sonraki paketi işlemez.

```vhdl
type t_transaction_metadata is record
    internal_addr : std_logic_vector(15 downto 0);
    service_size  : std_logic_vector(15 downto 0);
end record;
```

### Metadata commit ve görünürlük

`IN_COMMIT_METADATA` durumu, işlemin kuyrukta mantıksal olarak görünür olma kararını payload veya header aktarım kenarından ayırır.

| Evre | Davranış |
|---|---|
| GET giriş koşulu | Geçerli header doğrulanmış ve metadata yeri rezerve edilmiştir. |
| SET giriş koşulu | Beklenen son payload byte'ı `LAST=1` ile handshake edilmiştir. |
| Duruma giriş kenarı | Metadata push edilmez; rezervasyon `reserved` sınıfında kalır. |
| Durum çevrimi | Child okuma kontrolü `READY=0`, `DROP=0` |
| Çıkış yükselen kenarı | Tek `meta_commit` ile metadata yazılır; metadata ve SET geçici payload'ının tamamı `reserved -> committed` geçer; alım `IN_HEADER_0`'a döner. |

Metadata push edilmeden önce işlem Scheduler'a veya Engine'e görünmez. Dış portlardaki görünürlüğü [Registered metadata issue modeli](#registered-metadata-issue-modeli) belirler.

### Metadata FIFO kaynakları

| Kaynak | İşlev |
|---|---|
| Dairesel kayıt dizisi | Metadata depolama |
| Okuma pointer'ı | Kuyruk başı adresi |
| Ayırma ve yazma pointer'ı | Commit adresi |
| `metadata_committed` | Valid holding'deki kuyruk başı dahil committed kayıt sayısı |
| Tek kayıtlık registered holding | Committed kuyruk başının kapasite eklemeyen kopyası |

Ayırma ve yazma pointer'ının yaşam döngüsü:

```text
reset / illegal fallback:
    metadata_write_pointer_next = 0

meta_commit_addr = pre-edge metadata_write_pointer

meta_commit:
    metadata_array[meta_commit_addr] <- committed metadata
    metadata_write_pointer_next <- advance(pre-edge metadata_write_pointer)

meta_reserve veya meta_rollback, meta_commit olmadan:
    metadata_write_pointer_next <- pre-edge metadata_write_pointer

diğer bütün edge'ler:
    metadata_write_pointer_next <- pre-edge metadata_write_pointer
```

`advance`, [Derinlik ve pointer wrap](#derinlik-ve-pointer-wrap) kuralını uygular. Rezervasyon dizi adresi tüketmez; tek alım işleminin reserve ve rollback işlemleri dizide boşluk oluşturmaz.

### Pointer eşzamanlılığı

Metadata FIFO'da aynı kenardaki commit ve tüketme, SET main payload FIFO'da aynı kenardaki yazma ve okuma, kenar öncesi pointer değerlerinden türetilen iki bağımsız olay olarak birleşik sonraki değer hesabına girer.

| İşlem | Pointer ve adres kuralı |
|---|---|
| `meta_fire` | Okuma pointer'ı ilerler. |
| `meta_commit` | Ayırma ve yazma pointer'ı ilerler; dizi yazma adresi `meta_commit_addr` olur. |
| `meta_issue` | Sahiplik serbest bırakmaz; adresi [Registered metadata issue modeli](#registered-metadata-issue-modeli) belirler. |
| Eşzamanlı ilerleme | Her sonraki değer kendi kenar öncesi pointer'ından hesaplanır; diğer pointer'ın yeni değeri geri okunmaz. |

### Derinlik ve pointer wrap

`G_METADATA_DEPTH` ve SET `G_PAYLOAD_FIFO_DEPTH` `positive` tipindedir. Bütün pozitif derinlikler desteklenir; ikinin kuvveti zorunluluğu veya bunu denetleyen bir assertion yoktur.

```text
metadata pointer range = 0 .. G_METADATA_DEPTH-1
payload pointer range  = 0 .. G_PAYLOAD_FIFO_DEPTH-1   -- yalnız SET generate

if pointer = DEPTH-1 then
    next_pointer = 0
else
    next_pointer = pointer + 1
end if
```

Pointer doğal unsigned taşmaya bırakılamaz; `clog2(DEPTH)` genişliğinin kullanılmayan binary kodlarına çıkmak yasaktır. `DEPTH=1` için `0 to 0` range'i yasaldır ve bütün ilerletme olayları pointer'ı `0`'da tutar.

### Commit assertion'ları

Normal commit invariant'ları:

```text
meta_commit -> pre-edge r_INGEST_STATE = C_IN_COMMIT_METADATA
pre-edge r_INGEST_STATE = C_IN_COMMIT_METADATA -> exactly one meta_commit
```

Reset ve geçersiz durum fallback'i bu garantinin dışındadır; ikisi de rezerve edilmiş ve geçici işlem bilgisini reset eşdeğeri olarak temizler.

| Koşul veya olay | Assertion veya kısıt |
|---|---|
| `meta_commit` | Reset veya fallback yoksa `IN_COMMIT_METADATA` tam çevriminin çıkış kenarı tek bir commit üretir ve `IN_HEADER_0`'a döner. Başlığın veya payload'ın son byte kenarından doğrudan metadata push edilmez. |
| Görünürlük | Payload'ın son handshake'i mantıksal görünürlük oluşturmaz. Child'ın staging paket commit'i ayrı ve daha erken bir olaydır. Metadata ve SET payload committed kuyrukta `meta_commit` ile birlikte görünür olur; dış metadata portu [Registered metadata issue modeli](#registered-metadata-issue-modeli) kuralını izler. |
| Commit sırası | Metadata sırası, child staging paket commit sırasındaki doğrulamadan geçen işlemlerin sırası korunmuş alt dizisidir. Metadata kuyruk başı atlanmaz; SET metadata'sı görünmeden payload committed okuyucuya görünmez. |
| Pointer aralığı | Metadata ve SET payload pointer'ları ikinin kuvveti olmayan derinlikte kullanılmayan binary kodlara çıkmaz; `DEPTH=1` yasaldır. Doğal binary taşma yerine açık `DEPTH-1 -> 0` wrap kullanılır. |
| `meta_commit_addr` | Yalnız kenar öncesi metadata ayırma ve yazma pointer'ıdır. Pointer yalnız `meta_commit` ile [Derinlik ve pointer wrap](#derinlik-ve-pointer-wrap) kuralına göre ilerler; rezervasyon, rollback ve diğer kenarlarda değerini korur. |
| `meta_commit` ve `meta_fire` aynı kenarda | Ayırma ve yazma pointer'ının ve okuma pointer'ının sonraki değerleri kendi kenar öncesi değerlerinden bağımsız hesaplanır. |

## Metadata sunumu ve kabul handshake'i

Okuma arayüzü önce inceleme, sonra tüketme düzenindedir:

| Durum | Davranış |
|---|---|
| `o_RD_META_VALID=1` | Kuyruk başında işlem vardır; adres ve size handshake'ten önce incelenebilir. |
| `o_RD_META_VALID='0'` | `o_RD_INTERNAL_ADDR` ve `o_RD_SERVICE_SIZE` anlamlı değildir; eski veya kullanılmayan register değeri kalabilir. |
| `o_RD_META_VALID=1`, `i_RD_META_READY=0` | Holding, okuma pointer'ı, adres ve size kararlı kalır. |
| Scheduler budget'ı yetersiz | İşlem FIFO'da bekler. |
| `o_RD_META_VALID=1`, `i_RD_META_READY=1` | Metadata handshake'i olur: işlemin sahipliği Engine'e geçer ve metadata yeri serbest bırakılır. |

| Mod | Metadata handshake'i sonrası sahiplik |
|---|---|
| GET | Kuyruk başı FIFO'dan pop edilir. Engine'in sahipliğindeki işlem metadata yeri olarak sayılmaz. |
| SET | Kuyruk başı, etkin okuma context'ine kopyalanarak FIFO'dan pop edilir. Payload aktarımı tamamlanana kadar okuma context'inde kalır ve `G_METADATA_DEPTH` sayımına girmez. |

### Metadata register'ları ve portlar

```vhdl
signal r_META_VALID   : std_logic;
signal r_META_HOLDING : t_transaction_metadata;
```

Dış port alias'ları:

```text
o_RD_META_VALID    = r_META_VALID
o_RD_INTERNAL_ADDR = r_META_HOLDING.internal_addr
o_RD_SERVICE_SIZE  = r_META_HOLDING.service_size
```

Holding, [Registered metadata issue modeli](#registered-metadata-issue-modeli) uyarınca yalnız `meta_issue` kenarında yüklenir; kenardan sonra valid ve veri aynı kayda aittir.

GET metadata handshake'i işlemin sahipliğini Engine'e verir ve metadata yerini serbest bırakır; GET'te payload evresi yoktur. SET'te `o_RD_META_VALID='1'` ve `i_RD_META_READY='1'` handshake'i de metadata yerini serbest bırakır.

### Registered metadata issue modeli

Kenar öncesi olaylar:

```text
meta_fire = r_META_VALID AND i_RD_META_READY

set_payload_last_fire =
    r_RD_DATA_VALID AND i_RD_DATA_READY AND r_RD_DATA_LAST

meta_idle_issue =
    (r_META_VALID = 0)
    AND (r_SET_READER_ACTIVE = 0)
    AND (pre-edge metadata_committed > 0)

meta_get_next_issue =
    (G_PACKET_MODE = GET)
    AND meta_fire
    AND (pre-edge metadata_committed >= 2)

meta_set_terminal_issue =
    (G_PACKET_MODE = SET)
    AND set_payload_last_fire
    AND (pre-edge metadata_committed > 0)

meta_issue =
    meta_idle_issue
    OR meta_get_next_issue
    OR meta_set_terminal_issue
```

`r_META_VALID` sonraki değer önceliği:

```text
reset / illegal fallback       -> 0
SET meta_fire                  -> 0
meta_issue                     -> 1
GET meta_fire, issue yok       -> 0
aksi                           -> hold
```

SET `meta_fire` ile `meta_issue` aynı kenarda oluşmaz; üç issue nedeni de birbirini dışlar.

Issue adresi:

```text
meta_get_next_issue      -> advance(pre-edge metadata_read_pointer)
meta_idle_issue          -> pre-edge metadata_read_pointer
meta_set_terminal_issue  -> pre-edge metadata_read_pointer
```

`advance`, [Derinlik ve pointer wrap](#derinlik-ve-pointer-wrap) kuralını uygular.

| Kenar öncesi durum veya olay | Issue | Kenardan sonra metadata portu |
|---|---|---|
| Reset veya fallback | Yok | `META_VALID=0`; holding içeriği anlamsızdır. |
| Kuyruk boş, yalnız `meta_commit` | Yok | Commit mantıksal kuyruğa girer; bir tam clock boyunca `META_VALID=0` kalır. |
| `META_VALID=0`, SET okuyucusu etkin değil, committed sayısı `>0` | Mevcut kuyruk başı | Holding ve valid aynı kayıt için aynı kenarda register edilir; `META_VALID=1` |
| GET `meta_fire`, committed sayısı `>=2` | Önceden var olan sonraki kuyruk başı | Eski kuyruk başı pop edilir; `META_VALID=1` yeni kuyruk başıyla kesintisiz sürer. |
| GET `meta_fire`, committed sayısı `=1`, `meta_commit=0` | Yok | Kuyruk boştur, `META_VALID=0` |
| GET `meta_fire`, committed sayısı `=1`, aynı kenarda `meta_commit=1` | Yok | Commit bypass edilmez; `META_VALID=0` olur ve sonraki issue kenarından sonra `1` olur. |
| SET `meta_fire` | Yok | Etkin payload boyunca sonraki kuyruk başı sunulmaz; payload'ın son byte handshake'ine kadar `META_VALID=0` |
| SET payload'ının son byte handshake'i, committed sayısı `>0` | Önceden var olan sonraki kuyruk başı | Etkin context kapanır; sonraki kuyruk başıyla `META_VALID=1` |
| SET payload'ının son byte handshake'i, committed sayısı `=0`, aynı kenarda `meta_commit=1` | Yok | Commit bypass edilmez; bir tam clock `META_VALID=0` kaldıktan sonra registered issue yapılır. |

`metadata_committed`, GET'te holding'deki kuyruk başını da sayar. SET metadata handshake'i kuyruk başını pop ettiğinden etkin SET payload'ı boyunca yalnız arkadaki kayıtları sayar.

`meta_commit` ve `meta_issue` aynı kenarda oluşabilir: issue yalnız kenar öncesi committed kaydı okur ve yazma pointer'ının ilerlemesi issue kararını değiştirmez. Dizi yazma adresi ile issue adresinin eşit olması `severity failure` invariant ihlalidir.

| `G_METADATA_DEPTH=1` olayı | Davranış |
|---|---|
| `meta_fire + meta_commit` | Committed kuyruk başı ile ayrı bir rezerve kayıt birlikte bulunamayacağından, kaynak korunumu gereği erişilemez. |
| Boş kuyruğa commit | Tek dizi adresine yazılır; okuma en erken sonraki kenarda yapılır. |
| Etkin SET'in son byte handshake'i ile sonraki işlemin `meta_commit`'i | İkisi aynı fiziksel adresi ilgilendirebilir. Kenar öncesi committed sayısı sıfır olduğundan `meta_set_terminal_issue` oluşmaz; yeni metadata kaydı sonraki kenarda okunur. |

Metadata gecikmesi RAM veya LUTRAM çıkarımından ve hedefin aynı adreste eşzamanlı okuma-yazma davranışından bağımsızdır.

### Metadata assertion'ları ve yasaklar

| Koşul veya olay | Assertion veya kısıt |
|---|---|
| `meta_issue` | Issue kaydı kuyruktan çıkarmaz; metadata okuma pointer'ı yalnız `meta_fire` ile ilerler. Bütün issue nedenlerinde holding ve valid aynı kayıt için aynı kenarda register edilir. |
| `r_META_VALID` | `r_META_VALID=1 -> metadata_committed>0 AND r_SET_READER_ACTIVE=0`. `r_META_VALID=1 AND i_RD_META_READY=0` iken holding ve okuma pointer'ı kararlı kalır. |

Şu metadata uygulamaları yasaktır:

- Diziden kuyruk başı veya port için asenkron okuma, yazılan verinin aynı clock'ta çıkışa geçmesi ve fall-through.
- `meta_commit` bilgisinden çıkışa bypass.
- Aynı adrese eşzamanlı okuma-yazma davranışına işlevsel bağımlılık.
- Yeni commit edilmiş tek sonraki kayıt için boş çevrimin atlanması.

### Metadata çıkış assertion'ları

| Sinyal veya olay | Assertion veya kısıt |
|---|---|
| Tüketmeden inceleme | Scheduler metadata'yı tüketmeden inceleyebilir. `i_RD_META_READY`'yi yalnız Engine sürer. |
| Geçerli çıkış | Metadata adres ve size çıkışları yalnız `o_RD_META_VALID=1` iken anlamlıdır. Stall boyunca metadata çıkışları kararlı kalır. |

## SET payload çıkışı

```vhdl
signal r_RD_DATA_VALID : std_logic;
signal r_RD_DATA_LAST  : std_logic;
```

| Çıkış | Kaynak ve geçerlilik |
|---|---|
| `o_RD_DATA_VALID` | Registered `r_RD_DATA_VALID` alias'ı |
| `o_RD_DATA_LAST` | Registered `r_RD_DATA_LAST` alias'ı; yalnız `o_RD_DATA_VALID='1'` iken anlamlıdır. |
| `o_RD_DATA` | Registered RAM okuma verisi; yalnız `o_RD_DATA_VALID='1'` iken anlamlıdır. |

Payload handshake'i ve `set_payload_last_fire`, çıkış portlarından değil iç kontrol kaynaklarından hesaplanır. Valid sıfırken veri register'ı önceki değerini tutabilir; tüketici bu veriyi kullanmaz.

### Okuma context register'ları

SET okuyucusu için ayrı bir enum FSM zorunlu değildir. Register bildirimleri [Sayaç genişliği](#sayaç-genişliği) altındaki kod bloğundadır.

| Register | Davranış |
|---|---|
| `r_SET_READER_ACTIVE` | Reset veya fallback sonrası `0`; SET metadata handshake kenarında `1`; SET payload'ının son byte handshake kenarında `0` olur. |
| `r_ACTIVE_INTERNAL_ADDR` | SET metadata handshake kenarında kuyruk başının `internal_addr` değerinin kopyasını alır. |
| `r_ACTIVE_REMAINING` | `C_COUNT_W` bit unsigned kalan byte geri sayacıdır: holding'deki veya okuması başlatılmış (issue edilmiş) byte dahil, işlemin henüz handshake edilmemiş byte sayısını tutar. SET metadata handshake kenarında kuyruk başının `service_size` değeriyle yüklenir. Etkinken `1..G_MAX_LENGTH` aralığındadır (`G_MAX_LENGTH=65535` iken `1..65535`). Son olmayan payload handshake'inde 1 azalır, stall'da değişmez. Reset veya fallback sonrası `0`'dır; son byte handshake'inden sonra değeri anlamsızdır ve sonraki metadata handshake'inde yeniden yüklenir. |

Etkin payload context'i GET generate'ında kullanılmaz. GET generate'ında payload RAM'i ve payload storage process'i oluşmaz; çıkışlar sabittir:

```text
o_RD_DATA_VALID = 0
o_RD_DATA       = 0
o_RD_DATA_LAST  = 0
```

### Okuyucu kenar işlemleri

| Kenar | İşlem |
|---|---|
| Metadata handshake'i | Kuyruk başının `internal_addr` değeri aktif okuyucu context register'ına alınır, `r_ACTIVE_REMAINING` kuyruk başının `service_size` değeriyle yüklenir ve kuyruk başı pop edilir. Metadata yeri payload'ın son byte'ı beklenmeden serbest bırakılır. İlk payload byte'ı için senkron RAM okuması başlatılır (issue). Kenar öncesi `o_RD_DATA_VALID='0'` olduğundan bu kenarda payload handshake'i oluşmaz; registered veri ve `LAST` kenardan sonra geçerli olur ve ilk handshake en erken sonraki yükselen kenardadır. |
| İlk issue | Adres, kenar öncesi committed payload okuma pointer'ıdır. İlk `LAST`, mevcut metadata kuyruk başının `service_size` değerinden üretilir; `service_size=1` için `LAST=1` olur. Yeni yüklenen `r_ACTIVE_REMAINING` veya önceki işlemden kalan sayaç değeri kullanılmaz. |
| Son olmayan payload handshake'i | Sonraki byte için senkron issue yapılır ve valid kenardan sonra korunur; kesintisiz `i_RD_DATA_READY='1'` ile throughput clock başına bir byte'tır. Adres, kenar öncesi payload okuma pointer'ıdır. Kenar öncesi `R = r_ACTIVE_REMAINING` için sonraki `LAST`, `C_COUNT_W` bitlik sabit `R = 2` karşılaştırmasıyla belirlenir (`C_COUNT_W >= 2`, karşılaştırma kesilmez) ve `r_ACTIVE_REMAINING <= R-1` yüklenir. Son olmayan handshake'te `R >= 2` olduğundan çıkarma taşmaz; wrap ve genişletilmiş karşılaştırma kullanılmaz. Yeni atanan sayaç değeri geri okunmaz. |
| Son payload handshake'i | Payload valid ve aktif sahiplik temizlenir, son byte'ın committed payload kapasitesi serbest bırakılır ve işlem tamamlanır. Sonraki metadata aynı kenarda handshake yapamaz; [Registered metadata issue modeli](#registered-metadata-issue-modeli) uyarınca izleyen hazır çevrimde sunulur. |

| Sinyal veya kaynak | Kural |
|---|---|
| `o_RD_META_VALID` | Metadata handshake çevriminde `1`'dir; aktif payload bitene kadar `0` olur ve sonraki metadata gizlenir. |
| `o_RD_DATA_LAST` | Kalan byte sayacından üretilir: ilk issue'da kuyruk başı `service_size = 1` iken, sonraki issue'larda kenar öncesi `r_ACTIVE_REMAINING = 2` iken `1` olur. RAM'e last biti yazılmaz. |
| Payload okuma pointer'ı | Yalnız ilk ve sonraki RAM okuma issue olaylarında, açık `DEPTH-1 -> 0` wrap ile ilerler. |
| Payload kapasitesi | Yalnız kabul edilmiş okuyucu handshake'leriyle byte byte serbest bırakılır. Issue edilmiş ama tüketilmemiş byte yazıcı için boş sayılmaz. |

| SET payload stall öğesi | Davranış |
|---|---|
| `o_RD_DATA_VALID`, `o_RD_DATA`, `o_RD_DATA_LAST` | Kararlı kalır. |
| RAM okuması | Yeni issue yapılmaz. |
| Okuyucu issue pointer'ı, `r_ACTIVE_REMAINING` ve okuyucu context'i | Aktif `internal_addr` ve `r_ACTIVE_REMAINING` dahil değişmez. |
| Okuyucunun serbest bırakma ve azaltma katkısı | Üretilmez. |
| Global free, reserved ve committed toplamları | Bağımsız alım olaylarıyla değişebilir. Aynı kenardaki alım `meta_commit`'i `payload_committed` değerini artırabilir; birleşik sonraki değer hesabı bu artışı korur. |
| Sonraki metadata kuyruk başı | Dış arayüzde görünmez. |

### Payload çıkış assertion'ları

| Sinyal veya olay | Assertion veya kısıt |
|---|---|
| Geçerli çıkış | SET payload data ve last çıkışları yalnız `o_RD_DATA_VALID=1` iken anlamlıdır. |
| Payload sahipliği | Pop edilen kuyruk başı kaydının payload sahipliğini `r_SET_READER_ACTIVE` taşır. |
| Okuyucu kuralları | [Okuyucu kenar işlemleri](#okuyucu-kenar-işlemleri) altındaki ilk ve sonraki issue, `LAST`, throughput, stall kararlılığı, açık pointer wrap ve kapasitenin yalnız handshake'te serbest bırakılması kuralları keyfi backpressure altında doğrulanır. |
| Son payload handshake'i | `LAST`, işlemin son byte'ını (`r_ACTIVE_REMAINING = 1`) işaretler. Alım tarafındaki son byte hesabı 17 bit genişletilmiştir; okuyucu sayacı `C_COUNT_W` bit unsigned'dır. `G_MAX_LENGTH=65535` iken `C_COUNT_W=16` olur ve `SERVICE_SIZE=65535` wrap olmadan desteklenir. |
| GET data valid | GET'te her zaman sıfırdır. |

## Hata pulse vektörü

```vhdl
o_ERROR_FLAGS_P : out std_logic_vector(4 downto 0);
```

Bitlerin hangi modda uygulandığı stimulus'tan bağımsızdır:

| Bit | Sabit | Anlam | GET | SET | Doğrudan enjeksiyon (birim test) |
|---:|---|---|---|---|---|
| 0 | `C_ERR_SHORT_HEADER` | Dört byte tamamlanmadan `LAST` | Uygulanır | Uygulanır | İki modda erişilebilir |
| 1 | `C_ERR_LENGTH_ZERO` | `SERVICE_SIZE=0` | Uygulanır | Uygulanır | İki modda erişilebilir |
| 2 | `C_ERR_LENGTH_EXCEEDS_MAX` | `SERVICE_SIZE>G_MAX_LENGTH` | Uygulanır | Uygulanır | GET'te erişilebilir; SET'te yalnız uzunluğu tutarsız stimulus ile |
| 3 | `C_ERR_PACKET_LENGTH_MISMATCH` | Fiziksel uzunluk uyumsuz | Yapısal olarak oluşamaz | Uygulanır | Yalnız SET'te erişilebilir |
| 4 | `C_ERR_STAGING_OVERFLOW` | Child staging bank kapasitesi aşıldı | Uygulanır | Uygulanır | İki modda erişilebilir |

Production parser–dispatcher akışında beş bitin hiçbiri oluşamaz. Bu, [Production entegrasyonunda erişilebilirlik](#production-entegrasyonunda-erişilebilirlik) ve [mod bazlı erişilebilirlik ve kapasite zinciri](#mod-bazlı-erişilebilirlik-ve-kapasite-zinciri) sözleşmesine bağlı bir durumdur; yapısal olarak oluşamama değildir.

| Pulse özelliği | Kural |
|---|---|
| Üretim | Her bit bağımsız, registered, bir clock'luk pulse'dur. Her normal clock'ta bütün bitler önce sıfırlanır, sonra o kenardaki olaylar ilgili bitleri set eder. |
| Backpressure ve kapasite beklemesi | Hata pulse'ı üretilmez. |
| İşlem etkisi | Tekrar deneme üretilmez; geçersiz paket metadata veya payload olarak görünmez. |
| Birlikte aktif bitler | Aynı paketin birden fazla yapısal koşulunu veya farklı paketleri gösterebilir. Bit 4 child'ın yazma tarafında, bit 0–3 child'dan okuma (alım) tarafında oluşur; farklı paketler için aynı kenarda aktif olabilirler. |
| Aşağı yönde tüketim | Olay kimliği korunacaksa bitler birleştirilmeden tüketilir. Modül sayaç veya paket kimliği tutmaz; vektör paket başına teşhis değildir. |
| Production composition | `OR(o_ERROR_FLAGS_P)`, top-level savunma hatası toplamına katılır ve olay indeksi 24 / `INTERNAL_FAULT_COUNT` (`0x0360`) / `ERROR_STATUS.INTERNAL_FAULT` üretir. Host'a beş ayrı yapısal sayaç yayınlanmaz; PTF'nin beş pulse çıkışı ve testbench'in kök neden gözlemi korunur. |

| Sinyal | Zamanlama |
|---|---|
| `s_STAGING_OVERFLOW_P` | Child'ın registered overflow pulse'u kenardan sonra child çıkışında görünür; PTF `P_CONTROL` onu izleyen yükselen kenarda örnekleyip bit 4'e yükler. |
| `o_ERROR_FLAGS_P` bit 4 | Child overflow'unun bir clock gecikmeli registered kopyasıdır; combinational alias değildir. |

Child'ın iptal ettiği overflow paketi alım akışına ulaşmaz.

### Child, diagnostic ve mod erişilebilirliği

| Sinyal veya koşul | Assertion veya kısıt |
|---|---|
| Child yazma drop'u | Sıfıra bağlıdır. |
| `o_ERROR_FLAGS_P(4 downto 0)` | Ortak `o_ERROR_VALID`, kalıcı (sticky) hata bayrağı veya fatal portu yoktur. Bit 4, [Eşzamanlı olaylar ve kontrol sahipliği](#eşzamanlı-olaylar-ve-kontrol-sahipliği) altındaki gecikme ve bağımsızlık kurallarına uyar. |
| Diagnostic kapsamı | Production parser–dispatcher entegrasyonunda bit 0–4 inaktif kalır. Pulse yalnız savunma amaçlı sözleşme, yapılandırma veya üretici ihlalini gösterir. Aşağı yönde sayma, saklama ve temizleme politikası FIFO'nun kapsamı dışındadır; modül sınırı beş registered pulse bitidir. |
| GET | `C_ERR_PACKET_LENGTH_MISMATCH`'in set edilmemesi, `IN_DROP_REMAINDER`'a girilmemesi ve child `i_RD_DROP_P`'nin pulse edilmemesi ayrı assertion'lardır. İhlal, bank derinliği ile en büyük paket boyu arasındaki eşitliğin bozulduğunu gösterir; kapasite zinciri incelenmelidir. |
| SET `C_ERR_LENGTH_EXCEEDS_MAX` | İnaktif kalmasını zorlayan assertion yazılmaz, çünkü uzunluğu tutarsız stimulus bu biti erişilebilir tutar ([Mod bazlı erişilebilirlik ve kapasite zinciri](#mod-bazlı-erişilebilirlik-ve-kapasite-zinciri)). Production stimulus'unda inaktif kalması [Doğrulama](#doğrulama) altındaki başlık ve doğrulama testi 19d ile doğrulanır. |

## Eşzamanlı olaylar ve kontrol sahipliği

Sentezlenebilir `variable` kullanılmaz. Durum geçişleri tek clocked process içinde yapılır.

| Olay | Aynı kenarda desteklenen olay |
|---|---|
| Child staging yazması | Child staging okuması |
| Metadata commit | Başka bir metadata tüketimi veya önceden committed kuyruk başı için registered metadata issue |
| Main payload geçici yazması | Committed payload okuması |
| Payload kapasitesinin serbest bırakılması | Yeni rezervasyon |
| Child paket commit'i | Önceki child paketinin serbest bırakılması |
| Child yazma tarafı overflow pulse'u | Başka pakete ait alım ve/veya okuyucu handshake'i |
| Alım rollback'i veya drop'u | Engine tarafındaki bağımsız metadata veya payload tüketimi |

Senkron reset ve geçersiz durumdaki reset eşdeğeri fallback, bütün kontrol alanlarını kesen tek global önceliklerdir. Diğer olay sınıfları birbirinden bağımsız hesaplanır:

| Olay sınıfı | Kural |
|---|---|
| Child yazma diagnostic'i | Kenar öncesi `s_STAGING_OVERFLOW_P`, kenardan sonra yalnız hata bit 4'ünde bir clock'luk pulse üretir. Bu registered aktarım alım durumunu, rezervasyonu, metadata ve payload okuyucu kontrolünü veya child okuma handshake'ini bastırmaz. |
| Alım ve rezervasyon | Yerel öncelik sırası `structural abort/rollback > successful metadata commit > normal header/payload transfer > hold` şeklindedir. |
| Okuyucu, serbest bırakma ve issue | Geçerli metadata ve payload handshake'i ile [metadata issue](#registered-metadata-issue-modeli), bağımsız alım hatası veya commit olaylarıyla bastırılmaz. |
| `s_STAGE_RD_DROP_P` | Yalnız aynı child paketinin normal okuma handshake'ini bastırır; Engine tarafındaki bağımsız handshake'leri bastırmaz. |

Child overflow'u veya alım iptali bütün modülü saran bir `elsif` olarak yazılmaz. Kenar öncesi yüksek `READY` ve `VALID` ile gerçekleşen bağımsız bir handshake'in durum ve kaynak güncellemesi korunur.

Aynı sayacı, pointer'ı, valid'i, sahiplik bitini veya hata bitini birden fazla clocked process süremez. Sentezlenebilir `variable`, ayrı combinational sonraki durum process'i ve sinyal atamalarının metindeki sırasına dayanan kaynak muhasebesi kullanılmaz.

Metadata ve payload okuyucu çıkışlarındaki valid, veri ve `LAST` registered'dır. Dispatcher köprüsüyle birlikte şu combinational döngüler yasaktır:

- FIFO `READY` → dispatcher `VALID` → FIFO `READY`.
- PTF `META_VALID` → Scheduler iş kabul denetimi → Engine `META_READY` → PTF `META_VALID`; `i_RD_META_READY`'yi süren Engine kontrol zincirinden `o_RD_META_VALID`'e combinational yol kurulmaz.
- Payload ready → payload valid → payload ready.

### Kontrol ve storage sahipliği

Tek clocked `P_CONTROL`, paylaşılan bütün kontrol durumunun sahibidir:

| Register grubu | Kapsam |
|---|---|
| Alım ve okuyucu | FSM, okuyucunun boşta veya etkin olma sahipliği ve kontrolü, dışa giden VALID ve LAST |
| İşlem context'i | Header ve context register'ları, geçici checkpoint register'ları |
| Kaynak muhasebesi | Metadata ve payload rezervasyon sınıfları; free, reserved ve committed sayaçları |
| FIFO kontrolü | Metadata ve payload pointer ve sayaç register'ları, `r_META_VALID`, metadata issue kontrolü |
| Hata | `o_ERROR_FLAGS_P` pulse register'ları |

Child overflow, alım hatası, reserve, commit, rollback, metadata serbest bırakma ve issue ile payload serbest bırakma koşulları, register sürmeyen concurrent saf olay sinyalleri olabilir. `P_CONTROL` olayları her kenarda bir kez indirger ve ardışık sinyal atamalarının metindeki sırasına güvenmez.

| Storage process'i | Sahiplik |
|---|---|
| `P_META_STORAGE` | Reset içermez; metadata dizisinin ve registered `r_META_HOLDING`'in tek sürücüsüdür. `meta_issue` olduğunda [Registered metadata issue modeli](#registered-metadata-issue-modeli) ile seçilen adresten senkron dizi okuması yapar. |
| SET main payload storage | Ayrı ve reset içermeyen bir process'tir. |

Storage process'leri yalnız dizi yazmasını ve okuma verisi register'larını sürer; kontrol sayaçlarını, pointer'ları, sahiplik, valid, last veya hata register'larını sürmez.

## Modül geneli reset ve fallback

Reset ve geçersiz kod dalı (`when others`) en yüksek öncelikle `C_IN_HEADER_0` ve `r_STAGE_RD_READY=0` yükler ve reset eşdeğeri kontrol temizliğini uygular; bu nedenle drop biti sıfırdır ve READY'yi ilk normal başlık başlangıç kenarı ([Child PSB okuma kontrol çevrimleri](#child-psb-okuma-kontrol-çevrimleri)) açar. Keyfi fiziksel geçersiz kodların sınırlandırılması için ek bir garanti verilmez.

### Reset

Senkron active-low reset, bütün kontrol process'lerinde en yüksek önceliğe sahiptir.

| Kontrol | Reset davranışı |
|---|---|
| Alım ve başlık | Alım durumu ve `r_HEADER3_LAST` dahil başlık register'ları resetlenir. |
| Child okuma kontrolü | `r_INGEST_STATE=C_IN_HEADER_0` ve `r_STAGE_RD_READY=0` yüklenir; doğrudan drop biti `r_INGEST_STATE(IN_DROP_REMAINDER)=0` olur. Resetten sonraki ilk normal header başlangıç kenarı ([tanım](#child-psb-okuma-kontrol-çevrimleri)) ready'yi `1` yükler. |
| Geçici işlem bilgisi ve rezervasyon | Checkpoint'ler ve rezervasyon sayaçları resetlenir. |
| Metadata FIFO | Okuma pointer'ı, ayırma ve yazma pointer'ı ve sayaç `0` olur; `r_META_VALID` temizlenir. İlk metadata yalnız [issue kenarında](#registered-metadata-issue-modeli) görünür. |
| Main payload | Pointer'lar ve sayaç resetlenir. |
| Okuyucu | Aktif işlem bilgisi ve çıkış valid ve `LAST` register'ları resetlenir. |
| Hata | `o_ERROR_FLAGS_P` pulse register'ları resetlenir. |
| Child staging | Aynı reset bank durumlarını, commit kuyruğunu ve prefetch durumunu temizler. |

Staging RAM, metadata dizisi ve main payload RAM bitleri fiziksel olarak resetlenmez; sayaç, pointer ve valid sıfırlandığından eski içerik görünmez.

### Geçersiz durum

Alım vektörünün tam kod `case` yapısında ve diğer enum `case` yapılarında `when others` zorunludur. Alımda yalnız tanımlı dokuz one-hot tam kod normal daldır; sıfır, birden fazla bitin bir olduğu kodlar ve diğer geçersiz kodlar `when others` dalına gider. Bu dal kaynak kod ve simülasyon düzeyinde reset eşdeğeri yerel temizleme yapar ve `severity failure` ile simülasyon assertion'ı üretir: alım durumu `C_IN_HEADER_0`, `r_STAGE_RD_READY` `0` olur ve doğrudan drop biti temizlenir. İlk normal header başlangıç kenarı ([tanım](#child-psb-okuma-kontrol-çevrimleri)) READY'yi `1` yükler. Sentezin durum yeniden kodlamasından ve hata modelinden bağımsız, taşınabilir bir hard-SEU sınırlama garantisi yoktur.

| Kontrol | Fallback |
|---|---|
| Alım | Başlangıç durumu |
| Okuyucu | Boşta ve aktif işlem bilgisi resetlenir. |
| Rezervasyonlar, pointer'lar ve sayaçlar | Reset değerleri |
| Dışa giden valid ve hata pulse'u | İnaktif |
| RAM içeriği | Değişmez. |
| `r_FATAL`, `o_FATAL`, kalıcı fatal latch'i, ortak reset isteği | Yoktur. |

Yerel temizleme normal bir kurtarma protokolü değildir: aktif alım, geçici payload veya okuyucu işleminin tamamlanması ve metadata ile payload hizasının korunması garanti edilmez; yalnız yerel kontrol register'ları güvenli değerlere gelir. Her hedef ve hata modelinde garantili yeniden başlangıç yolu senkron sistem reset'idir.

### Fallback kapsamı

[Reset](#reset) ve [Geçersiz durum](#geçersiz-durum) kuralları bütün FSM'lerde kaynak seviyesinde reset eşdeğeri `when others` dalıyla uygulanır. Alım durum makinesinin geçersiz tam kod dalı `C_IN_HEADER_0` ve READY low yükler, doğrudan drop bitini temizler ve mevcut bütün kontrol temizleme yükümlülüklerini korur.

## Zamanlama ve fiziksel kısıtlar

Modül tek clock domain'inde çalışır; hedef frekans 100 MHz'dir.

### RAM style ve fiziksel kaynak

Aşağıdaki zorunlu değerler production composition'daki instance bağlarıdır: SET modundaki SET_RAM instance'ı `"block"`, GET modundaki GET_RAM ve GET_REG instance'ları `"distributed"` ile bağlanır. Entity'nin kabul ettiği değer kümesi [Generic'ler](#genericler) ve [Configuration ve composition](#configuration-ve-composition) altındaki gibi `"auto"`, `"block"` ve `"distributed"`'dır ve moda göre ek kısıt içermez.

| Child staging modu | Mantıksal derinlik | Zorunlu `G_STAGING_RAM_STYLE` |
|---|---|---|
| SET | `2 * C_CHILD_BANK_DEPTH`; `C_CHILD_BANK_DEPTH = safe_child_bank_depth(SET, G_MAX_LENGTH)` | `"block"` |
| GET | `2 * C_CHILD_BANK_DEPTH = 8 byte` | `"distributed"` |

SET main payload kaynak sinyali `ram_style="block"` attribute'ını taşır; production sentez kabulünde payload storage'ın block RAM'e eşlendiği doğrulanır. Okuyucu ve yazıcı aynı clock'ta farklı adreslerde bir okuma ve bir yazma yapabilir. Aynı adrese eşzamanlı okuma-yazma davranışına işlevsel bağımlılık kurulmaz.

Metadata storage, resetlenmeyen dairesel bir kayıt dizisi ve senkron registered okuma holding'idir; fiziksel eşleme işlevsel sözleşmenin parçası değildir. Ayrı bir RAM style generic'i eklenmez; araç `G_METADATA_DEPTH` değerine göre register veya LUTRAM çıkarımı yapar. Bu seçim child staging `G_STAGING_RAM_STYLE` generic'inden bağımsızdır ve [metadata issue ve gecikme kurallarını](#registered-metadata-issue-modeli) değiştirmez.

Vivado mantıksal RAM'leri kapasiteye ve hedef teknolojiye göre birden fazla fiziksel primitive'e bölebilir. Mantıksal kapasite, port sayısı, senkron okuma, RAM reset yasağı ve production style kabulü zorunludur.

OOC ve entegrasyon sentezinde `Combinational loop = 0` zorunludur.

## Doğrulama

Testbench'ler VHDL-2008 ile yazılır. Ayrı bir doğrulama altyapısı istenmez; birim kabul ve test maddeleri uygulama kontrol listesidir.

`severity failure` beklenen invariant-negatif testleri ayrı negatif koşumlarda çalıştırılır; geçme ölçütü, beklenen assertion'ın doğru sebeple görülmesidir. Geçersiz durum simülasyonda zorlanmaz; `when others` fallback'i incelemeyle doğrulanır (madde 40). RTL assertion severity'si testler için değiştirilmez.

### Child staging ve yazıcı

| Test | Stimulus ve kabul koşulu |
|---|---|
| 1 | Tek byte'lık ve çok byte'lık aşağı yönlü paket. |
| 2 | Yazma tarafında valid boşlukları. |
| 3 | İki bank dolu. |
| 4 | Paket ortasında ready high kalır. |
| 5 | Commit sırası. |
| 6 | Tam staging kapasitesi. |
| 7 | Overflow ve hata bit 4. |
| 8 | Production composition bağları doğrulanır: SET_RAM instance'ında `"block"`, GET_RAM ve GET_REG instance'larında `"distributed"` style bağlıdır ([RAM style ve fiziksel kaynak](#ram-style-ve-fiziksel-kaynak)). Bu test diğer mod ve style kombinasyonlarının reddedilmesini beklemez. |
| 8a | `G_MAX_LENGTH=65535` sınırında elaboration yapılır; SET child derinliği `65539`'dur. `G_MAX_LENGTH>65535` configuration-negatif koşumunda `safe_child_bank_depth` beklenen `severity failure`'ı ve geçerli bir fallback aralığı üretir. |
| 8b | SET modunda `G_PAYLOAD_FIFO_DEPTH=G_MAX_LENGTH` ile elaboration kabul edilir. `G_PAYLOAD_FIFO_DEPTH<G_MAX_LENGTH` configuration-negatif koşumunda [Generic'ler](#genericler) kuralının beklenen `severity failure`'ı doğru sebeple görülür. GET instance'ları için ret beklenmez. |

### Header ve doğrulama

Geçersiz paket testleri stimulus'u doğrudan FIFO girişine uygular ve production parser sözleşmesini bypass eder.

| Test | Stimulus ve kabul koşulu |
|---|---|
| 9 | Normal GET_RAM ve GET_REG header'ı. |
| 10 | Normal SET_RAM, en küçük ve en büyük payload. |
| 11 | İki modda offset 0–2'de biten kısa header → bit 0. |
| 12 | GET'te offset 3'te `LAST` eksik, paket 5 byte → bit 4; bit 3 oluşmaz. |
| 13 | GET'te fazla byte, paket 8 byte → bit 4; bit 3 oluşmaz. |
| 14 | SET header'ında erken `LAST` → bit 3. |
| 15 | Sıfır size doğrudan enjeksiyonu: GET → yalnız bit 1; SET'te paket offset 3'te `LAST` ile biterse → bit 1 + bit 3. |
| 16 | Yalnız `G_MAX_LENGTH < 65535` için, en büyük değerin üstünde size ve uzunlukla tutarlı stimulus: [GET](#header-yakalama-ve-doğrulama) fiziksel boyu dört byte, [SET](#header-yakalama-ve-doğrulama) boyu `4 + SERVICE_SIZE`. GET → bit 2; staging paketi temiz commit edilir ve header okunur. SET → bit 4; paket bankı aşar ve header okunamaz. `G_MAX_LENGTH=65535` için daha büyük değer 16 bitlik alanda temsil edilemez; test uygulanmaz. |
| 17 | SET payload'ında erken `LAST` → bit 3 + rollback. |
| 18 | SET payload'ında geç `LAST` → bit 3 + rollback + `IN_DROP_REMAINDER`. |
| 19 | Hatadan sonra sıradaki paket korunur. |
| 19a | GET negatif kontrolü: hiçbir stimulus bit 3'ü set etmez. |
| 19b | Yalnız `G_MAX_LENGTH < 65535` için SET'te uzunlukla tutarsız aşırı boy enjeksiyonu: `SERVICE_SIZE > G_MAX_LENGTH` ve fiziksel boy bank içinde. Offset 3'te `LAST='1'` ise → bit 2 + bit 3; paket serbest kalır, `RD_DROP_P` üretilmez. Offset 3'te `LAST='0'` ise → bit 2; yalnız mevcut paket `IN_DROP_REMAINDER` ile atılır. İki alt durumda da rezervasyon, geçici payload, rollback ve metadata push oluşmaz; `IN_WAIT_RESERVATION`'a girilmez. |
| 19c | GET'te `IN_DROP_REMAINDER`'a girilmez. |
| 19d | Production parser sözleşmesine uyan stimulus'ta bit 0–4 sürekli inactive kalır. |
| 19e | SET savunma amaçlı kalan byte atma: karar kenarından sonraki tam çevrimde yalnız `IN_DROP_REMAINDER`, `RD_DROP_P=1` ve `RD_READY=0` olur; çıkış kenarından sonra sıradaki paket korunur. |
| 19f | SET'te erken `LAST`: paket child'daki `LAST` handshake'iyle serbest kalır, rollback yapılır ve doğrudan `IN_HEADER_0`'a geçilir; çevrim sonunda `RD_READY=1`, `RD_DROP_P=0`. SET'te geç `LAST`: rollback, bit 3 ve tam registered drop penceresi oluşur, `RD_READY=0`. |
| 19g | GET ve SET'te `IN_COMMIT_METADATA` bir tam çevrim sürer. Giriş kenarında metadata görünmez; çıkış kenarında tek commit olur. Sonraki paket commit'ten sonra okunur. |

### Rezervasyon ve rollback

| Test | Stimulus ve kabul koşulu |
|---|---|
| 20 | Metadata FIFO doluyken bekleme. |
| 20a | Kapasite baştan uygunken geçerli GET veya SET header'ı: `IN_VALIDATE` kenarında rezervasyon yapılmaz; bir tam `IN_WAIT_RESERVATION` çevrimi gerekir. Rezervasyon en erken, kenar öncesi durumun WAIT olduğu sonraki yükselen kenarda verilir. |
| 20b | GET'te rezervasyon kenarında `IN_COMMIT_METADATA` ve `RD_READY=0` yüklenir. SET'te rezervasyon kenarından sonra `IN_TRANSFER_SET_PAYLOAD` ve `RD_READY=1` olur; ilk payload handshake'i en erken sonraki kenardadır. |
| 21 | Payload kapasitesi yetersizken bekleme. |
| 22 | Aynı clock'ta serbest bırakma ve rezervasyon: aynı kenardaki gerçek serbest bırakma rezervasyon kararında kullanılabilir; korunum sağlanır. |
| 22a | `READY=1` iken registered `VALID=0` ise serbest bırakma sayılmaz; tahmini bitiş veya serbest bırakma erken rezervasyon sağlamaz. |
| 23 | Geçerli kenar öncesi durumlarda alım tarafının yerel olayları bağımsız okuyucu serbest bırakmasıyla aynı kenarda birleşir: WAIT'te `meta_reserve + meta_release`, COMMIT'te `meta_commit + meta_release`, payload hata yolunda `meta_rollback + meta_release`. SET'te karşılık gelen payload serbest bırakma miktarları dahildir. Boş, rezerve ve committed toplamı sabit kalır; alım tarafı olay çiftleri oluşmaz. |
| 23a | `meta_reserve`, `meta_commit` ve `meta_rollback` ikili dışlama assertion'ları geçerli akışta geçer; doğrudan geçersiz olay enjekte eden negatif koşumlar doğru assertion'ı üretir. |
| 23b | `reserve→rollback→reserve` sırasında metadata ayırma ve yazma pointer'ı değişmez. İkinci rezervasyon sonraki commit adresini korur; halkada boşluk oluşmaz. |
| 24 | Geçici payload okuyucuya görünmez. |
| 25 | Erken ve geç uyuşmazlıkta rollback. |
| 26 | Rezervasyon ve geçici payload oluşturmuş SET işlemi rollback yaptığında geçici yazma pointer'ı başlangıç checkpoint'ine döner ve metadata ile payload rezervasyonları geri verilir. |

### Okuyucu

| Test | Stimulus ve kabul koşulu |
|---|---|
| 27 | Metadata tüketilmeden incelenirken stall. |
| 27a | Boş FIFO'da `meta_commit` sonrası `META_VALID=0` bir tam çevrim sürer. Sonraki issue kenarı doğru registered adres ve size ile `META_VALID=1` üretir. |
| 28 | GET metadata tüketimi. |
| 28a | GET'te kenar öncesi committed sayısı `>=2` ise pop kenarında mevcut sonraki kuyruk başı issue edilir; registered metadata boşluk çevrimi olmadan sunulur. |
| 28b | GET'te kenar öncesi committed sayısı `=1` ve aynı kenarda `meta_commit` varsa bypass yapılmaz; issue bir tam geçersiz boşluk çevriminden sonraki kenarda yapılır. |
| 29 | SET metadata handshake kenarında snapshot alınır ve kuyruk başı pop edilir. |
| 29a | SET'in son payload handshake kenarında kuyruktaki mevcut kuyruk başı issue edilir; sonraki çevrimde sunulur. |
| 29b | SET'in son payload handshake kenarında kenar öncesi committed sayısı `0` ve aynı kenarda `meta_commit` varsa registered issue bir tam geçersiz boşluk çevriminden sonra yapılır. |
| 29c | `G_METADATA_DEPTH=1` için boş→commit vakasında ve etkin SET'in son byte'ı ile aynı kenarda commit vakasında aynı adreste aynı kenarda okuma yapılmaz. Korunum nedeniyle `meta_fire+meta_commit` oluşmaz. |
| 29d | Geçerli `meta_commit+meta_issue` sırasında commit adresi kenar öncesi ayırma ve yazma pointer'ından, issue adresi kenar öncesi okuma pointer'ı kuralından gelir. Adresler farklıdır; pointer sonraki değer hesapları bağımsızdır. Metadata portu, çıkarılan RAM'in aynı adreste yazma sırasında okuma modundan bağımsızdır. |
| 29e | `G_METADATA_DEPTH=1`, `3` ve `5` için yazma pointer'ının reset değeri `0`'dır. Ardışık commit adresleri `0..DEPTH-1` olur; son adresten açıkça `0`'a wrap yapılır. Rezervasyon ve rollback kenarlarında pointer sabittir. |
| 30 | Metadata handshake kenarında senkron ilk payload issue'su eski okuma pointer adresini kullanır; pointer sonraki issue adresine ilerler. İlk payload handshake'i en erken sonraki kenardadır. |
| 31 | Etkin SET boyunca metadata valid sıfırdır; sonraki metadata gizlidir. |
| 32 | Keyfi payload stall'u boyunca `o_RD_DATA`, `o_RD_DATA_LAST` ve okuyucu context register'ları değişmez; yeni RAM okuması başlatılmaz. |
| 33 | Son olmayan handshake kenarında eski okuma pointer'ından sonraki byte issue edilir ve pointer açıkça ilerletilir. Ready kesintisiz 1 iken her clock bir byte aktarılır. |
| 34 | Payload `LAST`'ı kalan byte sayacından üretilir: ilk issue'da kuyruk başının `service_size` değerinden, sonraki issue'larda `r_ACTIVE_REMAINING = 2` karşılaştırmasından. `service_size` 1, 2, 3 ve 65535 için `LAST` yalnız son byte'ta `1` olur ve bu dizi rastgele backpressure altında değişmez. Beklenen size, metadata handshake'indeki `o_RD_SERVICE_SIZE` değerinden alınır. |
| 34a | `SERVICE_SIZE=65535` sınırında alım tarafının `count+1` hesabı 17 bit genişletilmiştir. `G_MAX_LENGTH=65535` iken okuyucunun `r_ACTIVE_REMAINING` sayacı (`C_COUNT_W=16`) 65535'ten başlar ve wrap etmeden 1'e iner; 65535'ten sonra wrap kaynaklı yanlış devam, yanlış commit veya erken `LAST` oluşmaz. Aynı sayaç ve `LAST` dizisi kontrolleri `G_MAX_LENGTH` = 1, 2, 511, 512 ve 65535 için tekrarlanır; hiçbirinde wrap veya `LAST` dizisi değişimi oluşmaz. |
| 35 | Son payload handshake'i sahipliği bırakır; sonraki metadata aynı kenarda tüketilmez. |
| 36 | Ardışık metadata ve payload işlemleri. |
| 36a | Önceki işlem farklı `service_size` taşırken sonraki SET'te `service_size=1` ise ilk payload'ın `LAST`'ı metadata handshake kenarında mevcut kuyruk başından üretilir. Eski `r_ACTIVE_REMAINING` değeri veya yeni yüklenen sayaç kullanılmaz. |
| 36b | Son olmayan handshake'ten sonraki issue'nun `LAST` kararı, yeni atanan sayaç okunmadan kenar öncesi `r_ACTIVE_REMAINING = 2` karşılaştırmasından üretilir; sayaç `R-1` olur. |

### Reset, fallback ve rastgele testler

| Test | Stimulus ve kabul koşulu |
|---|---|
| 37 | Her alım durumunda reset. |
| 38 | Geçici payload yazılırken reset. |
| 39 | Okuyucu payload verirken reset. |
| 40 | Geçersiz durum (simülasyon koşumu değildir; incelemeyle doğrulanır): alım durum makinesinin `when others` dalı reset eşdeğeri temizleme uygular; `C_IN_HEADER_0`, READY low ve drop biti low olur, READY child VALID'den bağımsız olarak ilk normal header-start kenarında ([tanım](#child-psb-okuma-kontrol-çevrimleri)) açılır. Fiziksel geçersiz durum kodlaması için taşınabilir hard-SEU garantisi yoktur. |
| 41 | Rastgele valid, ready, uzunluk ve reset ile scoreboard. |
| 42 | Uzun süreli pointer wrap: metadata derinliği `1`, `3` ve `5` için ayırma ve yazma pointer'ı yalnız commit ile ilerler. Reset ve açık wrap koşulları [Okuyucu](#okuyucu) tablosundaki gibidir. SET payload pointer'larının açık `DEPTH-1 -> 0` sarımı, ikinin kuvveti olmayan en az bir payload derinliğinde doğrulanır. |
| 43 | Paylaşılan sayaç, pointer, valid, sahiplik ve hata register'larının tek sahibi vardır; birden fazla sürücü yoktur. |
| 44 | Yeni yazıcı paketinde child `s_STAGING_OVERFLOW_P` oluşurken diğer banktaki alım `s_STAGE_RD` handshake'i kaybolmadan ilerler. PTF bit 4 sonraki kenarda pulse olur. |
| 45 | Child overflow bit 4'ü ile başka bir pakete ait bit 0–3 koşulu aynı kenarda oluşursa ilgili bitlerin tümü birlikte pulse olur. |
| 46 | Alımdaki yapısal rollback veya drop ile Engine'in metadata tüketimi ya da etkin SET payload tüketimi aynı kenarda bağımsız işlenir. |
| 47 | Metadata commit ile önceki işlemin bağımsız okuyucu serbest bırakması aynı kenardaysa commit adresi kenar öncesi ayırma ve yazma pointer'ı, serbest bırakmanın pop adresi kenar öncesi okuma pointer'ıdır. Pointer sonraki değer hesapları bağımsızdır; sayaç ve korunum sağlanır. |
| 48 | Rastgele reserve, commit, rollback, metadata serbest bırakma ve payload serbest bırakma olayları yalnız geçerli kenar öncesi durumlardan üretilir. Alım tarafının yerel reserve, commit ve rollback olayları ikişer ikişer birbirini dışlar; her biri bağımsız okuyucu serbest bırakmasıyla çakıştırılır. [Rezervasyon muhasebesi](#rezervasyon-muhasebesi) korunum invariant'ları her kenarda sağlanır. |
| 49 | Child okuma kontrol tablosundaki bütün tam durum kodları ve geçişler doğrulanır: reset ve fallback `C_IN_HEADER_0`, READY low ve doğrudan drop biti low üretir; READY ilk normal header-start kenarında ([tanım](#child-psb-okuma-kontrol-çevrimleri)) child VALID'den bağımsız açılır ve offset-3 handshake'inden sonra kapanır. Rezervasyon beklenirken ilk SET payload byte'ı tüketilmez; commit ve drop çıkışında sonraki paket erken tüketilmez. |
| 49a | One-hot ve doğrudan bit uygulaması; drop giriş kenarı, tam drop çevrimi, çıkış kenarı, `LAST` ile serbest kalmış paket istisnaları ve sonraki paket için [Giriş koşulları](#giriş-koşulları) ve [Drop çevrimi](#drop-çevrimi) bölümlerindeki izleri üretir. Reset ve kaynak seviyesindeki geçersiz kod fallback'i için [Reset](#reset), [Geçersiz durum](#geçersiz-durum) ve [Alım durum makinesi](#alım-durum-makinesi) bölümlerindeki izleri üretir. Test 19e, 19f, 37 ve 40'ın kapsamı korunur; aynı kenardaki bağımsız metadata ve payload okuyucu olayları bastırılmaz. Durum kodu ve READY, [Child PSB okuma kontrol çevrimleri](#child-psb-okuma-kontrol-çevrimleri) tablosunda belirtilen geçiş kenarlarında güncellenir. |
| 50 | Offset 3'teki `LAST` handshake'te yakalanır. Child portu sonradan değişse de doğrulama `r_HEADER3_LAST`'ı kullanır; reset ve fallback yakalanan değeri temizler. |
| 51 | Child overflow pulse'undan PTF bit 4'e gecikme tam bir clock'tur ve registered'dır; bit 4 combinational bir takma ad değildir. |

### Sentez

| Kaynak veya ölçüt | Kabul koşulu |
|---|---|
| GET generate | Main payload RAM yoktur. |
| Metadata dizisi | Bir yazma portu ve bir senkron registered okuma portu vardır; asenkron kuyruk başı okuması, fall-through ve aynı adreste yazma sırasında okuma bağımlılığı yoktur. |
| Child staging | SET block RAM'e, GET distributed RAM'e eşlenir; bu kabul production composition'daki instance bağları içindir ([RAM style ve fiziksel kaynak](#ram-style-ve-fiziksel-kaynak)). |
| SET main payload RAM | Block RAM'e eşlenir. |
| RAM | Reset yoktur; bir okuma ve bir yazma portlu çıkarım sağlanır. |
| Yapısal sonuç | Latch, birden fazla sürücü ve combinational loop yoktur. |
| Alım durum ve drop eşlemesi | Uygulanan child drop kaynağının sentezdeki yeniden kodlamadan sonra da doğrudan clocked register biti olduğu doğrulanır. Combinational eşitlik çözümü veya ek çıkış register'ı bu koşulu karşılamaz. |
| Alım kontrolü kaynak karşılaştırması | Etkilenen durum, geçiş mantığı, READY ve drop kaynağı birlikte değerlendirilir. Önceki enum kodlaması belirsizdir; bağımsız drop bildiriminin kaldırılması net mantıksal bit veya FF ve LUT tasarrufunu kanıtlamaz. Fiziksel kaynak, güç veya timing iyileşmesi yalnız dış implementation ölçümleriyle raporlanır. |
| Zamanlama | 100 MHz timing closure sağlanır. |
