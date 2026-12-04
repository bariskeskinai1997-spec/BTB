# ALGORITHM_BRAM_ACCESS_CONTROLLER — RTL Uygulama Sözleşmesi

`ALGORITHM_BRAM_ACCESS_CONTROLLER`, Engine'den aldığı tek okuma veya yazma komutunu (`i_REQ_OP`, başlangıç byte adresi `i_REQ_ADDR`, byte sayısı `i_REQ_LENGTH`) tek Algorithm BRAM'in Port-B'si üzerinde artan adreslerle sıralı byte erişimleriyle yürütür; komut kuyruğu yoktur. Yazma byte'larını `i_WR_DATA` akışından alır, okunan byte'ları `o_RD_DATA` ve `o_RD_LAST` akışıyla verir ve son byte'tan sonra bir clock'luk `o_DONE_P` üretir.

## Amaç ve sistem konumu

Controller, [COMM_TRANSACTION_ENGINE](comm_transaction_engine.md) içinde ayrı bir VHDL entity'si olarak instance edilir ve Engine'in ana FSM'ine gömülmez. Mevcut Algorithm TDP RAM'in haberleşmeye ayrılmış Port-B arayüzünü kullanır. Fiziksel TDP RAM yeniden oluşturulmaz. Port A, algoritmanın mevcut RAM bağlantısı olarak kalır.

```text
COMM_TRANSACTION_ENGINE
  |
  | Command + WRITE stream / READ stream + DONE
  v
ALGORITHM_BRAM_ACCESS_CONTROLLER
  |
  | EN / WE / ADDR / DIN / DOUT
  v
Mevcut Algorithm TDP RAM — Port B

Algoritmanın mevcut RAM bağlantısı — Port A
```

| Sınır | Controller dışındaki işler |
|---|---|
| Üst katman | Paket türü; GET_RAM, SET_RAM ve telemetry ayrımı; PTF sahipliği; TX başlığı; PSB commit'i; UART; CRC |
| RAM hedefleme ve yetki | Alias taraması, RAM seçimi, adres yeniden eşleme, `RAM_ACCESS_INDEX`, çalışma zamanında RAM enable, izin (permission) kontrolü |
| Veri ve adres doğrulama | Adres, uzunluk ve alignment doğrulaması; veri genişliği dönüşümü; byte-lane seçimi; okuma-değiştirme-yazma |
| Zamanlama ve işlem yönetimi | Scheduler zaman penceresi hesabı, arbitration, retry, rollback, paket büyüklüğünde ara bellek |
| Hedef genişletme | `BACKEND_ID`, adapter fabric ve çoklu RAM hazırlık katmanı eklenmez |

## Yapılandırma ve entity arayüzü

Bağlantılar [ortak package sözleşmesine](ortak_rtl_package_sozlesmesi.md) ve [top-level entegrasyona](communication.md) uyar.

| Yapılandırma | Değer ve kısıt |
|---|---|
| Önerilen RTL dosyası | `algorithm_bram_access_controller.vhd` |
| Dil uyumu | RTL: VHDL-93/2002; testbench: VHDL-2008 |
| Entity generic'leri | Yoktur; kapasite veya latency generic'i kullanılmaz |
| RAM port uyarlaması | Dış port adı veya `WE`'nin tek bitlik vector biçimi üst bağlantıda uyarlanabilir. İşlemin anlamı ve RAM gecikmesi değiştirilemez |

```vhdl
library ieee;
use ieee.std_logic_1164.all;

entity ALGORITHM_BRAM_ACCESS_CONTROLLER is
    port (
        i_CLK        : in  std_logic;
        i_RST_N      : in  std_logic;

        -- Tek transaction command kanalı
        i_REQ_VALID  : in  std_logic;
        o_REQ_READY  : out std_logic;
        i_REQ_OP     : in  std_logic;  -- '0': READ, '1': WRITE
        i_REQ_ADDR   : in  std_logic_vector(15 downto 0);
        i_REQ_LENGTH : in  std_logic_vector(15 downto 0);

        -- Engine -> controller WRITE byte stream
        i_WR_VALID   : in  std_logic;
        o_WR_READY   : out std_logic;
        i_WR_DATA    : in  std_logic_vector(7 downto 0);

        -- Controller -> Engine READ byte stream
        o_RD_VALID   : out std_logic;
        i_RD_READY   : in  std_logic;
        o_RD_DATA    : out std_logic_vector(7 downto 0);
        o_RD_LAST    : out std_logic;

        -- Bir çevrimlik transaction completion
        o_DONE_P     : out std_logic;

        -- Mevcut TDP RAM Port-B
        o_RAM_EN     : out std_logic;
        o_RAM_WE     : out std_logic;
        o_RAM_ADDR   : out std_logic_vector(15 downto 0);
        o_RAM_DIN    : out std_logic_vector(7 downto 0);
        i_RAM_DOUT   : in  std_logic_vector(7 downto 0)
    );
end entity ALGORITHM_BRAM_ACCESS_CONTROLLER;
```

| Portlar | Sözleşme |
|---|---|
| `i_CLK` | Engine, controller ve TDP RAM Port-B için ortak, yükselen kenarda çalışan clock; CDC yoktur |
| `i_RST_N` | Senkron, aktif-low reset; Engine ve controller aynı sistem reset kapsamındadır |
| `i_REQ_VALID`, `o_REQ_READY`, `i_REQ_OP`, `i_REQ_ADDR`, `i_REQ_LENGTH` | Komut kanalı; `i_REQ_OP` yalnız komut handshake'inde örneklenir |
| `i_WR_VALID`, `o_WR_READY`, `i_WR_DATA` | Engine'den controller'a yazma byte akışı |
| `o_RD_VALID`, `i_RD_READY`, `o_RD_DATA`, `o_RD_LAST` | Controller'dan Engine'e okuma byte akışı |
| `o_DONE_P` | İşlemin tek terminali, yani işlemin sonucunu kesinleştiren son olay; READY'si yoktur |
| `o_RAM_EN`, `o_RAM_WE`, `o_RAM_ADDR`, `o_RAM_DIN`, `i_RAM_DOUT` | Mevcut TDP RAM Port-B bağlantısı |

Entity'de `ERROR_P`, `TIMEOUT_P`, `WR_LAST`, `ABORT`, `BUSY` ve `DONE_READY` portları yoktur.

### RAM arayüzü

| Yükselen kenar öncesi | Kenardaki işlem | Kenar sonrası |
|---|---|---|
| `EN=0` | Erişim yok | Yeni okuma sonucu beklenmez |
| `EN=1, WE=0` | `ADDR` adresindeki byte senkron olarak okunur | İstenen byte `DOUT` üzerinde geçerlidir |
| `EN=1, WE=1` | `DIN`, `ADDR` adresine yazılır | Yazma tamamlanır; `DOUT` kullanılmaz |

Okuma sonucu istek kenarından sonra oluşur. Sonraki yükselen kenarda yakalanabilecek şekilde geçerli kalır. RAM wrapper sabit bir çevrimlik okuma modelini sağlamalıdır. Ek bir çıkış pipeline register'ıyla bir kenar gecikme eklenemez.

## Komut kabulü

### Geçerli komut

Engine yalnız şu koşulları sağlayan komutları sunar:

```text
1 <= unsigned(REQ_LENGTH) <= 65535
REQ_ADDR doğrudan TDP RAM Port-B byte adresidir.
[REQ_ADDR, REQ_ADDR + REQ_LENGTH) aralığının tamamı fiziksel RAM içinde kalır.
Adres ilerlemesi 16-bit adres uzayında wrap etmez.
```

Aralık genişletilmiş aritmetikle doğrulanır. Bu kontrol functional RTL'e eklenmez. Fiziksel RAM kapasitesini entegrasyon ve testbench bilir.

Host RAM işlemlerinin yapısal geçerliliğini upstream modüller sağlar. RX Parser'dan geçmeyen okuma kaynakları (örneğin telemetry) descriptor ve yapılandırma kabulünde ve entegrasyon doğrulamasında (Engine telemetry ACCESS kabulünde pencere karşılaştırması yapmaz, [Telemetry oturumu](comm_transaction_engine.md#telemetry-oturumu)) doğrulanır, çünkü host paket doğrulaması bunları kapsamaz.

| Alan veya veri | Anlam ve kısıt |
|---|---|
| `LENGTH` | `1` yasaldır. `0` sözleşme dışıdır ve 65536 byte anlamına gelmez |
| Adres hizalaması | Byte hizasındaki her geçerli adres yasaldır; controller 8-byte alignment veya 512-byte host paket sınırı uygulamaz |
| `REQ_ADDR` | Engine'in normalize ettiği adres doğrudan kullanılır: sembolik adres çözülmez, base çıkarılmaz, offset eklenmez, adres daraltılmaz |
| Okuma ve yazma verisi | 8-bit byte akışı artan adres sırasıyla ve içerik değiştirilmeden aktarılır |
| Endian | Dönüşüm yapılmaz; çok byte'lı sayıların yorumu üst katmana aittir |

### Kabul olayları

Denklemlerde port adları ön eksiz yazılır. `FIRE`, ilgili yükselen kenardaki kabul olayıdır; bir register veya pulse portu değildir.

```text
REQ_READY = (r_STATE = AC_IDLE)
WR_READY  = (r_STATE = AC_WR_STREAM)
RD_VALID  = (r_STATE = AC_RD_HOLD)

REQ_FIRE = (RST_N = 1) AND REQ_VALID AND REQ_READY
WR_FIRE  = (RST_N = 1) AND WR_VALID  AND WR_READY
RD_FIRE  = (RST_N = 1) AND RD_VALID  AND RD_READY
```

VALID'i yüksek olmayan bir kanalın veri alanları kullanılmaz.

### Komut kanalı

`REQ_FIRE` kenarında komut yakalanır:

```text
r_ADDR      <- unsigned(REQ_ADDR)
r_REMAINING <- unsigned(REQ_LENGTH)

REQ_OP = 0 -> AC_RD_ISSUE
REQ_OP = 1 -> AC_WR_STREAM
```

| Koşul | Davranış |
|---|---|
| Komut kabul kenarı | Byte aktarılmaz; ilk byte işlemi sonraki state'te yapılır |
| `REQ_VALID=1 && REQ_READY=0` | Kaynak, reset dışında `REQ_VALID`, `REQ_OP`, `REQ_ADDR` ve `REQ_LENGTH` alanlarını sabit tutar |
| Kabul edilmiş komut | Yakalanmış register'lardan yürütülür |
| Controller meşgulken yeni komut | Sunulabilir. Kabul edilmiş komutun `VALID` seviyesi yüksek tutulursa sonraki `AC_IDLE` handshake'i yeni bir komut sayılır; bunu kaynak yönetir |

## Register'lar ve durum makinesi

```vhdl
type t_state is (
    AC_IDLE,
    AC_RD_ISSUE,
    AC_RD_WAIT,
    AC_RD_HOLD,
    AC_WR_STREAM,
    AC_COMPLETE
);

signal r_STATE     : t_state;
signal r_ADDR      : unsigned(15 downto 0);
signal r_REMAINING : unsigned(15 downto 0);
signal r_RD_DATA   : std_logic_vector(7 downto 0);
```

`unsigned` işlemleri `ieee.numeric_std` ile yapılır. Bütün register'ların tek sahibi `P_CONTROL` clocked process'idir.

| Register | Anlamı | Güncellendiği durumlar |
|---|---|---|
| `r_STATE` | Aktif kontrol fazı | FSM geçişleri; reset; fallback |
| `r_ADDR` | Aktif byte'ın fiziksel RAM adresi | Komut kabulü; son olmayan byte aktarımı; reset; fallback |
| `r_REMAINING` | Henüz tamamlanmamış byte sayısı | Komut kabulü; son olmayan byte aktarımı; reset; fallback |
| `r_RD_DATA` | Engine'e sunulacak tek okuma byte'ını tüketici alana kadar tutan holding register'ı | `AC_RD_WAIT` state'ini bitiren yakalama kenarı; reset; fallback |

`r_OP`, `r_START_ADDR`, ikinci bir uzunluk register'ı, `r_WR_DATA`, `r_RD_VALID` ve `r_RD_LAST` tutulmaz.

Okuma byte'ı tüketicinin kabul ettiği kenarda, yazma byte'ı RAM'e yazıldığı kabul kenarında tamamlanır. Son byte aktarımında adres ve sayaç güncellenmez, bu yüzden `AC_COMPLETE` boyunca `r_REMAINING=1` kalabilir. Adres ve sayaç yalnız aktif işlem içinde anlam taşır.

Veri, adres ve sayaç için toplam 40 bit register kullanılır; FSM register'ları buna eklenir. FSM encoding'i sabitlenmemiştir. Payload için tutulan tek register `r_RD_DATA` byte'ıdır.

### FSM

| Mevcut state | İşlem veya koşul | Sonraki state |
|---|---|---|
| `AC_IDLE` | Komut yok | `AC_IDLE` |
| `AC_IDLE` | Okuma komutu handshake'i | `AC_RD_ISSUE` |
| `AC_IDLE` | Yazma komutu handshake'i | `AC_WR_STREAM` |
| `AC_RD_ISSUE` | RAM okuması, state'i bitiren kenarda örneklenir | `AC_RD_WAIT` |
| `AC_RD_WAIT` | `RAM_DOUT`, `r_RD_DATA` içine alınır | `AC_RD_HOLD` |
| `AC_RD_HOLD` | Okuma handshake'i yok | `AC_RD_HOLD` |
| `AC_RD_HOLD` | Okuma handshake'i; `r_REMAINING > 1` | `AC_RD_ISSUE` |
| `AC_RD_HOLD` | Okuma handshake'i; `r_REMAINING = 1` | `AC_COMPLETE` |
| `AC_WR_STREAM` | Yazma handshake'i yok | `AC_WR_STREAM` |
| `AC_WR_STREAM` | Yazma handshake'i; `r_REMAINING > 1` | `AC_WR_STREAM` |
| `AC_WR_STREAM` | Yazma handshake'i; `r_REMAINING = 1` | `AC_COMPLETE` |
| `AC_COMPLETE` | Terminal bir çevrim sunulur | `AC_IDLE` |
| `when others` | Yerel, reset eşdeğeri fallback | `AC_IDLE` |

Reset dışında, son olmayan her başarılı byte aktarımında:

```text
r_ADDR      <- r_ADDR + 1
r_REMAINING <- r_REMAINING - 1
```

Güncellemeler kenar öncesindeki register değerleriyle hesaplanır; aynı process'te yeni atanan bir signal hemen değişmiş sayılmaz. Geçerli komut koşulları adres wrap'ini ve sayaç underflow'unu önler.

### RTL kodlama kuralları

| Kural | Zorunluluk |
|---|---|
| VHDL-93/2002 uyumu | `out` portları içeriden okunmaz; handshake hesapları iç `s_*` sinyallerini kullanır |
| Combinational logic | Her sinyal her dalda atanır; latch oluşamaz |
| Sentezlenebilir RTL | `variable` veya `shared variable` kullanılmaz |

## Okuma akışı

| State | RAM ve veri işlemi |
|---|---|
| `AC_RD_ISSUE` | RAM okuması başlatılır: mevcut adresle `RAM_EN=1`, `RAM_WE=0` sunulur. Bu state'i bitiren kenarda `RAM_DOUT` yakalanırsa önceki `DOUT` değeri alınır |
| `AC_RD_WAIT` | Okuma sonucu state'i bitiren kenarda yakalanır |
| `AC_RD_HOLD` | Byte'ın tüketici tarafından kabulü beklenir |

Aynı anda en çok bir tamamlanmamış RAM okuması vardır. Byte tüketilmeden sonraki adres okunmaz, çünkü ikinci bir holding yeri yoktur.

```text
RD_DATA = r_RD_DATA
RD_LAST = (r_STATE = AC_RD_HOLD) AND (r_REMAINING = 1)
```

| Koşul veya alan | Davranış |
|---|---|
| `RD_VALID=1 && RD_READY=0` | Son byte dahil `RD_VALID`, `RD_DATA`, `RD_LAST`, `r_ADDR` ve `r_REMAINING` sabit kalır |
| İlerleme | Yalnız `RD_FIRE` ile olur; `LAST=1` tek başına tamamlanma değildir |
| `RD_VALID=0` | `RD_DATA` eski register değerini tutabilir; tüketici onu kullanmaz |
| `RD_LAST` | Yalnız mevcut okuma işleminin son byte'ını belirtir. TX paketinin sonunu veya telemetry session'ının (kabul edilmiş tek telemetry işinin yürütme oturumu) sonunu belirtmez |

## Yazma akışı

| Koşul | Davranış |
|---|---|
| `WR_VALID=1 && WR_READY=0` | Kaynak byte'ı ve VALID'i sabit tutar; controller'da yazma için holding register'ı yoktur |
| Yazma VALID'inde boşluk | Akış aynı adresten sürer |
| Komuttan önce veya `AC_WR_STREAM` dışında | Yazma VALID'i kabul edilmez |
| İstenen byte sayısı tamamlandığında | `WR_READY` düşer; fazla byte yazılamaz |
| Yazmanın sonu | Yalnız `r_REMAINING=1` iken gelen `WR_FIRE` ile belirlenir |

`AC_WR_STREAM` durumunda `WR_FIRE`, fiziksel RAM yazma koşuludur:

```text
RAM_ADDR = r_ADDR
RAM_DIN  = WR_DATA
RAM_EN   = 1
RAM_WE   = 1
```

RAM, kenar öncesindeki `r_ADDR` ile o kenardaki `WR_DATA` değerini kullanır.

## Çıkış denklemleri

```text
s_REQ_READY = (r_STATE = AC_IDLE)
s_WR_READY  = (r_STATE = AC_WR_STREAM)
s_RD_VALID  = (r_STATE = AC_RD_HOLD)
s_RD_LAST   = s_RD_VALID AND (r_REMAINING = 1)
s_DONE_P    = (r_STATE = AC_COMPLETE)

s_REQ_FIRE  = (RST_N = 1) AND REQ_VALID AND s_REQ_READY
s_WR_FIRE   = (RST_N = 1) AND WR_VALID  AND s_WR_READY
s_RD_FIRE   = (RST_N = 1) AND s_RD_VALID AND RD_READY

s_RAM_RD_ISSUE = (RST_N = 1) AND (r_STATE = AC_RD_ISSUE)

RAM_EN   = s_RAM_RD_ISSUE OR s_WR_FIRE
RAM_WE   = s_WR_FIRE
RAM_ADDR = r_ADDR
RAM_DIN  = WR_DATA, yalnız AC_WR_STREAM'de; diğer state'lerde 0

RD_DATA  = r_RD_DATA
```

| Çıkış | Bağlantı |
|---|---|
| `o_REQ_READY` | `s_REQ_READY` alias'ı |
| `o_WR_READY` | `s_WR_READY` alias'ı |
| `o_RD_VALID` | `s_RD_VALID` alias'ı |
| `o_RD_LAST` | `s_RD_LAST` alias'ı |
| `o_DONE_P` | `s_DONE_P` alias'ı |
| `o_RAM_ADDR` | `r_ADDR`'in `unsigned` → `std_logic_vector` dönüşümü |

READY, okuma VALID'i, LAST ve DONE için ek çıkış register'ı kullanılmaz. `DONE_P`, registered state'in Moore decode'udur; ayrı pulse register'ı yoktur.

## Tamamlanma ve eşzamanlı olaylar

Reset bütün aktarımlara önceliklidir: `RST_N=0` örneklenen kenarda VALID ve READY yüksek olsa bile komut veya byte kabul edilmez.

`C0`, komutun kabul edildiği yükselen kenardır. `Ck -> Ck+1`, iki kenar arasındaki çevrimdir. Aktarım, çevrim sonunda örneklenen VALID ve READY ile gerçekleşir.

| Zaman | Son byte aktarımı `T` kenarında tamamlandığında |
|---|---|
| `T` öncesi çevrim | Okumada `AC_RD_HOLD`, yazmada `AC_WR_STREAM`; `DONE_P=0` |
| `T` kenarı | Son byte kabul edilir; yazma işleminde aynı kenarda RAM'e yazılır |
| `T -> T+1` | `AC_COMPLETE`; `DONE_P=1`, `REQ_READY=0`, `WR_READY=0`, `RD_VALID=0`, `RAM_EN=0`, `RAM_WE=0` |
| `T+1` kenarı | Engine `DONE_P=1` örnekler; controller `AC_IDLE`'a geçer |
| `T+1 -> T+2` | `DONE_P=0`, `REQ_READY=1` |
| `T+2` kenarı | VALID sunulmuşsa yeni komutun en erken kabulü |

Ek bekleme state'i veya ikinci bir tamamlanma gecikmesi kullanılmaz.

| Tamamlanan işlem | `DONE_P`'nin anlamı |
|---|---|
| Okuma | Bütün byte'lar okuma tüketicisine teslim edilmiştir. TX mesajının PSB'ye commit edildiğini veya UART'tan gönderildiğini belirtmez |
| Yazma | Bütün byte'lar fiziksel RAM'e yazılmıştır. Rollback veya işlem atomikliği garantisi vermez |

## Engine bağlantı sözleşmesi

| Engine'in sorumluluğu | Controller'ın gördüğü |
|---|---|
| Geçerli adres ve uzunluk; güvenli çalışma zamanı | Tek okuma veya yazma komutu |
| SET payload kaynağını doğru işleme bağlamak | `WR_VALID`, `WR_READY`, `WR_DATA` |
| Okuma kaynağını erişimden önce seçmek ve erişim boyunca sabit tutmak | `RD_VALID`, `RD_READY`, `RD_DATA`, `RD_LAST` |
| Controller terminalini kaçırmadan tüketmek | `DONE_P` |
| TX mesajının commit'ini ve Scheduler job terminalini yönetmek | Controller bu olayları görmez |

Job, Scheduler'ın Engine'e verdiği tek iş birimidir; terminali `JOB_DONE_P` veya `JOB_ERROR_P`'dir.

SET_RAM bağlantısındaki PTF `RD_DATA_LAST` portu için controller'a `WR_LAST` eklenmez. Kaynağın LAST'i ile beklenen byte sayısının uyumu entegrasyon testinde kontrol edilir.

GET_RAM okumaları ve BRAM kaynaklı telemetry okumaları aynı controller portunu kullanır; controller bunları ayırt etmez. REG_MAP erişimi bu entity'den geçmez.

TX yazıcısı (yazma tarafı), kabul ettiği son payload byte'ını PSB commit'i (paketin `LAST` ile ve taşma olmadan bitip okunmak üzere kuyruğa alınması) için kendi holding register'ında tutabilir. Engine, TX terminalini controller'ın `DONE_P`'sinden bağımsız olarak bekler.

Engine normal çalışmada aktif işlemi yarıda bırakmaz. Yeni komut beklemek iptal sayılmaz; işlemi yalnız sistem reseti iptal eder.

## Modül geneli reset ve fallback

### Senkron aktif-low reset

```vhdl
if rising_edge(i_CLK) then
    if i_RST_N = '0' then
        r_STATE     <= AC_IDLE;
        r_ADDR      <= (others => '0');
        r_REMAINING <= (others => '0');
        r_RD_DATA   <= (others => '0');
    else
        -- FSM
    end if;
end if;
```

Reset en az bir yükselen kenarda örneklenmeli ve senkron giriş zamanlama koşullarını sağlamalıdır.

| Reset etkisi | Davranış |
|---|---|
| Aktif işlem | İptal edilir; DONE veya ERROR terminali üretilmez |
| Okuma byte'ı ve RAM içeriği | Tüketilmemiş okuma byte'ı atılır; önceki yazmalar geri alınmaz; RAM içeriği temizlenmez |
| RAM erişiminin gate edilmesi | [Çıkış denklemlerindeki](#çıkış-denklemleri) `RST_N` gate'i, reset kenarında önceki yazma state'inin `RAM_WE`'sinin örneklenmesini önler; yalnız `AC_IDLE`'a dönmek yeterli değildir |
| Gate'in kapsamı | Bu gate bir RAM izni veya asenkron register reseti değildir; register'lar yalnız yükselen kenarda resetlenir |
| Reset kenarından sonra | `WR_READY`, `RD_VALID`, `RD_LAST`, `DONE_P`, `RAM_EN` ve `RAM_WE` sıfırdır |
| `REQ_READY` | Resetle ayrıca gate edilmez; `AC_IDLE`'daki `REQ_READY=1` reset altında handshake oluşturmaz |
| Reset bırakıldıktan sonra | Controller yeni komuta hazırdır; ayrı bir başlatma adımı yoktur |

### Geçersiz FSM durumu

Fallback, geçersiz bir duruma (`when others`) düşüldüğünde uygulanan, reset eşdeğeri yerel temizlemedir.

| Koşul | Davranış |
|---|---|
| Clocked state case'inin `when others` dalı | Resetteki dört register atamasının aynısını yapar |
| Tanınmayan state kodu | Combinational decode, işlem VALID'lerini, READY'leri, terminali ve RAM erişim sinyallerini pasif tutar; sonraki kenarda `AC_IDLE`'a dönülür |
| Recovery | Fatal hold, hata terminali veya otomatik retry kullanılmaz; simülasyonda ve doğrulamada değişmez ihlali raporlanır |
| Aktif işlem sırasında geçersiz state | `DONE_P` bekleyen üst katmanın normal ilerleme garantisi kalkar; sistem genelinde hata kurtarma controller'ın işi değildir |

## Zamanlama ve fiziksel kısıtlar

Engine ve Scheduler, algoritma ile haberleşmenin zaman izolasyonu için komutu yalnız erişimi tamamlamaya yetecek güvenli bir aralıkta başlatır. Controller algoritma durumunu veya pencere sonunu izlemez.

Yazma kaynağı sonunda tam `REQ_LENGTH` byte sunmalı, okuma tüketicisi sonunda her byte'ı kabul etmelidir. Backpressure için timeout yoktur: akış sınırsız durursa işlem de sınırsız bekler. Sistem zaman bütçesi komut başlangıcını ve izin verilen akış beklemelerini kapsamalıdır.

Stall ve reset yokken:

| İşlem | Son byte aktarım kenarı | Engine'in DONE'u örneklediği kenar | En erken sonraki komut |
|---|---|---|---|
| N byte okuma | `C(3N)` | `C(3N+1)` | `C(3N+2)` |
| N byte yazma | `C(N)` | `C(N+1)` | `C(N+2)` |

| Koşul veya sınır | Etki |
|---|---|
| Okumada `AC_RD_HOLD` içinde toplam `S_R` çevrim bekleme | Okuma kenar indekslerine `S_R` eklenir |
| Yazmada VALID için toplam `S_W` çevrim bekleme | Yazma kenar indekslerine `S_W` eklenir |
| Beklemeler | Byte sayısını veya adres dizisini değiştirmez |
| Süre kapsamı | Komut kabulünden sonraki controller gecikmesidir; Engine'in komut hazırlığı ve TX commit'i hariçtir |
| İdeal hız | Okumada üç çevrimde bir byte, yazmada çevrim başına bir byte |
| Fiziksel sonuçlar | Hız hesapları post-synthesis frekans veya timing-closure sonucu değildir |
| Kullanılmayan kaynaklar | Paket RAM'i, FIFO, prefetch kuyruğu (sıradaki byte'ı tüketici istemeden okuyan yapı), DSP, divider, multiplier |
| Yazma veri yolu | Engine ve PTF tarafındaki registered kaynaktan doğrudan RAM yazma portuna gider; bu combinational yolun fiziksel timing kontrolü implementasyonda yapılır |

### RAM quiescence ve Scheduler sınırı

Okumada son RAM okumasının başlatıldığı kenar, holding register'ına yakalama kenarı ve Engine'e teslim kenarı farklıdır. Fiziksel erişim aralığı, sonucun güvenle yakalanmasını da kapsar.

| İşlem | Komut kabulünden DONE örneklemesine kadar konservatif RAM erişim süresi |
|---|---|
| Okuma | `3N+S_R+1` çevrim |
| Yazma | `N+S_W+1` çevrim |

`JOB_FIRE` ile komut arasındaki Engine hazırlık süresi bu controller'a ait sürelere eklenir.

Güvenli başlangıcı, Scheduler'ın `ACTIVE` yükselişine hizalı phase sayacı üretir. Controller'a `ACTIVE`, kalan süre, izin veya iptal portu gelmez. Başlamış bir işlem, algoritmanın çalışma zamanı yaklaşırken duraklatılmaz.

## Doğrulama

Ayrı bir verification altyapısı gerekmez. `LENGTH=3` kullanan controller unit-test senaryoları host protokolünün alignment ve uzunluk kurallarını değiştirmez.

### Okuma örneği — `ADDR=0x1200`, `LENGTH=3`, tüketici daima hazır

| Kenar | Kenar öncesi state | Kenardaki olay | Kenar sonrası state ve bilgi |
|---|---|---|---|
| `C0` | `AC_IDLE` | Okuma komutu kabulü | `AC_RD_ISSUE`, adres `0x1200`, kalan `3` |
| `C1` | `AC_RD_ISSUE` | RAM `0x1200` adresini okur | `AC_RD_WAIT`; kenar sonrasında `DOUT=D0` |
| `C2` | `AC_RD_WAIT` | `D0` holding register'ına alınır | `AC_RD_HOLD`; `VALID=1, DATA=D0, LAST=0` |
| `C3` | `AC_RD_HOLD` | Engine `D0`'ı kabul eder | `AC_RD_ISSUE`, adres `0x1201`, kalan `2` |
| `C4` | `AC_RD_ISSUE` | RAM `0x1201` adresini okur | `AC_RD_WAIT`; ardından `DOUT=D1` |
| `C5` | `AC_RD_WAIT` | `D1` holding register'ına alınır | `AC_RD_HOLD`; `VALID=1, DATA=D1, LAST=0` |
| `C6` | `AC_RD_HOLD` | `D1` kabul edilir | `AC_RD_ISSUE`, adres `0x1202`, kalan `1` |
| `C7` | `AC_RD_ISSUE` | RAM `0x1202` adresini okur | `AC_RD_WAIT`; ardından `DOUT=D2` |
| `C8` | `AC_RD_WAIT` | `D2` holding register'ına alınır | `AC_RD_HOLD`; `VALID=1, DATA=D2, LAST=1` |
| `C9` | `AC_RD_HOLD` | Son byte `D2` kabul edilir | `AC_COMPLETE`; `DONE_P=1` |
| `C10` | `AC_COMPLETE` | Engine DONE'u örnekler | `AC_IDLE`; `DONE_P=0, REQ_READY=1` |
| `C11` | `AC_IDLE` | Varsa yeni komut kabul edilir | Yeni işlem |

### Yazma örneği — `ADDR=0x1200`, `LENGTH=3`, kaynak daima valid

| Kenar | Kenar öncesi state | Kenardaki aktarım ve RAM etkisi | Kenar sonrası |
|---|---|---|---|
| `C0` | `AC_IDLE` | Yazma komutu kabulü | `AC_WR_STREAM`, adres `0x1200`, kalan `3` |
| `C1` | `AC_WR_STREAM` | `AA` kabul edilir; `RAM[0x1200] <- AA` | Adres `0x1201`, kalan `2` |
| `C2` | `AC_WR_STREAM` | `BB` kabul edilir; `RAM[0x1201] <- BB` | Adres `0x1202`, kalan `1` |
| `C3` | `AC_WR_STREAM` | `CC` kabul edilir; `RAM[0x1202] <- CC` | `AC_COMPLETE`; `DONE_P=1` |
| `C4` | `AC_COMPLETE` | Engine DONE'u örnekler | `AC_IDLE`; `REQ_READY=1` |
| `C5` | `AC_IDLE` | Varsa yeni komut kabul edilir | Yeni işlem |

### Testbench önkoşul kontrolleri

Bu kontroller testbench veya monitor ya da yalnız simülasyonda çalışan assertion'lardır. Functional RTL'e karşılaştırma veya hata state'i eklenmez.

| Kontrol | Koşul |
|---|---|
| Kabul edilen komut | OP, adres ve uzunluk bilinir; uzunluk sıfır değildir; aralık fiziksel RAM'e ve 16-bit adres uzayına sığar |
| Stall | Komut kaynağı ve yazma kaynağı VALID'i, veriyi ve komut alanlarını kararlı tutar |
| Okuma dönüşü | [RAM arayüzü](#ram-arayüzü) gecikmesine uyar; eski veya bir kenar gecikmiş byte sunulmaz |
| Entegrasyon | Engine doğru akışı bağlar; yazma akışı tam N byte beslenir; üst sistem güvenli zaman aralığını ve gerekli ilerleme sınırlarını sağlar |

Önkoşullar, host Parser dahil controller'a komut verebilen her yolda doğrulanır. Geçersiz komutla yapılan fault-injection testleri host ERROR terminali yerine assertion ihlali bekler.

### Controller değişmezleri

Değişmezler, reset veya fallback ile iptal edilmemiş geçerli işlemler için geçerlidir. Son satır ise reset veya fallback ile iptal edilen işlemlerin davranışını belirtir.

| Konu | Değişmez |
|---|---|
| Komut sahipliği | Aynı anda en çok bir kabul edilmiş komut aktiftir; `AC_COMPLETE`'te komut kabul edilmez |
| RAM yazması | `RAM_WE=1` yalnız `WR_FIRE` varken olabilir; `RAM_WE=1` ise `RAM_EN=1`'dir |
| Aktarım sayısı | Okumada tam N RAM okuması ve N okuma handshake'i; yazmada tam N yazma handshake'i ve aynı kenarlarda N RAM yazması olur |
| Adres sırası | Erişimler tam `A, A+1, ..., A+N-1` dizisidir; tekrar, atlama veya son byte'tan sonra fazladan erişim yoktur |
| Okuma verisi | Payload, RAM modelinin beklediği byte sırasını izler; `RD_LAST=1` yalnız son byte sunulurken, stall sırasında da, olur; bu yüzden LAST ile kabul edilen tek byte son byte'tır |
| Stall | Okuma stall'ı boyunca çıkışlar, `r_ADDR` ve `r_REMAINING` sabittir ve RAM okuması başlatılmaz; yazma VALID'i yokken adres ve sayaç ilerlemez ve RAM'e yazılmaz |
| Tamamlanma | Son byte kabulünden önce DONE yoktur; normal tamamlanan her komut tam bir DONE üretir |
| Sayaç | Aktif okuma ve yazma state'lerinde `r_REMAINING >= 1`'dir; terminalde sıfıra zorlanmaz |
| Kanal ve erişim izolasyonu | Okuma sırasında yazma handshake'i, yazma sırasında okuma handshake'i oluşmaz; `AC_RD_WAIT`, `AC_RD_HOLD` ve `AC_COMPLETE`'te beklenmeyen RAM erişimi yoktur |
| Reset ve fallback | Sahte başarı terminali üretilmez; fallback sonrasında yerel `AC_IDLE`'a dönülmesi, iptal edilmiş job'un tamamlandığı anlamına gelmez |

### Asgari unit-test matrisi

| Senaryo | Beklenen sonuç |
|---|---|
| Tek byte'lık okuma ve yazma | Doğru adres ve veri; okumada ilk byte LAST'lıdır; bir DONE |
| Çok byte'lı kesintisiz okuma | `AC_RD_ISSUE`, `AC_RD_WAIT`, `AC_RD_HOLD` sırası; üç çevrimde bir byte |
| Çok byte'lı kesintisiz yazma | Her kabulde aynı kenarda RAM yazması |
| Okumanın ilk, orta ve son byte'ında stall | Byte, LAST, adres ve sayaç sabit; erken DONE yok |
| Yazmanın ilk, orta ve son byte'ından önce VALID boşlukları | RAM erişimi ve sayaç ilerlemesi yok |
| Controller meşgulken yeni komutun VALID'inin tutulması | Aktif işlem değişmez; yeni işlem yalnız sonraki `AC_IDLE`'da kabul edilir |
| Okuma sırasında yazma VALID'i veya yazma sırasında okuma READY'si | Yanlış kanaldan aktarım yok |
| `ADDR=0xFFFF, LENGTH=1` ve fiziksel kapasitenin tam sonunda biten aralık | Son byte'tan sonra adres wrap'iyle erişim yok |
| Unit düzeyinde byte hizalı adresler ve tek sayılı uzunluklar | Üst protokolün alignment kısıtı controller'a uygulanmaz |
| `LENGTH=65535`, uygun başlangıç adresi ve yeterli RAM | Sayaç ve genişletilmiş aritmetik sınırları doğru; eksiksiz aktarım |
| Yazmanın ardından geri okuma; ardışık okuma ve yazma tür değişimi | Önceki işlemin adres, sayaç ve verisi yeni işleme taşınmaz |
| Her FSM state'inde reset | State ve register'lar temizlenir; sahte DONE yok |
| Yazma VALID'i yüksekken resetin örneklenmesi | O kenarda RAM yazması yok; önceki yazmalar korunur |
| `AC_COMPLETE` sırasında reset | Reset önceliklidir; üst katmanda tamamlanma kabul edilmez |
| Geçersiz state (simülasyon koşumu değildir; incelemeyle doğrulanır) | Clocked state case'inin `when others` dalı resetteki dört register atamasının aynısını yapar; combinational decode işlem VALID'lerini, READY'leri, terminali ve RAM erişim sinyallerini pasif tutar. Standart enum RTL'de kaynak düzeyinde geçersiz state zorlaması taşınabilir bir doğrulama yöntemi değildir. |
| Sıfır uzunluk, taşan aralık, kaynak protokol ihlali | Testbench assertion ihlali; functional ERROR yolu beklenmez |

Testbench RAM modeli, controller ile RAM'in aynı kenarda sinyallerin eski değerlerini örneklediği senkron davranışı temsil etmelidir. Scoreboard, RAM okuma sonucunu okumanın başlatıldığı kenarda controller tarafından hemen tüketilmiş gibi göstermemelidir.

### Uygulama kabul ölçütleri

| Kapsam | Kabul ölçütü |
|---|---|
| RTL | Entity sınırı, dört register'ın sahipliği, altı state, reset önceliği ve kenar ile çevrim tabloları korunur |
| Ek işlevler | Yeni çalışma zamanı doğrulaması, izin, terminal, ara bellek veya çoklu hedef katmanı eklenmez |
| Unit testler | [Testbench önkoşul kontrollerini](#testbench-önkoşul-kontrolleri), [Controller değişmezlerini](#controller-değişmezleri) ve [Asgari unit-test matrisini](#asgari-unit-test-matrisi) kapsar |
| Entegrasyon | Gerçek TDP RAM gecikmesi, adres eşlemesi, yazma timing yolu ve güvenli zaman aralığı doğrulanır |
| Unit-test sınırı | Controller unit testi Engine job yaşam döngüsünü veya TX commit zincirini doğrulamaz |
