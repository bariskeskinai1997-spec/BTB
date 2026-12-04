# PACKET_STAGING_BUFFER — RTL Uygulama Sözleşmesi

`PACKET_STAGING_BUFFER`, içeriğini yorumlamadığı bir byte akışını üreten tek bir üretici ile bu akışı tüketen tek bir tüketici arasında en çok iki paketi iki RAM bankında saklar ve tüketiciye yalnız başarıyla tamamlanmış paketleri, tamamlanma sırasıyla verir. Yeni bir paket ancak boş bir bank varken başlayabilir: iki bank da doluysa `o_WR_READY` 0 olur. Paket başladıktan sonra `o_WR_READY`, `i_WR_LAST` işaretli byte kabul edilene veya `i_WR_DROP_P` iptal pulse'u gelene kadar 1 kalır. `i_WR_LAST` ile ve bank kapasitesi aşılmadan biten paket commit edilir, yani okunmak üzere iki kayıtlık sıralı bir kuyruğa alınır. Kapasiteyi aşan pakette `o_WR_OVERFLOW_ERROR_P` bir clock'luk pulse üretir; paketin kalan byte'ları `LAST`'e kadar alınıp atılır ve paket okuma tarafında hiç görünmez. Okuma tarafı kuyruğun başındaki paketi `o_RD_VALID` ve `i_RD_READY` handshake'iyle, sıradaki byte'ı RAM'den önceden okuyup tutan bir byte'lık register katmanı üzerinden `o_RD_DATA` ve `o_RD_LAST` olarak verir; tüketici `i_RD_DROP_P` ile paketin kalanını okumadan atabilir. Modül tek clock domain'inde (`i_CLK`, senkron active-low `i_RST_N`) çalışır ve paket içeriğini, uzunluk alanlarını, CRC'yi veya tekrar denetimini yorumlamaz.

## Amaç ve sistem konumu

Aynı RTL, farklı üretici ve tüketici çiftleri için bağımsız instance'larda kullanılır. Her instance'ın iki bankı, commit kuyruğu, sayaçları ve prefetch register'ları ayrıdır. Prefetch register'ları, sıradaki byte'ı RAM'den önceden okuyup tutan okuma çıkışı register'larıdır. Instance sayısını, yerleşimini, bank derinliklerini ve RAM style bağlamalarını üst bileşim belirler; bu bağlamalar çekirdek davranışını değiştirmez. Komşu modüller yalnız entity portlarını görür.

| Sınır | Sözleşme |
|---|---|
| Çekirdeğin anladığı bilgiler | Byte, paket sonu (`LAST`), yazma tarafındaki iptal ve okuma tarafındaki atma. |
| Yorumlanmayan bilgiler | Sekiz bitlik byte'ın paket içindeki konumu ve anlamı, alan adı, endian sırası, paket türü, beyan edilmiş uzunluk, checksum, `TYPE`, `INTERNAL_ADDR`, `SERVICE_SIZE`, `DUPLICATE_KEY`, CRC, transaction sınıfı, `windowed_mode` ve diğer içerik anlamları. |
| Sağlanmayan işlevler | Descriptor veya metadata record'u, transaction türü çözümleme, paket formatı veya uzunluk alanı doğrulaması, CRC ve tekrar denetimi, `windowed_mode` saklama, timeout, yeniden deneme ve CDC. |
| Dışarı açılmayan bilgiler ve portlar | Bank numarası, pointer, paket sayısı, bank serbest bırakma bilgisi ve `FATAL`. |
| Tüketici sorumluluğu | Okuma tarafında atmanın nedeni, sonraki kurtarma kararı ve paket içeriğinin anlamı. |
| Üst bileşim sorumluluğu | İçerik doğruluğu ve üretimde kullanılan instance'ların bank derinlikleri. |

Bank derinliği yalnız fiziksel üst sınırdır. Anlamsal doğrulama [İçerik doğrulama sınırı](#içerik-doğrulama-sınırı) kurallarına uyar.

PSB'ye yeni port, metadata alanı, paket formatı yorumu veya bank görünürlüğü eklemek mimari değişikliktir; yeniden gözden geçirme ve onay gerektirir.

## Yapılandırma ve entity arayüzü

Bağlamalar [ortak package sözleşmesine](ortak_rtl_package_sozlesmesi.md) ve [üst düzey entegrasyona](communication.md) uyar. RTL yalnız `std_logic_1164`, `numeric_std` ve dosya içindeki saf yardımcı fonksiyonları kullanır; `COMM_PKG` veya transaction'a özgü bir package'a bağımlı değildir.

| Özellik | Değer |
|---|---|
| Entity | `PACKET_STAGING_BUFFER` |
| RTL dosyası | `packet_staging_buffer.vhd` |
| RTL standardı | VHDL-2002 |
| Testbench standardı | VHDL-2008 |
| Clock domain | Tek clock domain |

| Generic | Sözleşme |
|---|---|
| `G_BANK_DEPTH_BYTES` | Pozitif bank kapasitesi (byte); en fazla `integer'high / 2`. Üreticinin en büyük fiziksel paket boyu bu kapasiteye sığmalıdır. |
| `G_RAM_STYLE` | Varsayılan `"auto"`. Yalnız `"auto"`, `"block"` ve `"distributed"` kabul edilir; başka bir değeri statik elaboration assertion'ı reddeder. |

| Port | Yön / genişlik | Görev |
|---|---|---|
| `i_CLK` | in / `std_logic` | Clock. |
| `i_RST_N` | in / `std_logic` | Senkron, active-low reset. |
| `i_WR_VALID` | in / `std_logic` | Üreticinin sunduğu byte'ın geçerliliği. |
| `o_WR_READY` | out / `std_logic` | Registered yazma kabul durumu. |
| `i_WR_DATA` | in / 8 bit | Yazılacak byte. |
| `i_WR_LAST` | in / `std_logic` | Kabul edilen byte'ın paketin son byte'ı olduğunu gösterir. |
| `i_WR_DROP_P` | in / `std_logic` | Aktif ve commit edilmemiş yazma paketini iptal eden bir clock'luk komut. |
| `o_WR_OVERFLOW_ERROR_P` | out / `std_logic` | İlk fiziksel taşma tespitinde bir clock'luk registered pulse. |
| `o_RD_VALID` | out / `std_logic` | Okunan byte'ın geçerliliği. |
| `i_RD_READY` | in / `std_logic` | Tüketicinin byte kabulü. |
| `o_RD_DATA` | out / 8 bit | Okunan byte. |
| `o_RD_LAST` | out / `std_logic` | Okunan byte'ın paketin son byte'ı olduğunu gösterir. |
| `i_RD_DROP_P` | in / `std_logic` | Kuyruk başındaki paketin kalanını tüketmeden atan komut. |

```vhdl
entity PACKET_STAGING_BUFFER is
    generic (
        G_BANK_DEPTH_BYTES : positive;
        G_RAM_STYLE        : string := "auto"
    );
    port (
        i_CLK : in std_logic;
        i_RST_N : in std_logic;

        i_WR_VALID  : in  std_logic;
        o_WR_READY  : out std_logic;
        i_WR_DATA   : in  std_logic_vector(7 downto 0);
        i_WR_LAST   : in  std_logic;
        i_WR_DROP_P : in  std_logic;

        o_WR_OVERFLOW_ERROR_P : out std_logic;

        o_RD_VALID  : out std_logic;
        i_RD_READY  : in  std_logic;
        o_RD_DATA   : out std_logic_vector(7 downto 0);
        o_RD_LAST   : out std_logic;
        i_RD_DROP_P : in  std_logic
    );
end entity PACKET_STAGING_BUFFER;
```

Toplam mantıksal RAM derinliğinin range ifadesinde korunmasız `2 * G_BANK_DEPTH_BYTES` kullanılmaz; yerine dosya içindeki saf yardımcı fonksiyon kullanılır:

```vhdl
function safe_times_2(value : positive) return positive is
begin
    if value > integer'high / 2 then
        assert false
            report "PACKET_STAGING_BUFFER total-depth multiplication overflow"
            severity failure;
        return 1;
    else
        return value * 2;
    end if;
end function;

constant C_TOTAL_DEPTH_BYTES : positive :=
    safe_times_2(G_BANK_DEPTH_BYTES);
```

Geçerli generic aralığı:

```text
1 <= G_BANK_DEPTH_BYTES <= integer'high / 2
```

Üst bileşim geçerli generic değerlerini sağlamalıdır. Geçersiz yapılandırma, array range'i oluşturulmadan kontrollü `severity failure` üretir.

`G_RAM_STYLE`, `r_DATA_RAM` signal'ına `ram_style` attribute'u olarak bağlanır:

```vhdl
attribute ram_style : string;
attribute ram_style of r_DATA_RAM : signal is G_RAM_STYLE;
```

VHDL-2002 RTL'de `out` portlar process içinde geri okunmaz: handshake iç kontrol register'ları üzerinden uygulanır ve çıkışlar bu register'lardan atanır. Çıkış atamaları ve handshake olayları:

```text
o_WR_READY <= r_WR_READY
o_RD_VALID  <= r_RD_VALID
o_RD_LAST   <= r_RD_LAST

wr_fire      = i_WR_VALID and r_WR_READY
rd_fire      = r_RD_VALID and i_RD_READY
rd_last_fire = rd_fire and r_RD_LAST
```

`wr_fire` ve `rd_fire` ham VALID∧READY koşullarıdır. Aynı taraftaki DROP çevriminde (yazmada `i_WR_DROP_P='1'`, okumada `i_RD_DROP_P='1'`) bu koşulun bank, sahiplik, offset, uzunluk, kuyruk ve okuma başlatma etkileri mevcut öncelik zincirleri gereği uygulanmaz: yazmada WR_DROP normal kabul edilmiş byte'tan ([Öncelik ve `r_WR_READY`](#öncelik-ve-r_wr_ready)), okumada RD_DROP `RD_LAST` ve son olmayan handshake'ten ([Öncelik ve paket sonu](#öncelik-ve-paket-sonu)) önceliklidir. Bu çevrimler normal protokol dışıdır; normal protokolde yazma iptal çevriminde `i_WR_VALID='0'` ve `i_WR_LAST='0'`, okuma atma çevriminde `i_RD_READY='0'` olur. Karşı taraftaki yasal fire'ın etkisi sürer ([Eşzamanlı yazma ve okuma olayları](#eşzamanlı-yazma-ve-okuma-olayları)).

## RAM ve bank adresleme

| Özellik | Değer |
|---|---|
| Bellek | Tek mantıksal simple-dual-port `r_DATA_RAM` |
| Veri genişliği | 8 bit; byte'ın yanında `LAST` saklanmaz. |
| Toplam derinlik | `C_TOTAL_DEPTH_BYTES = safe_times_2(G_BANK_DEPTH_BYTES)` |
| Portlar | Bir yazma portu ve bir senkron okuma portu |
| Aynı clock'ta izin verilen erişim | Bir yazma ve bir okuma |

| Bank | Fiziksel mantıksal aralık | Paketin bank içindeki yerel offset'i |
|---|---|---|
| Bank 0 | `0 .. G_BANK_DEPTH_BYTES-1` | `0 .. length-1` |
| Bank 1 | `G_BANK_DEPTH_BYTES .. C_TOTAL_DEPTH_BYTES-1` | `0 .. length-1` |

```text
bank 0 -> physical_address = local_offset
bank 1 -> physical_address = G_BANK_DEPTH_BYTES + local_offset
```

Adres üretimi açık iki dallı bir seçim kullanır: bank biti sabit bir taban adres seçer ve generic çarpımı (`issue_bank * G_BANK_DEPTH_BYTES` gibi) çalışma anındaki adres yoluna taşınmaz. Banklar ayrı RAM signal'ları olarak kodlanmaz. Vivado, kapasiteye ve hedef primitive kurallarına göre mantıksal RAM'i birden fazla fiziksel primitive'e bölebilir.

## Bank durum modeli

```vhdl
type t_bank_state is (
    BANK_FREE,
    BANK_FILLING,
    BANK_COMMITTED,
    BANK_READING
);
```

| Mevcut durum | Olay | Sonraki durum |
|---|---|---|
| `BANK_FREE` | İlk kabul edilmiş byte, `LAST=0` | `BANK_FILLING` |
| `BANK_FREE` | İlk kabul edilmiş byte, `LAST=1` | `BANK_COMMITTED` |
| `BANK_FILLING` | Son olmayan kabul edilmiş byte | `BANK_FILLING` |
| `BANK_FILLING` | Kabul edilmiş `LAST`, `r_WR_OVERFLOW_SEEN=0` | `BANK_COMMITTED` |
| `BANK_FILLING` | Kabul edilmiş `LAST`, `r_WR_OVERFLOW_SEEN=1` | `BANK_FREE`; taşmalı paket `LAST` ile iptal edilir, kuyruğa push edilmez |
| `BANK_FILLING` | `WR_DROP_P` | `BANK_FREE` |
| `BANK_COMMITTED` | İlk okuma handshake'i, byte son değil | `BANK_READING` |
| `BANK_COMMITTED` | Tek byte'lık paketin, yani son byte'ın okuma handshake'i | `BANK_FREE` |
| `BANK_COMMITTED` | `RD_DROP_P` | `BANK_FREE` |
| `BANK_READING` | Son olmayan byte'ın okuma handshake'i | `BANK_READING` |
| `BANK_READING` | Son byte'ın okuma handshake'i | `BANK_FREE` |
| `BANK_READING` | `RD_DROP_P` | `BANK_FREE` |

## Yazma yolu

| Koşul | Davranış |
|---|---|
| Aktif yazma paketi yokken ilk `wr_fire` | Paketi başlatır ve byte'ı offset `0`'a yazar. |
| `wr_fire='1'` | `i_WR_DATA` ve `i_WR_LAST` tüketilir; `wr_fire='0'` olan çevrimlerde tüketilmez. |
| Paket içinde `VALID` boşluğu | Yasaldır. |
| İlk byte'ta `LAST='1'` | Yasal, tek byte'lık pakettir. |
| İlk byte'ın kabulünden `LAST` işaretli byte'ın handshake'ine veya `i_WR_DROP_P` olayına kadar | `o_WR_READY='1'` kalır. |
| Aktif yazma paketi yokken iki bank da dolu | `o_WR_READY='0'` olur. |
| `i_WR_VALID='1' and o_WR_READY='0' and i_WR_DROP_P='0'` | Üretici `i_WR_VALID`, `i_WR_DATA` ve `i_WR_LAST` değerlerini kararlı tutar. |

Transaction ve metadata commit'i üst katmanın ayrı bir olayıdır.

### Yazma sahipliği ve sayaçlar

Aynı anda en çok bir aktif yazma paketi bulunur. İlk byte handshake'inde seçilen bank, paketi bitiren terminal olaya kadar bu pakete kilitlenir; terminal olay, `LAST` işaretli byte'ın kabulü ya da `i_WR_DROP_P` iptalidir. Okuma tarafı aynı clock'ta diğer bankı okuyabilir.

| Register veya bilgi | Anlam |
|---|---|
| `r_WR_BANK` | Aktif yazma paketinin bankı. |
| `r_WR_OFFSET` | Sıradaki kabul edilecek byte'ın bank içindeki yerel yazma offset'i; yeni bir bankta sıfırdan başlar. |
| `bank_length` | Her bankta kabul edilmiş paket byte'larının toplam sayısı. Payload'daki anlamsal uzunluk alanı bunun yerine kullanılmaz. |
| `C_COUNT_WIDTH` | Kapasiteden türetilen sayaç genişliği. |

```text
C_COUNT_WIDTH = clog2(G_BANK_DEPTH_BYTES + 1)
```

Dosya içindeki saf `clog2` en az `1` döndürür. Sayaç genişliği `8` veya `16` bite sabitlenmez: örneğin üst modülün bank derinliği `7 + 65535` ise toplam byte sayısı için genişlik `17` bittir.

### Hedef bank ve offset seçimi

Hedef bank ve mevcut yerel offset, kenar öncesi durumdan türetilir; iki bank da `BANK_FREE` ise Bank 0 seçilir:

```text
writer active  -> wr_target_bank = r_WR_BANK, wr_current_offset = r_WR_OFFSET
writer inactive and bank 0 FREE -> wr_target_bank = 0, wr_current_offset = 0
writer inactive and bank 0 not FREE, bank 1 FREE -> wr_target_bank = 1, wr_current_offset = 0

wr_accepted_count = wr_current_offset + 1
```

İlk kabul edilmiş byte'ın RAM yazma adresi, bank durum geçişi, yazma sahipliği, kabul edilmiş byte sayısı ve uzunluk hesabı ve tek byte'lık paketin kuyruk kaydı aynı `wr_target_bank` ve `wr_current_offset` değerlerini kullanır.

Aynı kenarda yeni değer atanan `r_WR_BANK` veya `r_WR_OFFSET` geri okunmaz; ilk byte eski veya geçersiz yazma bilgisinin gösterdiği yere yazılmaz. Önce `r_WR_OFFSET <= r_WR_OFFSET + 1` atayıp ardından uzunluk için eski mi yeni mi olduğu belirsiz offset'i okumak yasaktır.

### Uzunluk ve offset ilerlemesi

Başarılı `WR_LAST` handshake'inde mevcut byte aynı kenarda uzunluğa katılır:

```text
wr_accepted_count = wr_current_offset + 1
bank_length(wr_target_bank) <= wr_accepted_count
```

İlk byte'ta biten pakette uzunluk `1`, kapasiteyi tam dolduran pakette `G_BANK_DEPTH_BYTES` olur. Son olmayan bir byte bankın son slotunda (bank içindeki son byte konumunda) değilse sonraki offset `wr_current_offset+1` olur. Son slotta `LAST=0` ise offset ilerlemez ve [Taşma](#taşma) yoluna girilir.

### Öncelik ve `r_WR_READY`

Yazma tarafında öncelik sırası:

```text
reset / module-wide fallback
> WR_DROP
> overflow paketinin terminal abort'u
> `r_WR_OVERFLOW_SEEN=0` koşullu başarılı WR_LAST staging-packet commit
> normal accepted byte
> hold
```

`r_WR_READY` yalnız clock kenarında, birleşik sonraki durum sonucundan yüklenir. Reset veya fallback (geçersiz bir duruma düşüldüğünde uygulanan, reset eşdeğeri yerel temizleme) yokken sonraki durumda aktif yazma paketi varsa `1` olur. Aktif yazma paketi yoksa sonraki durumdaki banklardan en az biri `BANK_FREE` ise `1`, değilse `0` olur.

Aynı kenarda serbest bırakılan bank bu sonraki değer hesabına girebilir; ancak `wr_fire` yalnız kenar öncesi `r_WR_READY` ile hesaplandığı için serbest bırakma o kenarda yeni paket handshake'i oluşturmaz. Serbest kalacağı öngörülen bank için combinational ready üretilmez; bank en erken bir sonraki clock kenarında yeni pakete atanabilir.

### Üretici sınırı ve başlangıç kabulü

Üretici sınırı:

```text
WR_VALID / WR_READY / WR_DATA / WR_LAST / WR_DROP_P
```

Üretici, ilk `wr_fire`'dan önce bilinebilen kendi başlangıç kabul koşullarını (admission) tamamlamalıdır; tamponun boş bank denetimi ayrıca `o_WR_READY` ile yapılır. Bütün byte'lara veya kaynak yürütme sonucuna bağlı CRC ve bütünlük kararının başlangıçta tamamlanması gerekmez: son olmayan byte'lar doldurulan banka yazılabilir ve tüketiciye görünmez.

Üretici kalan bütünlük kararını, başarılı `LAST` byte'ını sunmadan önce tamamlamalıdır. Karar ret ise paketi [Yazma tarafında paket iptali](#yazma-tarafında-paket-iptali) kurallarıyla iptal eder. Karar kesinleşene kadar `LAST` byte'ını kendi içinde tutabilir.

İlk byte kabul edilmeden reddedilen aday paket yazma sahipliği oluşturmaz ve üretici arayüzü boşta kalır:

```text
i_WR_VALID  = 0
i_WR_LAST   = 0
i_WR_DROP_P = 0
```

## Yazma tarafında paket iptali

`i_WR_DROP_P`, yazılmakta olan paketi iptal eder. Pulse yalnız örneklendiği çevrimdeki aktif yazma paketine uygulanır ve sonraki pakete taşınmaz. İptal nedeni ve üreticinin sonraki kurtarma davranışı çekirdeğin sorumluluğu dışındadır.

| Durum | Etki |
|---|---|
| Aktif, commit edilmemiş paket var | Paket iptal edilir ve commit kuyruğuna girmez. Bank `BANK_FREE` olur, `r_WR_OVERFLOW_SEEN` temizlenir; sonraki paket yerel offset `0`'dan başlar. |
| Aktif yazma paketi yok | Pulse yok sayılır: bank durumları, yazma pointer'ı, paket uzunluğu, commit kuyruğu ve sayaçları değişmez, yazma sahipliği geçersiz kalır. Simulation assertion'ı `severity failure` üretir. |

İlk `wr_fire`'dan sonra paketi commit ettirmekten vazgeçen üretici bir clock'luk `i_WR_DROP_P` üretir. Normal iptal çevriminde girişler şöyledir:

```text
i_WR_DROP_P = 1
i_WR_VALID  = 0
i_WR_LAST   = 0
```

`i_WR_DROP_P='1'` ile `i_WR_VALID='1'` aynı çevrimde gelirse yalnız yazma tarafındaki `wr_fire` [bastırılır](#yapılandırma-ve-entity-arayüzü): ham `wr_fire` koşulunun yazma tarafı etkileri WR_DROP önceliğiyle uygulanmaz; diğer banktaki yasal `rd_fire` ve okuma başlatma (`rd_issue`) sürer.

## Taşma

1. Son fiziksel slot `LAST='1'` ile kabul edilirse paket geçerlidir ve commit edilir.
2. Son slot `LAST='0'` ile kabul edilirse ilk taşma oluşur, çünkü bu byte paketin banktan uzun olacağını gösterir. `o_WR_OVERFLOW_ERROR_P` yalnız bu tespit çevriminde bir clock'luk pulse olur.
3. `o_WR_READY='1'` kalır. Sonraki byte'lar tüketilir, ancak RAM'e yazılmaz ve pointer başa sarmaz.
4. Ardından kabul edilen `LAST` byte'ı atma dönemini bitirir: paket iptal edilir, bank `BANK_FREE` olur ve paket okuma tarafında görünmez.

| Register | Yaşam döngüsü |
|---|---|
| `r_WR_OVERFLOW_SEEN` | Yalnız son slotta son olmayan bir byte kabul edildiğinde set edilir. Reset veya fallback, yeni paket için bank atanması, aktif paketin `WR_DROP_P` ile iptali, taşmalı paketin `LAST` ile iptali ve başarılı commit onu temizler. Önceki paketin taşma durumu sonraki pakete taşınmaz. |

### Tanı sınırı

Taşma pulse'u çekirdeğin tek donanım tanı çıkışıdır; diğer protokol ihlalleri simulation assertion'ı ve güvenli fallback ile ele alınır.

Her instance'ın pulse'u ayrı bir olay hattıyla entegrasyon katmanına çıkarılmalıdır. Pulse'u registered bir tanı çıkışına aktaran parent, eklenen gecikmeyi ve olayın kimliğini tanımlamalıdır. Aynı fiziksel taşma ikinci bir üretici tarafından yeniden üretilmemelidir. Olayın tam bit indeksi ile sonraki katmanlardaki sayma, saklama ve temizleme politikası PSB'nin dışındadır.

## Commit kuyruğu

İki kayıtlık dairesel bank numarası kuyruğu, commit sırasını katı biçimde korur; bank numarası veya paket uzunluğu sırayı değiştirmez.

| Kuyruk alanı | Genişlik / aralık |
|---|---|
| Bank numarası kayıtları | İki adet 1 bitlik kayıt |
| Kuyruk başı işaretçisi | 1 bit |
| Kuyruk sonu işaretçisi | 1 bit |
| Sayaç | 2 bit, `0..2` |

Kuyruğa yalnız başarılı commit push edilir; iptal edilen veya taşmalı paket push edilmez. Pop yalnız `rd_last_fire` veya `i_RD_DROP_P` ile yapılır. Kuyruk başı, okunan paket boyunca değişmez ve atlanamaz. Bir bank yalnız `BANK_COMMITTED` veya `BANK_READING` durumundayken kuyrukta bulunur ve kuyrukta tam bir kez bulunur.

Aynı clock'ta farklı banklara ait push ve pop desteklenir:

| Push | Pop | Kuyruk sayacı |
|---:|---:|---|
| 0 | 0 | Değişmez |
| 1 | 0 | `+1` |
| 0 | 1 | `-1` |
| 1 | 1 | Değişmez |

## Okuma yolu

Tüketici sınırı:

```text
RD_VALID / RD_READY / RD_DATA / RD_LAST / RD_DROP_P
```

Kuyruk boş değilse en eski başarılı paket okumaya hazırlanır. Kabul edilmiş byte'lar ve `LAST` işareti, commit sonrasında değiştirilmeden ve üreticinin yazdığı sırayla tüketiciye çıkar. Tüketici bank seçmeden `VALID`, `READY`, `DATA` ve `LAST` sinyallerini kullanır ve her byte'ta `READY='0'` yapabilir. Normal tamamlanma yalnız `rd_last_fire` ile olur.

### Holding ve prefetch katmanı

Okuma çıkışında bir byte'lık registered holding katmanı bulunur: sıradaki byte'ı tüketici istemeden RAM'den önceden okur (prefetch) ve tüketici alana kadar tutar.

```vhdl
signal r_RD_VALID  : std_logic;
signal r_RD_DATA   : std_logic_vector(7 downto 0);
signal r_RD_LAST   : std_logic;
signal r_RD_BANK   : natural range 0 to 1;
signal r_RD_OFFSET : natural range 0 to G_BANK_DEPTH_BYTES-1;
```

| Register | Görev |
|---|---|
| `r_RD_VALID` | Tutulan byte'ın geçerliliği. |
| `r_RD_DATA` | Okuması başlatılmış byte; `P_RAM` içindeki resetsiz register. |
| `r_RD_LAST` | Bu byte'ın paketin son byte'ı olduğunu gösterir. |
| `r_RD_BANK` | Bu byte'ın bankı. |
| `r_RD_OFFSET` | Bu byte'ın bank içindeki yerel offset'i. |

```text
o_RD_VALID = r_RD_VALID
o_RD_LAST  = r_RD_LAST
```

### Senkron okuma başlatma

Okuma başlatma (`rd_issue`), RAM'den bir byte okumasının başlatılmasıdır. Olaylar kenar öncesi durumdan ve girişlerden türetilir:

```text
rd_fire       = r_RD_VALID and i_RD_READY
rd_last_fire  = rd_fire and r_RD_LAST

rd_first_issue =
    (r_RD_VALID = 0)
    and (pre-edge queue_count /= 0)
    and (i_RD_DROP_P = 0)

rd_next_issue =
    rd_fire
    and (r_RD_LAST = 0)
    and (i_RD_DROP_P = 0)

rd_issue = rd_first_issue or rd_next_issue
```

| Başlatma koşulu | Adres veya işlem |
|---|---|
| `rd_first_issue` | Kenar öncesi commit kuyruğunun başındaki bank, yerel offset `0`. |
| `rd_next_issue` | Mevcut `r_RD_BANK`, `r_RD_OFFSET + 1`. |
| `rd_issue=0` | RAM okuma enable'ı verilmez; okunan veri register'ı değişmez. |

`rd_first_issue` ve `rd_next_issue` aynı kenarda aktif olamaz. `P_RAM`, `rd_issue` olan kenarda senkron okuma yapar; adres, bank bitinin seçtiği sabit taban adresle oluşturulur:

```text
issue_bank = 0 -> issue_physical_address = issue_offset
issue_bank = 1 -> issue_physical_address = G_BANK_DEPTH_BYTES + issue_offset

r_RD_DATA <= r_DATA_RAM(issue_physical_address)
```

Aynı kenarda `P_CONTROL` şu atamaları yapar:

| Register | Atama |
|---|---|
| `r_RD_VALID` | `1` yapılır; son olmayan byte'larla süren akışta `1` tutulur. |
| `r_RD_BANK` | `issue_bank` |
| `r_RD_OFFSET` | `issue_offset` |
| `r_RD_LAST` | Yalnız `issue_offset = bank_length(issue_bank) - 1` ise `1`. |

Son byte karşılaştırması:

```text
o_RD_LAST = r_RD_LAST
r_RD_LAST = 1 when issue_offset = bank_length(issue_bank) - 1   (yalnız issue kenarında yüklenir)
```

Kenardan sonra `r_RD_DATA`, `r_RD_LAST` ve `r_RD_VALID` aynı byte'a aittir.

### Öncelik ve paket sonu

Okuma tarafında öncelik sırası:

```text
reset / module-wide fallback
> RD_DROP
> RD_LAST handshake
> non-last read handshake + next-byte issue
> boş holding + nonempty pre-edge queue first-byte issue
> hold
```

`rd_last_fire` olduğunda bank `BANK_FREE` yapılır, kuyruk başı pop edilir ve `r_RD_VALID` sıfırlanır; aynı kenarda sonraki paketin ilk byte okuması başlatılmaz.

### Çevrim davranışı

| Durum | Çevrim davranışı |
|---|---|
| Commit öncesi kuyruk boş | Commit kenarında okuma başlatılmaz, çünkü kuyruk ve bank durumu güncellemesi kenardan sonra görünür. İlk okuma bir sonraki yükselen clock kenarında başlatılır ve `o_RD_VALID` o kenardan sonra `1` olur; commit ile ilk valid arasında tam bir clock vardır. |
| Paket içinde son olmayan byte'ta `rd_fire` | Sonraki byte'ın okuması aynı kenarda başlatılır ve kenardan sonra valid olur. `i_RD_READY='1'` kesintisiz tutulursa throughput bir byte/clock'tur. |
| `r_RD_VALID='1' and i_RD_READY='0' and i_RD_DROP_P='0'` | Okuma başlatılmaz. `r_RD_VALID`, `r_RD_DATA`, `r_RD_LAST`, `r_RD_BANK`, `r_RD_OFFSET` ve dış karşılıkları `o_RD_VALID`, `o_RD_DATA`, `o_RD_LAST` kararlı kalır. |
| Son byte'ın normal handshake'inden sonra | Sonraki tam çevrimde `o_RD_VALID='0'` olur. Yeni kuyruk başının ilk byte okuması bir sonraki yükselen clock kenarında başlatılır; böylece paketler arasında bir clock'luk geçersiz boşluk oluşur. |

## Okuma tarafında paket atma

Tüketici, `i_RD_DROP_P` ile kuyruk başındaki commit edilmiş paketin kalanını son byte'ı tüketmeden atar. Normal işletimde tüketici bu pulse'u yalnız elinde paket varken üretir.

| Durum | Etki |
|---|---|
| Kuyrukta `BANK_COMMITTED` veya `BANK_READING` durumunda paket var | `i_RD_READY` aktif olsa da normal okuma handshake'i ve bütün okuma başlatma olayları [bastırılır](#yapılandırma-ve-entity-arayüzü): ham `rd_fire` koşulunun pop, bank ve okuma başlatma etkileri RD_DROP önceliğiyle uygulanmaz; normal protokolde bu çevrimde `i_RD_READY='0'` olmalıdır. Kuyruk başındaki bank `BANK_FREE` yapılır, kuyruk başı kaydı pop edilir ve `r_RD_VALID` sıfırlanır; sonraki paket yeni kuyruk başı olarak seçilebilir olur. Diğer banktaki yasal `wr_fire` sürer. |
| Kuyrukta böyle bir paket yok | Pulse yok sayılır: bank durumları ve kuyruk sayacı değişmez, okuma başlatılmaz ve pulse sonraki pakete veya commit'e taşınmaz. Simulation assertion'ı `severity failure` üretir. |

`i_RD_DROP_P`, stall sırasında okuma çıkışlarını kararlı tutma kuralından önceliklidir: pulse varsa bu kararlılık kuralı uygulanmaz. Atmadan sonraki tam çevrimde `o_RD_VALID='0'` olur ve yeni kuyruk başının ilk byte okuması bir sonraki yükselen clock kenarında başlatılır; böylece bir clock'luk geçersiz boşluk oluşur.

## Eşzamanlı yazma ve okuma olayları

Modül genelinde öncelikli olan yalnız senkron reset ve geçersiz durum fallback'idir. Diğer durumlarda yazma ve okuma aynı yükselen clock kenarında bağımsız değerlendirilir; bir tarafın handshake'ini diğer tarafın olayıyla bastıran global `elsif` zinciri yasaktır.

| Olay veya koşul | Davranış |
|---|---|
| `WR_DROP` ile `rd_fire`, `RD_DROP` ile `wr_fire` veya aynı kenarda iki taraftaki iptal ve atma | Her olay kendi bankına ve kendi sahiplik bilgisine uygulanır. |
| Aktif yazma paketi | Bankı kuyrukta değildir; bu yüzden yazma ve okuma bankları yapısal olarak farklıdır. |
| Aynı kenardaki güncellemeler | Bank durumu, sahiplik, pointer, uzunluk ve kuyruk için tek birleşik sonraki değer üretilir; bağımsız güncellemeler birbirini ezmez. |
| Aynı bankın serbest bırakılması ve yeniden atanması | Aynı kenarda desteklenmez; aynı çevrimde öngörülü yeniden kullanım yoktur. |

## İçerik doğrulama sınırı

Taşma olmadan `1 .. G_BANK_DEPTH_BYTES` uzunluğunda olan ve kabul edilmiş `LAST` ile biten her paket, içerikten ve anlamsal uzunluk beklentisinden bağımsız olarak commit edilir. Bu yüzden üretici ve tüketici protokolüne göre eksik, fazla alanlı, yanlış sıralı veya başka biçimde bozuk içerik tanı üretilmeden commit edilebilir. Kapasiteden türetilen uzunluk sayaçları en küçük veya tam uzunluğu doğrulamaz.

En küçük ve tam uzunluk, alan ve içerik doğrulaması üreticinin başlangıç kabul koşullarına, üreticinin `LAST` öncesi bütünlük kararına veya commit edilmiş paketi yorumlayan tüketiciye aittir. Çekirdek komşu modüllere özgü hata kodu, yönlendirme veya kurtarma durumu üretmez.

## RTL process yapısı ve kaynak sahipliği

Sentezlenebilir RTL'de `variable` ve `shared variable` kullanılmaz. Tasarımda iki clocked process bulunur:

| Process | Reset ve kaynak sahipliği |
|---|---|
| `P_CONTROL` | Senkron active-low resetlidir. Şu kaynakların tek sahibidir: bank durumları, `r_WR_READY`, yazma ve okuma sahipliği, yazma ve okuma offset'i ile uzunluk sayaçları, commit kuyruğunun baş, kuyruk sonu ve sayaç değerleri ile kayıt register'ları, `r_RD_VALID`, `r_RD_LAST`, `r_RD_BANK`, `r_RD_OFFSET`, taşma durumu ve tanı pulse'u, geçersiz durum fallback kontrolü. |
| `P_RAM` | Resetlenmez. Tek `r_DATA_RAM` signal'ının yazma portunun ve `r_RD_DATA` register'ının tek sahibidir. Senkron okuma verisini `rd_issue`'nun aktif olduğu clock kenarında register'a alır; `rd_issue=0` iken değeri tutar. |

`rd_first_issue`, `rd_next_issue`, `rd_issue` ile okuma başlatılan bank ve offset, kenar öncesi register ve giriş değerlerinden concurrent, saf olay ifadeleriyle türetilir; bu ifadeler kontrol register'larını sürmez.

Ayrı bir sentezlenebilir combinational sonraki durum process'i, combinational durum zincirleme ve üçüncü bir clocked kontrol sahibi kullanılmaz. Modüle mode register'ı eklenmez. Türetilen sayaç ve adres aralıkları elaboration sırasında yasal olmalıdır.

## Modül geneli reset ve fallback

```vhdl
if rising_edge(i_CLK) then
    if i_RST_N = '0' then
        -- control reset
    else
        -- normal operation
    end if;
end if;
```

| Kontrol alanı | Reset değeri |
|---|---|
| `r_WR_READY`, dolayısıyla `o_WR_READY` | `0` |
| İki bankın durumu | `BANK_FREE` |
| Bank uzunlukları ve yerel offset'ler | `0` |
| Yazma ve okuma sahipliği | Geçersiz |
| Taşma durumu ve pulse | `0` |
| Commit kuyruğu | Boş |
| Kuyruk başı ve kuyruk sonu işaretçileri, sayaç | `0` |
| Holding (prefetch) valid | `0` |
| Okuma çıkışı valid ve last | `0` |
| `o_RD_DATA`, valid değilken | `0` |

Reset sonrasındaki ilk normal kontrol clock'unda aktif yazma paketi yoksa ve en az bir bank `BANK_FREE` ise `r_WR_READY` `1` yapılır. Ham `i_RST_N` çıkışları combinational olarak etkilemez.

RAM resetlenmez: reset, atma, iptal veya bank serbest bırakma yalnız ilgili valid, durum ve sayaç bilgisini temizler, RAM içeriğini silmez. `P_RAM` register'ı `r_RD_DATA` da fiziksel reset gerektirmez, çünkü dış port registered valid ile maskelenir:

```vhdl
o_RD_DATA <= r_RD_DATA when r_RD_VALID = '1' else (others => '0');
```

Her `case` yapısında `when others` bulunur. Kaynak kod düzeyinde bu dala ulaşan geçersiz durum, kontrol register'larında modül geneli, reset eşdeğeri yerel temizleme uygular; `FATAL` üretilmez.

Fallback normal protokolün kurtarma mekanizması değildir ve hard-SEU'yu sınırlama garantisi vermez. Fiziksel olarak geçersiz bir kodun `when others` dalına yönlenmesi senteze, enum kodlamasına ve hata modeline bağlıdır; taşınabilir biçimde garanti edilemez. Aktif bir paket sırasında kısmen yazılmış veya okunmuş paketin tamamlanması ve akış hizasının korunması garanti edilmez. Her hedefte garantili yeniden başlangıç yolu senkron sistem reset'idir.

Simulation assertion'ları `severity failure` kullanır. Sentezlenen tasarıma sticky fatal latch veya `FATAL` portu eklenmez.

## Zamanlama ve fiziksel kısıtlar

Hedef frekans `100 MHz`'dir.

`o_WR_READY` yalnız registered bank durumundan ve yazma sahipliği bilgisinden türetilir; `i_WR_VALID`, `i_WR_LAST` veya `i_WR_DATA` ile combinational yol oluşturmaz. Yazma verisinden veya yazma adresinden okuma çıkışına bypass ve combinational fall-through yoktur.

| Özellik | Koşul |
|---|---|
| `o_WR_READY` | Yalnız registered `r_WR_READY` kontrol durumundan üretilir; paket başladıktan sonra, `LAST` işaretli byte kabul edilene veya paket `i_WR_DROP_P` ile iptal edilene kadar `0` yapılmaz. |
| `o_RD_VALID`, `o_RD_LAST` | Yalnız `P_CONTROL` register'larından üretilir. |
| `o_RD_DATA` | Yalnız `P_RAM`'in registered verisinin registered valid ile maskelenmesinden üretilir; girişe bağlı bypass veya fall-through yoktur. |
| Okuma backpressure'ı | Tüketici `i_RD_READY`'yi keyfi çevrimlerde `0` tutabilir. |
| Okuma çıkış yolu | `i_RD_READY` veya `i_RD_DROP_P`'den aynı çevrimde veri çıkışına yol yoktur. |
| Yapısal kabul | Latch, birden çok sürücülü net ve combinational döngü bulunmaz. |
| Style doğrulaması | `"block"` ve `"distributed"` için ayrı OOC synthesis yapılır. |
| Eşleme | `"block"` instance'ı BRAM'e, `"distributed"` instance'ı LUTRAM veya FF yapısına eşlenebilir. |
| Implementation | WNS `>= 0`; TNS `= 0`; kısıtlanmamış endpoint sayısı `= 0`; combinational döngü sayısı `= 0`. |

## Doğrulama

Boş kuyrukta `RD_DROP_P` ve aktif yazma paketi yokken `WR_DROP_P` negatif stimulus'larında assertion doğru çevrimde ve doğru sebeple yakalanmalıdır. Geçersiz durum simülasyonda zorlanmaz; fallback incelemeyle doğrulanır (madde 18). Bu stimulus'lar pozitif koşumda denetimsiz bırakılmaz; ardından gelen güvenli donanım davranışı ayrı bir negatif koşumda gözlenir. Simulator assertion'ı kaydedip simülasyonu sürdürür ya da eşdeğer bir assertion-monitor harness'i kullanılır. RTL assertion severity'si değiştirilmez.

Self-checking VHDL-2008 testbench en az şu durumları kapsamalıdır:

1. Reset ve resetten çıkış.
2. Tek byte'lık ve çok byte'lık paket.
3. Yazma tarafında `VALID` boşlukları.
4. Okuma backpressure'ı ve stall sırasında çıkışların kararlı kalması.
5. İki bankın dolu olması.
6. Bank 0 önceliği.
7. Commit sırasının bank numarasından bağımsız olması.
8. Paketler arasındaki bir clock'luk prefetch boşluğu.
9. Paketin başında ve ortasında `WR_DROP`.
10. Commit edilmiş ve okunmakta olan pakette `RD_DROP`.
11. Uzunluğu kapasiteye tam eşit başarılı paket.
12. İlk taşma pulse'u, `LAST`'e kadar byte'ların atılması ve paketin iptali.
13. Eşzamanlı yazma ve okuma.
14. Eşzamanlı kuyruk push ve pop.
15. Commit ile diğer bankın serbest bırakılmasının aynı anda olması.
16. Öngörülü yeniden kullanımın olmaması.
17. `"auto"`, `"block"` ve `"distributed"` için davranış eşitliği.
18. Geçersiz durum ve reset eşdeğeri fallback (simülasyon koşumu değildir; incelemeyle doğrulanır). Fiziksel geçersiz enum kodlaması için taşınabilir hard-SEU garantisi beklenmez.
19. Rastgele stall, iptal, atma, taşma ve reset altında paket scoreboard'u.
20. Boş kuyrukta `RD_DROP_P` değişmezi ve sonraki paketin kaybolmaması.
21. Kuyruğu boşaltan son paketin `LAST`'ından hemen sonra boş kuyruğa gelen `RD_DROP_P` pulse'unun yok sayılması ve sonraki commit'in korunması. İkinci commit edilmiş paket zaten kuyruktaysa [okuma tarafında paket atma](#okuma-tarafında-paket-atma) kuralına göre kuyruk başı atılır; bu durum testin dışındadır.
22. Aktif yazma paketi yokken `WR_DROP_P` değişmezi ve sonraki paketin eksiksiz commit edilip okunması.
23. Aktif yazma paketinin `WR_DROP_P` ile iptalinde diğer bankın aynı kenardaki `rd_fire` olayının, aktif okuma paketinin `RD_DROP_P` ile atılmasında diğer bankın aynı kenardaki `wr_fire` olayının eksiksiz işlenmesi.
24. Aynı kenarda gelen `WR_DROP_P` ve `RD_DROP_P` için sahipliklerin bağımsız serbest bırakılması ile kuyruk ve sayaç bütünlüğü.
25. Kenar öncesi boş olan kuyruğa commit kenarında okuma başlatılmaması; sonraki kenarda ilk okuma başlatma ve valid.
26. Kesintisiz ready altında son olmayan byte'ın handshake kenarında sonraki okumanın başlatılması ve paket içinde bir byte/clock throughput.
27. Stall sırasında okuma başlatma, adres, veri, `LAST`, bank ve offset bilgisinin kararlılığı.
28. Son byte handshake'inden veya `RD_DROP_P`'den sonra, ikinci paket kuyrukta olsa bile tam bir `RD_VALID=0` çevrimi ve ardından ilk okuma başlatma.
29. Kenar öncesi kuyruk sayacı 1 iken aynı kenarda commit ve pop olduğunda pop kenarında yeni paket için okuma başlatılmaması, kuyruk bütünlüğü ve sonraki ilk okuma başlatma.
30. İlk paket Bank 0'a, sonraki uygun paket Bank 1'e başlarken ilk `wr_fire`'da RAM adresi, yazma sahipliği ve olası tek byte'lık commit kaydı için aynı `wr_target_bank`'in kullanılması.
31. Eski `r_WR_BANK` ve `r_WR_OFFSET` değerlerinin yeni paketin ilk byte'ındaki yazma, uzunluk ve commit kararına sızmaması; Bank 1'de başlayan tek byte'lık paketin doğru banktan uzunluk `1` ile okunması.
32. Çok byte'lık pakette `LAST` kabulünde `bank_length` = kenar öncesi `wr_current_offset` + 1 olması; iki byte'lık ve kapasiteye eşit paketlerde off-by-one hatası olmaması.
33. `safe_times_2` taşma denetimi: `G_BANK_DEPTH_BYTES = integer'high/2 + 1` ile negatif elaboration koşumunda `PACKET_STAGING_BUFFER total-depth multiplication overflow` rapor metni ve `severity failure` görülür. `integer'high/2` sınırındaki doğru sonuç ve assertion sonrasında fonksiyonun `1` döndürmesi incelemeyle doğrulanır.
34. İlk yazma backpressure'ında `i_WR_VALID`, `i_WR_DATA` ve `i_WR_LAST`'in kararlılığı; aktif yazma paketi yokken tek clock'luk `WR_DROP_P`'de durumun korunması ve ön koşul assertion'ı; aktif yazma paketinde handshake öncesi iptal.
35. Taşmalı paketin son kabul edilmiş `LAST` kenarında push ve commit olmadan bankı serbest bırakması; taşma bayrağının sonraki pakete sızmaması.
36. `RD_VALID=1, RD_READY=0, RD_DROP_P=1` için stall tutma assertion'ının uygulanmaması, kuyruk başı paketin atılması, aynı kenarda sonraki prefetch olmaması ve tam bir geçersiz çevrim.
37. `G_BANK_DEPTH_BYTES=4` için dört byte'lık, `LAST` ile biten paketin temiz commit'i. Dördüncü kabul edilmiş byte'ta `LAST='0'` ise tek taşma pulse'u, sonraki byte'ların `LAST`'e kadar atılması ve kapasiteyi aşan paketin commit edilmemesi.
38. Aynı yerel kapasitede 1, 2 ve 3 byte'lık, `LAST` ile biten paketlerin taşma veya anlamsal uzunluk assertion'ı olmadan temiz commit'i; en küçük veya tam uzunluk doğrulaması yapılmaması.
39. `RD_DROP_P` çevriminde `RD_READY=0`, aktif yazma paketinin iptal çevriminde `WR_VALID=0` ve `WR_LAST=0` olması normal protokol gereğidir; PSB bunları yerel assertion ile denetlemez. Bu gerekler [PTF'nin alt modül okuma değişmezinde](packet_transaction_fifo.md#child-psb-okuma-kontrol-çevrimleri) (`RD_DROP_P='1'` çevrimi sonunda `RD_READY='0'`), [RX Transaction Dispatcher doğrulamasında](rx_transaction_dispatcher.md#doğrulama) ve [RX Parser'ın iptal kabulünde](rx_parser.md#doğrulama) izlenir; RX Parser WR_DROP kurallarına atıf yapar, `WR_VALID=0` ve `WR_LAST=0` bu atıfla dolaylı olarak kapsanır. TX instance'ında aktif yazma iptali gereği [Engine doğrulamasında](comm_transaction_engine.md#doğrulama) ve onun bağlandığı [mesaj yazıcısı iptali ve temizleme](generic_tx_message_writer.md#mesaj-iptali-ve-temizleme) kurallarında, `RD_DROP_P` çevrimindeki `RD_READY=0` gereği [communication doğrulamasının TX PSB satırında](communication.md#doğrulama) ve [Registered PSB serbest bırakma gözlemcisi](communication.md#registered-psb-serbest-bırakma-gözlemcisi) kurallarında izlenir.
40. `C_COUNT_WIDTH` genişliği `clog2(G_BANK_DEPTH_BYTES+1)` ile türetilir; 8 veya 16 bite sabitlemeyi ayırt eden bir kapasitede (örneğin `7 + 65535` için 17 bit) genişlik denetimi.
41. `"auto"`, `"block"` ve `"distributed"` dışındaki bir `G_RAM_STYLE` değerinin statik elaboration assertion'ıyla reddi; ayrı bir negatif elaboration koşumunda.
42. `r_RD_DATA` eski sıfır olmayan veriyi tutarken `RD_VALID=0` olan her çevrimde (reset sonrası ile paket sonu ve atma boşlukları dahil) `o_RD_DATA=0` olduğunun doğrulanması.

Scoreboard'a yalnız başarılı, taşmasız, iptal edilmemiş ve atılmamış paketler eklenir; çıkış sırası scoreboard sırasıyla aynı olmalıdır.
