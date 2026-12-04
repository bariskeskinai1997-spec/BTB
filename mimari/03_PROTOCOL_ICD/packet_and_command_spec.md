# Paket ve komutlar — Kullanıcı arayüz sözleşmesi

Host ile FPGA, 921600 baud 8N1 UART üzerinden `HEADER` (41 42 43) ile başlayıp `CRC` ile biten binary frame'ler alışverişi yapar. Host SET_RAM ve SET_REG ile onay almadan yazar, GET_RAM ve GET_REG ile okur; FPGA istek beklemeden TELEMETRY frame'leri gönderir. Hatalı istekler yanıtsız kalır ve timeout sonrasında UNCERTAIN sayılan sınıftan garantili çıkış ortak cihaz resetidir.

## Bağlantı, adresleme ve veri biçimleri

| Özellik | Kural |
|---|---|
| Üretim profili | 921600 baud, 8 data bit, parity yok, 1 stop bit (8N1) |
| UART bit sırası | bit0 önce gönderilir |
| Çok byte'lı alanlar | Big-endian |
| Gönderim biçimi | Binary byte; `"41 42 43"` gibi yazı karakterleri frame değildir |

Elektriksel pin, voltaj ve konnektör bilgisi hedef kartın kullanıcı ekinde verilir. 3.3V, 5V veya RS232 seviyesi tahmin edilmez.

| Byte index (0 tabanlı) | Alan | Boyut | Kural |
|---|---|---:|---|
| 0..2 | `HEADER` | 3 | 41 42 43 (ASCII ABC) |
| 3 | `DIRECTION` | 1 | Host→FPGA 50; FPGA→Host 41 |
| 4 | `CMD` | 1 | Komut kataloğundaki değer |
| 5 | `REGION` | 1 | RAM için ASCII karakter; REG ve telemetry için 00 |
| 6 | `ALIAS` | 1 | RAM için ASCII karakter; REG ve telemetry için 00 |
| 7..8 | `OFFSET` | 2 | — |
| 9..10 | `LENGTH` | 2 | Hat üzerindeki ek byte'lar hariç payload veya işlem byte sayısıdır; desteklenen bütün işlemlerde pozitiftir |
| 11.. | `PAYLOAD` | Koşullu | GET isteğinde yoktur |
| Son 2 | `CRC` | 2 | Sırasıyla CRC_MSB, CRC_LSB; `HEADER` hariç, `DIRECTION`'dan `PAYLOAD` sonuna kadar hesaplanır |

Escaping, byte stuffing ve ayrı bir bitiş (tail) byte'ı yoktur. Frame uzunluğu biliniyorken payload içinde geçen 41 42 43 yeni paket başlığı sayılmaz.

## Komut, register ve kaynak katalogları

| CMD hex | İşlem | Host isteğindeki payload | `LENGTH` | FPGA çıktısı |
|---:|---|---|---|---|
| 01 | SET_RAM | Tam `LENGTH` byte | Yazılacak byte sayısı | ACK yok |
| 02 | GET_RAM | Yok | İstenen byte sayısı | Başarıda aynı CMD ile `LENGTH` byte |
| 03 | GET_REG | Yok | İstenen byte sayısı | Başarıda aynı CMD ile `LENGTH` byte |
| 04 | SET_REG | Tam `LENGTH` byte | Yazılacak byte sayısı | ACK yok |
| 05 | TELEMETRY | Host isteği yok | FPGA payload byte sayısı | Yalnız FPGA→Host |

GET isteği 13 byte'tır. SET isteği, başarılı GET yanıtı ve telemetry frame'i toplam 13+`LENGTH` byte'tır. Descriptor tanımlı değilse FPGA sıfır uzunluklu telemetry üretmez.

## Geçerlilik kuralları ve işlem semantiği

`write()` çağrısının tamamlanması, cihazın isteği kabul ettiğini veya register'ın etkinleştiğini göstermez. Host bunu doğrulaması gerektiğinde normal GET ile geri okuma yapar. Host, read-clear veya komut gibi yan etkisi olan işlemleri sonuçlarını doğrulamadan yeniden göndermez.

GET_RAM duplicate suppression, MODE register'ının değerine bağlıdır: WINDOWED (0) reset varsayılanıdır, FREE (1) modunda yeni telemetry başlatılmaz.

| Mod | GET_RAM duplicate suppression |
|---|---|
| WINDOWED | Region ve alias bazında uygulanır: aynı alias için aynı epoch içindeki sonraki sorgu, `OFFSET` veya `LENGTH` farklı olsa da reddedilebilir. Epoch, cihazda resetten başlayan ve 1000000 clock (10 ms) periyotla çalışan bağımsız sayacın her periyodudur. Guard (GET_RAM_DUPLICATE_GUARD) reddettiği sorgu için eski yanıtı yeniden göndermez. Host'un 10 ms beklemesi, isteğin guard'da yeni bir epoch'a düşmesini garanti etmez. |
| FREE | Uygulanmaz. Diğer erişim kuralları ve RAM güvenlik koşulları geçerliliğini korur. |

## İşlem akışları ve kullanım prosedürleri

Host her frame'i tek, kesintisiz bir binary buffer olarak göndermeyi hedefler.

No-burst profilinde host, aynı SET sınıfının iki gönderiminin başlangıçları arasında en az 10 ms bırakır. Aralık kuralı sınıf başına uygulanır: farklı SET sınıfları arasında aralık şartı yoktur; SET_RAM ve SET_REG'den birer işlem aynı 10 ms'lik başlangıç aralığında gönderilebilir. Bu host hız sınırı, cihazın bağımsız epoch ve window sınırlarının bilinmesini gerektirmez.

No-burst profili bu sürümde hostun uyması zorunlu üç trafik kuralından oluşur: (1) aynı SET sınıfının iki gönderiminin başlangıçları arasında en az 10 ms; (2) kural (1) sınıf başına uygulanır: farklı SET sınıfları arasında aralık şartı yoktur ve aynı 10 ms'lik başlangıç aralığında SET_RAM ve SET_REG'den birer işlem gönderilebilir; (3) sınıf başına en çok bir bekleyen GET ([yanıtlar](#yanıtlar-veri-sırası-ve-tutarlılık)). Bu kuralların ötesinde bir trafik zarfı tanımlanmaz. Kurallara uyulsa da bu sürümde RX FIFO taşmazlığı ve işlem kabul sınırları garanti edilmez; sayısal timeout yayımlanmaz ([garanti sınırları](#garanti-sınırları-içerik-kaynakları-ve-yayın-koşulları)).

Garanti kapsamı notu: WINDOWED'da GET_REG desteklenir ve mevcut [Scheduler sırası](../02_RTL_MODULES/scheduler.md#windowed-sırası-ve-ssiz-skip) ile [işin Engine'e sunulmasından önce yapılan kabul denetiminin koşullarıyla](../02_RTL_MODULES/scheduler.md#dinamik-admission) işlenir. GET_REG, [sayılan host servis hedefinin](../00_GENEL_MIMARI/haberlesme_sistemi_genel_mimarisi.md#tutarlılık-ve-kapasite-sınırları) kapsamına girmez; GET_REG bulunan window'da hedef garanti edilmez, koşullu kalır. Bu not zorunlu no-burst trafik kurallarından ayrıdır.

Host, duplicate suppression'dan kaçınmak için MODE'a FREE yazabilir ve etkin modu GET ile doğrulayabilir. Bu yol, daha önce oluşmuş [UNCERTAIN](#hata-ret-timeout-ve-toparlanma) durumunu temizlemez.

## Yanıtlar, veri sırası ve tutarlılık

| Çıktı | Alan kuralları |
|---|---|
| Başarılı GET yanıtı | İstekteki `CMD`, `REGION`, `ALIAS`, `OFFSET` ve `LENGTH` geri taşınır; `DIRECTION`=41. GET_REG için `REGION`=`ALIAS`=00. |
| Telemetry | `OFFSET`=0000 |

Host bir GET'i ancak tam yanıtı aldıktan ve yanıtın `HEADER`, `DIRECTION`, `CRC` alanlarını ve beklenen `CMD`, `REGION`, `ALIAS`, `OFFSET`, `LENGTH` değerlerini doğruladıktan sonra başarılı sayar.

Transaction-ID yoktur. Host, [no-burst profilinin](#işlem-akışları-ve-kullanım-prosedürleri) zorunlu kuralı olarak aynı anda en çok 1 bekleyen GET_RAM ve 1 bekleyen GET_REG tutar. Farklı sınıfların yanıtları farklı sırada dönebilir; yanıtın hangi bekleyen sınıfa ait olduğunu `CMD` belirler. Host aynı sınıfta önceki geçerli yanıt gelmeden yeni istek göndermez.

Bu kurallar, reset öncesine ait ve aynı alan değerlerini taşıyan geçerli bir yanıtı yeni isteğin yanıtından ayıramaz; bu yüzden reset sonrası yeni GET [toparlanma önkoşuluna](#hata-ret-timeout-ve-toparlanma) bağlıdır.

## Hata, ret, timeout ve toparlanma

SET hata durumunda NACK veya ERROR_RESPONSE üretmez. CRC, format, desteklenmeyen komut, adres, cell, servis kapasitesi ve duplicate nedenli retler geçerli yanıt üretmez; cihaz ilgili diagnostic olayları tutabilir. Hat üzerinde gönderim başladıktan sonra oluşan fiziksel veya dahili bir arıza eksik frame oluşturabilir.

### Host decoder'ı

Host decoder'ı şu sırayla çalışır:

1. `HEADER`'ı bulur.
2. `DIRECTION` ve `CMD` ile payload'ın olup olmadığını çözer.
3. `LENGTH`'in profil tavanını aşmadığını kontrol eder.
4. Frame tamamlanınca `CRC`'yi doğrular.

Decoder bozuk bir `LENGTH` için sınırsız buffer ayırmaz. CRC hatasında veya frame kesildiğinde decoder aday paket başlığını (candidate header) yeniden arar. ABC payload içinde de bulunabildiği için yanlış kilitlenme olasılığı CRC ile ele alınır; ABC tek başına güvenilir bir yeniden eşzamanlama kanıtı değildir.

### Timeout

Fiziksel timeout, isteğin son CRC_LSB byte'ının stop biti tamamlandığı andan tam yanıtın son stop biti tamamlandığı ana kadar ölçülür. PC API'si fiziksel gönderim anını sunmuyorsa GUI'nin gönderimi başlattığı zaman yerel bir gözlemdir; OS ve USB buffering ile alım işleme payı ayrıca değerlendirilir. `write()` çağrısının dönmesi fiziksel gönderimin bittiği an olarak kabul edilemez.

Timeout sonrasında:

- Eski istek FPGA'dan silinmez; sınıf UNCERTAIN sayılır.
- Host yalnız bekleyen istek bayrağını sıfırlayarak yeni istek başlatmaz.
- Yerel buffer'ın boşaltılması veya portun kapatılıp açılması, FPGA'da kuyrukta bekleyen işlemleri iptal etmez.
- Güvenilir yeniden başlangıç için ya mevcut borçların (sunulmuş veya kabul edilmiş işlerin, gerçek kapanış olayı gelene kadar açık kalan kapatma yükümlülüklerinin) bittiği kanıtlanmış bir sınır ya da ortak cihaz reseti gerekir.
  - Kanıtlanmış sınır, FPGA içindeki borçların gerçek kapanış olaylarıyla kapandığının kanıtıdır ([borç tanımı](../00_GENEL_MIMARI/veri_akisi_ve_modul_iliskileri.md#modüller-arası-aktarımlar-ve-borcun-kapanması)). Bu sürümde resetsiz kanıtlı sınır kriteri tanımlanmamıştır; garantili çıkış ortak cihaz resetidir. FPGA içi borç kapanışı da, ortak reset gibi, host ve bridge tamponlarının ve decoder bağlamının temizlendiğini kanıtlamaz; [Reset ve toparlanma önkoşulundaki](#reset-ve-toparlanma-önkoşulu) 2. koşulun eski yanıt dışlama sınırı ayrıca gerekir.
  - Ortak reset FPGA içi sahiplikleri temizler; host ve bridge tamponlarının ile decoder bağlamının temizlendiğini kanıtlamaz ([Reset ve toparlanma önkoşulu](#reset-ve-toparlanma-önkoşulu)).
  - CRC doğrulaması, yanıt alanlarının (`CMD`, `REGION`, `ALIAS`, `OFFSET`, `LENGTH`) istekle eşleştirilmesi ve sınıf başına tek bekleyen GET kuralı, eski geçerli yanıtı yeni isteğin yanıtından ayıramaz ([Yanıtlar, veri sırası ve tutarlılık](#yanıtlar-veri-sırası-ve-tutarlılık)).
  - Yerel timeout, servis üst sınırları ve alıcı watchdog'u eski yanıt dışlama sınırının kanıtı değildir ([Garanti sınırları](#garanti-sınırları-içerik-kaynakları-ve-yayın-koşulları)).
- Toparlanma için yeni bir hat komutu tanımlanmaz.

Host, WINDOWED modundaki [alias bazlı duplicate suppression](#geçerlilik-kuralları-ve-işlem-semantiği) reddini timeout veya kayıptan ayırt edemez; bu durumda da sınıf UNCERTAIN sayılır ve resetsiz kanıtlı sınır kriteri tanımlanmadığından garantili çıkış ortak cihaz resetidir.

### Reset ve toparlanma önkoşulu

| Alan veya işlem | Toparlanma ve reset kuralı |
|---|---|
| ERROR_STATUS bit3 | Resetsiz toparlanma sınırı sayılmaz. |
| [READ_CLEAR](register_interface_spec.md#okunduğunda-temizleme) | Resetsiz toparlanma sınırı veya host'a teslim onayı (ACK) değildir. |
| MODE | Bütün desteklenen profillerde ortak resette WINDOWED'e döner. |
| Descriptor tablosu | Bütün desteklenen profillerde ortak resette tüm bitleri 0 olur; bütün descriptor'lar disabled başlar. |
| FPGA'da kuyrukta bekleyen işlemler ve sahiplik borçları | Ortak cihaz resetiyle kapanır. |
| Host ve bridge alım yolu, host decoder'ı ve eşleştirme bağlamı | FPGA reseti, daha önce dışarı çıkmış yanıtların bu yoldan dışlandığını kendiliğinden kanıtlamaz. |

Ortak reset sonrasında yeni GET, yeni bekleyen istek ve yanıt eşleştirme için iki koşul birlikte sağlanmalıdır:

1. Ortak cihaz reseti tamamlanmalıdır.
2. Reset öncesine ait byte'ların, tam veya kısmi frame'lerin ve decoder'ın aday başlık ve eşleştirme bağlamının yeni işlemlere taşınmasını önleyen bir host ve bridge entegrasyon sınırı sağlanmalıdır. Bu sınır, gecikmeyle ulaşabilecek eski veriyi de kapsamalıdır.

## Garanti sınırları, içerik kaynakları ve yayın koşulları

No-burst profilinin [üç zorunlu trafik kuralı](#işlem-akışları-ve-kullanım-prosedürleri) (SET hız sınırı ve GET için sınıf başına tek bekleyen istek sınırı dahil), tek başına FIFO'nun taşmayacağını veya her büyüklükteki işlemin 10 ms içinde biteceğini garanti etmez. GET_REG için aynı kullanım bölümündeki ayrı garanti kapsamı notu geçerlidir.

Bu sürümde sayısal timeout değeri yayımlanmaz; RX FIFO taşmazlığı ve işlem kabul sınırları garanti edilmez. Kullanıcının yerel timeout değeri koşulsuz bir SLA değildir.

Yerel timeout, servis üst sınırları veya alıcı watchdog'u, [toparlanma önkoşulundaki](#hata-ret-timeout-ve-toparlanma) eski yanıt dışlama sınırının kanıtı değildir.

Alıcının seçilebilir clock'larla sayan dahili watchdog değeri, fiziksel hatta mutlak bir boşluk süresi (idle gap) garantisi değildir. Gerçek en büyük host boşluğu, board ve bridge entegrasyonunun kendi profiliyle ölçtüğü bir dış sınırdır; generator girdisi veya ICD'de yayımlanan sayısal bir değer değildir.
