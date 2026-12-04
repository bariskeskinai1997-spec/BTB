# Adresleme ve namespace sözleşmesi

Host ve telemetry adresleri byte adresli COMM RAM'ine ve REG_MAP'in 1 KiB'lık register penceresine eşlenir; RAM yerleşimi byte cinsindendir. Adres türünü host isteklerinde komut, telemetry'de `SOURCE`'un `0xFC00` ile karşılaştırılması seçer.

## Adres birimleri

Algoritmanın yerel word sayacı ile COMM byte sayacı ayrıdır.

| Alan | Başlangıç byte adresi |
|---|---|
| `REGION_BASE_BYTES` | Region'ın RAM içindeki |
| `ALIAS_OFFSET_BYTES` | Alias'ın region içindeki |
| Host `OFFSET` | Erişimin alias içindeki |

```text
RAM_BLOCK_BASE = REGION_BASE_BYTES + ALIAS_OFFSET_BYTES  -- generator hesabı
INTERNAL_ADDR  = RAM_BLOCK_BASE + packet.OFFSET          -- runtime hesabı
END_EXCLUSIVE  = INTERNAL_ADDR + packet.LENGTH          -- genişletilmiş kontrol
ALGO_WORD_ADDR = INTERNAL_ADDR / 8                       -- hizalı başlangıç için
```

Bir COMM byte adresi `word=floor(byte_addr/8)` ve `lane=byte_addr mod 8` ile word ve lane'e ayrılır. `INTERNAL_ADDR / 8` bölmesi yalnız adres hizalı bir word başlangıcıysa tersinirdir.

## Namespace

Native adres, kaynağın kendi adresidir: REG için `SOURCE-FC00` (1 KiB REG penceresinde alt 10 bit), RAM için 16-bit COMM byte adresi.

| Kullanım | Türü seçen | Adres ve geçerlilik |
|---|---|---|
| Host RAM | CMD: SET_RAM, GET_RAM | ASCII REGION + ASCII ALIAS + byte OFFSET |
| Host REG | CMD: SET_REG, GET_REG | REGION=00, ALIAS=00, native byte OFFSET |
| Telemetry RAM | SOURCE < FC00 ve adresin gerçek bir block'a ait olması | COMM fiziksel byte adresi; etkin descriptor'ın byte aralığı tek bir generated RAM block'una sığmalı, SOURCE ve LENGTH 8-byte hizalı olmalıdır ([REG_MAP RAM sınıfı](../02_RTL_MODULES/reg_map.md#set-alımı-ve-candidate-uygulama)) |
| Telemetry REG | SOURCE ≥ FC00 | native_addr=SOURCE-FC00; byte aralığı native 0000..03FF içinde kalmalı ve yalnız gerçek, okunabilir, okuması yan etkisiz tam cell'lerden oluşmalıdır |

`SOURCE<FC00` yalnız yönlendirme sınıfını seçer: kullanılmayan bir adres alanı bu koşulla legal olmaz.

### Sabit telemetry penceresi

```text
C_ADDR_WIDTH = 16
C_TELEMETRY_REG_BASE = 0xFC00
C_REG_MAP_SIZE_BYTES = 0x0400
C_TELEMETRY_REG_END_EXCLUSIVE = 0x10000
TOTAL_RAM_SIZE <= 0xFC00
```

`C_TELEMETRY_REG_END_EXCLUSIVE` natural veya 17-bit sınır değeri olarak gösterilir; wire adresi, iç adres ve LENGTH 16 bittir.

## Register görünümü

REG_MAP'in native penceresi 0x0000..0x03FF'tir; 16-bit wire alanı 0x0400..0xFFFF aralığına native REG erişimini legal yapmaz.

Tekil adresler açıkça yazılır; tekrarlı gruplar base, stride ve üye sayısıyla [açılım kuralına](../01_GENERATOR/communication_artifact_generator.md#group-expansion) göre açılır. Diagnostic (`role=DIAG_COUNTER`) grubu yalnız `member_names` dalıyla tanımlanır ve üye sayısı `member_names` uzunluğundan türetilir. Cell boyutu ve çakışma kontrolleri grup sınırlarının dışında da yapılır. Aşağıdaki tablodaki başlangıç adresleri, boyutlar ve boşluk aralıkları varsayılan profil değerleridir. Başlangıç adresleri ve boşluk aralıkları USER CONFIG'te düzenlenebilir; cell boyutları kendi rol kısıtlarına tabidir. MODE ve PROTOCOL_VERSION rollerinin [bütün desteklenen profillerde zorunlu 4-byte genişliği](../01_GENERATOR/communication_artifact_generator.md#izinli-değerler-ve-kombinasyonlar), boyutların düzenlenebilirliğinin dışındadır. Diğer cell boyutları kendi kısıtları içinde düzenlenebilir. 0x0000..0x03FF native pencere sınırı sabit profil değeridir ve düzenlenebilir değildir.

| Alan (varsayılan profil) | Başlangıç | Boyut veya davranış |
|---|---|---|
| MODE | 0000 | 4B |
| DIAG_CONTROL | 0004 | 4B |
| PROTOCOL_VERSION | 0008 | 4B |
| DESC tablo | 0100 | 64B |
| ERROR_STATUS | 0200 | 4B |
| Diagnostic snapshot | 0300 | 104B |
| Reserved counter slotu | 0x031C | Okunabilir, sabit sıfır; genel adres boşluğu (hole) değildir |
| Diagnostic sonrası ilk boşluk | 0x0368 | Hole |

Diagnostic snapshot, `SNAPSHOT_CLEAR` ile LIVE sayaçlardan kopyalanan 26 sayaç slotundan oluşur; reserved counter slotu bunlardan biridir.

## Byte düzeni

| Veri | Byte eşlemesi |
|---|---|
| 64-bit mantıksal RAM word'ü `0x1122334455667788` | COMM +0..+7 byte'ları `11 22 33 44 55 66 77 88` olmalıdır |
| Native 32-bit register | base+0 adresindeki byte bit 31:24'ü taşır |

Controller ve TX serializer byte'ları artan byte adresi sırasıyla aktarır.

Asimetrik TDPRAM primitive'inin doğal lane sırası bu eşlemeyi sağlamayabilir; sistem RAM wrapper'ında veya hedef bellek sınırında sabit lane bağlantısı ya da düşük adres bitleriyle lane permütasyonu gerekebilir: [Fiziksel RAM sözleşmesi](../02_RTL_MODULES/communication.md).

Bu eşleme veri formatını değiştirmez ve hedef IP üzerinde iki yönde de kontrol edilmelidir. Package constant'ı tek başına fiziksel big-endian eşlemeyi kanıtlamaz.

## RAM yapılandırması ve yerleşim

RAM yapılandırması için `RegionDef(name,code)` ve `AliasDef(name,code,word_count)` yeterlidir; RAM alias'ına zorunlu parametre sözlüğü eklenmez.

| Girdi | Kural |
|---|---|
| `word_count` | Pozitif tam sayı; bool veya float kabul edilmez |
| ASCII `code` | Açıkça verilir, otomatik atanmaz; tek printable ASCII karakter, 0x21..0x7E; yerleşimden bağımsızdır |
| Region kodları | Region'lar arasında unique |
| Alias kodları | Alias'lar arasında unique; region kodlarıyla aynı karakteri kullanabilir |
| VHDL sembolleri | Büyük-küçük harf ayrımı olmadan unique ve geçerli identifier; isimler sessizce dönüştürülmez |

Her region aynı alias listesini kopyalar ve her alias'ın boyutu `word_count*8` byte'tır. Alias'lar boyutu azalan sırayla, eşit boyutta tanım sırasıyla dizilir: ilk alias region içinde 0'dan, sonraki her alias bir öncekinin bitişinden (`previous_end`) başlar. Bu nedenle bütün alias başlangıçları ve region boyutu 8 byte hizalıdır; padding sıfırdır. Boyuta göre sıralama alan kazandırmaz. Region'lar config sırasıyla, 0'dan başlayarak bitişik yerleştirilir.

```text
REGION_SIZE = sum(alias_size_bytes)
REGION_BASE(i) = i * REGION_SIZE
TOTAL_RAM_SIZE = REGION_COUNT * REGION_SIZE
```

`C_RAM_MAP` her legal region ve alias için `region_code`, `alias_code`, `ram_block_base`, `alias_size_bytes` alanlarını tutar.

Block'ların çakışmaması ve pozitif boyutlu olması statik olarak garanti edilir. Çakışmaları gizlemek için ilk eşleşmeyi seçen bir politika kullanılamaz.

## Host görünür veri

Host, normal GET_RAM ve SET_RAM için yalnız wire kimliklerini (REGION ve ALIAS kodlarını) kullanır.

RAM telemetry descriptor'ını hazırlayan host için `telemetry_source_base` JSON'da ve ICD telemetry tablosunda zorunludur; yalnız debug amaçlı değildir.

Sabit ASCII kodlara rağmen RAM yerleşimi değişince telemetry fiziksel kaynak adresleri değişebilir; bu nedenle aynı sürüme ait eşleşen dosyalar birlikte kullanılmalıdır.

## Adres eşleme akışları

RX tarafı ileri eşlemeyi bütün tablo üzerinde durum tutmayan bir aramayla yapabilir. TX tarafında GET_RAM ters eşlemesi, her clock'ta bir tablo kaydını inceleyen durumlu bir sıralı taramadır; bütün tabloyu dolaşan package fonksiyonunu TX'te tek clock'ta çağırmak sıralı tarama sayılmaz.

```text
forward: (REGION,ALIAS) -> (base,size)
request: offset mod 8=0, length>0, length mod 8=0,
         offset+length<=size, length<=service_limit
reverse: base<=addr AND addr+length<=base+size AND (addr-base) mod 8=0
result:  region,alias,offset=addr-base
```

GET_RAM duplicate denetiminin anahtarı (key) block base'dir; `OFFSET` ve `LENGTH` anahtara katılmaz. Üretici yalnız paket içinde geçerli bir anahtar sağlıyorsa, [GET_RAM_DUPLICATE_GUARD](../02_RTL_MODULES/get_ram_duplicate_guard.md) seen listesinin (WINDOWED (MODE=0) modunda, her `EPOCH_CLEAR_P` ile boşalan 1000000 clock'luk duplicate epoch içinde ACCEPT almış tekil anahtarlar) kapasitesi için `seen capacity=block_count` yeterlidir.

## Tutarlılık ve kapasite sınırları

`SOURCE` + uzunluk, base + size ve native adres + uzunluk toplamları, operandlar genişletildikten sonra hesaplanır.

Sekiz descriptor'ın 16-bit uzunluk alanlarının toplamı en az 19 bitlik bir toplayıcı gerektirir; bunun yerine toplam, daha küçük bir yapısal limitle erken kontrol edilerek sınırlanabilir.
