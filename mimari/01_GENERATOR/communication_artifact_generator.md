# Communication artifact generator uygulama sözleşmesi

`communication_artifact_generator.py`, haberleşme sisteminin config, adres haritası ve protokol tanımından türeyen dosyaları tek bir Python çağrısıyla üreten tek uygulama dosyasıdır. Program başındaki USER CONFIG bölümünü ve program içinde tek yerde tutulan PROTOCOL_SPEC verisini doğrular, bunlardan değiştirilemez tek bir normalized model kurar ve seçili bütün çıktıları bu modelden üretir. Geçersiz girdi hiçbir çıktı yayımlanmadan reddedilir; doğrulanmış çıktılar önce aynı filesystem'deki geçici bir kardeş dizine yazılır, yeniden açılarak denetlenir ve henüz var olmayan PATH'e tek rename ile yayımlanır; PATH zaten varsa çağrı reddedilir.

## Amaç, kapsam ve çalışma sözleşmesi

Program dosyası fonksiyon ve sınıf içerebilir; VHDL, ICD ve JSON için ayrı kod üretici uygulamaları oluşturulmaz. Program [Genel mimari](../00_GENEL_MIMARI/haberlesme_sistemi_genel_mimarisi.md) ve [ICD içerik sözleşmesi](../03_PROTOCOL_ICD/icd_content_spec.md) kurallarını uygular.

Program GUI'nin kullandığı veri JSON'unu da üretir; RTL entity veya FSM, bitstream, bağımsız test altyapısı ya da GUI uygulaması üretmez. Word ve Excel çıktıları paket yazma ve çözme bilgisini içerir, RTL mimarisini içermez.

```text
python communication_artifact_generator.py --check
python communication_artifact_generator.py --out generated --icd both
python communication_artifact_generator.py --out demo_output --icd xlsx --demo
```

| Seçenek | Davranış |
|---|---|
| `--check` | Yapılandırmayı ve normalized modeli doğrular. `--out` verilmiş olsa bile hiçbir dosya yazmaz ve yayımlamaz. |
| `--out PATH` | Yeni çıktı kümesinin kök dizinidir; kaynak MD dizini olamaz. `--check` dışındaki her çağrıda (`--demo` dahil) zorunludur. Verilmezse çağrı exit 2 ile reddedilir. |
| `--icd xlsx\|docx\|both\|none` | Son kullanıcı belgesini seçer; varsayılan `both`'tur. `none` Office çıktısını yalnız kullanıcı açıkça seçtiğinde kapatır. Eksik dependency bu seçimin yerine geçmez. |
| `--demo` | Sabit DEMO model kümesini kullanır ve çıktıları üretim dışı işaretler. |

```text
generated/
  rtl/
    comm_address_config_pkg.vhd
    mem_layout_pkg.vhd
    ram_address_map_pkg.vhd
    reg_address_map_pkg.vhd
  host/
    host_memory_map.json
  icd/
    Host_FPGA_ICD.xlsx       # seçildiyse
    Host_FPGA_ICD.docx       # seçildiyse
```

`icd_ram_map.md`, `golden_vectors.md`, verification klasörü ve yeni tasarım MD'leri zorunlu değildir. Golden frame hesapları ICD örneklerine aktarılır.

STDOUT şunları gösterir: profil adı ve hash, region, alias, block ve register sayıları, RAM byte miktarı, seçili çıktılar ve üretim ya da demo durumu. Her hata mesajı ilgili config yolunu ve hatanın sebebini içerir. Sessizce varsayılan değer kullanmak ve yarım başarıyla bitmek yasaktır.

| Exit | Anlam |
|---:|---|
| 0 | Başarı |
| 2 | Girdi veya şema hatası |
| 3 | Model veya limit hatası |
| 4 | Emitter, IO veya dependency hatası |

Seçili bir Office formatının serializer dependency'si eksikse generator yalnız o format için açıklayıcı bir hata verir; bozuk veya boş dosya yayımlanmaz.

## Girdi yapılandırması ve şema

### USER CONFIG ve DEMO

Programın başında düzenlenebilir tek bir USER CONFIG bölümü bulunur. Güvenilmeyen dış Python dosyası için `eval` veya `exec` gerekmez. İleride eklenecek dosya tabanlı config katı bir veri şeması kullanır; ikinci bir config biçimi bu sürümde zorunlu değildir.

| Bölüm | Kural |
|---|---|
| USER CONFIG | METADATA, SYSTEM_CONFIG, SERVICE_LIMITS, REGIONS, ALIASES, REGISTERS, REGISTER_GROUPS ve DIAGNOSTIC_BINDINGS içerir. |
| PROTOCOL_SPEC | Programda tek yerde tutulan sabit veridir; emitter'larda literal olarak çoğaltılmaz. |
| METADATA | `protocol_version`, `map_revision` ve `profile_name` açıkça yazılmış USER CONFIG girdileridir. [Metadata kaynak kaydındaki](../00_GENEL_MIMARI/source_of_truth_ve_artifact_uretimi.md#metadata) UK-02 değerleri METADATA bölümünün düzenlenebilir varsayılan içeriğidir. |
| REGIONS, ALIASES | Production kodları ve ALIASES `word_count` değerleri [RAM production kataloğuna](../03_PROTOCOL_ICD/ram_interface_spec.md#region-ve-alias-katalogları) uyan, açıkça yazılmış USER CONFIG girdileridir. Katalogdaki word_count değerleri (UK-11) ve tanım sırası, REGIONS ve ALIASES bölümlerinin düzenlenebilir varsayılan içeriğidir. |

[Concrete REG kataloğu](#concrete-reg-kataloğu), REGISTERS ve REGISTER_GROUPS bölümlerinin düzenlenebilir varsayılan içeriğidir; MODE ve PROTOCOL_VERSION rollerinin [zorunlu 4-byte genişliği](#izinli-değerler-ve-kombinasyonlar) bu düzenlenebilirliğin dışındadır. Maske regresyonlarının koştuğu config [Yerel kontroller ve kabul ölçütleri](#yerel-kontroller-ve-kabul-ölçütleri) bölümünde belirtilir.

Generator Markdown ve bağlam (context) metnini config olarak ayrıştırmaz, kodları sıraya veya isme göre atamaz ve eksik ASCII değerini doldurmaz.

| DEMO içeriği | Kural |
|---|---|
| RAM eşlemesi | [ICD örneklerindeki](../03_PROTOCOL_ICD/crc_and_examples_spec.md#icdde-bulunması-gereken-örnekler) X/A eşlemesi: REGIONS yalnız `DEMO_REGION` (ASCII `X`, 0x58), ALIASES yalnız `DEMO_ALIAS` (ASCII `A`, 0x41, `word_count=4`, 32 byte) içerir. |
| Sürüm | 0.0.0 |
| `map_revision`, `profile_name` | DEMO'ya ait sabit değerler: `map_revision="DEMO"`, `profile_name="DEMO"` |
| Kullanıcı bölümleri | Bölümlerin tamamı; REGISTERS içinde MODE (address 0x0000) ve PROTOCOL_VERSION (address 0x0008) `size_bytes=4` ile tanımlıdır, DIAGNOSTIC_BINDINGS dahildir. Sabit DEMO kümesinde MODE ve DESCRIPTOR resetleri sayısal 0'dır. Sabit DEMO kümesinde PROTOCOL_VERSION cell'inin reseti PROTOCOL_VERSION özel metnidir. REGISTER_GROUPS tek `role=DIAG_COUNTER` grubunu `member_names` dalıyla içerir. |
| Örnek değerler | Referans frame'ler için gereken değerler. Telemetry örneğinin RAM kaynağı `DEMO_REGION`/`DEMO_ALIAS` OFFSET 16, LENGTH 8; REG kaynağı PROTOCOL_VERSION cell'idir (LENGTH 4). |
| Dört servis tavanı | 512 varsayılanları; [statik doğrulama](#statik-doğrulama-ve-hata-davranışı) aralıklarıyla uyumludur. |
| SYSTEM_CONFIG | Sabit `0xFC00/0x0400` profili; `max_telemetry_payload_bytes` açıkça 512 yazılır. |

Normal mod DEMO kümesine erişmez. `--demo` USER CONFIG'in tamamını DEMO kümesiyle değiştirir; ikisini kısmen birleştirmez ve eksik değer doldurmaz. [Üretim kuralları](../00_GENEL_MIMARI/source_of_truth_ve_artifact_uretimi.md#üretim-ve-bağımlılık-sırası) uyarınca çalışma çıktısı ve host JSON dahil bütün çıktılar `production=false` ve `DEMO` olarak işaretlenir. DEMO'da yalnız [statik doğrulamada](#statik-doğrulama-ve-hata-davranışı) normal moda özgü tutulan üretim metadata, ASCII ve açıklama koşullarından muafiyet vardır. MODE, DESCRIPTOR ve PROTOCOL_VERSION reset-protokol tutarlılığı denetimi normal modla aynı biçimde etkin kalır ve ihlali exit 2'dir. DEMO muafiyetleri [rol genişliği model denetimini](#statik-doğrulama-ve-hata-davranışı) kaldırmaz; diğer girdi koşulları geçerliyken bu denetimin ihlali exit 3'tür. Diğer statik doğrulamalar da uygulanır. `--out` kuralı DEMO'da da geçerlidir ([çalışma sözleşmesi](#amaç-kapsam-ve-çalışma-sözleşmesi)). DEMO, [sekiz DEMO referans frame'ini](../03_PROTOCOL_ICD/crc_and_examples_spec.md#demo-referans-frameleri) birebir üretir.

RAM alias'ı parametre sözlüğü içermez; `word_count` kullanıcı girdisidir. Generator bilinmeyen uygulama verisine otomatik olarak double, float, gain, limit veya fiziksel nicelik anlamı atamaz.

### Canonical tipler

`frozen=True` nesnenin içindeki değiştirilebilir alanları tek başına korumaz; bu nedenle enum çiftleri ve field listeleri tuple olarak tutulur. Type hint'ler doğrulamanın yerine geçmez. Kullanılan Python sürümü koddaki union ve tip sözdizimini desteklemelidir.

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class RegionDef:
    name: str
    code: str

@dataclass(frozen=True)
class AliasDef:
    name: str
    code: str
    word_count: int

@dataclass(frozen=True)
class FieldDef:
    name: str
    lsb: int
    width: int
    description: str = ""
    enum_values: tuple[tuple[int, str], ...] = ()
    enum_closed: bool = False
    reserved: bool = False

@dataclass(frozen=True)
class RegDef:
    name: str
    address: int
    size_bytes: int
    access: str
    description: str = ""
    reset: int | str = 0
    role: str = "ORDINARY"
    read_shape: str = "FULL_CELL_ONLY"
    write_shape: str = "FULL_CELL_ONLY"
    read_effect: str = "NORMAL"
    write_effect: str = "NORMAL"
    commit_domain: str = "NONE"
    fields: tuple[FieldDef, ...] = ()

@dataclass(frozen=True)
class RegGroupDef:
    name: str
    base_address: int
    stride_bytes: int
    size_bytes: int
    access: str
    count: int | None = None
    member_names: tuple[str, ...] = ()
    member_descriptions: tuple[str, ...] = ()
    description: str = ""
    reset: int | str = 0
    role: str = "ORDINARY"
    read_shape: str = "FULL_CELL_ONLY"
    write_shape: str = "FULL_CELL_ONLY"
    read_effect: str = "NORMAL"
    write_effect: str = "NORMAL"
    commit_domain: str = "NONE"
    fields: tuple[FieldDef, ...] = ()

# DIAGNOSTIC_BINDINGS: tuple[DiagnosticBindingDef, ...]
@dataclass(frozen=True)
class DiagnosticBindingDef:
    member_name: str  # tek role=DIAG_COUNTER grubunun RegGroupDef.member_names içindeki ad; ikinci count/slot girdisi yok
    event: str | None = None  # RESERVED_RAM_ACCESS için None
    status_bit: int | None = None  # ERROR_STATUS bit0..7; RESERVED_RAM_ACCESS için None
    source_description: str = ""
```

### İzinli değerler ve kombinasyonlar

| Alan | Değer ve koşul |
|---|---|
| `access` | RO, RW, WO; temel erişim kapısıdır. |
| `read_shape`, `write_shape` | V1 üretim profilinde yalnız FULL_CELL_ONLY izinlidir. PARTIAL_ALLOWED, erişim birimi ve ayrı gereksinimi tanımlanmadan açılmaz. |
| `read_effect` | NORMAL, CLEAR |
| `write_effect` | NORMAL, COMMAND, W1C. Concrete V1 kataloğu W1C cell gerektirmez. RO cell'de NORMAL, yazma izni vermeyen etkisiz bir yer tutucu olabilir. |
| `commit_domain` | NONE, MODE, DESCRIPTOR; Python ve JSON aynı yazımı kullanır. REG_ADDRESS_MAP_PKG'deki VHDL `t_reg_commit_domain` literal'leri COMMIT_NONE, COMMIT_MODE, COMMIT_DESCRIPTOR'dır. |
| `role` | ORDINARY, MODE, DIAG_CONTROL, PROTOCOL_VERSION, DESCRIPTOR, ERROR_STATUS, DIAG_COUNTER. MODE rolü MODE domain'ini, DESCRIPTOR rolü DESCRIPTOR domain'ini gerektirir. |
| `size_bytes`: MODE ve PROTOCOL_VERSION | `role=MODE` veya `role=PROTOCOL_VERSION` olan her cell için yalnız `size_bytes=4` kabul edilir. Kural üye adlarından bağımsızdır; doğrudan tanımlar ve açılmış grup üyeleri dahil bütün desteklenen normal ve DEMO profillerinde geçerlidir. Diğer girdi koşulları geçerliyken 4 dışındaki pozitif genişlik [statik doğrulamada](#statik-doğrulama-ve-hata-davranışı) Türetilmiş model sınıfında exit 3 ile reddedilir. |
| `reset` | Cell genişliğine sığan unsigned integer veya tek özel metin olan PROTOCOL_VERSION. Başka hiçbir ifade metni çalıştırılmaz. MODE ve DESCRIPTOR rollerinde bütün desteklenen profillerde, normal üretimde ve DEMO'da yalnız sayısal 0 kabul edilir; kısıt üye adlarına bağlı değildir. Genişliğe sığan sıfır dışı değer [statik doğrulamada](#statik-doğrulama-ve-hata-davranışı) reset ile protokol arasında tutarsızlık olarak exit 2 ile reddedilir. `role=PROTOCOL_VERSION` cell'inde bütün desteklenen profillerde, normal üretimde ve DEMO'da yalnız PROTOCOL_VERSION özel metni kabul edilir; kısıt üye adına değil role bağlıdır. Bu cell'e verilen, genişliğe sığan sayısal değer [statik doğrulamada](#statik-doğrulama-ve-hata-davranışı) reset ile protokol arasında tutarsızlık olarak exit 2 ile reddedilir; reset taşması mevcut Türetilmiş model sınıfında kalır. |

Şu kombinasyonlar reddedilir: WO ile CLEAR, RO ile COMMAND veya W1C ve yan etkili bir effect ile shadow domain. Sıradan (ORDINARY) doğrudan RW cell destekleniyorsa NORMAL storage davranışını kullanır.

### İsimler ve kodlar

İsimler dönüştürülmeden VHDL basic identifier kurallarına uymalıdır: harfle başlar, yalnız harf, rakam ve tek underscore içerir. Sonda veya ardışık underscore, büyük-küçük harf ayrımı gözetilmeden oluşan çakışma ve reserved word yasaktır. Generator ürettiği adlarda güvenli sabit önekler kullanır.

| Alan | Kural |
|---|---|
| Record erişim alanı | Adı `host_access`'tir; `access` kullanılmaz. |
| `code` | ASCII `0x21..0x7E` aralığında tek karakterdir. Null, boşluk, çok byte'lı UTF-8 ve iki karakter reddedilir. Region kodları kendi aralarında, alias kodları kendi aralarında benzersizdir; bir region ile bir alias aynı karakteri kullanabilir. |

## SYSTEM_CONFIG, servis tavanları ve sürüm

| Girdi | Değer veya kural |
|---|---|
| `addr_width` | Sabit profil: 16 |
| `comm_bytes_per_addr` | Sabit profil: 1 |
| `algo_bytes_per_addr` | Sabit profil: 8 |
| `telemetry_reg_base` | Sabit profil: `0xFC00`; dinamik base yoktur. |
| `reg_map_size_bytes` | Sabit profil: `0x0400` |
| `max_telemetry_payload_bytes` | SYSTEM_CONFIG'te açıkça yazılır. Düzenlenebilir compile-time varsayılanı 512'dir; sabit profil değeri değildir. |
| `max_set_ram_bytes`, `max_get_ram_bytes`, `max_set_reg_bytes`, `max_get_reg_bytes` | Her birinin compile-time varsayılanı 512 byte'tır. Bütün üretilen tüketicilere ortak aktarılır; entity generic bağlantıları aynı sabitleri kullanır. |
| `TELEMETRY_DESCRIPTOR_COUNT` | Descriptor grubunun [statik doğrulamada](#statik-doğrulama-ve-hata-davranışı) denetlenen açılmış üye sayısından (slot sayısı) türetilir; `member_names` dalındaki `count=None` girdisi kullanılmaz. |
| `REG_CELL_COUNT` | Açılmış cell listesinden türetilir. |
| Diagnostic slot sayısı | Üye listesinden türetilir; SYSTEM_CONFIG'te ikinci bir sayı literal'i yoktur. |
| `protocol_version` | METADATA girdisi `(major,minor,patch)`; her parça `0..255`. |
| `map_revision`, `profile_name` | METADATA'nın zorunlu, boş olmayan, kullanıcının yazdığı sürüm metinleridir. Generator bunlar için varsayılan veya örnek değer üretmez. |
| `VERSION_WORD` | `(major<<24)\|(minor<<16)\|(patch<<8)` |
| JSON sürüm metni, PROTOCOL_VERSION değeri ve reset'i | Aynı sürüm girdisinden türetilir. |

| Host akışı | Kapasite önkoşulu |
|---|---|
| 64 byte'lık descriptor profilini tek işlemle yazma ve aktif tabloyu tam geri okuma | `max_set_reg_bytes >= 64` ve `max_get_reg_bytes >= 64` olmalıdır; [telemetry profil kurma prosedürü](../03_PROTOCOL_ICD/telemetry_interface_spec.md#profil-değiştirme-prosedürü) uygulanır. |

Bu önkoşul genel bir servis minimumu veya üretim ret koşulu değildir; daha dar profillerde prosedürün tamamlanması garanti edilmez.

V1 protokolünde adres genişliği ve port oranları serbestçe değiştirilemez. Sabit profil doğrulaması bu oranları ve iki sabit adres ve pencere değerini kapsar, payload tavanını kapsamaz. Aralıklar ve ret koşulları [statik doğrulamada](#statik-doğrulama-ve-hata-davranışı) tanımlıdır.

Kapasite limitleri timing rezervi değildir. Baud ve 8N1 kullanıcı link bilgisi PROTOCOL_SPEC'tedir. Q/J/W katsayı hesapları generator dışında, Engine ve Scheduler config'indedir.

00/00 REG kodlamasına geçen ürün, eski X/R protokol sürümüyle eşdeğer olarak yayımlanmaz. Nihai sürüm kullanıcının sürüm girdisidir.

Mevcut ürün seçimleri [ürün entegrasyon girdilerinde](../02_RTL_MODULES/communication.md#ürün-entegrasyon-girdileri) tanımlıdır. Gerçek bileşimden ölçülecek veya türetilecek sonlu Q/J/W, guard, observation ve normal SET_REG süre sınırları [açık ölçüm ve entegrasyon işleridir](../02_RTL_MODULES/communication.md#açık-ölçüm-ve-entegrasyon-işleri). Elle yazılan timing profilinin sahipliği ve türetme bağları [ortak package sözleşmesinde](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#comm_engine_config_pkg-ve-scheduler-profil-bağları) tanımlıdır.

## Register grubu açılımı ve field modeli

### Group expansion

| Girdi | Açılım kuralı |
|---|---|
| `count` verilmiş ve `count>0` | `member_names` boş olmalıdır. Üye adları `<RegGroupDef.name>_<i>` biçiminde, i=0..count-1 için türetilir. Bu dal `role=DIAG_COUNTER` grubuna uygulanmaz. |
| `count` verilmiş (None değil) ve `member_names` boş değil | Girdi [girdi sınıfında](#statik-doğrulama-ve-hata-davranışı) exit 2 ile reddedilir; açılım üretilmez. |
| `count=None` ve `member_names=()`, ya da `count<=0` | Girdi [girdi sınıfında](#statik-doğrulama-ve-hata-davranışı) exit 2 ile reddedilir; boş açılım üretilmez. |
| `member_names` verilmiş | `count=None` olmalıdır; sayı `len(member_names)` değerinden türetilir. Diagnostic slot adları (26 elemanlı diagnostic sayaç dizisindeki konumların adları) korunur; ikinci bir sayı girdisi yoktur. |
| `member_descriptions` verilmiş | Sayısı üye adı sayısına eşittir. Üretim ICD'sinde her üyenin açıklaması veya anlamlı bir ortak açıklama gerekir. |
| Üye adresi | `base_address+i*stride_bytes`; boy bütün üyelerde aynıdır; `stride>=size`. `stride>size` ise üyeler arasında boşluk kalır. Bu boşluk, descriptor grubunda [64 byte'lık tek descriptor yazmasının yerleşim önkoşulunu](../03_PROTOCOL_ICD/telemetry_interface_spec.md#profil-değiştirme-prosedürü), diagnostic grubunda [Full64 diagnostic okumasının yerleşim önkoşulunu](#paket-crc-ve-örnek-yardımcıları) sağlamaz. |
| DESCRIPTOR grubu | Adla değil `role=DESCRIPTOR` ile bulunur; tam olarak bir grup olmalıdır. Sıfır veya birden fazla `role=DESCRIPTOR` grubu statik doğrulamada Türetilmiş model sınıfında exit 3 ile reddedilir. Açılmış üye sayısı (slot sayısı) 8 ve `size_bytes=8` config'ten bağımsız sabit değerlerdir ve [statik doğrulamada](#statik-doğrulama-ve-hata-davranışı) exit 3 ile denetlenir. Slot sayısı `count` dalında `count`, `member_names` dalında (`count=None`) `len(member_names)` değeridir. Varsayılan profilde `base=0100` ve `stride=8`'dir; bu iki değer düzenlenebilir. Count dalıyla türetilen adlar [Concrete REG kataloğundaki](#concrete-reg-kataloğu) varsayılan profilin `DESC_0..7` adlarıyla tutarlıdır. |
| DIAG_COUNTER grubu | Adla değil `role=DIAG_COUNTER` ile bulunur; tam olarak bir grup olmalıdır. Sıfır veya birden fazla DIAG_COUNTER grubu DESCRIPTOR grubu ihlaliyle aynı sınıf ve exit koduyla (Türetilmiş model, exit 3) reddedilir. Grup yalnız `member_names` dalıyla tanımlanır; `count` dalı [girdi sınıfında](#statik-doğrulama-ve-hata-davranışı) exit 2 ile reddedilir. Diagnostic binding üyeliği, slot adları ve sırası `member_names`'ten gelir. |
| `RegGroupDef.fields=()`, `access`, `size_bytes` | İki adlandırma dalında da üyeler boş `fields` ile grubun `access` ve `size_bytes` değerlerini alır. |
| `RegGroupDef.fields` dolu, `access`, `size_bytes` | İki adlandırma dalında da her açılan üye grubun FieldDef tuple'ını değiştirmeden ve grubun `access` ve `size_bytes` değerleriyle alır. Üye maskeleri [Field modeli](#field-modeli) kuralıyla model builder'da üye başına türetilir. |

Açılan üyeler RegDef modeline dönüştürülür; RTL grup üretici sınıfını bilmez. Boş ve dolu `fields` aktarımı [yerel kabul kontrollerinde](#yerel-kontroller-ve-kabul-ölçütleri) denetlenir.

### Field modeli

| Alan veya değer | Kural |
|---|---|
| `lsb` | Sayısal cell'in bit numarasıdır; byte'a göreli değildir. |
| `msb`, `mask` | `msb=lsb+width-1`; `mask=((1<<width)-1)<<lsb`. Field'ların örtüşmesi ve cell dışına taşması yasaktır. |
| `enum_values` | Değerler `0..2^width-1` aralığında ve benzersizdir; etiketler aynı field içinde benzersizdir. |
| `enum_closed=True` | Listede olmayan girdi değeri semantik olarak reddedilir. |
| `enum_closed=False` | Enum yalnız bir etiket sözlüğüdür. |
| `reserved` field | Enum taşımaz; okunan değeri 0'dır, yazılan değer yok sayılır. |
| `WRITE_MASK` | RO cell'de 0'dır. RW veya WO cell'de açık field veya reserved tanımı varsa tanımlı ve reserved olmayan bitlerin birleşiminden türetilir. |
| İçeriği yorumlanmayan cell: `fields=()`, `W=8*size_bytes` | Bütün bitler örtük olarak tanımlı ve reserved olmayan sayılır; `RESERVED_MASK=0`. RW ve WO için `WRITE_MASK=(1<<W)-1`, RO için `WRITE_MASK=0`. |

Concrete V1 register'larının bütün bitleri field veya reserved olarak açıklanır. Yeni bir içeriği yorumlanmayan register'da `fields` boş kalır ve ICD değerin cell'in tamamı olduğunu belirtir. Sentetik FieldDef veya adlandırılmamış bit anlamı üretilmez. Field düzeyinde ayrı bir erişim modeli yoktur; cell'in [erişim, effect, domain ve FULL_CELL_ONLY kuralları](#izinli-değerler-ve-kombinasyonlar) geçerlidir. İçeriği yorumlanmayan cell'lerin maske kuralı yeni bir cell veya kısmi erişim desteği gerektirmez.

## Concrete REG kataloğu

Bu katalog, [USER CONFIG](#user-config-ve-demo) REGISTERS ve REGISTER_GROUPS bölümlerinin düzenlenebilir varsayılan profilidir; sabit profil sınıfında değildir. MODE ve PROTOCOL_VERSION rollerinin [bütün desteklenen profillerde zorunlu 4-byte genişliği](#izinli-değerler-ve-kombinasyonlar), bu düzenlenebilirliğin istisnasıdır ve [statik doğrulamada](#statik-doğrulama-ve-hata-davranışı) denetlenir. MODE ve DESCRIPTOR rollerinin [sayısal 0 resetleri](#izinli-değerler-ve-kombinasyonlar), bütün desteklenen normal ve DEMO profilleri için zorunlu istisnadır; adres, rol ve yerleşimin düzenlenebilirliği bu reset kısıtını kaldırmaz. `role=PROTOCOL_VERSION` cell'inin reseti de bütün desteklenen normal ve DEMO profillerinde yalnız PROTOCOL_VERSION özel metnidir; bu kısıt da düzenlenebilirlikle kaldırılmaz. Config'ten bağımsız denetlenenler [Statik doğrulama ve hata davranışı](#statik-doğrulama-ve-hata-davranışı) bölümünde sayılır.

| Rol veya ad | Address | Size | Access | Etki; domain |
|---|---:|---:|---|---|
| MODE | 0000 | 4 | RW | NORMAL; MODE |
| DIAG_CONTROL | 0004 | 4 | WO | COMMAND; NONE |
| PROTOCOL_VERSION | 0008 | 4 | RO | NORMAL; NONE |
| DESC_0..7 | 0100+i*8 | 8 | RW | NORMAL; DESCRIPTOR |
| ERROR_STATUS | 0200 | 4 | RO | CLEAR; NONE |
| 26 diagnostic snapshot slotu (`role=DIAG_COUNTER`; `member_names` dalıyla tanımlanır, adlar register arayüzündeki diagnostic adlarıdır, RESERVED_RAM_ACCESS slot 7 dahil) | 0300+i*4 | 4 | RO | NORMAL; NONE |

| Cell: field | Bitler ve davranış | Reset |
|---|---|---|
| MODE: MODE_VALUE | FieldDef `lsb0 width32`; enum `{0:WINDOWED,1:FREE}`, `enum_closed=True`. Üst bitleri yok sayılan reserved bitler yapmak yalnız 0 ve 1 kabul eden semantiği bozar ve yasaktır. | 0 |
| DIAG_CONTROL: SNAPSHOT_CLEAR | Bit0; 31:1 reserved. 1 değeri snapshot-and-clear komutudur: diagnostic snapshot slotları bu komutla LIVE sayaçlardan kopyalanan değerleri tutar. 0 değeri etkisizdir; host okuması geçersizdir. | 0 |
| PROTOCOL_VERSION | MAJOR 31:24, MINOR 23:16, PATCH 15:8, RESERVED 7:0 | PROTOCOL_VERSION |
| DESC | ENABLE bit56; reserved 63:57 ve 55:48; SOURCE 47:32; `LENGTH` 31:16; reserved 15:0. İlk byte'ın bit0'ı ENABLE'dır. | Bütün bitler 0 |
| ERROR_STATUS | Bit0..7 olay gruplarıdır; 31:8 reserved. | 0 |
| Sayaç: VALUE | 32 bitin tamamı | 0 |
| `0x031C=RESERVED_RAM_ACCESS` | Concrete, RO, değeri sıfır olan cell; bağlı sayaç olayı yoktur. | 0 |

Diagnostic adları, adresleri ve aggregate sahipliği [register arayüzünde](../03_PROTOCOL_ICD/register_interface_spec.md) tanımlıdır. Olay→slot→status-bit eşlemesi DIAGNOSTIC_BINDINGS'ten üretilir. Pulse sinyallerinin gerçek bağlantısı RTL kompozisyonunda yapılır; generator var olmayan sinyal üretmez.

## Normalized model ve RAM yerleşimi

### Model oluşturma

1. Girdilerin temel değer ve tip doğrulaması yapılır.
2. Gruplar açılır.
3. RAM geometrisi hesaplanır.
4. Concrete REG ve field değerleri hesaplanır; maskeler [Field modeli](#field-modeli) kuralıyla model builder'da bir kez türetilir.
5. Alanlar arası çapraz doğrulama yapılır.
6. Değiştirilemez normalized model oluşturulur.
7. Emitter'lar çalışır.

| Model | İçerik |
|---|---|
| RAM region | Kimlikler, code, indeksler, byte ve word cinsinden base |
| RAM alias | Kimlikler, code, `word_count`, boy, byte ve word cinsinden region offset'i |
| Flat `ram_blocks` | Her region ve alias birleşiminin base, size, `telemetry_source_base` ve geniş değerli `end_exclusive` değerleri. `base`, COMM byte cinsinden [RAM yerleşimindeki](#ram-yerleşimi) `final base` değeridir ([Adres birimlerindeki](../00_GENEL_MIMARI/adresleme_ve_namespace_mimarisi.md#adres-birimleri) RAM_BLOCK_BASE); `telemetry_source_base=base`'dir. ALGO word base JSON'a ve ICD'ye girmez. |
| Registry | Açılmış cell'ler, maskeler, enum semantiği, sayısal reset, `telemetry_readable`, kaynak adresi veya null, açıklama ve diagnostic binding. Maskeler açılmış cell'in `access`, `size_bytes` ve aktarılmış `fields` değerleriyle [Field modeli](#field-modeli) kuralına göre türetilir. Boş `fields` için verilen karar (cell'in tamamının tek değer olması) değiştirilemez normalized registry'de tamamlanır. |

DIAGNOSTIC_BINDINGS normalized modele yalnız [statik doğrulamayı](#statik-doğrulama-ve-hata-davranışı) geçmiş haliyle girer; RESERVED_RAM_ACCESS dışındaki her üye için tam olarak bir binding bulunur. RESERVED_RAM_ACCESS için binding verilmemişse normalized modelde `event` ve `status_bit` None'dır.

Türetilmiş byte adreslerini yalnız model builder hesaplar. REG package, JSON ve ICD emitter'ları boş `fields` kararını ve maskeleri yeniden türetmez; yalnız hex biçimlendirme, metin escape ve tablo düzeni gibi gösterim dönüşümleri yapar.

### RAM yerleşimi

1. Alias'lar `(-size_bytes, original_index)` anahtarıyla sıralanır.
2. Region içinde `cur=0` ile başlanır; her alias için `base=cur`, `size=word_count*8`, `cur=base+size`.
3. `region_size=cur`; her region'ın base'i `declaration index * region_size`'dır.
4. Her region ve alias kaydı için `final base=region_base+alias_offset`; boy alias boyudur.
5. COMM byte base `finalbase`, ALGO word base `finalbase//8`'dir; region ve alias word boyları byte değerlerinin `/8`'idir.
6. Toplam `end<=telemetry_reg_base` olmalıdır; sabit profilde sınır `0xFC00`'dır.

Sabit V1 geometrisinde cursor 0'dan başlayıp her adımda `word_count*8` arttığından 8-byte hizalı kalır; alias base ve region size hesabına ek hizalama eklenmez. Girdi, taşma ve sabit profil doğrulamaları ayrıca uygulanır.

Gerçek fiziksel RAM kapasitesi [Engine kapasite tablosundaki](../02_RTL_MODULES/comm_transaction_engine.md#zamanlama-ve-fiziksel-kısıtlar) bir entegrasyon önkoşuludur ve entegrasyonda doğrulanır.

Fiziksel yerleşim sırası wire code sırasından bağımsızdır. Operandları sabit adres olan bir RTL ifadesi kendiliğinden çalışma zamanı toplayıcısı gerektirmez. Flat `C_RAM_MAP` nihai base değerini taşıdığı için RX'te region ve alias base'lerinin çalışma zamanında toplanmasına gerek kalmaz; istekteki OFFSET çalışma zamanı girdisi olduğundan başlangıç adresi hesabı kalır.

## COMM_ADDRESS_CONFIG_PKG

Package ortak yapısal sabitleri, yapısal kapasiteyi ve kaynak penceresi sınırlarını tanımlar; protokol ve host servis limitlerinin makinece okunan tek sahibidir. Generated package sayısı dörtte kalır ve elle yazılan COMM_PKG bu literal'leri çoğaltmaz.

| Tip veya sabit | Tanım |
|---|---|
| `t_comm_addr` | `unsigned(15 downto 0)` |
| `t_addr_boundary` | 17-bit |
| C_ADDR_WIDTH | Adres genişliği |
| C_COMM_BYTES_PER_ADDR, C_ALGO_BYTES_PER_ADDR | COMM ve ALGO için adres başına byte sayıları |
| C_ADDRESS_SPACE_BYTES | natural 65536 |
| C_TELEMETRY_REG_BASE, C_REG_MAP_SIZE_BYTES | Kaynak penceresi yapılandırması |
| C_TELEMETRY_REG_END_EXCLUSIVE | Model builder'da `telemetry_reg_base + reg_map_size_bytes` değerinden türetilir; emitter hesaplamaz. |
| C_MAX_TELEMETRY_PAYLOAD_BYTES | Telemetry payload tavanı |
| C_MAX_SERVICE_SIZE_SET_RAM/GET_RAM/SET_REG/GET_REG | Dört servis tavanı |
| C_PROTOCOL_VERSION_WORD | Protokol sürüm sözcüğü |
| Sabit protokol alanları | 3 header byte'ı, iki yön byte'ı, beş CMD byte'ı, CRC_POLY, CRC_INIT, CRC_XOROUT ve REF bayrakları |
| UART link referans değerleri | Baud, data bit, parity ve stop. Parity (NONE, EVEN, ODD) ve stop (1, 1.5, 2) kodlarının her değeri adlandırılmış bir generated sabittir. |

Protokol ve UART değerleri PROTOCOL_SPEC'ten serialize edilir; elle literal yazılmaz. Package, [derleme sırasına](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#üretim-ve-bağımlılık-sırası) göre COMM_PKG'den önce derlenir.

Link değerleri [COMM_PKG](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#comm_pkg-ortak-tipleri-ve-sabitleri) enum'larından bağımsız tiplerle yazılır. COMM_CONFIG_PKG enum değerlerini kodlarla, adlandırılmış generated sabitlere açık eşleme yaparak karşılaştırır; `'pos`, `'val` veya elle kopyalanmış literal kullanmaz. Sabit adları ve tip kodlaması uygulayıcının kararıdır.

Package Q/J/W, baud için clock bölücü sayaçları, scheduler durumu veya timing'den türetilen LIMIT(K) içermez; UART link referansları yalnız link sabitleridir.

## MEM_LAYOUT_PKG

| Tip veya değer | Kural |
|---|---|
| `t_region_id`, `t_alias_id` | Sembolik isimli enum'lardır; konuma bağlı wire kodlaması kullanılmaz. |
| Adresler | `t_comm_addr` tipindedir. |
| Miktarlar | Ayrı natural veya positive array'lerde tutulur. Adres ve miktar aynı tipte olmak zorunda değildir. Miktarın taşarak sarması (wrap) engellenir. |

```vhdl
subtype t_layout_addr is unsigned(C_ADDR_WIDTH-1 downto 0);
type t_region_addr_array is array(t_region_id) of t_layout_addr;
type t_alias_addr_array  is array(t_alias_id) of t_layout_addr;
type t_alias_count_array is array(t_alias_id) of positive;
```

| Sabitler | İçerik |
|---|---|
| C_REGION_BASE_COMM, C_REGION_BASE_ALGO | Region base adresleri |
| C_ALIAS_OFFSET_COMM, C_ALIAS_OFFSET_ALGO | Alias offset'leri |
| C_ALIAS_LENGTH_COMM, C_ALIAS_LENGTH_ALGO | Alias uzunlukları |
| C_REGION_SIZE_BYTES, C_TOTAL_RAM_SIZE_BYTES | Byte cinsinden boylar |
| C_REGION_COUNT, C_ALIAS_COUNT | Sayılar |

Adres array'leri initial literal'lerle veya deferred constant ve package body ile tamamlanmalıdır; çözülmemiş (unresolved) constant bırakılamaz. Wire ASCII kodları bu package'a konmaz.

## RAM_ADDRESS_MAP_PKG

```vhdl
type t_ram_map_entry is record
    region_code      : std_logic_vector(7 downto 0);
    alias_code       : std_logic_vector(7 downto 0);
    ram_block_base   : unsigned(C_ADDR_WIDTH-1 downto 0);
    alias_size_bytes : positive;
end record;
type t_ram_map is array(natural range <>) of t_ram_map_entry;
```

| Sabit, helper veya sonuç | Sözleşme |
|---|---|
| C_RAM_BLOCK_COUNT | `region_count*alias_count` |
| C_GET_RAM_LEGAL_BLOCK_COUNT | C_RAM_BLOCK_COUNT'un alias'ıdır; ikinci bir girdi değildir. |
| C_RAM_MAP(0..count-1) | Nihai literal base ve size değerlerini içerir. Kayıt sırası önce region, sonra alias tanım sırasıdır; fiziksel yerleşim sırasıyla aynı olmak zorunda değildir. |
| RX sonucu | `found:boolean, ram_block_base:t_comm_addr, alias_size_bytes:natural`; eşleşme yoksa sonuç `false,0,0`'dır. |
| `find_ram_by_wire` | Durum tutmayan, tabloyu tam dolaşan bir döngü olabilir. |
| `region_present/alias_present` | Region hatasını alias hatasından ayıran helper veya eşdeğer bir tablo taraması sağlanır. |
| `ram_entry_contains_span(entry,addr,length)`, `ram_entry_offset(entry,addr)` | TX için tek kayıt üzerinde çalışan helper'lardır. Uzunluk 0 ise eşleşme sayılmaz. Adres ve bitiş, pozitif size aralığıyla genişletilmiş bit genişliğinde karşılaştırılır. REG_MAP telemetry RAM kaynağı doğrulamasında da kullanılabilir. |

TX state machine her clock'ta bir kayıt seçer; normal TX datapath'ında adresi RAM kaydına eşlemek için bütün tabloyu tarayan ters arama fonksiyonu kullanılmaz.

## REG_ADDRESS_MAP_PKG

| Canonical tip | Değerler |
|---|---|
| t_reg_id | Register kimlikleri |
| t_reg_access | REG_RO, REG_RW, REG_WO |
| t_reg_shape | FULL_CELL_ONLY |
| t_reg_read_effect | READ_NORMAL, READ_CLEAR |
| t_reg_write_effect | WRITE_NORMAL, WRITE_COMMAND, WRITE_W1C |
| t_reg_commit_domain | COMMIT_NONE, COMMIT_MODE, COMMIT_DESCRIPTOR |

```vhdl
type t_reg_map_entry is record
    base_addr     : unsigned(C_ADDR_WIDTH-1 downto 0);
    size_bytes    : positive;
    host_access   : t_reg_access;
    read_shape    : t_reg_shape;
    write_shape   : t_reg_shape;
    read_effect   : t_reg_read_effect;
    write_effect  : t_reg_write_effect;
    commit_domain : t_reg_commit_domain;
end record;
type t_reg_map is array(t_reg_id) of t_reg_map_entry;
```

| Sabit veya değer | Sözleşme |
|---|---|
| C_REG_MAP | `t_reg_id` enum'u ile indekslenir. Adrese göre sıralı dolaşma için üretilmiş sıralı ID array'i eklenebilir; ikinci bir adres tablosu oluşturulmaz. |
| C_REG_RESET_VALUE | En geniş register genişliğinde slv array'dir. Dar bir cell'in sayısal değeri sağa hizalanır, üst bitler 0 ile doldurulur. 64-bit genişlikte Python int değeri 16 hex digit'lik VHDL literal'ine çevrilir; 32-bit VHDL integer dönüşümü kullanılmaz. |
| Field constant'ları | LSB, WIDTH, MSB ve cell genişliğinde MASK üretilir. |
| Enum değeri | Field genişliğinde vector'dür. |
| RESERVED_MASK, WRITE_MASK | Ayrı üretilmiş array'lerdir. |
| MODE kapalı enum helper'ı | 32-bit `{0,1}` değer kümesini kullanır. |
| C_TELEMETRY_DESCRIPTOR_COUNT, C_DESC_BLOCK_BASE, C_DESC_STRIDE_BYTES, C_DIAG_SLOT_COUNT | Aynı modelden türetilir. |
| Olay→status maskesi | Aynı modelden türetilir. |
| Diagnostic slot-index sembolleri | RESERVED_RAM_ACCESS (slot 7) dahil her registry üyesi için, member_names sırasına ve slot indeksine ad üzerinden bağlanan tek bir sembol üretilir. Gerekirse diagnostic base ve stride sabiti üretilir. REG_MAP_PKG'deki `C_DIAG_IDX_*` alias'ları bu sembollere ad üzerinden bağlanır; değer tekrar yazılmaz. |

Diagnostic slot-index ile JSON `diagnostics.slot` aynı normalized model alanından gelir. Sembol adı ve kodlaması uygulayıcının kararıdır.

| Bağ | Referans |
|---|---|
| Diagnostic isim ve indeks | [REG_MAP_PKG ve COMM_ENGINE_PKG](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#reg_map_pkg-ve-comm_engine_pkg) |
| C_DIAG_IDX_* alias'ları | [REG_MAP_PKG ve COMM_ENGINE_PKG](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#reg_map_pkg-ve-comm_engine_pkg) |
| p_diag_vector | [Diagnostic slotları ve canonical indeksler](../02_RTL_MODULES/communication.md#slot-eşlemesi-ve-canonical-indeksler), [tam bağlantı referansı](../02_RTL_MODULES/communication.md#tam-bağlantı-referansı-ve-child-entity-sınırları) |

| Helper | Sözleşme |
|---|---|
| `readable/writable(reg_id)` | Register'ın host tarafından okunup yazılabildiğini belirler. |
| `telemetry_readable(reg_id)` | Register'ın telemetry ile okunabildiğini belirler. |
| `find_cell(addr)` | `found+reg_id` döndürür. Eşleşme yokken dönen reg_id sentinel'i tek başına kullanılmaz; found kontrolü zorunludur. |
| Segment ve tam cell geçerliliği; GET, SET ve telemetry span geçerliliği | Span bir hole'un üzerinden atlayamaz. Dokunulan her cell tamamen kapsanmalıdır. SET, farklı commit/apply sınıflarındaki cell'leri veya yan etkili bir cell'i başka bir cell'le aynı span'de birleştiremez. Telemetry yalnız okunabilir ve okuma etkisi READ_NORMAL olan cell'leri kabul eder. |

RX ve REG_MAP span FSM'i adrese göre sıralı cell'leri tek tek inceleyebilir. Durum tutmayan helper'lar, kontrolün tek clock'ta yapılmasını veya span'in tamamının fonksiyon içinde combinational olarak açılmasını gerektirmez. Package FSM veya storage içermez.

## Host JSON şeması

Bütün sayısal alanlar integer'dır. 64-bit unsigned reset ve mask değerleri ayrıca canonical hex string olarak verilir ve büyük sayılarda asıl temsil hex'tir, çünkü IEEE754 double kullanan tüketicilerde hassasiyet kaybeden 64-bit decimal sayı tek temsil olamaz.

| Root key | İçerik |
|---|---|
| metadata | schema_version, protocol_version, map_revision, profile_name, config_hash, generator_version, production:boolean. DEMO'da production=false'tur. |
| protocol | Başlık byte'ları; direction ve command eşlemesi; alan boyları; CRC parametreleri; byte_order=big; REG için reserved region ve alias 0; telemetry reserved0. |
| system | address_width, ram_access_granularity_bytes=8, telemetry_reg_base, reg_map_size_bytes, max_telemetry_payload_bytes. Son alan sabit profil değeri değil, etkin generator girdisidir ve C_MAX_TELEMETRY_PAYLOAD_BYTES ile aynı model değerini taşır. |
| service_limits | Dört host tavanı. |
| regions | name, code_ascii, code. |
| aliases | name, code_ascii, code, word_count, size_bytes. |
| ram_blocks | region, alias, telemetry_source_base, size_bytes. telemetry_source_base zorunludur; fiziksel ALGO adresleri gerekmez. |
| registers | name, address, size_bytes, access, reset_hex, role, read_shape, write_shape, read_effect, write_effect, commit_domain, description, fields[], telemetry_allowed, telemetry_source_addr. Register telemetry'ye uygun değilse telemetry_source_addr null'dur. telemetry_allowed girdi değildir; `readable AND read_effect=NORMAL` koşulundan türetilir. |
| telemetry_descriptor | base, stride, count, size_bytes, field yerleşimi. |
| diagnostics | slot, name, address, `event`, status_bit, source_description. Her kayıtta `event` ve status_bit bulunur; [DiagnosticBindingDef](#canonical-tipler) uyarınca RESERVED_RAM_ACCESS slotunda ikisi de null'dur. |
| host_usage | 00/00 REG kuralı, timeout belirsizliği ve [telemetry profil kurma ve active readback prosedürüne](../03_PROTOCOL_ICD/telemetry_interface_spec.md#profil-değiştirme-prosedürü) referans metni. No-burst profilinin üç zorunlu trafik kuralı (sınıf başına en çok bir bekleyen GET bunlardan biridir), ayrı WINDOWED GET_REG garanti notu, ortak reset başlangıcı (WINDOWED, tüm bitleri sıfır ve disabled descriptor tablosu), toparlanma ile 64-byte kurulum ve tam active readback için kapasite ve descriptor yerleşim önkoşulları ile telemetry yeniden açma kuralları [ortak açıklama şablonuna](#icd-üretimi) uygun bağımsız metinle verilir. Q/J/W ve iç FSM bilgisi içermez. |

| fields[] alanları | İçerik |
|---|---|
| Alan tanımı | name, lsb, width, msb, mask_hex, description, reserved, enum_closed, enum_values [{value_hex,label}]. |

## ICD üretimi

Office belgeleri aynı normalized içerik modelinden üretilir; Markdown ara tabloları parse edilmez. Bir kez kodlanan protokol açıklama şablonları [ICD içerik sözleşmesine](../03_PROTOCOL_ICD/icd_content_spec.md) uyar. Değişken adres, kod, reset ve örnek byte değerleri modele bağlanır; anlatım metni ikinci bir sayısal kaynak oluşturmaz.

Emitter, Word değişiklik notunu METADATA ve normalized modeldeki `map_revision`, `profile_name`, `protocol_version`, `config_hash`, `generator_version` değerlerinden sabit biçimli bir yayın özeti olarak türetir. Not için serbest metin girdisi yoktur ve kapak tarihi nota girmez.

Opsiyonel telemetry profil örneği yeni bir kullanıcı girdisi değildir; yayımlanan gerçek modelin source, descriptor ve limit değerlerinden türetilir.

| Ortak açıklama şablonu | Zorunlu içerik |
|---|---|
| No-burst trafik kuralları ve GET_REG garanti kapsamı | [Paket kullanım sözleşmesindeki](../03_PROTOCOL_ICD/packet_and_command_spec.md#işlem-akışları-ve-kullanım-prosedürleri) üç zorunlu trafik kuralı her seçili Word ve Excel çıktısının kullanım içeriğinde bağımsız açık metinle verilir: aynı SET sınıfının iki gönderiminin başlangıçları arasında en az 10 ms; aralık kuralı sınıf başına uygulanır: farklı SET sınıfları arasında aralık şartı yoktur ve aynı 10 ms'lik başlangıç aralığında SET_RAM ve SET_REG'den birer işlem gönderilebilir; sınıf başına en çok bir bekleyen GET. Ayrı garanti notu, WINDOWED GET_REG'in mevcut işlem sırası ve kabul koşullarıyla desteklendiğini, sayılan SET_REG/SET_RAM/GET_RAM host servis hedefinin kapsamına girmediğini ve GET_REG bulunan window'da bu hedefin garanti edilmeyip koşullu kaldığını açıklar. Bütün ilgili Office tekrarları ve ilgili JSON `host_usage` metinleri aynı şablonla tutarlı olmalıdır. |
| Ortak reset başlangıcı | [Reset ve toparlanma önkoşulundaki](../03_PROTOCOL_ICD/packet_and_command_spec.md#reset-ve-toparlanma-önkoşulu) bütün desteklenen profillere ait WINDOWED ve tüm bitleri sıfır, disabled descriptor tablosu başlangıcı her seçili Word ve Excel çıktısının mevcut katalog ve kullanım yerlerinde, ilgili JSON `host_usage` içeriğinde ve bütün ilgili tekrarlarda aktarılır. Reset değerleri doğrulanmış normalized modelden alınır; anlatım ikinci reset kaynağı oluşturmaz. |
| Kapasiteye bağlı örnek yayını | [Örnek kapasite tablosundaki](#paket-crc-ve-örnek-yardımcıları) bütün dalların kuralları, her seçili Word ve Excel dosyasındaki, başlangıç kısmı dahil, bütün ilgili tekrarlara uygulanır. Uygulanabilirlik, işlem adı, tavan veya koşul adı, gerekli asgari değer ve etkin değer aynı normalized modelden alınır. Tek 64-byte yazma kartı veya bloğu korunur; uygulanabilirliği tam kurulum ve readback koşullarından ayrı değerlendirilir. Tek 64-byte yazmanın uygulanabilirliği `max_set_reg_bytes >= 64` ile birlikte [prosedürdeki](../03_PROTOCOL_ICD/telemetry_interface_spec.md#profil-değiştirme-prosedürü) etkin descriptor yerleşimi önkoşuluna da bağlıdır; yerleşim bu önkoşulu sağlamıyorsa kapasite yeterli olsa da örnek uygulanamayan örnek kurallarıyla yayımlanır. |
| 64-byte descriptor kurulumu ve tam active readback | Gerçek `max_set_reg_bytes >= 64` ve `max_get_reg_bytes >= 64` önkoşulları aynı normalized modelden bağlanarak her Word ve Excel çıktısında ve ilgili JSON `host_usage` içeriğinde bağımsız olarak verilir. Etkin descriptor yerleşiminin hole içermeyen tek 64 byte'lık span olması önkoşulu da aynı modelden hesaplanarak verilir. Daha dar profilde veya bu yerleşim önkoşulu sağlanmadığında başarılı tam akış vaat edilmez. Akış [telemetry profil kurma ve active readback prosedürüne](../03_PROTOCOL_ICD/telemetry_interface_spec.md#profil-değiştirme-prosedürü) uyar. Her seçili çıktı ve ilgili JSON `host_usage` içeriği telemetry'nin yeniden açılmasını şöyle açıklar: telemetry periyodu FREE boyunca ilerler; mode değişikliği fazı sıfırlamaz; izinli geçişin gözlenmesinden sonraki ilk periyodik fırsat kullanılır, aynı clock kenarındaki veya geçmişteki fırsatlar kullanılmaz. Fırsat zamanı ilk frame'in teslim garantisi değildir. Yeni bir periyot girdisi veya ikinci bir timing modeli oluşturulmaz. Descriptor kurulumunu gösteren opsiyonel profil örneği de bu önkoşullara tabidir. |
| GET_RAM duplicate reddi ve UNCERTAIN toparlanma sınırı | [Paket ve komutlar hata ve timeout kuralı](../03_PROTOCOL_ICD/packet_and_command_spec.md#hata-ret-timeout-ve-toparlanma), her seçili Word çıktısının timeout bölümünde ve Excel çıktısının KULLANIM sheet'inde bağımsız ve açık metinle verilir; yalnız bağlantı vermek yeterli değildir. Ortak FPGA reseti, kuyruğa alınmış işlemleri ve bunlara ait sahipliklerin kapatılması için bekleyen yükümlülükleri sonlandırır. Host veya bridge'de kalan reset öncesi byte'ların, tam veya kısmi yanıtların ve decoder'ın aday paket başlığı ve eşleştirme kalıntılarının, gecikmeli eski veri dahil, yeni işlemlere taşınması ayrıca dışlanmalıdır. Ortak reset tamamlanıp bu sınır sağlanmadan yeni GET, pending ve yanıt eşleştirmesi açılmaz. CRC ve tuple doğrulaması ile tek pending kuralı, eski geçerli bir yanıtı yeni isteğin yanıtından ayıramaz. Bütün ilgili tekrarlar ve JSON host_usage aynı şablona uyar; emitter'lar farklı toparlanma davranışı tanımlamaz. Host API'si veya bekleme süresi seçilmez. Resetsiz garantili çıkış, yeni wire command, register veya sayısal timeout vaat edilmez. |

[Word şablonu](../03_PROTOCOL_ICD/templates/word_icd_template_spec.md) ve [Excel şablonu](../03_PROTOCOL_ICD/templates/excel_icd_template_spec.md) uygulanır. Her çıktı protokol kullanımı için tek başına yeterli olmalıdır; Excel yalnız bir indeks olamaz. Anlamı verilmemiş ürün RAM payload'ı ham big-endian64 bit deseni olarak belirtilir: generic haberleşme gösterilebilir, fiziksel değer yorumu uydurulmaz.

## Paket, CRC ve örnek yardımcıları

İç yardımcı `encode_frame(direction,cmd,region,alias,offset,length,payload)`, LENGTH alanını CMD ve direction değerine göre yorumlar.

| Durum | Kural |
|---|---|
| GET isteği | `payload=b''`; `length` pozitif olabilir. |
| SET isteği, GET yanıtı, telemetry | `len(payload)=length`. |
| Desteklenmeyen direction veya CMD | Normal builder hata verir; negatif örnek yalnız açıkça seçilmiş test modunda oluşturulur. |

| CRC-16/CCITT-FALSE parametresi | Değer |
|---|---|
| poly | 1021 |
| init | FFFF |
| refin | false |
| refout | false |
| xorout | 0000 |
| Girdi | DIRECTION byte'ından, varsa son payload byte'ına kadar; ABC ve CRC byte'ları hariç. |
| Çıktı | Son uint16 değeri big-endian olarak eklenir. |
| Standart vektör | ASCII `123456789` → 29B1. Sonuç ikinci, bağımsız bir standart hesapla veya sabit bilinen bir vektörle doğrulanır; aynı hatalı olabilecek fonksiyonun hem üretici hem denetleyici olarak çağrılması bağımsız kanıt değildir. |

Her örnek dalı diğerlerinden bağımsız değerlendirilir. Koşulu sağlanan dalda normal builder kurallarıyla gerçek profile uygun, legal bir örnek üretilir. Koşulu sağlanmayan dalda hex frame yerine işlem adı, tavan veya koşul adı, gerekli asgari değer ve etkin model değerini içeren açık bir `bu profilde uygulanamaz` kaydı verilir.

GET isteği ve yanıtı birlikte kapsanır; payload'sız istek de kapasite kontrolüne tabidir. Bir örneğin uygulanamaz olması, statik olarak legal bir profili reddetme nedeni değildir. Full64 diagnostic, sıfır olmayan offset'li RAM, karışık RAM/REG telemetry ve tek 64-byte descriptor yazması için küçültülmüş varyant üretilmez; Full64 span daraltılmaz.

| Örnek | Kapasite ve boy koşulu |
|---|---|
| SET_RAM | `max_set_ram_bytes >= 8` byte. |
| GET_RAM isteği ve yanıtı | `max_get_ram_bytes >= 8` byte. |
| MODE SET | `max_set_reg_bytes >= 4` byte; koşul [statik doğrulamadan geçmiş 4-byte MODE rol cell'ine](#izinli-değerler-ve-kombinasyonlar) uygulanır. |
| PROTOCOL_VERSION GET isteği ve yanıtı | `max_get_reg_bytes >= 4` byte; koşul [statik doğrulamadan geçmiş 4-byte PROTOCOL_VERSION rol cell'ine](#izinli-değerler-ve-kombinasyonlar) uygulanır. |
| Uygulanabilir RAM örneğinin boyu | LENGTH pozitif, 8'in katı ve ilgili etkin servis tavanı içinde olmalıdır. İlgili RAM tavanı 8..15 byte iken 8-byte örnek üretilir; 16-byte DEMO frame'i kopyalanmaz. |
| Tek 64-byte descriptor tablosu yazması | Servis tavanı olarak yalnız `max_set_reg_bytes >= 64` byte koşuluna bağlıdır; GET tavanı ek koşul değildir. Ayrıca etkin descriptor yerleşimi hole içermeyen tek 64 byte'lık span olmalıdır ([yerleşim önkoşulu](../03_PROTOCOL_ICD/telemetry_interface_spec.md#profil-değiştirme-prosedürü)); varsayılan profil bunu sağlar. İki koşul da sağlanırsa legal, tam 64-byte bir yazma üretilir. Tavan sağlanmazsa kayıt `max_set_reg_bytes` adını, asgari 64 byte'ı ve etkin normalized model değerini içerir. Yerleşim sağlanmazsa kapasite yeterli olsa da kayıt yerleşim önkoşulunun adını, hole içermeyen tek 64 byte'lık span gereğini ve etkin descriptor base, stride ve size değerlerini içerir; hex frame verilmez. |
| Bu yazmayı kullanan tam kurulum ve active readback | [ICD üretimi](#icd-üretimi) kapasite koşulları ve [telemetry profil kurma ve active readback prosedürü](../03_PROTOCOL_ICD/telemetry_interface_spec.md#profil-değiştirme-prosedürü) uygulanır. Daha dar profilde frame byte gösterimi başarılı bir tam kurulum örneği olarak sunulmaz. |
| Full64 diagnostic GET_REG isteği ve yanıtı | `max_get_reg_bytes >= 64` byte olmalıdır. Ayrıca Full64 diagnostic yerleşim önkoşulu sağlanmalıdır: etkin diagnostic grubunun base'inden başlayan 64-byte span hole içermemeli ve tam cell sınırlarında bitmelidir. İki koşul birlikte sağlanırsa legal tam GET isteği ve yanıtı üretilir. Tavan yetersizse kart korunur; kayıt `max_get_reg_bytes` adını, asgari 64 byte'ı ve etkin model değerini içerir. Yerleşim sağlanmazsa kapasite yeterli olsa da kart korunur; kayıt Full64 diagnostic yerleşim önkoşulunun adını, gerekli span niteliğini ve etkin diagnostic base, stride, size ve üye sayısını içerir. Uygulanamayan dalda ne GET isteğinin ne de yanıtının hex gösterimi verilir. |
| Sıfır olmayan offset'li RAM | Kullanılan CMD'nin RAM tavanı (`max_set_ram_bytes` veya `max_get_ram_bytes`) `>= 8` byte olmalı ve en az bir alias'ın `size_bytes >= 16` olmalıdır. |
| Karışık RAM/REG telemetry | Geçerli telemetry RAM ve REG kaynakları bulunmalıdır. Toplam payload `max_telemetry_payload_bytes` içinde, REG kaynak uzunluğu `max_get_reg_bytes` içinde olmalıdır. |

Farklı rol genişliği, uygulanamaz örnek olarak ele alınmaz; [statik doğrulamada](#statik-doğrulama-ve-hata-davranışı) diğer girdi koşulları geçerliyken Türetilmiş model sınıfında exit 3 ile reddedilir. Geçerli 4-byte rol cell'i ve ilgili servis tavanı 1 veya 3 byte olan profil, diğer koşullar sağlandığında legal kalır; yalnız ilgili örnek uygulanamaz. GET isteği ve yanıtının hex'i birlikte bastırılır.

Önceden tanımlı sürüm cevabının payload'ı gerçek VERSION_WORD'dür. Hatalı semantik örneklerin CRC'si doğru olmalıdır; CRC hatası ayrı bir örnektir.

Varsayılan profilde Full64 diagnostic grup okuması GET_REG `OFFSET=0x0300`, `LENGTH=64` kullanır ve 0x0300..0x033F aralığını (slot 0..15), 0x031C'deki okunabilir reserved slot dahil, tam cell sınırlarında kapsar. Hole span örneği gerçek bir hole kullanmalıdır.

## Statik doğrulama ve hata davranışı

Generator bütün retleri yayından önce yapar.

| Hata sınıfı | Reddedilen durumlar | Exit |
|---|---|---:|
| Girdi | Boş region veya alias listesi, geçersiz ASCII, tekrarlanan code veya ad, size<=0, RegGroupDef'te count ile member_names'in ikisinin de verilmemesi, count'un (None değil) dolu member_names ile birlikte verilmesi, `role=DIAG_COUNTER` grubunun count dalıyla tanımlanması, count<=0, kesirli veya bool sayılar, desteklenmeyen shape veya effect, tekrarlanan enum, negatif adres, RO maske ihlali | 2 |
| Girdi: DIAGNOSTIC_BINDINGS | tek `role=DIAG_COUNTER` grubunun `member_names` kümesinde olmayan `member_name`; aynı `member_name` için birden fazla binding; DIAG_COUNTER grubunun RESERVED_RAM_ACCESS dışındaki bir `member_names` üyesi için binding olmaması; RESERVED_RAM_ACCESS dışındaki binding'de None `event` veya `status_bit`, ya da tam sayı olmayan (kesirli veya bool dahil) veya 0..7 dışındaki `status_bit`; RESERVED_RAM_ACCESS binding'inde (`member_name` değeri RESERVED_RAM_ACCESS olan binding) dolu `event` veya `status_bit` | 2 |
| Türetilmiş model | Girdiler tek tek geçerliyken harita taşması, field örtüşmesi, grup örtüşmesi, reset taşması, kaynak penceresi çakışması, diğer girdi koşulları geçerliyken MODE veya PROTOCOL_VERSION rolündeki doğrudan cell'lerin veya açılmış grup üyelerinin `size_bytes≠4` olması, descriptor grubunun açılmış üye sayısının (slot sayısı) 8'den veya üye genişliğinin (`size_bytes`) 8 byte'tan farklı olması, `role=DESCRIPTOR` grubunun veya `role=DIAG_COUNTER` grubunun sıfır ya da birden fazla olması | 3 |
| Üretim kapısı | Yalnız normal modda: eksik ASCII kodu, 0.0.0 veya eksik sürüm, eksik veya boş `map_revision` ya da `profile_name`, eksik zorunlu açıklama | 2 |
| Üretim kapısı: reset ile protokol arasında tutarsızlık | Normal modda ve DEMO'da: MODE ve açılmış sekiz DESCRIPTOR üyesinin [sayısal 0 reset koşulunu](#izinli-değerler-ve-kombinasyonlar) sağlamayan, genişliğe sığan reset değeri. `role=PROTOCOL_VERSION` cell'ine verilen, genişliğe sığan sayısal reset değeri; bu cell'de yalnız PROTOCOL_VERSION özel metni kabul edilir. Reset taşması mevcut Türetilmiş model sınıfında kalır. | 2 |
| Sabit profil | `addr_width≠16`, `comm_bytes_per_addr≠1`, `algo_bytes_per_addr≠8`, `telemetry_reg_base≠0xFC00` veya `reg_map_size_bytes≠0x0400`; bu durumlar kaynak penceresi çakışması sınıfına girmez. | 2 |
| Servis ve payload aralığı | `max_telemetry_payload_bytes`, `max_set_ram_bytes`, `max_get_ram_bytes`, `max_set_reg_bytes` veya `max_get_reg_bytes` pozitif tam sayı değilse ya da 65535'i aşarsa (örneğin 0 veya 65536) | 2 |

Config'ten bağımsız olarak şunlar denetlenir: Sabit profil satırı; MODE ve PROTOCOL_VERSION rollerindeki doğrudan cell'ler ve açılmış grup üyeleri için [rol genişliği koşulu](#izinli-değerler-ve-kombinasyonlar) (diğer girdi koşulları geçerliyken `size_bytes≠4` Türetilmiş model sınıfında exit 3 ile reddedilir; denetim normal modda ve etkin DEMO doğrulama yolunda emitter'lardan, PATH denetiminden ve bütün çıktı yazımlarından önce uygulanır); descriptor grubunun açılmış üye sayısının (slot sayısı; `count` dalında `count`, `member_names` dalında `len(member_names)`) tam 8 ve her üyesinin 8 byte (`size_bytes=8`) olması (Türetilmiş model sınıfı; slot sayısı≠8 veya `size_bytes≠8` exit 3 ile reddedilir); tek `DESCRIPTOR` grubu ve tek `DIAG_COUNTER` grubu ([Group expansion](#group-expansion); Türetilmiş model sınıfı; sıfır veya birden fazla grup exit 3); [izinli değerler ve kombinasyonlar](#izinli-değerler-ve-kombinasyonlar), bunların MODE ve açılmış sekiz DESCRIPTOR üyesi için normal modda ve DEMO'da zorunlu sayısal 0 reset koşulu ve `role=PROTOCOL_VERSION` cell'i için zorunlu PROTOCOL_VERSION özel metni reset koşulu dahil. Genişliğe sığan sıfır dışı resetin anlamsal reddi ve PROTOCOL_VERSION cell'ine sayısal reset reddi exit 2'dir; mevcut reset taşması denetimi exit 3 olarak kalır. Concrete register adresleri, rolleri ve `DESC` base ile stride değerleri Sabit profil satırına girmez; [varsayılan profil](#concrete-reg-kataloğu) olarak düzenlenebilir. Bu değerler düzenlendiğinde `stride>size` gibi yerleşimler legal kalır ve ret sebebi değildir; bunların tek 64 byte'lık descriptor yazmasına etkisi [ICD üretiminde](#icd-üretimi), Full64 diagnostic okuma örneğine etkisi [Paket, CRC ve örnek yardımcılarında](#paket-crc-ve-örnek-yardımcıları) ele alınır.

RESERVED_RAM_ACCESS üyesi için binding verilmemesi ret sebebi değildir: `event` ve `status_bit` değerleri None olan binding ile aynı sonucu verir ve Host JSON'da slot 7 kaydı `event=null`, `status_bit=null` olarak yer alır.

| Sabit | Statik koşul |
|---|---|
| C_TELEMETRY_REG_END_EXCLUSIVE | `telemetry_reg_base+reg_map_size_bytes=0x10000` olmalıdır; eşitsizlik hatadır ([sabit telemetry penceresi](../00_GENEL_MIMARI/adresleme_ve_namespace_mimarisi.md#sabit-telemetry-penceresi)). |

65535 tavanı wire `LENGTH` alanının kapasitesidir; değerin 512'ye eşit olması aranmaz. Daha dar bir sınır ürünün timing profili girdisidir.

| Hesap veya değer | Genişlik koşulu |
|---|---|
| Ara toplamlar | Python'un sınırsız integer'ı ile hesaplanır; generated VHDL'deki aralık genişlikleri ayrıca sınanır. |
| ADDR | 16-bit |
| Adres+uzunluk ve end | En az 17-bit |
| Descriptor toplamı | En az 19-bit veya toplamadan önce sınır denetimi |
| Byte sayısı | `13+65535` gibi değerler 16-bit sayıya sığmaz. |

Generator, REG_MAP'in çalışma zamanında hazırladığı descriptor aday değer kümesinin (candidate) doğrulamasını yapmaz; RTL'nin kullandığı kaynak haritası ve yardımcı fonksiyon semantiğini üretir.

Türetilmiş model sınıfındaki slot sayısı denetimi yalnız descriptor slotları içindir. Tek DESCRIPTOR ve tek DIAG_COUNTER grup sayısı denetimi bu slot sayısı denetiminden ayrıdır. Generator diagnostic registry'yi sabit RTL diagnostic kataloğuna karşı ad ve sayı bakımından denetlemez ve çıktısına katalog adı dayatmaz. Bu uyum RTL'de [diagnostic slotları](../02_RTL_MODULES/communication.md#slot-eşlemesi-ve-canonical-indeksler) ve [REG_MAP_PKG](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#reg_map_pkg-ve-comm_engine_pkg) kurallarıyla denetlenir; uyumsuzluk generator aşamasında yakalanmaz.

Başarısızlıklar [exit tablosundaki](#amaç-kapsam-ve-çalışma-sözleşmesi) sınıflara şöyle eşlenir:

| Başarısızlık | Exit |
|---|---|
| Girdi veya şema reddi, mevcut statik üretim kapısının reddi, `--check` dışında (`--demo` dahil) `--out` verilmemesi | 2 (input/schema) |
| Türetilmiş model veya limit reddi | 3 (model/limit) |
| Doğrulanmış modelden üretilen çıktının yeniden açılamaması, içeriğinin modele eşit olmaması veya beklenen CRC doğrulamasının başarısız olması | 4 (emitter/IO/dependency) |

Bu başarısızlıkların hiçbirinde [tek rename ile yayın kapısı](#determinizm-ve-yayınlama) geçilmez ve nihai PATH yayımlanmaz. Seçili dosyalardan kontrolleri geçenler de ayrıca yayımlanmaz.

## Determinizm ve yayınlama

Aynı etkin config aynı sayısal modeli ve aynı metin ve JSON çıktısını verir. Office çıktılarında mantıksal içerik deterministiktir; üretim anında alınan Word kapak tarihi ve Office ZIP metadata zamanları bunun dışındadır. Kapak tarihi config_hash'e ve JSON metadata'ya girmez. Kontrol edilmeden DOCX ve XLSX için byte düzeyinde hash eşitliği vaat edilmez.

Sıra şöyledir:

1. Input ve şema doğrulaması (hata: exit 2) ile model ve limit doğrulaması (hata: exit 3) yapılır.
2. Yalnız doğrulamadan geçen çağrıda, geçici dizin dahil herhangi bir yazmadan hemen önce PATH'in var olup olmadığı denetlenir; mevcut PATH reddedilir (exit 4).
3. Seçili bütün dosyalar PATH'in yanında, aynı filesystem'deki geçici bir kardeş dizine yazılır.
4. Yeniden açma kontrolleri başarılı olunca PATH tek bir rename ile yayımlanır; rename edilmiş çıktı yayımlanmış sayılır.

| Yayınlama girdisi veya yerleşimi | Kural |
|---|---|
| `--out PATH` | Doğrulanmış çıktının rename ile yayımlandığı nihai dizindir ve her yayın yeni bir PATH kullanır. Sürümlü çıktı dizininin adı kullanıcının verdiği PATH'tir; program metadata'dan ayrı bir ad türetmez. Sürüm bilgisi çıktı metadata'sında kalır. |
| rtl/, host/, icd/ | Doğrudan PATH altındadır. Dizin ağacı [Amaç, kapsam ve çalışma sözleşmesi](#amaç-kapsam-ve-çalışma-sözleşmesi) ve README üretim iş akışları ile aynıdır. |
| Mevcut PATH | Boş veya dolu olmasına bakılmaksızın hiçbir dosya yazılmadan reddedilir ve exit 4 (emitter, IO veya dependency hatası) bildirilir. Windows'ta ve dolu dizinlerde rename sınırlamaları olduğundan mevcut çıktı dosya dosya üzerine yazılmaz. |

IO hatasında önceki başarılı yayın dizinleri korunur, geçici dizin temizlenir ve program exit 4 ile sonlanır. Tek dosyanın atomik yazılması, bütün yayının atomikliği olarak sunulmaz.

| `--icd` seçimi | Üretim ve denetim |
|---|---|
| `docx`, `xlsx`, `both` | Seçili her dosya bağımsız denetlenir. Yayın, bütün çıktı için geçerli tek rename kuralına göre yapılır. |
| `none` | Office üretimi ve yeniden açma kontrolü yapılmaz. JSON, generator ve örnek içeriği kontrolleri sürer. |

## Yerel kontroller ve kabul ölçütleri

Girdi, şema ve model kontrolleri (exit 2 ve 3) herhangi bir çıktı yazımından önce uygulanır. `--out` ile yapılan yayın çağrısında yeniden açma ve içerik/model eşitliği kontrolleri (exit 4), geçici kardeş dizine yazılmış seçili çıktılar üzerinde ve rename'den önce uygulanır. Bütün kontroller yayından önce tamamlanır. Yazmadan önceki mevcut PATH denetimi bu gruplamaya girmez; [Determinizm ve yayınlama](#determinizm-ve-yayınlama) sırasındaki yerinde uygulanır. Ayrı bir verification projesi yoktur. İçerik ve örnek yayını kontrolleri, içerik ve yayın denetimi ile yeniden açma ve rename kapısının parçasıdır.

| Kontrol | Kapsam |
|---|---|
| Input | Şunlar denetlenir: her block'ta ilk ve son legal hizalı aralık, dışarı taşan aralık, REG hole ve erişim örnekleri, descriptor encoding, standart CRC vektörü ve üretilen değerlerin modelle eşitliği. Şu RegGroupDef girdilerinin exit 2 ile reddedildiği ve retle hiçbir çıktının yayımlanmadığı denetlenir: `count` ve `member_names`'in ikisinin de verilmediği girdi, `count=0`, negatif `count`, `count` verilmiş (None değil) ve `member_names` boş olmayan girdi (ör. `count=8` ile 26 ad), `role=DIAG_COUNTER` grubunun `count` dalıyla tanımlandığı girdi. Şu DIAGNOSTIC_BINDINGS girdilerinin exit 2 ile reddedildiği ve retle hiçbir çıktının yayımlanmadığı denetlenir: bilinmeyen `member_name` (üyelik açılmış `<grup>_<i>` adlarına göre değil, tek DIAG_COUNTER grubunun `member_names` kümesine göre denetlenir); RESERVED_RAM_ACCESS dışındaki binding'de tam sayı olmayan veya 0..7 dışında kalan `status_bit` (örn. 9); RESERVED_RAM_ACCESS dışında None `event` veya `status_bit`; RESERVED_RAM_ACCESS'te dolu `event` veya `status_bit`; aynı `member_name` için birden fazla binding; RESERVED_RAM_ACCESS dışındaki bir diagnostic grup üyesi için binding bulunmaması. Diğer binding'ler geçerliyken yalnız RESERVED_RAM_ACCESS binding'i verilmeyen girdinin reddedilmediği denetlenir: bu girdide `diagnostics[]` içindeki reserved slotun `event` ve `status_bit` anahtarları null kalır ve o üyenin REG_ADDRESS_MAP_PKG slot sembolü bulunur. |
| VHDL | Çözülmemiş marker veya ertelenmiş değer (deferred value), aynı adın iki kez tanımlanması, yanlış type adı ve generator'ın beklediği bir constant'ın eksikliği denetlenir. Bu kontrol VHDL derlemesi veya sentez testi olarak raporlanmaz. |
| İçeriği yorumlanmayan cell maskeleri | Boş `fields` ile legal RegDef ve RegGroupDef girdilerinde RO, RW, WO erişimleri × 32 ve 64 bit matrisi [Field modeli](#field-modeli) kurallarına göre sınanır. WRITE_MASK, RW ve WO için 32 bitte `FFFFFFFF`, 64 bitte `FFFFFFFFFFFFFFFF`; RO için 0 olmalıdır. Bütün bu örneklerde RESERVED_MASK 0 olmalıdır. Üretilen değerler cell genişliğini aşmamalıdır. Field'ları açıkça verilen dalda tanımlı, reserved olmayan bitlerin birleşimi de denetlenir. |
| İçeriği yorumlanmayan cell'lerin açılımı ve çıktı içeriği | RegGroupDef'in `count` ve `member_names` dallarında açılan her üyenin `fields=()`, `access` ve `size_bytes` değerlerini koruduğu doğrulanır. Deserialize edilmiş JSON'da `fields[]` boş olmalıdır. Yeniden açılan seçili Office çıktılarında bütün cell'i kapsayan açıklama bulunmalı, sentetik field veya adlandırılmamış bit anlamı bulunmamalıdır. Mevcut şemada yayımlanan maskeler hex hassasiyetini korumalıdır. |
| Dolu field'lı grupların açılımı ve çıktı içeriği | Dolu `fields` taşıyan bir RegGroupDef'in `count` ve `member_names` dallarında açılan her üyesinin grubun FieldDef'lerini değiştirmeden taşıdığı, aynı WRITE_MASK ve RESERVED_MASK değerlerine sahip olduğu ve deserialize edilmiş JSON'da aynı `fields[]` içeriğini taşıdığı doğrulanır. Yeniden açılan seçili Office çıktılarında her üye için aynı field açıklaması bulunmalıdır. Denetim varsayılan katalogdan bağımsız olarak özelleştirilmiş üye adlarıyla da yapılır. |
| Concrete maske regresyonları | Şunlar doğrulanır: MODE için WRITE_MASK=`FFFFFFFF` ve kapalı enum 0/1, DIAG_CONTROL için WRITE_MASK=`1`, DESC için WRITE_MASK=`0100FFFFFFFF0000`, bütün RO cell'lerde WRITE_MASK=0. İçeriği yorumlanmayan cell kontrollerinin concrete field ve reserved davranışını değiştirmediği denetlenir. Bu regresyonlar yalnız varsayılan katalog (efektif config: varsayılan profil) üzerinde koşar; DEMO ve özelleştirilmiş config'ler kapsam dışıdır. |
| JSON | Deserialize edilen içeriğin zorunlu key, sayı (count) ve hash değerleri denetlenir. `diagnostics[]` kayıtları, reserved slotun null `event` ve `status_bit` anahtarları dahil, [Host JSON şemasına](#host-json-şeması) uymalıdır. |
| Kapasiteler ve telemetry prosedürü | Dört servis maksimumunun gerçek değerlerinin normalized modelle eşitliği denetlenir. Yeniden açılan seçili Word ve Excel çıktılarında `max_telemetry_payload_bytes` bulunmalı ve modelle eşit olmalıdır. JSON `host_usage`, Office kullanım içeriği, bağlı 64-byte tam kurulum ve geri okuma içeriği ve bunların bütün ilgili tekrarları [ortak açıklama şablonu](#icd-üretimi) ve kaynak telemetry prosedürüyle karşılaştırılır. Şunlar denetlenir: iki REG kapasite önkoşulu, descriptor yerleşim önkoşulu, FREE'de telemetry periyodunun sürmesi, mode ve faz, aynı clock kenarındaki ve eski fırsatların dışlanması, teslim garantisinin sınırı. Çıktı, fırsatın SET gönderimiyle değil, izinli geçişin gözlenmesinden sonraki ilk periyodik sınırla açıldığını aktarmalıdır. Tek yazmanın uygulanabilirliği ayrıca denetlenir. |
| No-burst trafik ve GET_REG garanti kapsamı içeriği | Yeniden açılan her seçili DOCX ve XLSX'in kullanım yerleri ve bütün ilgili tekrarları ile deserialize edilmiş JSON'un ilgili `host_usage` metinleri, [ortak açıklama şablonuyla](#icd-üretimi) ve [paket kullanım sözleşmesiyle](../03_PROTOCOL_ICD/packet_and_command_spec.md#işlem-akışları-ve-kullanım-prosedürleri) karşılaştırılır. Üç zorunlu trafik kuralı ile ayrı GET_REG garanti notu birlikte aranır. WINDOWED GET_REG desteği, sayılan host servis hedefinin kapsamı dışında kalması ve bulunduğu window'da hedefin koşullu olması açık olmalıdır. Eksik içerik, GET_REG'i WINDOWED'da yasaklayan veya profil ihlali sayan metin, dördüncü zorunlu trafik kuralı ya da koşulsuz hedef garantisi exit 4 ile mevcut yeniden açma ve rename kapısını başarısız kılmalı; hiçbir çıktı yayımlanmamalıdır. |
| Office yapısı | Seçili Office dosyaları açılmalı ve zorunlu sheet ve section'lar bulunmalıdır; bulunmazsa kontrol başarısız olur. |
| UNCERTAIN toparlanma içeriği | Deserialize edilmiş JSON `host_usage`, yeniden açılan seçili DOCX'lerin timeout bölümü, seçili XLSX'lerin KULLANIM sheet'i ve bütün ilgili tekrarlar [ortak açıklama şablonuyla](#icd-üretimi) karşılaştırılır. Şunlar denetlenir: FPGA resetinin kuyruğa alınmış transaction ve sahiplik kapsamı, gecikmeli alım dahil host ve bridge kalıntılarının dışlanması, iki koşul tamamlanmadan GET, pending ve eşleştirmenin açılmaması, CRC, tuple ve tek pending kuralının ayırt etme sınırı, WINDOWED modundaki GET_RAM duplicate nedenli reddin geçerli yanıt üretmemesi ve host bu reddi timeout veya kayıptan ayırt edemediği için durumun UNCERTAIN sayılması. |
| Örnek kapasitesinin sınır ve asimetri matrisi | [Örnek kapasite tablosundaki](#paket-crc-ve-örnek-yardımcıları) SET_RAM, GET_RAM, MODE SET ve PROTOCOL_VERSION GET dallarının her biri, diğer üç tavan yeterliyken ayrı sınanır. İlgili tavan için SET_RAM ve GET_RAM'de 1, 7, 8 byte; MODE SET ve PROTOCOL_VERSION GET'te 1, 3, 4 byte değerleri kullanılır. RAM ve REG çiftlerinde SET yetersiz ve GET yeterli profil ile SET yeterli ve GET yetersiz profil sınanır. Dört tavanın da 1 byte olduğu profil sınanır. Yeterli olan diğer dalların bağımsız kaldığı doğrulanır. |
| Örneklerin yayın içeriği | Dört dalın yayın kararı generator örnek içeriğinde ve yeniden açılan seçili Office dosyalarında denetlenir. Yetersiz dalda hex bulunmamalı; kapasite tablosundaki bilgilerle birlikte `bu profilde uygulanamaz` kaydı bulunmalıdır. GET request ve response, başlangıç dahil bütün ilgili tekrarlarda birlikte denetlenir. Yeterli dalda gerçek profile uygun frame, alan tablosu ve byte-index, uzunluk ve CRC doğrulanır. RAM tavanı 8 byte iken 16-byte DEMO frame'i legal sayılmaz. Aynı denetim Full64 diagnostic, sıfırdan farklı offset'li RAM ve karışık RAM/REG telemetry dallarına da uygulanır; yetersiz dalın kaydı tavanın veya koşulun adını taşımalıdır. |
| Tek 64-byte descriptor yazmasının yayını | [Tek yazma kuralı](#paket-crc-ve-örnek-yardımcıları), generator örnek içeriğinde ve yeniden açılan seçili Office çıktılarının bütün ilgili tekrarlarında bağımsız denetlenir. `max_set_reg_bytes < 64` iken veya etkin descriptor yerleşimi hole içermeyen tek 64 byte'lık span değilken kart veya blok korunmalı, gerekli uygulanamazlık bilgileri bulunmalı ve hex frame bulunmamalıdır. `max_set_reg_bytes >= 64` ve yerleşim bu önkoşulu sağlarken legal tam yazma frame'i, alan ve byte-index, uzunluk ve CRC doğrulanır. Bitişik olmayan bir yerleşim (örneğin `count=8`, `size=8`, `stride=16`) yeterli `max_set_reg_bytes` ile de sınanır. Aşağıdaki SET_REG/GET_REG matrisinin bütün çiftleri bitişik yerleşimle sınanır. Tek yazmanın yayını ile bağlı tam kurulum ve geri okumanın kapasite önkoşulu ayrı ayrı doğrulanır. |
| Ek örneklerin uygulanabilirlik sınır matrisi | Full64 diagnostic, sıfırdan farklı offset'li RAM ve karışık RAM/REG telemetry dallarının her biri, diğer koşullar yeterliyken ayrı sınanır. Full64 için aşağıdaki bağımsız kapasite ve yerleşim matrisi uygulanır. Sıfırdan farklı offset'li RAM için ilgili RAM tavanı 7 ve 8; bütün alias'ları 8 byte olan geometri ve en az bir alias'ı 16 byte olan geometri kullanılır. Karışık telemetry için şu profiller sınanır: toplamı `max_telemetry_payload_bytes`'ı aşan, REG uzunluğu `max_get_reg_bytes`'ı aşan, RAM kaynağı bulunmayan, REG kaynağı bulunmayan ve koşulları sağlayan. |

| Full64 diagnostic kabul matrisi | Kabul ölçütü |
|---|---|
| Bitişik diagnostic yerleşimi; `max_get_reg_bytes=63` | Tavan reddi nedeniyle kart korunur; `max_get_reg_bytes`, asgari 64 byte ve etkin değer kayıtlıdır. Ne GET isteğinin ne de yanıtının hex gösterimi bulunmalıdır. |
| Bitişik diagnostic yerleşimi; `max_get_reg_bytes=64` | [Full64 koşulları](#paket-crc-ve-örnek-yardımcıları) birlikte sağlanmalıdır. Gerçek diagnostic base'inden başlayan legal 64-byte GET isteği ve yanıtının adresi, alanları, byte-index'i, uzunluğu ve CRC'si doğrulanır. Varsayılan yerleşimde reserved slot 7 dahil pozitif örnek korunur. |
| `base=0x0300`, `size=4`, `stride=8`, 26 üye, `max_get_reg_bytes=64` | Profil legal kalır. Yerleşim koşulu sağlanmadığı için kart korunmalı, request ve response hex'i bulunmamalıdır. Kayıt, yerleşim koşulunun adını, gerekli 64-byte span niteliğini ve etkin diagnostic base, stride, size ve üye sayısını içermelidir. |
| Bütün Full64 tekrarları ve yayın kapısı | Kapasite ile hole ve tam-cell koşulları birlikte değerlendirilir. Generator örnek içeriği ve yeniden açılan her seçili DOCX/XLSX'in bütün ilgili tekrarları denetlenir. Legal uygulanamazlık kaydı yayımlanabilir; hatalı hex, eksik kayıt veya modelle tutarsız içerik exit 4 ile bütün yayını durdurmalıdır. Diğer örnek dalları bağımsız kalır. |

| MODE ve PROTOCOL_VERSION rol geometrisi matrisi | Kabul ölçütü |
|---|---|
| Her iki rol için `size_bytes=1` ve `size_bytes=3` | Diğer girdi ve model koşulları geçerli tutulduğunda her genişlik ayrı ayrı [Türetilmiş model sınıfında](#statik-doğrulama-ve-hata-davranışı) exit 3 ile reddedilmelidir. Dar geometri stimulus'u field veya reset taşması, örtüşme ya da başka girdi hatasıyla maskelenmemelidir. |
| Her iki rol için `size_bytes=4` | Diğer koşullar geçerliyken kabul edilmelidir. |
| Her iki rol için `size_bytes=8` | Diğer koşullar geçerliyken exit 3 ile reddedilmelidir. Özellikle 8-byte PROTOCOL_VERSION, örneğin uygulanamazlığına veya emitter exit 4 aşamasına bırakılmamalıdır. |
| Tanım ve doğrulama yolları | Bütün genişlikler özelleştirilmiş adlarla, doğrudan RegDef tanımıyla ve RegGroupDef'in `count` ile `member_names` açılım dallarıyla sınanır. Normal mod ve etkin DEMO modelinin doğrulama yolu ayrı kapsanır; DEMO testi `--demo` tarafından tamamen değiştirilen USER CONFIG'e dayandırılmaz. Geometri reddi emitter'lardan, PATH denetiminden ve bütün çıktı yazımlarından önce gerçekleşmeli; hiçbir çıktı yayımlanmamalıdır. |
| Rol geometrisi ve servis kapasitesinin ayrılığı | Bu matris mevcut servis tavanı sınır matrisinden ayrıdır. Geçerli 4-byte rol cell'leriyle ilgili servis tavanının 1, 3 ve 4 byte olduğu legal profiller korunur. Yetersiz tavanda yalnız ilgili örnek uygulanamaz olmalı; GET isteği ve yanıtının hex'i birlikte bastırılmalıdır. |

| Reset kabul matrisi | Kabul ölçütü |
|---|---|
| Normal ve DEMO doğrulama yollarında `MODE.reset=1` | Diğer girdiler geçerliyken [reset-protokol tutarsızlığı](#statik-doğrulama-ve-hata-davranışı) exit 2 vermelidir. Ret, PATH denetimi ve çıktı yazımından önce gerçekleşmeli; hiçbir çıktı yayımlanmamalıdır. |
| Normal ve DEMO doğrulama yollarında DESCRIPTOR grubuna genişliğe sığan sıfır dışı reset | `RegGroupDef` grup için tek `reset` taşır; bu değer sekiz slotun hepsine birlikte uygulanır ve slot başına ayrı reset girdisi yoktur. Kural, özelleştirilmiş üye adlarıyla ve hem `count` hem `member_names` açılım dalında sınanır. Rol temelli ret exit 2 vermeli; PATH denetimi ve çıktı yazımından önce bütün yayını durdurmalıdır. |
| Normal ve DEMO doğrulama yollarında `role=PROTOCOL_VERSION` cell'ine genişliğe sığan sayısal reset | Diğer girdiler geçerliyken exit 2 vermelidir. Ret PATH denetimi ve çıktı yazımından önce gerçekleşmeli; hiçbir çıktı yayımlanmamalıdır. |
| DEMO negatif stimulus'u | Test, etkin DEMO modelinin doğrulama yoluna uygulanır; `--demo` tarafından tamamen değiştirilen USER CONFIG'teki bir değere dayandırılmaz. |
| MODE ve bütün descriptor resetleri sayısal 0 ve PROTOCOL_VERSION reseti PROTOCOL_VERSION özel metni | Diğer koşullar geçerliyken normal ve DEMO yollarında kabul edilmelidir. Bu reset matrisi, yalnız varsayılan katalogda çalışan concrete maske regresyonlarından bağımsızdır. |
| Reset çıktıları ve başlangıç anlatımı | Generated REG reset array'i, deserialize edilmiş JSON `reset_hex` değerleri ve yeniden açılan her seçili Office çıktısının mevcut katalog ve kullanım yerlerindeki resetler doğrulanmış normalized modelle karşılaştırılır. JSON `host_usage` ve bütün ilgili Office tekrarları [ortak reset başlangıcı şablonuna](#icd-üretimi) uymalıdır. Çıktı içerik kusuru exit 4 ile bütün yayını durdurmalıdır. |
| ICD seçilmemesi | `--icd none` için generator, JSON ve örnek kontrolleri sürer; yalnız seçilmeyen Office dosyalarını yeniden açma kontrolleri uygulanmaz. |

| SET_REG / GET_REG maksimumları (byte) | Statik legalite | Tek 64-byte descriptor yazma örneği | 64-byte kurulum ve tam aktif geri okumanın kapasite önkoşulu |
|---|---|---|---|
| 63 / 64 | Legal | Uygulanamaz. | Sağlanmaz. |
| 64 / 64 | Legal | Yayımlanır. | Sağlanır. |
| 32 / 64 | Legal | Uygulanamaz. | Sağlanmaz. |
| 64 / 32 | Legal | Yayımlanır. | Sağlanmaz. |
| DEMO 512 / 512 | Legal | Yayımlanır. | Sağlanır. |

Kontroller küçük profiller için yeni bir ret kuralı oluşturmaz. Kontroller şunları kanıtlamaz: RTL veya donanımın başarısı, RTL'de telemetry periyodunun ve diğer davranışların çalışma anındaki doğruluğu, host ve bridge'in çalışma anındaki davranışı, görsel doğruluk.

Program dışında görsel bir insan incelemesi önerilir; bu inceleme exit ve rename kapısının parçası değildir. XML'in açılabilmesi tek başına okunabilirlik kanıtı değildir.

| Kabul ölçütü | Koşul |
|---|---|
| Üretim | Tek Python çağrısı seçili bütün gerçek çıktıları üretir. |
| Veri kaynağı | Üretim verisi tek giriştedir. Aynı sayısal model dört VHDL package'ına, JSON'a ve ICD'ye bağlanır. |
| Açıklamalar | Kod, sınır, geometri, etki ve reset açıklamaları eksiksizdir. |
| MODE ve descriptor | Bütün 32 bitlik MODE için 0/1 kuralı ve descriptor ENABLE'ın bit 56 olması doğrudur. |
| Adresler | Native adresler (kaynağın kendi düzeyindeki adres: REG için SOURCE−0xFC00, RAM için 16-bit COMM byte adresi) ile telemetry adresleri karıştırılmaz. |
| RAM ters arama helper'ı | RAM_ADDRESS_MAP_PKG, TX için yalnız tek kayıt üzerinde çalışan helper'ları (`ram_entry_contains_span`, `ram_entry_offset`) sağlar. TX tüketicisi GET_RAM ters eşlemesini her clock'ta bir kayıt inceleyen durumlu sıralı taramayla yürütmek zorundadır; tek clock'ta bütün tabloyu tarayan fonksiyon çağrısı bunu sağlamaz ([RAM_ADDRESS_MAP_PKG](#ram_address_map_pkg), [TX GET_RAM reverse scan](../02_RTL_MODULES/tx_parser.md#get_ram-reverse-scan)). |
| Eksik girdiler | Verilmemiş ürün sürümü ile region ve alias code'ları sessizce atanmaz. |
| Exit evreleri ve yayın bütünlüğü | [Statik doğrulama ve hata davranışı](#statik-doğrulama-ve-hata-davranışı) bölümündeki exit eşlemesinin her sınıfı doğrulanır: girdi veya şema reddinde ve mevcut statik üretim kapısının reddinde exit 2, türetilmiş model veya limit reddinde exit 3 beklenir. Sıfır ve iki `role=DESCRIPTOR` grubu ile sıfır ve iki `role=DIAG_COUNTER` grubu içeren girdiler exit 3 verir ve hiçbir çıktı yayımlanmaz. Geçerli modelden üretilmiş çıktıya yeniden açma, içerik/model eşitliği veya beklenen CRC doğrulama kusuru eklendiğinde exit 4 beklenir. Eksik production metadata exit 2, seçili dependency veya IO hatası exit 4 verir. Her ret koşumunda nihai PATH'in yayımlanmadığı ve kontrolü geçen tek bir dosyanın ayrıca yayımlanmadığı denetlenir. Hem input veya model hatası hem mevcut PATH bulunan çağrıda exit 4 değil, exit 2 veya 3 beklenir. Doğrulamayı geçen çağrıda mevcut PATH (boş veya dolu) exit 4 verir ve hiçbir dosya yazılmaz. `--check` dışında (`--demo` dahil) `--out` verilmezse exit 2 beklenir ve hiçbir çıktı oluşmaz. `--check` ile `--out` birlikte verilse de hiçbir dosya yazılmaz ve yayımlanmaz. Legal bir uygulanamazlık kaydı ve kasıtlı CRC hatası örneğinin beklenen negatif sonucu doğrulama arızası sayılmaz. |
