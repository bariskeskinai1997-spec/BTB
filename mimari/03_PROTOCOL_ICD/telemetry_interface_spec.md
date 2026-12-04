# Telemetry kurulumu ve mesaj çözümleme

FPGA, telemetry verisini yalnız FPGA→Host yönünde CMD05 frame'leriyle gönderir; payload içeriğini sekiz descriptor'lık (DESC0..DESC7) tablo belirler. Tablo varsayılan profilde REG `OFFSET 0100`'dedir; özelleştirilmiş katalogda etkin descriptor yerleşimi kullanılır ([profil değiştirme prosedürü](#profil-değiştirme-prosedürü)). Host tabloyu SET_REG ile yazar, GET_REG ile geri okur ve payload'ı doğruladığı aktif profile göre çözer. Telemetry WINDOWED modunda nominal 10 ms periyotla üretilir; profil MODE=FREE iken değiştirilir.

## Amaç ve kullanıcı görünümü

Host telemetry'yi CMD05 ile istemez; üretim MODE register'ına bağlıdır:

| Mod | Davranış |
|---|---|
| WINDOWED (MODE=0) | Telemetry, 10 ms aralıklarla oluşan periyodik fırsatlarda (due) nominal olarak üretilir. |
| FREE (MODE=1) | Yeni telemetry oturumu (kabul edilmiş tek telemetry işinin yürütülmesi) başlatılmaz. |

Her periyot için frame, boşluk (gap) veya sıra (sequence) bilgisi garanti edilmez.

Reset sekiz descriptor'ın tamamını disabled, `SOURCE`=0, `LENGTH`=0 ve reserved=0 yapar. Enabled descriptor yoksa FPGA paket, sıfır uzunluklu frame veya hata üretmez.

## Bağlantı, adresleme ve veri biçimleri

| CMD05 alanı | Değer |
|---|---|
| REGION | 00 |
| ALIAS | 00 |
| OFFSET | 0000 |
| `LENGTH` | Payload byte sayısı |

| Parametre veya sabit | Değer ve kaynak |
|---|---|
| `max_telemetry_payload_bytes` | Yayın modelindeki yapısal en büyük payload; varsayılan profilde 512 byte; ICD'de yayımlanan değer [modelden alınır](../01_GENERATOR/communication_artifact_generator.md#icd-üretimi) |
| `C_MAX_TELEMETRY_PAYLOAD_BYTES` | RTL'de aynı model değerine bağlanır |

Seçili timing profilinin kabul ettiği payload bu değerden farklı veya daha sınırlayıcı olabilir.

## Descriptor tablosu

Her descriptor 8 byte'tır; host her descriptor'a GET ve SET ile tam 8 byte olarak erişir.

| Byte | Alan | Hat üzerindeki ve geri okunan değer |
|---:|---|---|
| 0 | CONTROL | bit0 `ENABLE`; bit 7:1 reserved, 0 okunur |
| 2 | `SOURCE` high | [15:8] |
| 3 | `SOURCE` low | [7:0] |
| 4 | `LENGTH` high | [15:8] |
| 5 | `LENGTH` low | [7:0] |
| 1, 6..7 | RESERVED | GET'te 0 okunur, SET'te yok sayılır |

Varsayılan profilde tam tablo `SET_REG OFFSET0100,LENGTH0040` ve 64 byte payload ile yazılır.

`SOURCE` şöyle hesaplanır:

| Kaynak | `SOURCE` hesabı |
|---|---|
| RAM | JSON veya ICD'deki region/alias `telemetry_source_base` + alias içi OFFSET |
| REG | FC00 + native register byte adresi (REG penceresinde alt 10 bit; `SOURCE`−0xFC00) |

Descriptor byte düzeni örnekleri (`SOURCEFC08` örneğindeki `FC08`, varsayılan profilin PROTOCOL_VERSION adresidir):

| Descriptor | Byte'lar |
|---|---|
| `SOURCE0120,LENGTH0018,enable1` | `01 00 01 20 00 18 00 00` |
| `SOURCEFC08,LENGTH0004,enable1` | `01 00 FC 08 00 04 00 00` |

Bu örnekler belirli bir yayın modeline bağlı değildir; ICD'deki isteğe bağlı profil örneği gerçek yayın modelinin kaynak, descriptor ve limit değerlerinden türetilir ve bu byte'lardan farklı olabilir.

## Descriptor yazmasının geçerliliği ve yayını

Profili etkinleştiren ayrı bir register yoktur. Başarılı bir SET_REG yazılan descriptor slotlarını shadow tabloda günceller, yazılmayan slotları korur. Shadow tablo, Scheduler descriptor commit izni verdiğinde LIVE tabloya atomik olarak yayınlanır. SET'in gönderilmesi, yeni profilin aktif olduğunu göstermez.

Enabled bir descriptor şu koşulları sağlamalıdır:

| Enabled descriptor | Geçerlilik koşulları |
|---|---|
| RAM | `LENGTH` pozitif ve 8'in katı, başlangıç adresi 8'e hizalı olmalıdır. Aralık tek bir alias içinde kalmalı, alias veya region sınırını aşmamalıdır; toplam RAM alanına sığması yeterli değildir. |
| REG | `LENGTH` pozitif olmalı ve yayımlanan GET_REG servis maksimumunu aşmamalıdır. Aralık 1 KiB native REG penceresine ve gerçek cell kurallarına uymalıdır: dokunulan bütün cell'ler okunabilir ve `read-normal` olmalı, erişim yalnız tam cell'leri kapsamalı, boşluk (hole) veya yan etkili (side-effect) cell içermemelidir. ERROR_STATUS ve DIAG_CONTROL kaynak olarak kullanılamaz. |

Disabled descriptor `SOURCE` ve `LENGTH` değeri saklayabilir; bu değerler toplam uzunluğa ve geçerlilik denetimine girmez.

Aşağıdaki durumlardan birinde yazmanın tamamı [geçersiz descriptor yazması](#hata-ret-timeout-ve-toparlanma) olarak reddedilir. Sayaçtaki slot, diagnostic sayaç vektöründeki sayaç konumudur.

| Geçersizlik | Sayaç |
|---|---|
| Descriptor başına geçersizlik; enabled REG için `LENGTH`=0 veya servis maksimumunun aşılması dahil | Slot 16 |
| Bütün enabled descriptor'lar tek tek geçerliyken `LENGTH` toplamının `max_telemetry_payload_bytes` değerini aşması | Slot 17 `TELEM_DESCRIPTOR_TOTAL_OVERFLOW_COUNT` |
| Aynı yazmada hem descriptor başına geçersizlik hem toplam taşması | Yalnız slot 16, bir kez |

[Register arayüzünün Descriptor bölümü](register_interface_spec.md#telemetry-descriptor-tablosu) bu atomik ret ve sayım kuralına atıf yapar; [REG_MAP](../02_RTL_MODULES/reg_map.md#set-alımı-ve-candidate-uygulama) tamamen alınıp doğrulanan SET_REG aday değer kümesine (candidate) aynı önceliği uygular.

## Payload düzeni ve veri tutarlılığı

Enabled descriptor'ların verisi DESC0→DESC7 sırasıyla, aralarında boşluk, ID, TLV veya kaynak adresi byte'ı olmadan birleştirilir. Her descriptor'ın verisi artan kaynak byte adresi sırasıyla aktarılır. Bir descriptor'ın payload offset'i, kendisinden önceki enabled descriptor'ların `LENGTH` toplamıdır.

Descriptor aralıklarının örtüşmesi ve aynı kaynağın birden çok kez seçilmesi serbesttir; aynı veri payload'da tekrarlanabilir. Payload uzunluğunun 8'in katı olması gerekmez. Aynı toplam uzunlukta farklı profiller olabileceği için host profili yalnız toplam uzunluktan doğrulayamaz.

| Örnek profil | Sonuç |
|---|---|
| DESC0 RAM 8 byte, DESC1 disabled, DESC2 REG 4 byte | `LENGTH`=12; payload[0..7] RAM word, payload[8..11] REG değeri |

Tek bir descriptor'ın REG aralığı tek anda alınmış tutarlı bir kopyadır. Farklı REG descriptor'ları farklı anlarda örneklenebilir; bu nedenle frame tek bir anın global kopyası değildir. RAM verisinin okunması güvenli aralıkta (safe interval) tamamlanır. Fiziksel UART gönderimi sürerken algoritma yeniden çalışabilir; kaynak verisinin alındığı an, verinin UART üzerinden host'a ulaştığı an değildir.

## Profil değiştirme prosedürü

Sürekli telemetry çözümlemesi sırasında aktif profil sabit tutulur. FPGA bu sırada shadow tabloya yazma kabul edebilir, ancak bu kabul host'a eski ve yeni payload arasındaki sınırı bildirmez; pakette profil, generation veya sequence ID yoktur.

Profil kurma ve tam aktif readback şu kapasite önkoşullarını ve hedef implementasyonda sırayı koruyan dış bariyeri gerektirir:

| İşlem | Kapasite önkoşulu |
|---|---|
| Tam tabloyu tek transaction ile yazma | `max_set_reg_bytes >= 64` |
| Profil kurma ve tam aktif readback (cold reset sonrası kullanım dahil) | `max_set_reg_bytes >= 64` ve `max_get_reg_bytes >= 64` |

Daha dar servis profillerinde prosedürün tamamlanması garanti edilmez. Kapasite önkoşulları tek başına yeterli değildir; 4. adımdaki yerleşim önkoşulu da sağlanmalıdır. Başarısız veya belirsiz bir oturumda yalnız sabit süre beklemek garanti sağlamaz.

1. Yeni GET/SET burst'lerini durdur. Pending veya UNCERTAIN işlemler güvenilir biçimde kapanmadan yeniden yapılandırmaya başlama. UNCERTAIN durum oluşmuşsa yeni GET, pending, yanıt eşleştirme ve profil kurma akışı [paket toparlanma önkoşuluna](packet_and_command_spec.md#hata-ret-timeout-ve-toparlanma) tabidir: ortak reset tamamlanmış ve eski host veya bridge verisinin yeni işlemlere taşınması dışlanmış olmalıdır. Geçiş boyunca gelen telemetry'yi anlamsal olarak kullanma.
2. MODE=FREE değerini SET_REG ile gönder. Aynı anda en çok bir tamamlanmamış GET_REG kuralıyla MODE'u geri oku. Etkin FREE cevabı alınana kadar yeni telemetry profilini yorumlama.
3. FREE readback cevabı, gönderilmek üzere commit edilmiş (`LAST` ile taşmasız tamamlanıp kuyruğa alınmış) eski telemetry paketlerinden sonra gelir; tek Engine'li ve sırayı koruyan TX paket akışında dış bariyer budur. Bu bariyerin sınırları:
   - Etkin MODE=FREE cevabı, telemetry'nin bütün temizlik ve serbest bırakma gözlemlerinin tamamlandığını onaylamaz: [MODE/FREE geçişinde](../02_RTL_MODULES/scheduler.md#mode-geçişleri-free-turları-ve-kontrol-fazları) eski hazırlık [hazırlık sonuçlarına](../02_RTL_MODULES/scheduler.md#prepare-summary-ve-cancel) göre [iptalle temizlenir](../02_RTL_MODULES/telemetry_module.md#prepared-cancel); [hazırlık hatasında](../02_RTL_MODULES/telemetry_module.md#hatalar) kabul edilmiş iş yoktur ve hazırlık, bekleyen yerel işlemler kapanınca iptal komutu olmadan serbest bırakılır; [aktif oturum](../02_RTL_MODULES/telemetry_module.md#tamamlanma-yolları) gerçek oturum sonucundan ve yerel işlemlerin kapanmasından sonra serbest bırakılır. Kabul edilmiş işin sonucu ile serbest bırakma [bağımsız gözlemlerdir](../02_RTL_MODULES/scheduler.md#tx-ledger-ve-terminal-gözlemleri).
   - Port veya buffer boşaltma (flush) tek başına bariyer değildir.
   - FREE readback'in sıralı cevap bariyeri, oluşmuş UNCERTAIN durum için paket toparlanma önkoşulunun yerine geçmez.
4. Yeni 64 byte'lık descriptor profilini tek SET_REG ile yaz. Bu adım, etkin descriptor yerleşiminin hole içermeyen tek 64 byte'lık span olmasını önkoşul alır; varsayılan profil bunu sağlar. Özelleştirilmiş katalogda descriptor cell'leri arasında hole varsa tek 64 byte'lık SET tam tablo yazması olmaz ve [register erişim kurallarını](register_interface_spec.md#register-haritası-ve-erişim-kuralları) ihlal edebilir; prosedür bu önkoşul sağlanmadan uygulanmaz. Varsayılan profilde DESC0..7 için `GET_REG OFFSET0100,LENGTH0040` gönder; özelleştirilmiş katalogda etkin descriptor yerleşimi kullanılır. Aktif readback beklenen kanonik tabloyla aynı değilse, normal yanıt alındıktan sonra readback tekrarlanabilir. Timeout'ta [UNCERTAIN toparlanma önkoşulu](packet_and_command_spec.md#hata-ret-timeout-ve-toparlanma) uygulanır; bu önkoşul sağlanmadan akışı yeniden açma ve körlemesine yeniden deneme yapma.
5. Doğrulanmış aktif profilin descriptor payload offset'lerini hesapla. MODE=WINDOWED değerini SET ile gönderip telemetry'yi yeniden aç ve payload'ı bu profile göre çöz. Telemetry periyodu FREE boyunca ilerler; mode değişikliği periyodun fazını yeniden başlatmaz. İlk telemetry, [Scheduler'ın izinli FREE→WINDOWED geçişini gözlemesinden](../02_RTL_MODULES/scheduler.md#mode-geçişleri-free-turları-ve-kontrol-fazları) sonraki ilk periyodik fırsatta üretilebilir; gözlemle aynı anda oluşan veya daha önceki fırsatlar kullanılmaz. Bu fırsat, SET gönderiminden itibaren sabit bir bekleme süresi veya ilk frame'in teslim garantisi değildir; iş kabulü ve teslim koşulları yine geçerlidir. Geçiş sırasında aynı akışta birden fazla eski veya yeni profili tahmin ederek çözme.

## Hata, ret, timeout ve toparlanma

| Durum | Sonuç |
|---|---|
| Geçersiz descriptor yazması | Eski shadow ve aktif profil korunur; yazma `REG_WRITE_REJECT` ile reddedilir ve [geçerlilik tablosundaki](#descriptor-yazmasının-geçerliliği-ve-yayını) önceliğe göre ilgili sayaç artırılır |
| Yapısal olarak geçerli profilin seçili statik zamanlama sınırına (LIMIT) sığmaması | Telemetry `CFG_OVER_BUDGET` |
| Seçilmiş, statik denetimden geçmiş, boş olmayan ve hazırlanmış fırsatın admission sınırları (`start_deadline` veya kaynak bütçesi reddi) nedeniyle `JOB_FIRE` olmadan kapanması | `MISSED` |
| Fırsat seçilmeden kapanması | Diagnostic üretilmeden atlanır; `MISSED` sayılmaz |
| Aktif deadline ihlali | `TIMEOUT` |
| Kaynak hatası | `SOURCE_ERROR` |

Kaynak okuması sırasında veya paket commit edilmeden önce oluşan hatada frame düşürülür; geçerli kısmi telemetry gönderilmez. Fiziksel hattaki arıza veya paket commit edildikten sonraki iç arıza kesik (truncated) frame oluşturabilir; bu nedenle host başlık, `LENGTH` ve CRC doğrulamasını tam yapar. Kaybolan her telemetry periyodu için NACK veya ayrı hata frame'i beklenmez; sonraki periyot yeni bir deneme olabilir.
