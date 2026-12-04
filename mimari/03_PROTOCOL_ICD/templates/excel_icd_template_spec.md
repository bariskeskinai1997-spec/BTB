# Excel ICD — Çalışma kitabı şablonu sözleşmesi

Excel ICD, kullanıcının paketleri makro ve Excel uygulaması olmadan, bağımsız olarak yazıp çözebilmesi için yayımlanan `.xlsx` çalışma kitabıdır. Generator kitabı paketin normalized modelinden üretir ve içeriği on iki sheet'e dağıtır. Örnekler profilin servis tavanlarına göre ya tam frame olarak ya da `bu profilde uygulanamaz` kaydıyla verilir. Program üretilen XLSX'i yeniden açar ve içeriği denetler; bu denetimden geçmeyen çıktı yayımlanmaz.

## Amaç, hedef kullanıcı ve kabul sorusu

Kabul sorusu şudur: kullanıcı yalnız `.xlsx` çalışma kitabıyla, başka belge, makro veya Excel uygulaması bağımlılığı olmadan paket yazabiliyor ve çözebiliyor mu?

## İçerik kaynakları ve üretim sınırları

- Çalışma kitabı, paketin aynı revizyondaki belgelerinden üretilir. Kaynak kod veya eski raporlar kullanılmaz.
- Generator değerleri, açıklamaları ve türetilmiş geometriyi aynı normalized modelden alır.
- Çalışma kitabı yayımlanmış bir başvuru kaynağıdır. Hesaplayıcı, düzenlenebilir config veya memory-map source-of-truth olarak kullanılmaz.
- Formül düzenlenerek ikinci bir adres haritası oluşturulmaz.
- Paket ve CRC için yetkili hesap Python'dadır.

## Kullanıcı görevleri ve zorunlu içerik

SET için FPGA yanıt veya ACK üretmez. SET'in gönderilmiş olması, değerin etkinleştiğinin onayı değildir.

KULLANIM sheet'i, [paket kullanım sözleşmesindeki](../packet_and_command_spec.md#işlem-akışları-ve-kullanım-prosedürleri) üç zorunlu no-burst trafik kuralını bağımsız açık metinle vermelidir: aynı SET sınıfının iki gönderiminin başlangıçları arasında en az 10 ms; aralık kuralı sınıf başına uygulanır: farklı SET sınıfları arasında aralık şartı yoktur ve aynı 10 ms'lik başlangıç aralığında SET_RAM ve SET_REG'den birer işlem gönderilebilir; sınıf başına en çok bir bekleyen GET. Ayrı garanti notu, WINDOWED GET_REG'in mevcut işlem sırası ve kabul koşullarıyla desteklendiğini, sayılan SET_REG/SET_RAM/GET_RAM host servis hedefinin kapsamına girmediğini ve GET_REG bulunan window'da bu hedefin garanti edilmeyip koşullu kaldığını açıklamalıdır. BASLANGIC, KOMUTLAR, TELEMETRY ve ORNEKLER içindeki ilgili tekrarlar aynı kaynağı izlemelidir.

UNCERTAIN toparlanma anlatımı, [ortak açıklama şablonuna](../../01_GENERATOR/communication_artifact_generator.md#icd-üretimi) uyan bağımsız ve açık bir metin olmalıdır. Metin şu kuralların hepsini içerir:

- Ortak reset, FPGA'deki kuyruğa alınmış işlem ve sahiplik borçlarını kapatır. Borç, sunulmuş veya kabul edilmiş bir aktarımın ya da işin gerçek handshake'i veya bitiş olayı gelene kadar açık kalan kapatma yükümlülüğüdür.
- Host ve bridge tarafındaki eski byte'ların, tam veya kısmi yanıtların ve decoder kalıntılarının yeni işlemlere taşınması ayrıca dışlanmalıdır. Decoder kalıntıları, resync sırasında aranan aday paket başlıklarını (candidate header) ve yanıt eşleştirme durumunu kapsar.
- Dışlama, gecikmeli gelen eski veriyi de kapsamalıdır.
- Ortak reset tamamlanıp dışlama sınırı sağlanmadan yeni GET açılmaz, pending kaydı oluşturulmaz ve yanıt eşleştirmesi başlatılmaz.
- CRC ve tuple doğrulaması ile tek pending kuralı, eski ama geçerli bir yanıtı yeni isteğin yanıtından ayıramaz.
- WINDOWED modundaki GET_RAM duplicate nedenli ret geçerli yanıt üretmez; host bu reddi timeout veya kayıptan ayırt edemez ve durumu UNCERTAIN sayar.

## Belge, bölüm ve sheet düzeni

| Sheet | İçerik ve zorunlu kolonlar |
|---|---|
| BASLANGIC | Profil, protokol, map ve hash bilgisi; link ayarları; ilk GET_REG örneği; kullanım akışı; sekme linkleri |
| PAKET | Byte index, alan, boyut, byte sırası, alanın hangi CMD'de hangi anlamı taşıdığı, kural |
| KOMUTLAR | CMD hex, ad, yön, istek payload'ı, `LENGTH` anlamı, yanıt, toplam frame boyutu. SET_RAM, GET_RAM, SET_REG ve GET_REG için dört servis maksimumu modeldeki SERVICE_LIMITS'ten alınır. |
| RAM | Ayrı region ve alias tabloları; name, ASCII, hex, word_count ve bytes kolonları |
| REGISTER | Name, OFFSET hex, size, access, reset_hex, okuma etkisi, yazma etkisi, görünürlük açıklaması |
| BIT_ALANLARI | Register, field, bit aralığı, mask_hex, enum veya değer anlamı, reserved bitlerin davranışı |
| TELEMETRY | Descriptor byte yerleşimi, profil kurma adımları, payload offset örneği, normalized modelden max_telemetry_payload_bytes (descriptor toplam payload sınırı), nominal davranış |
| KAYNAKLAR | RAM region veya alias ya da REG name, source hex, size ve allowed, uygunsuzluk gerekçesi |
| DIAGNOSTIC | Status bitleri; her counter için slot (26 elemanlı olay vektöründeki sayaç konumu), adres, ad ve sebep; okuma sırasında temizleme (read-clear: ERROR_STATUS GET'i değerin o andaki kopyasını döndürür, temizleme [okunduğunda temizleme kuralına](../register_interface_spec.md#okunduğunda-temizleme) uyar) ile snapshot prosedürü ([snapshot alma ve okuma](../register_interface_spec.md#snapshot-alma-ve-okuma): snapshot'ı DIAG_CONTROL snapshot-and-clear SET komutu alır ve komut ACK üretmez; LIVE sayaçlar snapshot bankına kopyalanır ve yeni dönem için sıfırlanır; GET ve telemetry okumaları bankı değiştirmez, snapshot'ı yeniden okumak için komut tekrarlanmaz) arasındaki fark |
| ORNEKLER | Örnek ID, işlem, önkoşul, istek hex'i, yanıt hex'i veya "ACK yok", decode sonucu veya ret sebebi |
| CRC | Algoritma parametreleri, kapsam, standart test vektörü, uygulanabilir kod veya pseudocode |
| KULLANIM | Pending GET, SET hızı, timeout ve UNCERTAIN, profil eşleştirme ve yeniden yapılandırma, fault uyarıları; [toparlanma kurallarını](#kullanıcı-görevleri-ve-zorunlu-içerik) karşılayan açık metin |

- Sheet adları 31 karakterden kısa ve benzersiz olmalıdır.
- Genel mimari, FSM veya topoloji sheet'i oluşturulmaz.
- Sheet içi hyperlink'ler ilgili register, field ve örnek bölümlerine götürmelidir.

## Sayfa, tipografi ve görünüm

| Öğe | Kural |
|---|---|
| Normal metin | Aptos veya Calibri, 10–11 pt |
| Üst alan | İlk 2–4 satır başlık ve profil bilgisi; tablo başlığı uygun olan 5. veya 6. satırda |
| Başlık satırı | Koyu lacivert zemin, beyaz kalın yazı |
| Not ve uyarı | Küçük notlar açık mavi, uyarılar açık sarı zeminde |
| Hücre birleştirme | Yalnız başlık bandında kullanılabilir; veri tablosunda kullanılmaz |
| AutoFilter | Gerçek veri aralığına uygulanır |
| `Freeze Panes` | Tablo başlığının altında ve gerekli kimlik kolonlarından sonra |
| Kolon genişliği | Kod ve adres 10–16, isimler 24–32, açıklamalar 40–60 karakter; daha uzunu satır kaydırılır |
| Auto-fit | Yüzlerce karakter genişliğinde kolon oluşturmamalıdır |
| Satır yüksekliği | Kaydırılmış metni gösterecek kadar olmalıdır |
| Kenarlıklar | Tablo başlığı ve veri kenarlıkları hafif olmalıdır |
| Biçim kapsamı | Binlerce boş satır biçimlendirilmez |
| Hex hücreleri | Monospaced Consolas, 10 pt |

## Tablolar ve veri gösterimi

| Veri | Hücre gösterimi |
|---|---|
| Hex değer | `0x0008`, `0xFC08` biçiminde text; baştaki sıfırlar korunur |
| Paket byte dizisi | `41 42 43 ...` biçiminde text |
| Size ve count | Integer sayı |
| 64-bit reset ve mask | 16 hex digit text; Excel'in sayısal hassasiyetine bırakılmaz |
| Formül olarak yorumlanabilecek literal metin | Formül olarak çalışmayacak güvenli text |

Çalışma kitabında yardımcı gösterim formülü varsa, formül değerinin cache'te bulunduğu ve hesaplanabildiği kontrol edilir. CRC formüllerinin Excel sürümüne göre farklı sonuç vermesi kullanıcıyı yanlış yönlendirmemelidir.

## İşlem kartları ve örnekler

| Örnek | Kapasite ve uygulanabilirlik kuralı |
|---|---|
| SET_RAM, GET_RAM istek ve yanıtı, MODE SET, PROTOCOL_VERSION GET istek ve yanıtı | [Örnek kapasite tablosundaki dört dal][gp] uygulanır. |
| İlk PROTOCOL_VERSION GET | `max_get_reg_bytes < 4` ise uygulanamaz; gereken asgari değer 4 byte'tır. |
| Full64 diagnostic GET_REG, sıfır olmayan offset'li RAM, karışık RAM ve REG telemetry | [Üç ek uygulanabilirlik dalı][gp] uygulanır. Uygulanamazsa küçültülmüş varyant verilmez. |
| Tek 64-byte descriptor tablo yazması | [Generator tek yazma kuralı][gp] uygulanır. Tavan `max_set_reg_bytes`, gereken asgari değer 64 byte'tır. Tavan yetersizse veya etkin descriptor yerleşimi [yerleşim önkoşulunu][tp] sağlamıyorsa küçültülmüş varyant verilmez; ikisi de sağlanıyorsa legal tam yazma frame'i verilir. GET tavanı ek koşul değildir. |
| Bağlı tam kurulum ve etkin geri okuma | `max_set_reg_bytes >= 64` ve `max_get_reg_bytes >= 64` olmalıdır. Etkin descriptor yerleşimi de [yerleşim önkoşulunu][tp] sağlamalıdır. [Telemetry profil kurma ve geri okuma prosedürü][tp] uygulanır. |

SET_RAM ve GET_RAM örneklerinin beklenen etkisi ve geri okuma anlatımı [RAM işlem kuralına](../ram_interface_spec.md#get_ram-ve-set_ram-işlemleri) uyar: geri okunan veri yalnız SET uygulanmış ve hedef byte aralığı GET okumasına kadar yeniden yazılmamışsa yazılanla eşleşir; RAM erişimlerinin algoritmayla çakışmaması iki işlem arasında içeriği dondurmaz. Sabit bekleme süresi, algoritmanın yazmadığı alias listesi veya FREE moduna dayalı eşleşme garantisi verilmez.

### Uygulanamayan örnek

Dört kapasite dalında, üç ek uygulanabilirlik dalında veya tek 64-byte descriptor yazmasında koşul sağlanmazsa:

- Örnek bloğu ve bütün ilgili tekrarları korunur.
- Blokta açık bir `bu profilde uygulanamaz` kaydı bulunur. Kayıt işlem adını, tavanın veya koşulun adını, gereken asgari değeri ve etkin normalized model değerini içerir. Tek descriptor yazmasında etkin descriptor yerleşimi [yerleşim önkoşulunu](../telemetry_interface_spec.md#profil-değiştirme-prosedürü) sağlamıyorsa, kapasite yeterli olsa da kayıt yerleşim önkoşulunun adını, hole içermeyen tek 64 byte'lık span gereğini ve etkin descriptor base, stride ve size değerlerini içerir. Tek descriptor yazmasının kaydı bağlantılı olmalıdır.
- İlgili istek ve yanıt hex alanlarında frame bulunmaz; GET için iki alan birlikte boş kalır.
- BASLANGIC dahil bütün ilgili tekrarlarda aynı model değeri kullanılır.

### Bağlı tam kurulum koşulunun gösterimi

Bağlı tam kurulum ve etkin geri okuma koşulu KOMUTLAR, TELEMETRY, ORNEKLER ve KULLANIM sheet'lerinin her birinde görünür, tutarlı ve açıklanmış olmalıdır; yalnız KOMUTLAR'daki maksimum tablosuna yönlendirmek yeterli değildir. Daha dar bir profilde aynı örnek başarılı bir tam kurulum olarak sunulmaz.

### Uzun frame'lerin yerleşimi

ORNEKLER sheet'inde 64 byte'lık uzun descriptor frame'i, tek hücreye sığmayan tek bir satır olarak verilmez. [Uygulanamayan örnekler](#uygulanamayan-örnek) dışında her örnek, tam paket text'i ve altında offset'li 16 byte'lık parça satırları ya da genişletilmiş örnek blokları ile verilir. CRC dahil bütün byte'lar okunabilir olmalıdır; son byte'ı hücrede kırpılmış çıktı yayımlanamaz.

## Çıktı ve yayın kuralları

- Print area yalnız kullanılan alanı kapsar.
- Baskı yatayda 1 sayfa genişliğinde, dikeyde otomatik olmalıdır.
- Başlık satırları her baskı sayfasında tekrarlanır.
- Geniş tablolarda gerekirse yatay (landscape) sayfa kullanılır; içerik küçük fontla tek A4'e sıkıştırılmaz.
- Üretilen dosyalar arasında sıra ve biçim değişebilir, sayısal anlam aynı kalmalıdır.
- Çalışma kitabı bağlantılı bir dış workbook gerektirmemelidir.
- Hiçbir kullanım kuralı yalnız gizli bir sheet'te bulunamaz.
- Kullanıcının sonradan verdiği kurumsal şablonla stil değiştirilebilir.
- Adres, kod ve field açıklamaları elle düzenlenerek yeniden source-of-truth haline getirilemez.

## Üretim kontrolleri ve kabul ölçütleri

UNCERTAIN, örnek yayını ve bağlı kurulum ile geri okuma içerik kontrolleri, programın XLSX'i yeniden açma ve rename kapısının parçasıdır. Statik olarak legal dar bir profil veya bitişik olmayan descriptor yerleşimi, örneklerin uygulanamaması nedeniyle reddedilmez.

| Kontrol | Ölçüt |
|---|---|
| No-burst trafik ve GET_REG garanti kapsamı içeriği | Yeniden açılan her seçili XLSX'in KULLANIM sheet'i ile BASLANGIC, KOMUTLAR, TELEMETRY ve ORNEKLER içindeki bütün ilgili tekrarlar, [zorunlu kullanım içeriği](#kullanıcı-görevleri-ve-zorunlu-içerik) ve [ortak generator şablonu](../../01_GENERATOR/communication_artifact_generator.md#icd-üretimi) ile karşılaştırılır. Üç zorunlu trafik kuralı ile ayrı GET_REG garanti notu, WINDOWED GET_REG desteği ve bulunduğu window'da sayılan host hedefinin koşullu olması birlikte aranır. Eksik içerik, GET_REG yasağı, dördüncü zorunlu trafik kuralı veya koşulsuz hedef garantisi [mevcut yeniden açma ve rename kapısını][gk] başarısız kılmalı ve çıktı yayımlanmamalıdır. Sheet'in var olması içerik denetiminin yerine geçmez. |
| UNCERTAIN toparlanma açıklaması | Her seçili XLSX'in KULLANIM sheet'i ve bütün ilgili tekrarlar [toparlanma kuralları](#kullanıcı-görevleri-ve-zorunlu-içerik) ile bağımsız olarak karşılaştırılır. Bütün koşullar birlikte aranır. Yalnız reset, pending temizleme veya port flush ile yeniden başlamayı anlatan metin kabul edilmez. Eksik veya çelişkili içerik fail olur ve çıktı yayımlanmaz. Sheet'in var olması içerik denetiminin yerine geçmez. Bu kontrol canlı host ve bridge davranışını veya görsel doğruluğu kanıtlamaz. |
| Dört örneğin kapasiteye göre yayını | [Dört kapasite dalı](#işlem-kartları-ve-örnekler) ORNEKLER, BASLANGIC ve bütün ilgili tekrarlarda bağımsız olarak doğrulanır. Tavan yetersizse [uygulanamayan örnek](#uygulanamayan-örnek) kuralları denetlenir; GET istek ve yanıtı birlikte denetlenir. Tavan yeterliyse gerçek profile uygun legal tam örneğin alanları, byte index'leri, uzunluğu ve CRC'si doğrulanır. [Generator sınır ve asimetri matrisi][gk] uygulanır. |
| Üç ek örneğin uygulanabilirliğe göre yayını | [Üç ek dal](#işlem-kartları-ve-örnekler) ORNEKLER ve bütün ilgili tekrarlarda bağımsız olarak doğrulanır. Koşulu sağlanmayan dalda [uygulanamayan örnek](#uygulanamayan-örnek) kuralları denetlenir. Koşulu sağlanan dalda legal örneğin uzunluğu ve CRC'si doğrulanır. [Generator ek örnek sınır matrisi][gk] uygulanır. |
| Tek 64-byte descriptor yazmasının yayını | ORNEKLER ve bütün ilgili tekrarlarda [tek yazma kuralı][gp] bağımsız olarak doğrulanır. `max_set_reg_bytes < 64` iken veya etkin descriptor yerleşimi [yerleşim önkoşulunu][tp] sağlamıyorsa [uygulanamayan örnek](#uygulanamayan-örnek) kuralları denetlenir. `max_set_reg_bytes >= 64` ve yerleşim bu önkoşulu sağlarken legal tam frame'in alanları, byte index'leri, uzunluğu ve CRC'si doğrulanır. [Generator descriptor sınır ve asimetri matrisi][gk] uygulanır. |
| Yapı ve kaynak değerleri | Zorunlu sheet'ler ve kolonlar, gerçek satır sayıları, hash ve version değerleri ve source adresleri doğrulanır. |
| Servis maksimumları | Dört gerçek servis maksimumu bulunmalı ve normalized modeldeki değerlere eşit olmalıdır. |
| Telemetry payload maksimumu | max_telemetry_payload_bytes bulunmalı ve normalized modeldeki değere eşit olmalıdır. |
| Kullanım ve bağlı 64-byte tam kurulum ve geri okuma metni | [Bağlı kurulumun iki kapasite koşulu](#işlem-kartları-ve-örnekler) birlikte aktarılmalı ve tek yazmanın yayın koşulundan ayrı denetlenmelidir. Etkin descriptor yerleşiminin hole içermeyen tek 64 byte'lık span olması önkoşulu da aynı metinde aktarılmalıdır. SET_REG ve GET_REG tavan çiftlerinden 64/64 ve DEMO 512/512 kapasite önkoşulunu sağlamalı; statik olarak legal 32/64 ve 64/32 sağlamamalıdır. KOMUTLAR, TELEMETRY, ORNEKLER ve KULLANIM içindeki bütün ilgili tekrarlar [telemetry prosedürüyle][tp] karşılaştırılır. Metin, FREE modunda (MODE register'ının 1 değeri) 10 ms'lik telemetry periyodunu sayan sayacın ilerlemeye devam ettiğini, bu periyodun her vuruşunun due olduğunu ve izinli geçiş gözleminden sonraki ilk fırsatın kullanıldığını aktarmalıdır. Şu anlatımlar kabul edilmez: FREE'de telemetry periyodunun durması, mode geçişiyle periyot fazının sıfırlanması, izinli geçiş gözlemiyle aynı kenarda gelen veya daha eski fırsatın kullanılması, SET ile hemen fırsat açılması veya frame gönderilmesi, sabit bir teslim timeout'u. [Generator içerik denetimi][gk] uygulanır. |

Yayımlanmış XLSX'in bir kişi tarafından görsel olarak kontrol edilmesi önerilir; bu kontrol programın exit ve rename kapısına dahil değildir.

[gp]: ../../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları
[gk]: ../../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri
[tp]: ../telemetry_interface_spec.md#profil-değiştirme-prosedürü
