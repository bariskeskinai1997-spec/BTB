# Kullanıcı ICD’si — İçerik ve üretim sözleşmesi

Kullanıcı ICD'si `Host_FPGA_ICD.docx` (Word) ve `Host_FPGA_ICD.xlsx` (Excel) yayın dosyalarından oluşur. Generator içeriği aynı revizyonlu protokol sözleşmelerinden ve normalized modelden, her komut için bir işlem kartıyla üretir.

## Amaç, hedef kullanıcı ve kabul sorusu

Word ve Excel dosyalarının her biri tek başına yeterli olmalıdır. Kullanıcı, başka bir mimari belgeye bakmadan, elle, kendi yazılımıyla veya bir GUI ile doğru byte paketini oluşturabilmeli ve gelen mesajı çözebilmelidir.

ICD, kabul ve ret koşullarını, timeout ve retry sınırlarını açıklamalıdır. Aşağıdaki üç durum iç sinyal adları kullanılmadan anlatılmalıdır:

- ACK yoktur.
- Bir yazmanın etkisi gecikmeli görünebilir.
- Belirli bir timeout garantisi yoktur.

ICD'nin kapsamı dışındaki iç yapılar: RTL modül portları; PSB bank FSM'i; internal header; Q/J/W değerleri; controller'ın işlem başlatma (issue) ve bekleme yapısı; adder ve mux yapısı; scheduler iç state adları.

## İçerik kaynakları ve üretim sınırları

ICD, aynı revizyondaki paket belgelerinden birlikte üretilmelidir. Kaynak kod veya eski bir rapor bu belgelerin yerine kullanılamaz.

| Son kullanıcı içeriği | Sözleşme | Değişken veri |
|---|---|---|
| Seri bağlantı, ortak frame, işlemler | [Paket ve komutlar](packet_and_command_spec.md) | PROTOCOL_SPEC, SERVICE_LIMITS |
| RAM seçimi | [RAM erişimi](ram_interface_spec.md) | regions, aliases |
| Register kullanımı | [Register erişimi](register_interface_spec.md) | concrete register, field, reset ve description |
| Telemetry | [Telemetry kurulumu](telemetry_interface_spec.md) | source addresses, descriptor layout, max_telemetry_payload_bytes, `release` modelinden türetilen opsiyonel profil örneği |
| CRC ve örnekler | [CRC ve byte örnekleri](crc_and_examples_spec.md) | Aynı modelden hesaplanan frame ve CRC |
| Yayın biçimi | [Word şablonu](templates/word_icd_template_spec.md), [Excel şablonu](templates/excel_icd_template_spec.md) | Kapak metadata'sı, sürüm, profile ve hash; `map_revision`, `profile_name`, `protocol_version`, `config_hash` ve `generator_version` değerlerinden türetilen, sabit biçimli Word değişiklik özeti |

Generator bu Markdown belgelerini parse etmek zorunda değildir, ancak içerik emitter'ları bu sözleşmelere uymalıdır. Gerçek adres, boyut, sürüm ve hex değerleri modelden alınmalıdır. Farklı bir generated Office görünümü, adres haritası için ikinci bir kaynak sayılmaz.

Ölçülmüş max host gap generator girdisi değildir ve ICD'de sayısal değer olarak yer almaz. Bu değer board ve bridge entegrasyonunun sorumluluğundadır; ICD yalnız, gerçek değerin board ve bridge profiliyle ölçülmüş bir dış sınır olması gerektiğini yazar. Receiver'ın iç seçilebilir-clock watchdog değeri, fiziksel hattaki boşta kalma aralığı (idle gap) için bir garanti değildir.

## Kullanıcı görevleri ve zorunlu içerik

ICD, kullanıcının aşağıdaki görevleri sırayla yapabilmesini sağlamalıdır. Görev 2–4'ün örnekleri [işlem kartlarının kapasite kurallarına](#işlem-kartları-ve-örnekler) bağlıdır. Bir örnek bu profilde uygulanamıyorsa ICD bütün akışın başarıyla tamamlanacağını vaat etmez. Kapasitesi yeterli olan diğer işlemler bu durumdan etkilenmez.

| Sıra | Görev |
|---|---|
| 1 | Seri portu ayarlamak; frame byte alanlarını ve header, direction ve CMD alanlarını bulmak. |
| 2 | Kapasite yeterliyse PROTOCOL_VERSION için GET_REG oluşturmak ve cevabı decode etmek. |
| 3 | RAM ve REG adres seçimleriyle bir RAM alias'ının tek bir 64-bit word'ünü veya çok-word'lük bir bölümünü okumak ve yazmak. |
| 4 | Kapasite yeterliyse MODE değiştirmek. Etkin değerin geri okunması full-cell ve GET_REG servis kurallarına bağlıdır. SET komutuna cevap beklenmez. |
| 5 | [Üretim önkoşullarını](#üretim-kontrolleri-ve-kabul-ölçütleri) sağlayan profilde 64-byte descriptor tablosunu yazmak ve active tabloyu geri okuyarak doğrulamak. |
| 6 | Telemetry payload'ındaki her byte aralığını bir descriptor ile eşleştirmek. |
| 7 | ERROR_STATUS ile snapshot counter (LIVE sayaçlardan bir anda alınmış kopya) arasındaki farkı, command0 (no-op) ve READ_CLEAR etkisini anlamak. |
| 8 | Geçersiz, eksik veya CRC hatalı frame'i başarı saymamak. Timeout sonrasında aynı isteği koşulsuz tekrar göndermemek. [UNCERTAIN toparlanma koşullarına](#üretim-kontrolleri-ve-kabul-ölçütleri) ve [paket toparlanma sözleşmesine](packet_and_command_spec.md#hata-ret-timeout-ve-toparlanma) uymak. |

Her bağımsız ICD'nin ortak kullanım içeriği, [no-burst trafik kurallarını ve ayrı GET_REG garanti kapsamı notunu](packet_and_command_spec.md#işlem-akışları-ve-kullanım-prosedürleri) açık metinle aktarmalıdır. Üç zorunlu trafik kuralı şunlardır: aynı SET sınıfının iki gönderiminin başlangıçları arasında en az 10 ms; aralık kuralı sınıf başına uygulanır: farklı SET sınıfları arasında aralık şartı yoktur ve aynı 10 ms'lik başlangıç aralığında SET_RAM ve SET_REG'den birer işlem gönderilebilir; sınıf başına en çok bir bekleyen GET. Ayrı garanti notu, WINDOWED GET_REG'in mevcut işlem sırası ve kabul koşullarıyla desteklendiğini, sayılan SET_REG/SET_RAM/GET_RAM host servis hedefinin kapsamına girmediğini ve GET_REG bulunan window'da bu hedefin garanti edilmeyip koşullu kaldığını açıklamalıdır.

Production ICD şunların tamamını içermelidir: gerçek ASCII tablosu; protokol sürümü; dört service maximum değeri; register listesi, değerleri, bütün field açıklamaları ve yan etkileri; telemetry source adresleri; minimum, maksimum ve geçersiz örnekler; CRC hesabı; profile eşleşme uyarısı.

## Tablolar ve veri gösterimi

| Veri | Gösterim ve anlam |
|---|---|
| RAM taşıma birimi | Big-endian 64-bit word. |
| `word_count` | Verinin double, fixed-point veya int türü hakkında bilgi vermez. |
| Ürün veri sözlüğü yoksa | Şu metin yazılır: `opaque 64-bit bit pattern; bu üretim profilinde ürün veri sözlüğü tanımlanmaz, RAM ham big-endian 64-bit bitpattern olarak taşınır; birim/tip atanmaz` |
| Register field anlamları | Paket sözleşmesinde ve concrete config'te tam olarak tanımlıdır. |

Paket formatı ve word bit dizisinin çözümü, bilinmeyen sensör veya algoritma verisinin uygulamadaki anlamını vermez. Fiziksel birim ve ölçek dönüşümü için ayrı bir ürün açıklaması edinilmelidir. RAM layout config'ine zorunlu bir parameter listesi eklenmez.

## İşlem kartları ve örnekler

Her komut kartı direction'ı (komutun yönü), payload'ın olup olmadığını, LENGTH alanı ile payload arasındaki ayrımı, `length` değerinin anlamını ve response beklenip beklenmediğini vermelidir.

Uygulanabilirlik koşulları sağlanıyorsa kart, gerçek profile uygun legal bir hex mesaj örneği ve komut açıklaması içermek zorundadır. Koşullar sağlanmıyorsa kart veya örnek bloğu kaldırılmaz: hex yerine açık bir `bu profilde uygulanamaz` kaydı yazılır. Bu kayıt şu alanları içerir:

| Alan | İçerik |
|---|---|
| İşlem | İşlemin adı |
| Sınır | Tavanın adı; gerektiğinde koşulun adı |
| Gereksinim | Gerekli asgari değer |
| Model | Etkin normalized model değeri |

Aşağıdaki kurallar, ilk geçtiği yer dahil, bir örneğin belgedeki bütün ilgili tekrarlarına uygulanır.

| Örnek grubu | Uygulanabilirlik ve yayın kuralı |
|---|---|
| SET_RAM, GET_RAM request ve response, MODE SET, PROTOCOL_VERSION GET request ve response | [Örnek kapasite tablosundaki dört dal](../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) birbirinden bağımsız uygulanır. Bir GET'in request ve response örnekleri birlikte değerlendirilir. RAM okuma ve yazma örnekleri ayrı değerlendirilir. Uygulanamazlık kaydı yalnız kapasitesi yetersiz olan örneğe yazılır. |
| Full64 diagnostic GET_REG, nonzero-offset RAM, mixed RAM/REG telemetry | [Üç ek uygulanabilirlik dalı](../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) birbirinden bağımsız uygulanır. Full64 için `max_get_reg_bytes >= 64` ve etkin diagnostic base'inden başlayan, hole içermeyen ve tam cell sınırlarında biten 64-byte span birlikte gerekir. Tavan yetersizse kayıt Sınır alanında `max_get_reg_bytes`, Gereksinim alanında asgari 64 byte ve Model alanında etkin tavan değerini içerir. Yerleşim sağlanmazsa kapasite yeterli olsa da kart ve bütün ilgili tekrarlar korunur; request ve response hex'i birlikte verilmez. Bu durumda Sınır alanı Full64 diagnostic yerleşim önkoşulunun adını, Gereksinim alanı gerekli span niteliğini, Model alanı etkin diagnostic base, stride, size ve üye sayısının tamamını içerir. Diagnostic yerleşim koşulu diğer iki dala uygulanmaz. Küçültülmüş bir varyant verilmez. |
| Tek 64-byte descriptor yazma | [Tek yazma kuralı](../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) uygulanır. `max_set_reg_bytes < 64` ise kart korunur ve hex yerine uygulanamazlık kaydı yazılır (Sınır: `max_set_reg_bytes`, Gereksinim: 64 byte). Etkin descriptor yerleşimi [yerleşim önkoşulunu](telemetry_interface_spec.md#profil-değiştirme-prosedürü) sağlamıyorsa, kapasite yeterli olsa da kart korunur ve hex yerine uygulanamazlık kaydı yazılır; kayıt yerleşim önkoşulunun adını, hole içermeyen tek 64 byte'lık span gereğini ve etkin descriptor base, stride ve size değerlerini içerir. `max_set_reg_bytes >= 64` ve yerleşim bu önkoşulu sağlıyorsa legal bir tam yazma örneği zorunludur. Küçültülmüş bir varyant verilmez. GET tavanı bu örnek için ek koşul değildir. |
| Bağlı tam kurulum ve active readback | `max_set_reg_bytes >= 64` ve `max_get_reg_bytes >= 64` birlikte gerekir. Etkin descriptor yerleşimi de [yerleşim önkoşulunu](telemetry_interface_spec.md#profil-değiştirme-prosedürü) sağlamalıdır. [Profil kurma ve active readback prosedürü](telemetry_interface_spec.md#profil-değiştirme-prosedürü) uygulanır. Tek yazma örneğinin uygulanabilir olması, tam kurulumun başarılı olacağı anlamına gelmez. |

## Çıktı ve yayın kuralları

Word kapağındaki tarih üretim anından alınmalıdır. Nihai `.docx` ve `.xlsx` dosyaları için Markdown ara artifact'i gerekmez.

Kurallara uygun bir uygulanamazlık kaydı, ilgili zorunlu örnek içeriğini karşılar. Bu kayıt placeholder sayılmaz ve tek başına production ICD'nin DEMO olarak işaretlenmesini gerektirmez. Diğer minimum, maksimum ve geçersiz örnek yükümlülükleri bu durumda da geçerlidir.

Örnek alanlarından birinde placeholder varsa belge DEMO olarak işaretlenmelidir.

## Üretim kontrolleri ve kabul ölçütleri

Tablolar numeric modelle tutarlı olmalıdır. Dört servis maksimum değerinin bulunması tek başına kabul için yeterli değildir.

Seçilen her Word ve Excel ICD yeniden açılarak bağımsız olarak denetlenmelidir. Legal bir küçük veya dar profil, kurallara uygun uygulanamazlık kayıtları içerdiği için reddedilmez. Üç ek örnek dalı [kart kurallarına](#işlem-kartları-ve-örnekler) göre denetlenmelidir. Full64 için kapasite ve diagnostic yerleşim koşulları birlikte aranmalıdır. Koşullardan biri sağlanmıyorsa request ve response hex'i birlikte bulunmamalı ve uygulanamazlık kaydı doğru olmalıdır. Yerleşim başarısızlığında kaydın koşul adını, span gereğini ve etkin diagnostic base, stride, size ve üye sayısını içerdiği açıkça denetlenmelidir. İki koşul da sağlanıyorsa frame'in legal olduğu, uzunluğu ve CRC'si doğrulanmalıdır. Diğer iki dal kendi bağımsız uygulanabilirlik koşullarıyla denetlenmelidir. Tek descriptor yazması dalında aynı denetim hem kapasite hem de [yerleşim önkoşulu](telemetry_interface_spec.md#profil-değiştirme-prosedürü) için uygulanır: ikisinden biri sağlanmıyorsa hex frame bulunmamalı ve uygulanamazlık kaydı sağlanmayan koşulu adlandırmalı, ikisi de sağlanıyorsa frame'in legal olduğu, uzunluğu ve CRC'si doğrulanmalıdır.

| Üretim kontrolü | Ölçüt |
|---|---|
| No-burst trafik ve GET_REG garanti kapsamı anlatımı | Yeniden açılan her seçili Word ve Excel çıktısının kullanım içeriği ve bütün ilgili tekrarları, [zorunlu kullanım içeriğiyle](#kullanıcı-görevleri-ve-zorunlu-içerik) karşılaştırılmalıdır. Üç zorunlu trafik kuralı ile ayrı GET_REG garanti notunun bağımsız açık metinle bulunduğu doğrulanmalıdır. WINDOWED GET_REG desteği, sayılan host servis hedefinin kapsamı dışında kalması ve bulunduğu window'da hedefin koşullu olması birlikte aranmalıdır. Eksik içerik, WINDOWED GET_REG'i profil ihlali sayan veya yasaklayan metin, dördüncü zorunlu trafik kuralı ya da koşulsuz hedef garantisi [generator'ın mevcut yeniden açma ve rename kapısında](../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri) fail olmalı ve yayımlanmamalıdır. |
| Bağımsız UNCERTAIN toparlanma anlatımı | Word timeout bölümü, Excel KULLANIM sheet'i ve bütün ilgili tekrarlar [ortak açıklama şablonuyla](../01_GENERATOR/communication_artifact_generator.md#icd-üretimi) tutarlı olmalıdır. İki koşul ayrı ayrı açıklanmalıdır: (1) timeout veya UNCERTAIN durumundan sonra ortak reset'in FPGA'daki kuyruğa alınmış işlemleri ve sahiplik borçlarını kapatması (borç: gerçek handshake'i veya bitiş olayı gelene kadar açık kalan kapatma yükümlülüğü); (2) host ve bridge'de kalan eski tam veya kısmi veri ile decoder'ın aday paket başlığı (candidate header) ve eşleştirme kalıntılarının, gecikmeli alım dahil, yeni işlemlere taşınmasını dışlayan sınır. Bu iki koşul tamamlanmadan yeni GET, yeni pending istek ve yanıt eşleştirmesi başlatılmamalıdır. Ayrıca WINDOWED modundaki GET_RAM duplicate nedenli reddin geçerli yanıt üretmediği ve host bu reddi timeout veya kayıptan ayırt edemediği için durumun UNCERTAIN sayıldığı açık metinle bulunmalıdır. CRC ve tuple bakımından geçerli eski bir yanıt yeni isteğe ait olmayabilir ve bu doğrulamalar bunu ayırt edemez. Yalnız CRC, reset, pending temizliği veya flush ifadesi yeterli değildir. Eksik veya çelişkili içerik [generator'ın mevcut içerik ve yayın kapısında](../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri) fail olur ve yayımlanmaz. Bu kontrol, canlı host ve bridge entegrasyonunun doğrulaması değildir. |
| Dört örneğin kapasiteye göre yayını | [Dört kapasite dalı](#işlem-kartları-ve-örnekler), hex örnekleri ve uygulanamazlık kayıtları bağımsız olarak doğrulanmalıdır. [Generator sınır ve asimetri matrisi](../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri) uygulanmalıdır. |
| Üç ek örneğin uygulanabilirliğe göre yayını | [Üç ek dalın kart ve kayıt kuralları](#işlem-kartları-ve-örnekler) bağımsız olarak doğrulanmalıdır. [Generator ek örnek sınır matrisi ve Full64 kapasite/yerleşim matrisi](../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri), her seçili Word ve Excel çıktısının bütün ilgili tekrarlarına mevcut yeniden açma ve rename kapısında uygulanmalıdır. Legal uygulanamazlık kaydı profil reddi değildir. |
| Tek 64-byte descriptor yazmasının yayını | [Tek yazma koşulları](#işlem-kartları-ve-örnekler), korunması gereken kart ve blok ile uygulanamazlık kaydı doğrulanmalıdır. [Generator descriptor sınır ve asimetri matrisi](../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri) uygulanmalıdır. Bu kontrol tam kurulum ve readback kontrolünden ayrıdır ve seçilen çıktının mevcut yeniden açma ve rename kapısına dahildir. |
| 64-byte descriptor kurulum ve readback anlatımı ve örneği | [Birlikte gereken kapasite önkoşulları](#işlem-kartları-ve-örnekler) gerçek model limitleriyle tutarlı olmalıdır. Etkin descriptor yerleşiminin hole içermeyen tek 64 byte'lık span olması önkoşulu da aynı modelden aktarılmalıdır. Bütün ilgili tekrarlar üç kuralı aktarmalıdır: MODE register'ı FREE (1) değerindeyken telemetry periyodunun fazı korunur; izin verilen mode geçişinin gözlenmesinden sonraki ilk fırsat kullanılır; gözlemle aynı clock kenarındaki ve daha önceki fırsatlar kullanılmaz. SET gönderimi, fırsatın başlangıcı veya ilk frame'in belirli bir anda teslim edileceğinin garantisi sayılmamalıdır. [Generator içerik denetimi](../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri) mevcut yayın kapısında uygulanır; bu denetim RTL zamanlama doğrulaması değildir. |
| Descriptor toplam sınırı `max_telemetry_payload_bytes` | Yeniden açılan ICD çıktısında bulunmalı ve normalized modeldeki değere eşit olmalıdır. |
