# Word ICD — Yayın şablonu sözleşmesi

Word çıktısı (`.docx`), kullanıcının haberleşme kılavuzu ve ICD'sidir: kullanıcı yalnız bu belgeyle, Excel çalışma kitabını veya RTL belgelerini okumadan paket üretebilmeli ve gelen paketleri çözebilmelidir.

## İçerik kaynakları ve üretim sınırları

- İçerik yalnız paketin aynı revizyondaki belgelerinden alınır; kaynak kod veya eski raporlar kullanılmaz.
- Normatif RAM ve REG maksimumları ile telemetry payload maksimumu aynı normalized modelden alınır. Açıklama metinlerinde bu değerler elle çoğaltılmaz.

## Kullanıcı görevleri ve zorunlu içerik

| İçerik | Zorunlu koşul |
|---|---|
| 64 byte'lık kurulum ve tam aktif geri okuma | `max_set_reg_bytes >= 64` ve `max_get_reg_bytes >= 64` koşulları birlikte sağlanmalıdır. İki koşul komutlar tablosunda, telemetry profil kurma bölümünde, timeout ve uyumluluk sınırlamalarında ve tam hex örneklerinde açık ve tutarlı yazılmalıdır. Etkin descriptor yerleşiminin hole içermeyen tek 64 byte'lık span olması önkoşulu ([telemetry prosedürünün 4. adımı](../telemetry_interface_spec.md#profil-değiştirme-prosedürü)) bu iki koşulla birlikte aynı dört yerde açık ve tutarlı yazılır; değeri ve uygulanabilirliği normalized modelden gelir. Yalnız komut maksimumları tablosuna yönlendirmek yeterli değildir. |
| No-burst trafik ve GET_REG garanti kapsamı | Mevcut trafik ve uyumluluk kullanım içeriği, [paket kullanım sözleşmesindeki](../packet_and_command_spec.md#işlem-akışları-ve-kullanım-prosedürleri) üç zorunlu kuralı bağımsız açık metinle vermelidir: aynı SET sınıfının iki gönderiminin başlangıçları arasında en az 10 ms; aralık kuralı sınıf başına uygulanır: farklı SET sınıfları arasında aralık şartı yoktur ve aynı 10 ms'lik başlangıç aralığında SET_RAM ve SET_REG'den birer işlem gönderilebilir; sınıf başına en çok bir bekleyen GET. Ayrı garanti notu, WINDOWED modundaki (MODE register'ı 0) GET_REG'in mevcut işlem sırası ve kabul koşullarıyla desteklendiğini, sayılan SET_REG/SET_RAM/GET_RAM host servis hedefinin kapsamı dışında kaldığını ve GET_REG bulunan window'da (WINDOWED'da her uygun telemetry periyodu olayıyla başlayan 10 ms'lik aralık) bu hedefin garanti edilmeyip koşullu olduğunu açıklamalıdır. İlgili işlem kartı tekrarları aynı anlamı taşımalıdır. |
| Profil kurma ve aktif geri okuma | [Telemetry prosedürüne](../telemetry_interface_spec.md#profil-değiştirme-prosedürü) uyar. |
| Ürüne özgü uygulama anlamı | Ürüne özgü anlam yoksa bu durum yayın kimliğinde belirtilir. Örnek değer gerçek bir double değeri gibi sunulmaz. |

## Belge, bölüm ve sheet düzeni

Bölüm sırası:

1. Başlama: bağlantı ayarları ve ilk PROTOCOL_VERSION okuması.
2. Ortak frame ve byte sırası.
3. Komut, response, payload ve `LENGTH` tablosu.
4. CRC algoritması ve kapsamı.
5. RAM işlemleri ve ortak alias ve region tabloları.
6. Register kataloğu: field'lar, enum değerleri ve yan etkiler.
7. Telemetry profil kurma ve payload çözme.
8. Diagnostic okuma işlemleri.
9. Timeout, trafik ve yeniden deneme (retry) ile uyumluluk sınırlamaları.
10. Tam hex örnekleri: geçerli ve geçersiz vakalar.
11. Yayın kimliği, değişiklik notu ve ürün payload veri sözlüğünün durumu.

Emitter değişiklik notunu METADATA ve normalized model alanlarından, sabit biçimli bir yayın özeti olarak türetir. Serbest metin ve kapak tarihi bu nota girmez. Yayın özetinin alanları: `map_revision`, `profile_name`, `protocol_version`, `config_hash`, `generator_version`.

| İçerik | Kural |
|---|---|
| Timeout, trafik ve retry ile uyumluluk sınırlamalarındaki UNCERTAIN anlatımı | Her DOCX [ortak açıklama şablonuna](../../01_GENERATOR/communication_artifact_generator.md#icd-üretimi) uyar. İki konu ayrı ve açık anlatılır: (1) ortak reset, FPGA'daki kuyruktaki transaction'ları ve sahiplik borçlarını (sonucu henüz gelmemiş işlemlerin kapatma yükümlülükleri) kapatır; (2) host veya bridge'de kalan eski byte'ların, tam veya kısmi yanıtların ve decoder'ın aday paket başlığı (candidate) ve eşleştirme kalıntılarının yeni işlemlere taşınması dışlanır. Bu dışlama gecikmeli gelen eski veriyi de kapsar. Ayrıca WINDOWED modundaki GET_RAM duplicate nedenli reddin geçerli yanıt üretmediği ve host bu reddi timeout veya kayıptan ayırt edemediği için durumun UNCERTAIN sayıldığı açık anlatılır. Ortak reset tamamlanıp dışlama sınırı sağlanmadan yeni GET, yeni pending ve yanıt eşleştirme açılmaz, çünkü CRC ve tuple doğrulaması ile tek pending kuralı bir yanıtın reset öncesine ait olduğunu ayırt edemez. Yalnız başka bir belgeye bağlantı vermek yeterli değildir. |
| Başlama bölümündeki ilk PROTOCOL_VERSION GET | Normalized modelde `max_get_reg_bytes >= 4` ise request ve response örneği verilir; asgari kapasite 4 byte'tır. Kapasite yetersizse [işlem kartlarının uygulanamazlık kuralı](#işlem-kartları-ve-örnekler) ve [örnek kapasite tablosunun](../../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) ilgili dalı uygulanır. |
| SET_RAM, GET_RAM, SET_REG ve GET_REG service maksimumları | Komutlar tablosuna konur. RAM'e özgü olmadıkları için RAM tablolarına eklenmez. |
| `max_telemetry_payload_bytes` | Descriptor'ların toplam payload sınırı olarak verilir. |

İçerik tablosu otomatik üretilmeli veya güncellenebilir olmalıdır. Başlıklar gerçek Word heading stillerini kullanmalıdır.

## Sayfa, tipografi ve görünüm

| Öğe | Kural |
|---|---|
| Sayfa | A4 dikey; sol ve sağ kenar boşluğu 20 mm, üst ve alt 18 mm |
| Normal metin | Aptos veya Calibri 11 pt; satır aralığı 1.10; paragraf sonrası 6 pt |
| H1 / H2 / H3 | 18 pt koyu / 14 pt / 11 pt kalın |
| Hex ve kod | Consolas 9.5 pt; büyük paket örnekleri satır başına 16 byte olacak şekilde bölünür ve metin alanının dışına taşmaz |
| Ana renk / ikincil renk | Koyu lacivert #17324D / mavi #DCE6F1 |
| Uyarı arka planı | #FFF2CC |
| Kapak alt başlığı | `Host–FPGA Haberleşme Arayüzü` |
| Kapak alanları | Doküman adı, protocol_version, map_revision, profile_name, tarih, config_hash kısa gösterimi, üretim veya demo durumu |
| Kapak tarihi | Üretim anından alınır ve yayın girdisi değildir. config_hash'e ve JSON metadata'ya girmez; mantıksal içerik karşılaştırmasının dışındadır. |
| Son metadata alanı | Tam hash |
| Footer | `Profil • Revizyon • Sayfa X / Y` |

Renk tek başına anlam taşımaz.

## Tablolar ve veri gösterimi

| Tablo | Kolonlar ve yerleşim |
|---|---|
| RAM region | name, ASCII, hex |
| RAM alias | name, ASCII, hex, word_count, bytes |
| RAM telemetry | region, alias, source_base |
| REG özet | name, offset, size, access, reset_hex |
| REG field | name, bits, meaning/values; ilgili register'ın altında |
| REG telemetry | name, allowed, source |

- RAM tabloları küçük tutulur.
- Tablo başlık satırı lacivert dolgulu, beyaz ve kalın yazılır ve her sayfada tekrarlanır. Veri satırlarında dönüşümlü çok açık gri kullanılabilir.
- Satırlar sayfalar arasında bölünmez.
- Tabloyu aşırı genişleten register açıklamaları tablonun altındaki davranış paragrafına alınır.
- 64-bit reset ve mask değerleri tam 16 hex digit ile yazılır. Bilimsel gösterim kullanılmaz.

## İşlem kartları ve örnekler

GET ve SET örnekleri aynı görsel kartı kullanır. Uygulanabilir bir örnekte kart öğeleri şu sırayla verilir:

1. Amaç.
2. Kullanıcı seçimleri.
3. Byte alan tablosu.
4. CRC dahil tam request hex'i.
5. Beklenen response veya etki.
6. Uyarı.

Aşağıdaki uygulanabilirlik kuralları, örneğin belgede geçtiği her yerde geçerlidir.

| Örnek | Uygulanabilirlik kuralı |
|---|---|
| SET_RAM, GET_RAM request ve response, MODE SET ve PROTOCOL_VERSION GET request ve response | [Örnek kapasite tablosundaki dört dal](../../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) uygulanır. |
| Full64 diagnostic GET_REG, sıfırdan farklı offset'li RAM ve karışık RAM/REG telemetry | Aynı tablodaki [üç ek uygulanabilirlik dalı](../../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) uygulanır. Koşul sağlanmazsa küçültülmüş bir varyant gösterilmez. |
| Tek 64 byte'lık descriptor tablosu yazması | [Tek yazma kuralı](../../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) uygulanır. Gerekli tavan `max_set_reg_bytes`'tır ve asgari değeri 64 byte'tır; GET tavanı ek koşul değildir. Küçültülmüş varyant gösterilmez. Kart başarılı bir tam kurulum vaat etmez. |
| Bağlı tam kurulum ve aktif geri okuma | İki kapasite koşulu, [etkin descriptor yerleşim önkoşulu](../telemetry_interface_spec.md#profil-değiştirme-prosedürü) ve telemetry prosedürü ([zorunlu içerik](#kullanıcı-görevleri-ve-zorunlu-içerik)) birlikte uygulanır. Daha dar bir profilde aynı örnek başarılı tam kurulum olarak sunulmaz. |

| Koşul veya kart öğesi | Kural |
|---|---|
| Tavan yetersiz veya uygulanabilirlik koşulu sağlanmıyor | Kart korunur. Hex yerine açık bir `bu profilde uygulanamaz` kaydı konur; kayıt işlem adını, tavan veya koşul adını, gerekli asgari değeri ve normalized modeldeki etkin değeri içerir. GET örneğinde request hex'i de response hex'i de verilmez. |
| Uygulanabilir örnek | CRC dahil, protokole uygun (legal) tam paket byte'ları verilir. |
| SET cevabı | `Cevap: Yok (ACK üretilmez)` |
| Not kutusu | `SET'in gönderilmesi etkinleştiğinin onayı değildir` |
| İç adlar | `DESC_COMMIT_ALLOWED` gibi iç sinyal ve FSM adları kullanıcı kartına eklenmez. |
| MODE kartının beklenen etkisi, kullanım ve bağlı kurulum ile geri okuma anlatımı | [MODE davranışına](../register_interface_spec.md#mode) ve [telemetry prosedürüne](../telemetry_interface_spec.md#profil-değiştirme-prosedürü) uyar. Kullanıcı diliyle iki kural aktarılır: FREE modu (MODE register'ının 1 değeri) boyunca telemetry periyodunun fazı korunur ve izinli mod geçişi gözlendikten sonraki ilk uygun fırsat kullanılır. Aynı clock kenarındaki veya önceki bir fırsatın kullanılacağı, anında frame gönderileceği ya da SET gönderiminden sonra sabit bir bekleme veya teslim süresi olacağı yönünde garanti verilmez. |
| SET_RAM kartının beklenen etkisi ve GET_RAM geri okuma anlatımı | [RAM işlem kuralına](../ram_interface_spec.md#get_ram-ve-set_ram-işlemleri) uyar. Kullanıcı diliyle aktarılır: geri okunan veri yalnız SET uygulanmış ve hedef byte aralığı GET okumasına kadar yeniden yazılmamışsa yazılanla eşleşir; RAM erişimlerinin algoritmayla çakışmaması iki işlem arasında içeriği dondurmaz. Sabit bekleme süresi, algoritmanın yazmadığı alias listesi veya FREE moduna dayalı eşleşme garantisi verilmez. |

## Çıktı ve yayın kuralları

Kullanıcı bir kurum şablonu verirse içerik ve alan sözleşmesi korunarak yalnız stil bu şablona uyarlanır. Tablo değerleri elle yeniden yazılmaz.

## Üretim kontrolleri ve kabul ölçütleri

Program kontrolleri mevcut yeniden açma/rename kapısında çalışır: bir kontrol başarısız olursa kapı fail olur ve çıktı yayımlanmaz. DOCX'in açılabilmesi tek başına yeterli değildir.

| Kontrol | Ölçüt |
|---|---|
| No-burst trafik ve GET_REG garanti kapsamı içeriği | Yeniden açılan her seçili DOCX'in mevcut trafik ve uyumluluk kullanım içeriği ile ilgili bütün işlem kartı tekrarları, [zorunlu kullanım içeriğine](#kullanıcı-görevleri-ve-zorunlu-içerik), [ortak generator şablonuna](../../01_GENERATOR/communication_artifact_generator.md#icd-üretimi) ve [paket kullanım sözleşmesine](../packet_and_command_spec.md#işlem-akışları-ve-kullanım-prosedürleri) göre karşılaştırılır. Üç zorunlu trafik kuralı, ayrı GET_REG garanti notu, WINDOWED GET_REG desteği ve bulunduğu window'da sayılan host hedefinin koşullu olması birlikte aranır. Eksik, GET_REG'i yasaklayan veya dördüncü zorunlu trafik kuralı yapan ya da koşulsuz hedef garantisi veren içerik [mevcut program kapısında](../../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri) fail olur. |
| UNCERTAIN toparlanma içeriği | Yeniden açılan her seçili DOCX'in timeout bölümü ve ilgili bütün tekrarları, [UNCERTAIN anlatımı kuralına](#belge-bölüm-ve-sheet-düzeni) göre denetlenir. CRC ve tuple açısından geçerli eski bir yanıtın yeni GET'e bağlanmasını dışlayan önkoşul eksikse veya yalnız reset, pending temizliği ya da flush yeterli sayılıyorsa kapı fail olur. Bu kontrol canlı host veya bridge entegrasyon kanıtının ya da görsel insan incelemesinin yerine geçmez. |
| Dört örnek dalının program kontrolü | SET_RAM, GET_RAM request ve response, MODE SET ve PROTOCOL_VERSION GET request ve response dalları [işlem kartları kurallarına](#işlem-kartları-ve-örnekler) göre birbirinden bağımsız denetlenir; başlama bölümündeki version örneği ve ilgili bütün tekrarlar kapsanır. Tavan yetersizse hex'in bulunmadığı ve uygulanamazlık kaydının eksiksiz olduğu doğrulanır; GET request ve response birlikte denetlenir. Tavan yeterliyse gerçek profile uygun legal tam örnek, alanlar ve byte index'leri, uzunluk ve CRC doğrulanır. |
| Üç ek uygulanabilirlik dalının program kontrolü | Full64 diagnostic GET_REG, sıfırdan farklı offset'li RAM ve karışık RAM/REG telemetry dalları ilgili bütün tekrarlarda bağımsız denetlenir. Yetersiz dalda hex'in bulunmadığı ve [uygulanamazlık kaydının](#işlem-kartları-ve-örnekler) eksiksiz olduğu doğrulanır. Yeterli dalda legal örnek, uzunluk ve CRC doğrulanır. |
| Örnek kontrollerinin yayın kapısı | Dört dal ve üç ek dal için [generator sınır ve asimetri matrisi](../../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri) uygulanır. Legal dar bir profil, örneklerin uygulanamaz olması nedeniyle reddedilmez. |
| Tek 64 byte'lık descriptor yazmasının yayın kontrolü | İlgili bütün tekrarlarda [tek yazma kuralı](../../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) bağımsız denetlenir. `max_set_reg_bytes < 64` iken kartın korunduğu, hex'in bulunmadığı ve uygulanamazlık kaydında işlem adı, `max_set_reg_bytes` tavan adı, asgari 64 byte ve normalized modeldeki etkin değerin bulunduğu doğrulanır. Etkin descriptor yerleşimi [yerleşim önkoşulunu](../telemetry_interface_spec.md#profil-değiştirme-prosedürü) sağlamıyorsa, kapasite yeterli olsa da kartın korunduğu, hex'in bulunmadığı ve uygulanamazlık kaydında yerleşim önkoşulunun adı, hole içermeyen tek 64 byte'lık span gereği ile etkin descriptor base, stride ve size değerlerinin bulunduğu doğrulanır. `max_set_reg_bytes >= 64` ve yerleşim bu önkoşulu sağlarken legal tam örnek, alanlar ve byte index'leri, uzunluk ve CRC doğrulanır. Bitişik olmayan bir yerleşim (örneğin `count=8`, `size=8`, `stride=16`) yeterli `max_set_reg_bytes` ile de sınanır. [Generator descriptor sınır ve asimetri matrisi](../../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri) uygulanır. Tek yazma ile bağlı tam kurulum ve geri okuma ayrı değerlendirilir. Legal dar bir profil uygulanamazlık nedeniyle reddedilmez. |
| Model ve kapasite program kontrolü | Dört service maksimumu ve `max_telemetry_payload_bytes` normalized modeldeki değerlere eşit olmalıdır. Kullanım ve bağlı 64 byte'lık tam kurulum ve geri okuma metninin iki kapasite koşulunu ve etkin descriptor yerleşiminin hole içermeyen tek 64 byte'lık span olması önkoşulunu birlikte aktardığı, tek yazmanın yayın koşulundan ayrı denetlenir. SET/GET REG çiftlerinden 64/64 ve DEMO 512/512 kapasite önkoşulunu sağlamalı; statik olarak legal 32/64 ve 64/32 çiftleri sağlamamalıdır. |
| MODE içerik kontrolü | MODE kartının beklenen etkisi ile kullanım ve bağlı kurulum ve geri okuma metninin bütün tekrarları [işlem kartlarındaki MODE kuralıyla](#işlem-kartları-ve-örnekler) karşılaştırılır. [Generator içerik denetimi](../../01_GENERATOR/communication_artifact_generator.md#yerel-kontroller-ve-kabul-ölçütleri) yeniden açma/rename kapısında uygulanır. |
| Önerilen insan kontrolü | Yayımlanmış DOCX'te başlıklar sayfa sonunda yetim kalmamalı, tablo kolonları okunabilir, hex değerleri ve Türkçe karakterler eksiksiz, sayfa boşlukları makul olmalı ve kod satırları taşmamalıdır. |

Görsel kontrol program dışında yapılır ve programın exit/rename kapısına dahil değildir, çünkü XML'in başarıyla yazılması sayfa yerleşiminin doğru olduğunu tek başına kanıtlamaz.
