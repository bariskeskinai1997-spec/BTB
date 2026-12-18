# VHDL Kod Yazım Standardı ve Tasarım Rehberi

- **Sürüm:** v1.9
- **Tarih:** 22.11.2026
- **Hazırlayan:** Barış KESKİN
- **Kural kimliği biçimi:** `VHDL-<GRUP>-<NNN>`; kimlikler kalıcıdır, kaldırılan kuralın kimliği yeniden kullanılmaz.

> Bu doküman, VHDL ile üretilen sentezlenebilir RTL, paket ve testbench kodları için bağlayıcı yazım ve tasarım kurallarını tanımlar. REALIZA bu dokümanı VHDL için varsayılan kod yazım standardı olarak kullanır (REALIZA.md 10.5).

## Doküman Kontrol Bilgileri

| Sürüm | Tarih | Açıklama |
|---|---|---|
| 0.1 | Önceki çalışma | İlk VHDL coding rules taslağı; temel isimlendirme ve process/FSM kuralları. |
| 1.0 | 06.07.2026 | Nihai doküman: yeni kural grupları, detaylı açıklamalar, doğru/hatalı örnekler, kontrol listeleri ve şablonlar eklendi. |
| 1.1 | 13.07.2026 | VSCode/TerosHDL formatlayıcı uyumluluğu, RTL/pkg için standart VHDL, testbench için VHDL-2008 kullanımı ve variable kullanımının istisna haline getirilmesi eklendi. |
| 1.2 | 22.11.2026 | Markdown'a aktarıldı; her kurala denetim sınıfı eklendi; kurallar arası çelişkiler giderildi (girinti, register son ekleri, generic/constant ayrımı, başlık alanları, architecture adları, testbench sinyalleri); ölçülemeyen ifadeler kesinleştirildi; teknik olarak hatalı doğru örnekler düzeltildi (CDC-001, CDC-003, INTF-001, INTF-004, MEM-003, Ek A.1); eksik adlandırma kuralları eklendi (generate, alt program parametresi, record alanı, enum değeri, testbench sinyali, anahtar sözcük harfi, yorum dili). Ayrıntı: Ek E. |
| 1.3 | 22.11.2026 | Dosya düzeni (VHDL-ORG-001…004), doğrudan entity instance'ı (VHDL-ENT-INST-001), zorunlu yorum yerleri ve gereksinim referansları (VHDL-DOC-004…008), gereksinim başına test durumu, test durumu açıklama bloğu, makine tarafından okunabilir test çıktısı ve watchdog (VHDL-TB-007…011); Ek A şablonları bu kurallara göre yeniden yazıldı ve GHDL ile derlenip çalıştırılarak doğrulandı; yeni Ek A.5 testbench iskeleti. Ayrıntı: Ek E. |
| 1.4 | 30.11.2026 | VHDL-TB-007: testbench entity'sinde `g_TEST_ID` yanında varsayılan değerli koşum generic'lerine izin verildi (negatif elaboration, DUT generic'i değişen koşum, beklenen assertion). VHDL-TB-009: `Expected` alanındaki kaynak referansının yeri açıklandı. Ayrıntı: Ek E. |
| 1.5 | 30.11.2026 | VHDL-LIB-004: testbench'te bir test durumunun uyaran ve beklenen değer literalleri, anlamlarını test durumunun açıklama bloğu verdiği için magic number sayılmaz; paylaşılan değerler, süreler, genişlikler ve döngü sınırları adlandırılır. VHDL-TB-008: ortak sabit kontrolünün test durumu planın verdiği kontrol kimliğini taşır. |
| 1.6 | 01.12.2026 | VHDL-ORG-003: dilin zorladığı iki sıra kural dışı sayılmaz: ilk değeri aynı bildirim bölümündeki bir alt programı çağıran constant o alt programın gövdesinden sonra, sinyal okuyan impure fonksiyon okuduğu sinyallerden sonra yazılır. |
| 1.7 | 01.12.2026 | VHDL-ORG-003: ilk değeri dilin fonksiyon gövdesinden sonraya zorladığı bir constant'ı okuyan constant da o constant'tan sonra yazılır; sıra ihlali sayılmaz. |
| 1.8 | 02.12.2026 | VHDL-TB-007: `g_TEST_ID` generic'inin de varsayılan değeri vardır (`""`); testbench hiçbir generic verilmeden elaborate olur. |
| 1.9 | 03.12.2026 | VHDL-NC-GENERAL-002: kaynak belgenin küçük harfle adlandırdığı modülün (dosya adı planın kaynaktan aldığı addır) entity adı kaynaktaki yazımıyla kalır; dosya adıyla eşitlik yine aranır. |

## İçindekiler

1. Giriş
2. Kural Seviyeleri ve Dokümanın Kullanımı
3. Hızlı Uyum Matrisi
4. Genel Kod Organizasyonu ve Dosya Düzeni
5. İsimlendirme Kuralları
6. Kod Biçimi ve Okunabilirlik
7. Kütüphane, Tip ve Paket Kullanımı
8. Entity/Architecture ve Hiyerarşi Kuralları
9. Process, Reset ve Clock Kuralları
10. FSM Tasarım Kuralları
11. CDC ve Reset Domain Crossing Kuralları
12. Aritmetik, Fixed-Point ve Bit Genişliği Kuralları
13. Bellek, FIFO ve Buffer Kuralları
14. Arayüz ve Protokol Kuralları
15. Güvenlik, Güvenilirlik ve Hata Yönetimi
16. Sentez, Timing ve Kaynak Kullanımı
17. Testbench ve Doğrulama Kuralları
18. Dokümantasyon ve Kod İnceleme
- Ek A. Standart Şablonlar (RTL ve testbench)
- Ek B. Kod İnceleme Checklist
- Ek C. Terimler ve Kısaltmalar
- Ek D. Proje Repo Önerileri
- Ek E. Değişiklik listesi

## 1. Giriş

Bu doküman, VHDL ile geliştirilen FPGA/ASIC tasarımlarında ortak bir kod yazım standardı sağlamak için hazırlanmıştır. Hedef; kodun okunabilirliğini, doğrulanabilirliğini, sürdürülebilirliğini, sentez sonuçlarının öngörülebilirliğini ve ekipler arası tasarım tutarlılığını artırmaktır.

Doküman, güvenlik kritik geliştirme süreçlerinde kullanılan disiplinlere uygun olacak şekilde yazılmıştır. Ancak tek başına herhangi bir standardın resmi uyumluluk kanıtı değildir; proje gereksinimleri, doğrulama planı, araç raporları, gereksinim izlenebilirliği ve bağımsız inceleme kayıtlarıyla birlikte kullanılmalıdır.

### 1.1. Amaç

- Tüm projelerde tek tip VHDL kodlama yaklaşımı oluşturmak.
- Hatalı sentez, latch çıkarımı, eksik sensitivity list, implicit type conversion, CDC hatası, reset belirsizliği ve FSM kilitlenmesi gibi yaygın riskleri azaltmak.
- Kod inceleme ve doğrulama süreçlerini checklist tabanlı hale getirmek.
- Uzun ömürlü projelerde bakım, yeniden kullanım ve yeni ekip üyelerinin adaptasyonunu kolaylaştırmak.

### 1.2. Kapsam

- Sentezlenebilir VHDL RTL kodları.
- Testbench ve simülasyon yardımcı kodları.
- Paketler, tip tanımları, fonksiyon/prosedür kullanımı.
- Clock/reset, FSM, CDC, bellek, FIFO, valid/ready arayüzleri ve register map erişimleri.
- Kod dokümantasyonu, review, lint, timing ve doğrulama akışı.

Kurallar dizin adlarına değil kaynağın türüne bağlıdır: **sentezlenebilir kaynak** (RTL modülleri ve onların kullandığı paketler) ve **doğrulama kaynağı** (testbench, BFM, checker, scoreboard ve simülasyon yardımcı paketleri). Ek D'deki dizin yapısı bir öneridir.

## 2. Kural Seviyeleri ve Dokümanın Kullanımı

### 2.1. Seviyeler

| Seviye | Anlam | Uygulama |
|---|---|---|
| Yüksek | Sentez, timing, güvenilirlik, CDC, reset, FSM veya doğrulama açısından hata riski oluşturur ya da adlandırma düzeninin temelidir. | Zorunludur. İhlal kalan kod kabul edilmez. |
| Orta | Okunabilirlik, bakım, yeniden kullanım veya ekip standardı açısından önemlidir. | Zorunludur. İhlal kalan kod kabul edilmez. |
| Düşük | Biçimsel tutarlılık ve araç uyumluluğu açısından faydalıdır. | Uygulanır; ihlal kabulü engellemez, raporlanır. |

Bir kuralın bağlayıcılığını yalnızca seviyesi belirler. Kural metnindeki "olmalıdır" ve "kullanılmalıdır" ifadeleri aynı anlamdadır; v1.2'de "mümkünse", "tercihen" ve "mümkün olduğunca" gibi ölçülemeyen ifadeler kesin koşullara çevrilmiştir.

### 2.2. Denetim sınıfları

| Sınıf | Anlam |
|---|---|
| Otomatik | Kaynak metin üzerinde linter veya betikle, anlamsal yorum gerektirmeden denetlenir (ad öneki, harf düzeni, girinti, yasaklı yapı). |
| Araç | Derleme, elaborasyon, sentez veya formatter çıktısıyla denetlenir (latch, çoklu sürücü, dil sürümü uyumu). |
| İnceleme | Tasarım niyeti gerektirir; kod incelemesinde, Ek B checklist'i ve kural kimliğiyle kayıt altına alınarak denetlenir. |

Bir kuralda birden fazla sınıf yazıyorsa her biri kendi kısmını denetler. VHDL büyük-küçük harfe duyarsız olduğu için harf düzeni kuralları kaynak metin üzerinde denetlenir; derleyici bu kuralları denetlemez.

### 2.3. İstisna yönetimi

Yüksek veya Orta seviyeli bir kuraldan sapma, yalnızca kural kimliğini, kapsamını (dosya, öğe) ve gerekçesini içeren, yetkili kişi veya süreç tarafından verilmiş bir istisna kararıyla geçerlidir. Kararın referansı ilgili dosyanın başlığındaki `Notes` alanına yazılır. Kod yorumuna yazılmış gerekçe tek başına istisna değildir.

### 2.4. Davranış getiren kurallar

Bazı kurallar biçim değil tasarım davranışı tanımlar: FSM-003 (geçersiz durumdan hata durumuna dönüş), FSM-005 (timeout), ARITH-003 (overflow politikası), MEM-002 (read-during-write), INTF-001 ve INTF-003 (handshake ve güvenli güncelleme), SAFE-001 ve SAFE-002 (güvenli varsayılan değerler, hata bayrakları). Bu kurallar mimari ve gereksinim belgelerinin serbest bıraktığı iç gerçekleştirme alanında uygulanır. Kurala uymak dışarıdan gözlenen yeni bir davranış, port, durum veya protokol kuralı eklemeyi gerektiriyorsa tasarımcı bunu kendiliğinden eklemez; eksiklik tasarım sorusu olarak kaydedilir ve yetkili kararla çözülür. Mimari bir konuda bu standarttan farklı bir hüküm veriyorsa mimari hüküm uygulanır ve ilgili kural için istisna kararı istenir.

### 2.5. Mimari belgelerdeki adlar

Mimari ve gereksinim belgelerinde geçen adlar da kodda bu standarda uygun yazılır (örneğin mimarideki `rx_data` giriş portu kodda `i_RX_DATA` olur). Kaynak ad ile kod adı arasındaki eşleme kayıt altına alınır. Doğru kod adını belirlemek için gereken bilgi (port yönü, aktif-düşük olup olmadığı) kaynakta yoksa ad tahminle türetilmez; eksiklik tasarım sorusu olarak kaydedilir. Vendor primitifleri ve harici IP'lerin portları gibi bu standardın tanımlamadığı adlar olduğu gibi kullanılır.

### 2.6. Örneklerin kapsamı

Kural gövdelerindeki örnekler yalnızca o kuralı gösterir; başka kurallara (dosya başlığı, yorum yerleri, dosya düzeni) tam uyum göstermeyebilir. Bütün kurallara birlikte uyan başlangıç noktası Ek A şablonlarıdır. Ek A.1 ve Ek A.5 şablonları GHDL 4.1 ile derlenip çalıştırılarak doğrulanmıştır.

## 3. Hızlı Uyum Matrisi

Aşağıdaki tablo kural gövdelerinden üretilmiştir; ayrıntı ve örnekler ilgili kural başlığındadır.

| Kural | Başlık | Seviye | Denetim |
|---|---|---|---|
| VHDL-ENT-HIERARCHY-001 | Fonksiyonel hiyerarşi | Yüksek | İnceleme |
| VHDL-ORG-001 | Sentezlenebilir modül dosyasının düzeni | Orta | Otomatik + İnceleme |
| VHDL-ORG-002 | Port ve generic grupları | Orta | Otomatik + İnceleme |
| VHDL-ORG-003 | Architecture bildirim bölümünün düzeni | Orta | Otomatik |
| VHDL-ORG-004 | Architecture gövdesinin düzeni | Orta | Otomatik + İnceleme |
| VHDL-NC-GENERAL-001 | VHDL dosya uzantısı | Düşük | Otomatik |
| VHDL-NC-GENERAL-002 | Entity ve dosya adı uyumu | Yüksek | Otomatik |
| VHDL-NC-GENERAL-003 | Testbench dosya ve entity adı | Yüksek | Otomatik |
| VHDL-NC-PORT-001 | Port modları | Yüksek | Otomatik |
| VHDL-NC-PORT-002 | Port isimlendirme prefixleri | Yüksek | Otomatik |
| VHDL-NC-PORT-003 | Active-low sinyal suffixi | Yüksek | Otomatik + İnceleme |
| VHDL-NC-SIG-001 | Internal signal isimlendirme | Yüksek | Otomatik |
| VHDL-NC-SIG-002 | Register/delay sinyal suffixleri | Yüksek | Otomatik + İnceleme |
| VHDL-NC-SIG-003 | Anlamsız isimlerden kaçınma | Yüksek | Otomatik + İnceleme |
| VHDL-NC-CONS-001 | Constant isimlendirme | Yüksek | Otomatik |
| VHDL-NC-VAR-001 | Variable isimlendirme | Yüksek | Otomatik |
| VHDL-NC-GENERIC-001 | Generic isimlendirme | Yüksek | Otomatik |
| VHDL-NC-FSM-001 | FSM state isimlendirme | Yüksek | Otomatik |
| VHDL-NC-TYPE-001 | Type/subtype isimlendirme | Yüksek | Otomatik |
| VHDL-NC-PROCESS-001 | Process label isimlendirme | Yüksek | Otomatik |
| VHDL-NC-FUNC-001 | Function isimlendirme | Yüksek | Otomatik |
| VHDL-NC-PROCEDURE-001 | Procedure isimlendirme | Yüksek | Otomatik |
| VHDL-NC-INST-001 | Instance label isimlendirme | Yüksek | Otomatik |
| VHDL-NC-PKG-001 | Package isimlendirme | Orta | Otomatik |
| VHDL-NC-SIG-004 | Testbench sinyalleri | Orta | Otomatik |
| VHDL-NC-GEN-001 | Generate etiketi | Orta | Otomatik |
| VHDL-NC-PARAM-001 | Alt program parametreleri | Orta | Otomatik |
| VHDL-NC-REC-001 | Record alanları | Orta | Otomatik |
| VHDL-NC-ENUM-001 | FSM dışındaki enum değerleri | Orta | Otomatik |
| VHDL-ST-FMT-001 | Girinti ve boşluk standardı | Orta | Otomatik |
| VHDL-ST-FMT-002 | Satır uzunluğu | Düşük | Otomatik |
| VHDL-ST-FMT-003 | Bir satırda tek deklarasyon | Orta | Otomatik |
| VHDL-ST-COMMENT-001 | Yorum kalitesi | Orta | İnceleme |
| VHDL-ST-HEADER-001 | Dosya başlığı | Orta | Otomatik |
| VHDL-ST-FMT-004 | VSCode/TerosHDL formatlayıcı uyumluluğu | Yüksek | Araç |
| VHDL-ST-FMT-005 | Port/generic listesi ve map biçimi | Yüksek | Otomatik |
| VHDL-ST-FMT-006 | Parantez, operatör ve literal kararlılığı | Yüksek | Otomatik + Araç |
| VHDL-ST-FMT-007 | Agent teslim öncesi format güvenliği kontrolü | Yüksek | Otomatik + Araç |
| VHDL-ST-FMT-008 | Anahtar sözcük harfi | Düşük | Otomatik |
| VHDL-ST-COMMENT-002 | Yorum dili | Orta | İnceleme |
| VHDL-LIB-001 | Standart kütüphane kullanımı | Yüksek | Otomatik |
| VHDL-LIB-002 | Açık tip dönüşümü | Yüksek | Araç |
| VHDL-LIB-003 | Integer range sınırlandırması | Orta | Otomatik |
| VHDL-LIB-004 | Magic number yasağı | Yüksek | Otomatik + İnceleme |
| VHDL-LIB-005 | Package kullanım disiplini | Orta | Araç + İnceleme |
| VHDL-LIB-006 | RTL/pkg ve testbench VHDL standardı ayrımı | Yüksek | Araç |
| VHDL-ENT-PORTMAP-001 | Named association zorunluluğu | Yüksek | Otomatik |
| VHDL-ENT-INST-001 | Doğrudan entity instance'ı | Orta | Otomatik |
| VHDL-ENT-GENERIC-001 | Generic doğrulama ve varsayılan değer | Orta | İnceleme |
| VHDL-ENT-ARCH-001 | Architecture isimlendirme | Orta | Otomatik |
| VHDL-ENT-INOUT-001 | Internal tri-state yasağı | Yüksek | Otomatik |
| VHDL-PRC-EDGE-001 | Clock edge fonksiyonu | Yüksek | Otomatik |
| VHDL-PRC-COMB-001 | Combinational process sensitivity | Yüksek | Araç |
| VHDL-PRC-LATCH-001 | Latch önleme | Yüksek | Araç |
| VHDL-PRC-DRIVER-001 | Tek sürücü kuralı | Yüksek | Araç |
| VHDL-PRC-VAR-001 | Variable kullanım sınırı | Yüksek | İnceleme |
| VHDL-PRC-VAR-002 | Variable yerine register/FSM önceliği | Yüksek | İnceleme |
| VHDL-PRC-VAR-003 | Variable ile doğrudan çıkış üretme yasağı | Yüksek | Otomatik + İnceleme |
| VHDL-RST-001 | Reset politikası | Yüksek | İnceleme |
| VHDL-RST-002 | Asenkron reset şablonu | Yüksek | İnceleme |
| VHDL-CLK-001 | Gated clock yasağı | Yüksek | Araç + İnceleme |
| VHDL-CLK-002 | Generated clock kullanımı | Yüksek | İnceleme |
| VHDL-FSM-001 | Process başına tek FSM | Yüksek | İnceleme |
| VHDL-FSM-002 | Eksiksiz state tanımı | Yüksek | İnceleme |
| VHDL-FSM-003 | when others kurtarma davranışı | Yüksek | Otomatik + İnceleme |
| VHDL-FSM-004 | FSM çıkışlarının kayıtlanması | Orta | İnceleme |
| VHDL-FSM-005 | Timeout ve hata yönetimi | Yüksek | İnceleme |
| VHDL-CDC-001 | CDC sinyali doğrudan kullanılmamalıdır | Yüksek | İnceleme |
| VHDL-CDC-002 | Tek bit seviye senkronizer | Yüksek | İnceleme |
| VHDL-CDC-003 | Pulse CDC | Yüksek | İnceleme |
| VHDL-CDC-004 | Çok bitli veri CDC | Yüksek | İnceleme |
| VHDL-CDC-005 | Reset domain crossing | Yüksek | İnceleme |
| VHDL-ARITH-001 | signed/unsigned ayrımı | Yüksek | İnceleme |
| VHDL-ARITH-002 | Bit genişliği ve resize | Yüksek | Araç + İnceleme |
| VHDL-ARITH-003 | Overflow politikası | Yüksek | İnceleme |
| VHDL-ARITH-004 | Fixed-point ölçek dokümantasyonu | Yüksek | İnceleme |
| VHDL-ARITH-005 | Division/modulo kontrollü kullanım | Yüksek | İnceleme |
| VHDL-ARITH-006 | Çarpma/DSP kullanımı | Orta | İnceleme |
| VHDL-MEM-001 | RAM inference şablonu | Yüksek | İnceleme |
| VHDL-MEM-002 | Read-during-write davranışı | Yüksek | İnceleme |
| VHDL-MEM-003 | FIFO kullanımı | Yüksek | İnceleme |
| VHDL-MEM-004 | Array sınırları ve index güvenliği | Orta | İnceleme |
| VHDL-INTF-001 | Valid/ready handshake standardı | Yüksek | İnceleme |
| VHDL-INTF-002 | Pulse sinyali standardı | Orta | Otomatik + İnceleme |
| VHDL-INTF-003 | Register map güvenli güncelleme | Yüksek | İnceleme |
| VHDL-INTF-004 | Top-level IO ayrımı | Orta | İnceleme |
| VHDL-SAFE-001 | Güvenli varsayılan değerler | Yüksek | İnceleme |
| VHDL-SAFE-002 | Hata flag davranışı | Yüksek | İnceleme |
| VHDL-SAFE-003 | Assertion kullanımı | Orta | İnceleme |
| VHDL-SAFE-004 | X/U gizlememe | Orta | İnceleme |
| VHDL-SYN-001 | Sentezlenebilir RTL subset | Yüksek | Otomatik |
| VHDL-SYN-002 | Loop sınırları | Yüksek | Araç |
| VHDL-SYN-003 | Pipeline ve timing closure | Yüksek | İnceleme |
| VHDL-SYN-004 | Tool/vendor attribute yönetimi | Orta | İnceleme |
| VHDL-SYN-005 | Constraint uyumluluğu | Yüksek | İnceleme |
| VHDL-TB-001 | Self-checking testbench | Yüksek | İnceleme |
| VHDL-TB-002 | Clock/reset generator standardı | Orta | İnceleme |
| VHDL-TB-003 | Stimulus ve checker ayrımı | Orta | İnceleme |
| VHDL-TB-004 | Golden model ve tolerans | Orta | İnceleme |
| VHDL-TB-005 | File I/O yalnızca testbench | Yüksek | Otomatik |
| VHDL-TB-006 | Testbenchlerde VHDL-2008 kullanımı | Orta | Otomatik |
| VHDL-TB-007 | Testbench iskeleti ve dosya düzeni | Orta | Otomatik + İnceleme |
| VHDL-TB-008 | Gereksinim başına test durumu ve ayrı simülasyon | Yüksek | Otomatik + İnceleme |
| VHDL-TB-009 | Test durumu açıklama bloğu | Yüksek | Otomatik + İnceleme |
| VHDL-TB-010 | Makine tarafından okunabilir test çıktısı | Yüksek | Otomatik |
| VHDL-TB-011 | Watchdog | Yüksek | Otomatik |
| VHDL-DOC-001 | Modül header dokümantasyonu | Orta | Otomatik |
| VHDL-DOC-002 | Arayüz sözleşmesi | Yüksek | İnceleme |
| VHDL-DOC-003 | Review ve lint zorunluluğu | Yüksek | Araç |
| VHDL-DOC-004 | Generic, port ve constant yorumları | Orta | Otomatik + İnceleme |
| VHDL-DOC-005 | Process yorumları | Orta | Otomatik + İnceleme |
| VHDL-DOC-006 | FSM durum açıklamaları | Orta | Otomatik + İnceleme |
| VHDL-DOC-007 | Yasak yorum içerikleri | Orta | Otomatik + İnceleme |
| VHDL-DOC-008 | Gereksinim referansları | Yüksek | Otomatik |

Toplam 114 kural: Yüksek 73, Orta 38, Düşük 3.

## 4. Genel Kod Organizasyonu ve Dosya Düzeni

Kod organizasyonu, modül sınırlarının ve sorumluluklarının açık tanımlanmasını sağlar. Bu bölüm özellikle büyük FPGA projelerinde build süresi, test edilebilirlik, timing closure ve bakım kolaylığı için temel kabul edilir.

### VHDL-ENT-HIERARCHY-001 — Fonksiyonel hiyerarşi

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Modüller fonksiyonlarına göre küçük, test edilebilir ve yeniden kullanılabilir alt modüllere bölünmelidir.
- **Gerekçe:** Çok büyük tek bloklar doğrulama, timing closure ve bakım açısından risklidir.

**Uygulama notları:**

- Bir modül tek bir ana sorumluluk taşımalıdır.
- Arayüz, kontrol, datapath ve protokol katmanları gerektiğinde ayrılmalıdır.

**Doğru:**

```vhdl
u_uart_rx_core : entity work.UART_RX_CORE
  port map (...);

u_uart_rx_fifo : entity work.BYTE_FIFO
  port map (...);
```

### VHDL-ORG-001 — Sentezlenebilir modül dosyasının düzeni

- **Seviye:** Orta
- **Denetim:** Otomatik (sıra) + İnceleme
- **Kural:** Sentezlenebilir modül dosyası şu sırayla yazılır: (1) dosya başlığı (VHDL-ST-HEADER-001); (2) `library` ve `use` satırları, önce `ieee`, sonra proje kütüphanesinin paketleri, her `use` ayrı satırda; (3) entity; (4) architecture: bildirim bölümü (VHDL-ORG-003) ve gövde (VHDL-ORG-004).
- **Gerekçe:** Her dosyada aynı sıra, okuyucunun ve denetim aracının aradığı bölümü aynı yerde bulmasını sağlar.

**Uygulama notları:**

- Tam örnek: Ek A.1.

### VHDL-ORG-002 — Port ve generic grupları

- **Seviye:** Orta
- **Denetim:** Otomatik (grup yorumunun varlığı) + İnceleme (grup sırası)
- **Kural:** Portlar şu grup sırasıyla yazılır ve her grubun üstünde tek satırlık bir grup yorumu bulunur: (1) saat ve reset; (2) kontrol ve yapılandırma girişleri; (3) giriş arayüzleri; (4) çıkış arayüzleri; (5) durum ve hata çıkışları. Boş grup yazılmaz. Bir arayüzün bütün sinyalleri, ters yöndekiler dahil (ör. giriş akışının `o_READY` sinyali), o arayüzün grubunda art arda yazılır: önce `VALID`, sonra veri ve yan bilgi, sonra `READY`. Generic'ler şu sırayla yazılır: genişlikler, derinlikler ve boyutlar, zamanlama parametreleri, seçenekler.
- **Gerekçe:** Port listesi modülün arayüz sözleşmesini (VHDL-DOC-002) okunur kılar; instance'larda bağlantı hatası görünür olur.

**Doğru:**

```vhdl
port (
  -- Clock and reset
  i_CLK      : in  std_logic;                     -- System clock, 100 MHz
  i_RST_N    : in  std_logic;                     -- Active-low reset, synchronous to i_CLK
  -- Configuration
  i_BAUD_DIV : in  unsigned(15 downto 0);         -- Clock cycles per UART bit
  -- Input byte stream
  i_VALID    : in  std_logic;                     -- Byte on i_DATA is valid
  i_DATA     : in  std_logic_vector(7 downto 0);  -- Byte to transmit
  o_READY    : out std_logic;                     -- Transmitter accepts a byte
  -- UART line
  o_TX       : out std_logic;                     -- Serial output, idle high
  -- Status
  o_BUSY     : out std_logic                      -- A frame is being transmitted
);
```

### VHDL-ORG-003 — Architecture bildirim bölümünün düzeni

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Architecture bildirim bölümü şu sırayla yazılır: constant'lar; tip ve subtype'lar; bu tiplere bağlı constant'lar (ör. ROM içerikleri); yalnızca bu architecture'ın kullandığı fonksiyon ve procedure'ler; sinyaller; öznitelik bildirimleri ve atamaları. Sinyaller işleve göre gruplanır ve her grubun üstünde tek satırlık bir grup yorumu bulunur. Component bildirimi yalnızca VHDL-ENT-INST-001'in izin verdiği durumda yazılır ve sinyallerden önce gelir.
- **Gerekçe:** Bildirimlerin sabit sırası, bir adın tanımının nerede aranacağını belirler.

**Uygulama notları:**

- Dil üç bildirimin yerini kendisi belirler; bunlar sıra ihlali değildir. İlk değeri aynı bildirim bölümündeki bir fonksiyonu çağıran constant (ör. elaboration sırasında denetimli hesapla türetilen sabit), o fonksiyonun gövdesinden sonra yazılır. İlk değeri böyle bir constant'ı okuyan constant, okuduğu constant'tan sonra yazılır. Sinyal okuyan `impure function`, okuduğu sinyallerin bildiriminden sonra yazılır. Başka her bildirim kuraldaki sırada kalır.

### VHDL-ORG-004 — Architecture gövdesinin düzeni

- **Seviye:** Orta
- **Denetim:** Otomatik (bölüm başlığı biçimi, `Outputs` bölümünün yeri) + İnceleme (bölümleme)
- **Kural:** Gövde işlevsel bölümlere ayrılır. Her bölüm aşağıdaki biçimde bir bölüm başlığıyla başlar: kırk veya daha fazla `-` karakterinden oluşan bir yorum satırı, bölüm adını içeren bir yorum satırı ve aynı ayraç satırı. Bölüm içinde sıra şudur: alt modül instance'ları, clocked process'ler, kombinasyonel process'ler ve eşzamanlı atamalar. Gövdenin son bölümü `Outputs` adını taşır ve çıkış portlarına yapılan atamaları içerir. Çıkış portları başka bir bölümde atanmaz; yalnızca VHDL-MEM-001'deki RAM çıkarım şablonu gibi araç şablonlarının gerektirdiği yerde process içinde atanabilir ve bu durum process yorumunda belirtilir.
- **Gerekçe:** Modülün işlevsel parçaları ve dışarıya ne verdiği tek bakışta görülür.

**Doğru:**

```vhdl
  ------------------------------------------------------------
  -- RX bit timing
  ------------------------------------------------------------
  -- Counts clock cycles per UART bit and generates the sample tick.
  -- Implements: UART-REQ-012
  P_BIT_TIMER : process(i_CLK)
```

## 5. İsimlendirme Kuralları

İsimlendirme standardı, kodun okunabilirliğini doğrudan etkiler. Bu bölümdeki kurallar, mevcut taslak dokümandaki isimlendirme yaklaşımını koruyarak genişletir ve proje genelinde tek tip hale getirir.

### VHDL-NC-GENERAL-001 — VHDL dosya uzantısı

- **Seviye:** Düşük
- **Denetim:** Otomatik
- **Kural:** Tüm VHDL kaynak dosyaları .vhd uzantısına sahip olmalıdır. .vhdl uzantısı kullanılmamalıdır.
- **Gerekçe:** Tek uzantı kullanımı build script, simülasyon scripti, IP paketleme ve lint akışlarında karışıklığı önler.

**Uygulama notları:**

- Dosya adı işletim sistemi bağımsız şekilde ASCII karakterlerden oluşmalıdır.
- Boşluk, Türkçe karakter ve özel karakter kullanılmamalıdır.

**Hatalı:**

```vhdl
FIFO Controller.vhdl
veri_işleme.vhd
```

**Doğru:**

```vhdl
FIFO.vhd
UART_RX.vhd
FILTER_CORE.vhd
```

### VHDL-NC-GENERAL-002 — Entity ve dosya adı uyumu

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Sentezlenebilir bir modülde entity adı, dosya adı ile aynı olmalı ve büyük harflerle yazılmalıdır. Kaynak belge modülü küçük harfle adlandırıyorsa dosya adı ve entity adı kaynaktaki yazımı taşır; bu durumda büyük harf aranmaz, dosya adıyla eşitlik aranır.
- **Gerekçe:** Entity-dosya adı eşleşmesi, hiyerarşi takibini, IP entegrasyonunu ve debug sürecini kolaylaştırır.

**Uygulama notları:**

- Dosya adı: FIFO.vhd ise entity adı FIFO olmalıdır.
- Aynı dosyada birden fazla sentezlenebilir entity bulundurulmamalıdır.
- Dosya adını plan, kaynak belgedeki modül adından alır. Kaynak `entity communication` diyorsa dosya `communication.vhd`, entity adı `communication` olur; `COMMUNICATION` yazmak dosya adı eşitliğini bozar.

**Hatalı:**

```vhdl
-- Dosya: fifo_core.vhd
entity FIFO is
end entity FIFO;
```

**Doğru:**

```vhdl
-- Dosya: FIFO.vhd
entity FIFO is
end entity FIFO;
```

### VHDL-NC-GENERAL-003 — Testbench dosya ve entity adı

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Testbench dosya ve entity adı, test edilen modül adının sonuna küçük harfli `_tb` son eki eklenerek oluşturulur (`FIFO_tb`). DUT'un farklı bir yapılandırması (farklı generic değerleri) ayrı testbench gerektiriyorsa ad `<MODÜL>_<YAPILANDIRMA>_tb` olur; yapılandırma adı büyük harflidir (`FIFO_DEPTH16_tb`).
- **Gerekçe:** Testbenchlerin otomatik bulunması, regressions scriptlerine eklenmesi ve raporlanması kolaylaşır.

**Uygulama notları:**

- Testbench entity adı genellikle port içermemelidir.
- Test edilen modül FIFO ise testbench dosyası FIFO_tb.vhd ve entity adı FIFO_tb olmalıdır.

**Hatalı:**

```vhdl
-- Dosya: fifo_test.vhd
entity tb_fifo is
end entity;
```

**Doğru:**

```vhdl
-- Dosya: FIFO_tb.vhd
entity FIFO_tb is
end entity FIFO_tb;
```

### VHDL-NC-PORT-001 — Port modları

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Entity portları yalnızca in, out veya inout modlarıyla tanımlanmalıdır. buffer ve linkage kullanılmamalıdır.
- **Gerekçe:** buffer ve linkage modları taşınabilirliği azaltır ve farklı araçlarda beklenmedik davranış oluşturabilir.

**Uygulama notları:**

- inout yalnızca gerçek çift yönlü top-level pinler için kullanılmalıdır.
- İç hiyerarşide tri-state yerine ayrı input/output/output-enable sinyalleri kullanılmalıdır.

**Hatalı:**

```vhdl
o_READY : buffer std_logic;
```

**Doğru:**

```vhdl
o_READY : out std_logic;
```

### VHDL-NC-PORT-002 — Port isimlendirme prefixleri

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Giriş portları i_, çıkış portları o_, çift yönlü portlar io_ prefixi ile başlamalıdır. Prefix küçük, geri kalan port adı büyük harfle yazılmalıdır.
- **Gerekçe:** Port yönünün isimden anlaşılması, instantiation ve kod inceleme sırasında hata ihtimalini azaltır.

**Uygulama notları:**

- Saat portu i_CLK, reset portu i_RST veya i_RST_N olarak adlandırılmalıdır.
- Veri portları fonksiyonunu açıkça anlatmalıdır: i_DATA_IN yerine i_UART_RX_DATA gibi bağlamlı isimler tercih edilebilir.

**Hatalı:**

```vhdl
clk : in std_logic;
rxData : in std_logic_vector(7 downto 0);
dataOut : out std_logic_vector(7 downto 0);
```

**Doğru:**

```vhdl
i_CLK        : in  std_logic;
i_RX_DATA    : in  std_logic_vector(7 downto 0);
o_DATA_VALID : out std_logic;
```

### VHDL-NC-PORT-003 — Active-low sinyal suffixi

- **Seviye:** Yüksek
- **Denetim:** Otomatik (son ek biçimi) + İnceleme (sinyalin gerçekten aktif-düşük olması)
- **Kural:** Active-low portlar `_N`, active-low internal sinyaller `_n` son ekiyle biter.
- **Gerekçe:** Sinyalin aktif seviyesinin isimden anlaşılması, reset ve enable bağlantı hatalarını azaltır.

**Uygulama notları:**

- Top-level port: i_RST_N.
- Internal sinyal: s_reset_n veya s_adc_cs_n.
- Active-low sinyal terslenerek internal active-high forma çevriliyorsa isim açık olmalıdır.

**Hatalı:**

```vhdl
i_RESET : in std_logic; -- aslında active-low
```

**Doğru:**

```vhdl
i_RST_N : in std_logic;
s_reset <= not i_RST_N;
```

### VHDL-NC-SIG-001 — Internal signal isimlendirme

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Internal signal isimleri `s_` önekiyle başlar ve önek dahil küçük harfle yazılır. Testbench içindeki sinyaller de (DUT portlarına bağlananlar dahil) bu kurala uyar (bkz. VHDL-NC-SIG-004).
- **Gerekçe:** Portlar ile internal sinyallerin net ayrılması debug ve review sürecini hızlandırır.

**Uygulama notları:**

- İsim sinyalin görevini belirtmelidir.
- Kısaltma kullanılacaksa proje genelinde aynı kısaltma sözlüğü kullanılmalıdır. Sözlük projenin dokümantasyonunda tek yerde tutulur; sözlük yoksa yalnızca Ek C'deki kısaltmalar kullanılır.

**Hatalı:**

```vhdl
signal DATA : std_logic_vector(7 downto 0);
signal tmp  : std_logic;
```

**Doğru:**

```vhdl
signal s_rx_data       : std_logic_vector(7 downto 0);
signal s_rx_data_valid : std_logic;
```

### VHDL-NC-SIG-002 — Register/delay sinyal suffixleri

- **Seviye:** Yüksek
- **Denetim:** Otomatik (son ek biçimi) + İnceleme (kapsam)
- **Kural:** Bir sinyalin gecikmeli, pipeline veya senkronizer kopyası olan register'lar aşağıdaki son eklerden birini alır: bir clock gecikme `_r`, iki clock gecikme `_rr`, üç ve daha fazla `_d<N>` (ör. `_d3`), pipeline aşaması `_p<N>` (ör. `_p0`, `_p1`), senkronizer zinciri `_meta` ve `_sync`, yazılım tarafından erişilen register bank öğesi `_reg`. Bir değerin kombinasyonel sonraki değeri ile register'lı değeri birlikte varsa kombinasyonel olan `_next` son ekini alır. Kendi başına durum tutan register'lar (FSM durumu, sayaç, bayrak) ve doğrudan modül çıkışını süren register'lar başka bir sinyalin kopyası değilse son ek gerektirmez.
- **Gerekçe:** Pipeline, gecikme ve senkronizasyon zincirlerinin isimden anlaşılması timing ve CDC analizini kolaylaştırır.

**Uygulama notları:**

- Örnek: `s_data` kombinasyonel ise bir clock gecikmeli kopyası `s_data_r`, ikinci kopyası `s_data_rr` olur.
- Örnek: `s_state` FSM register'ıdır ve son ek almaz; sonraki durum sinyali `s_state_next` olur.
- Sticky hata bayrakları `_sticky` son ekini alabilir (VHDL-SAFE-002); bu ek register son ekinin yerine geçer.

**Hatalı:**

```vhdl
signal s_data2 : std_logic_vector(15 downto 0);
```

**Doğru:**

```vhdl
signal s_data     : std_logic_vector(15 downto 0);
signal s_data_r   : std_logic_vector(15 downto 0);
signal s_data_rr  : std_logic_vector(15 downto 0);
```

### VHDL-NC-SIG-003 — Anlamsız isimlerden kaçınma

- **Seviye:** Yüksek
- **Denetim:** Otomatik (yasak ad listesi) + İnceleme
- **Kural:** Fonksiyonu açıklamayan isimler kullanılmaz. Yasak ad listesi (önek ve son ekler çıkarıldıktan sonra kalan gövde): `tmp`, `temp`, `net`, `var`, `foo`, `bar`, `test`, `sig`, `x`, `y`, `data1`, `data2` gibi yalnızca rakamla ayrışan adlar. Liste dışındaki adların açıklayıcılığı inceleme ile denetlenir.
- **Gerekçe:** Anlamsız isimler hata ayıklamayı zorlaştırır ve tasarım niyetini gizler.

**Uygulama notları:**

- Geçici değişken gerekiyorsa görevi ifade edilmelidir: v_sum_ext, v_crc_next, v_sat_result.
- Tek harfli isimler (`i`, `j`, `k`) yalnızca `for` döngü indekslerinde kullanılabilir; döngü indeksi önek almaz.

**Hatalı:**

```vhdl
signal tmp  : unsigned(15 downto 0);
signal data : std_logic;
```

**Doğru:**

```vhdl
signal s_sum_ext       : unsigned(16 downto 0);
signal s_packet_crc_ok : std_logic;
```

### VHDL-NC-CONS-001 — Constant isimlendirme

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Constant isimleri `c_` önekiyle başlar, önek hariç büyük harfle yazılır.
- **Gerekçe:** Sabit değerlerin kod içinde net ayrılması magic number kullanımını azaltır.

**Uygulama notları:**

- Sabitin birimi veya anlamı isimde belirtilmelidir.
- Birden fazla modülün kullandığı sabitler package içinde toplanır; yalnızca bir modülün kullandığı sabit o modülün architecture bildirim bölümünde tanımlanabilir.
- Modülün örneğinden örneğine değişebilen parametreleri (genişlik, derinlik) generic olarak tanımlanır (VHDL-NC-GENERIC-001). Constant; protokol veya algoritmadan gelen sabit değerler ile generic'lerden türetilen değerler içindir.

**Hatalı:**

```vhdl
constant depth : integer := 256;
```

**Doğru:**

```vhdl
constant c_SYNC_WORD       : std_logic_vector(15 downto 0) := x"EB90";  -- protocol frame header
constant c_TIMEOUT_CYCLES  : natural := 1000;                           -- 10 us @ 100 MHz
constant c_ADDR_WIDTH      : positive := g_ADDR_WIDTH + 1;              -- derived from a generic
```

### VHDL-NC-VAR-001 — Variable isimlendirme

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Variable isimleri v_ prefixi ile başlamalı ve prefix dahil küçük harfle yazılmalıdır.
- **Gerekçe:** Variable ile signal ataması arasındaki semantik farkın görünür olması simülasyon/sentez uyumunu kolaylaştırır.

**Uygulama notları:**

- Variable kullanımı varsayılan yöntem değil istisnadır; önce signal, register, FSM ve gerekirse ek cycle çözümü değerlendirilmelidir.
- Variable yalnızca dar kapsamlı, aynı process/fonksiyon içinde kalan ara hesaplamalarda ve gerekçesi koddan açıkça anlaşıldığında kullanılabilir.
- Variable ile doğrudan modül çıkışı üretmek veya register davranışını gizlemek yasaktır; çıkışlar signal/register üzerinden sürülmelidir.

**Hatalı:**

```vhdl
variable sum : unsigned(15 downto 0);
```

**Doğru:**

```vhdl
variable v_sum_ext : unsigned(16 downto 0);
```

### VHDL-NC-GENERIC-001 — Generic isimlendirme

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Generic isimleri `g_` önekiyle başlar, önek hariç büyük harfle yazılır.
- **Gerekçe:** Genericlerin parametre olduğu isimden anlaşılır ve sabitlerle karışmaz.

**Uygulama notları:**

- Modülün örneğinden örneğine değişebilen tasarım parametreleri (bit genişliği, derinlik, örneğe göre değişen timeout) generic yapılır. Protokol veya algoritmanın sabitlediği değerler constant olarak kalır (VHDL-NC-CONS-001).
- Generic varsayılan değerleri güvenli ve test edilmiş olmalıdır.

**Hatalı:**

```vhdl
WIDTH : integer := 8;
```

**Doğru:**

```vhdl
g_DATA_WIDTH : positive := 8;
g_FIFO_DEPTH : positive := 256;
```

### VHDL-NC-FSM-001 — FSM state isimlendirme

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** FSM state isimleri `ST_` önekiyle başlar ve önek dahil büyük harfle yazılır. `ST_` öneki yalnızca FSM durum tiplerinin değerlerinde kullanılır.
- **Gerekçe:** State isimlerinin ayırt edilebilir olması waveform analizini ve illegal state debug sürecini kolaylaştırır.

**Uygulama notları:**

- State isimleri eylem veya bekleme koşulunu anlatmalıdır.
- `ST_S0`, `ST_S1` gibi yalnızca rakamla ayrışan state isimleri kullanılmaz.
- FSM durum tipinin adı `_state` ile biter (ör. `t_rx_state`); denetim aracı FSM tiplerini bu son ekten tanır.

**Hatalı:**

```vhdl
type t_state is (idle, s1, s2);
```

**Doğru:**

```vhdl
type t_main_state is (ST_IDLE, ST_WAIT_CMD, ST_SEND_RESP, ST_ERROR);
```

### VHDL-NC-TYPE-001 — Type/subtype isimlendirme

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Type ve subtype isimleri `t_` önekiyle başlar ve önek dahil küçük harfle yazılır.
- **Gerekçe:** Tip tanımlarının isimden anlaşılması package kullanımını ve yeniden kullanımı kolaylaştırır.

**Uygulama notları:**

- Record tipleri t_ prefixi ile adlandırılmalıdır.
- Array tiplerinde boyut ve içerik anlamı belirtilmelidir.

**Hatalı:**

```vhdl
type state is (ST_IDLE, ST_RUN);
```

**Doğru:**

```vhdl
type t_state is (ST_IDLE, ST_RUN);
type t_reg_array is array (natural range <>) of std_logic_vector(31 downto 0);
```

### VHDL-NC-PROCESS-001 — Process label isimlendirme

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Tüm process blokları `P_` önekiyle başlayan, önek dahil büyük harfli ve fonksiyonu açıklayan bir etiketle açılır ve `end process <ETİKET>;` ile kapatılır.
- **Gerekçe:** Label kullanımı sentez raporu, lint raporu ve waveform/debug hiyerarşisinde izlenebilirlik sağlar.

**Uygulama notları:**

- `P_SEQ`, `P_COMB` gibi genel isimler yalnızca architecture'da bir clocked ve en fazla bir kombinasyonel process varsa kullanılabilir.
- Birden fazla aynı tür process varsa `P_RX_FSM`, `P_TX_COUNTER` gibi açıklayıcı isimler kullanılır.

**Hatalı:**

```vhdl
process(i_CLK)
begin
  ...
end process;
```

**Doğru:**

```vhdl
P_RX_FSM : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    ...
  end if;
end process P_RX_FSM;
```

### VHDL-NC-FUNC-001 — Function isimlendirme

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Function isimleri fn_ prefixi ile başlamalı ve küçük harfle yazılmalıdır.
- **Gerekçe:** Fonksiyon çağrılarının kaynak kodda hızlı ayırt edilmesini sağlar.

**Uygulama notları:**

- Sentezlenecek fonksiyonlar yan etkisiz olmalıdır.
- Fonksiyonun döndürdüğü değer isimden anlaşılmalıdır.

**Hatalı:**

```vhdl
function calc_crc (...) return std_logic_vector is
```

**Doğru:**

```vhdl
function fn_calc_crc (...) return std_logic_vector is
```

### VHDL-NC-PROCEDURE-001 — Procedure isimlendirme

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Procedure isimleri pr_ prefixi ile başlamalı ve küçük harfle yazılmalıdır.
- **Gerekçe:** Procedure çağrıları fonksiyonlardan ve sinyal atamalarından ayrılır.

**Uygulama notları:**

- Sentezlenebilir procedure kullanılıyorsa kapsamı ve ürettiği donanım net olmalıdır.
- Testbench procedureleri ayrı package içinde tutulabilir.

**Hatalı:**

```vhdl
procedure reset_all (...) is
```

**Doğru:**

```vhdl
procedure pr_reset_ctrl_signals (...) is
```

### VHDL-NC-INST-001 — Instance label isimlendirme

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Alt modül instance label isimleri `u_` önekiyle başlar ve önek dahil küçük harfle yazılır. Instance biçimi VHDL-ENT-INST-001'dedir.
- **Gerekçe:** Hiyerarşi ağacında instance ve modül tipinin ayrılmasını sağlar.

**Uygulama notları:**

- Aynı modülden birden fazla instance varsa fonksiyon veya kanal ismi eklenmelidir.
- Generate içinde `u_channel` gibi sabit instance label ve `GEN_` önekli generate etiketi birlikte kullanılır (VHDL-NC-GEN-001).

**Hatalı:**

```vhdl
UART_RX : entity work.UART_RX_CORE port map (...);
```

**Doğru:**

```vhdl
u_uart_rx : entity work.UART_RX_CORE
  port map (...);
```

### VHDL-NC-PKG-001 — Package isimlendirme

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Package adı büyük harfle yazılır, `_PKG` son ekiyle biter ve dosya adıyla aynıdır (`UART_PKG` → `UART_PKG.vhd`).
- **Gerekçe:** Ortak tip, sabit ve fonksiyonların bulunabilirliğini artırır.

**Uygulama notları:**

- Genel proje paketi PROJECT_PKG.vhd, modül özel paketi UART_PKG.vhd gibi adlandırılabilir.
- Package body gerekiyorsa `<PAKET_ADI>_BODY.vhd` adlı ayrı dosyada tutulur (ör. `UART_PKG_BODY.vhd`).

**Hatalı:**

```vhdl
-- Dosya: helpers.vhd
package stuff is
```

**Doğru:**

```vhdl
-- Dosya: UART_PKG.vhd
package UART_PKG is
```

### VHDL-NC-SIG-004 — Testbench sinyalleri

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Testbench'te DUT portlarına bağlanan ve testbench'in kendi kullandığı bütün sinyaller `s_` önekiyle, küçük harfle yazılır. Port önekleri (`i_`, `o_`, `io_`) testbench sinyallerinde kullanılmaz; testbench entity'sinin portu yoktur (VHDL-NC-GENERAL-003).
- **Gerekçe:** Testbench'te port önekli sinyal adları, sinyalin testbench'e mi DUT'a mı ait olduğunu belirsizleştirir.

**Uygulama notları:**

- DUT portuna bağlanan sinyal, port adının öneksiz küçük harfli biçimini taşır: `i_RX_DATA` → `s_rx_data`.
- İki portun öneksiz adı aynıysa (`i_VALID` ve `o_VALID`), girişe bağlanan sinyal `_in`, çıkışa bağlanan sinyal `_out` son ekini alır: `s_valid_in`, `s_valid_out`.

**Doğru:**

```vhdl
signal s_clk     : std_logic := '0';
signal s_rst_n   : std_logic := '0';
signal s_rx_data : std_logic_vector(7 downto 0);

u_dut : entity work.UART_RX
  port map (
    i_CLK     => s_clk,
    i_RST_N   => s_rst_n,
    o_RX_DATA => s_rx_data
  );
```

### VHDL-NC-GEN-001 — Generate etiketi

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Her generate bloğu `GEN_` önekli, önek dahil büyük harfli bir etiketle açılır ve `end generate <ETİKET>;` ile kapatılır.
- **Gerekçe:** Generate etiketleri hiyerarşi yolunda görünür; tutarlı ad, sentez ve simülasyon raporlarında bloğun bulunmasını kolaylaştırır.

**Doğru:**

```vhdl
GEN_CHANNELS : for i in 0 to g_NUM_CHANNELS - 1 generate
  u_channel : entity work.CHANNEL_CORE
    port map (
      i_CLK  => i_CLK,
      i_DATA => s_ch_data(i),
      o_DATA => s_ch_result(i)
    );
end generate GEN_CHANNELS;
```

### VHDL-NC-PARAM-001 — Alt program parametreleri

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Function ve procedure parametreleri yön önekiyle (`i_` in, `o_` out, `io_` inout) başlar ve önek dahil küçük harfle yazılır.
- **Gerekçe:** Parametrenin yönü çağrı yerinde anlaşılır; küçük harf kullanımı parametreyi entity portlarından ayırır.

**Doğru:**

```vhdl
function fn_parity(i_value : std_logic_vector) return std_logic;
procedure pr_send_byte(i_byte : in std_logic_vector(7 downto 0); signal o_tx : out std_logic);
```

### VHDL-NC-REC-001 — Record alanları

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Record alanları önek almaz ve küçük harfle yazılır; alan adı içeriğini açıklar.
- **Gerekçe:** Alan, ait olduğu sinyal veya tip üzerinden erişildiği için (`s_cfg.gain`) önek tekrar bilgi taşımaz.

**Doğru:**

```vhdl
type t_uart_cfg is record
  baud_div   : unsigned(15 downto 0);
  parity_en  : std_logic;
  stop_bits  : natural range 1 to 2;
end record t_uart_cfg;
```

### VHDL-NC-ENUM-001 — FSM dışındaki enum değerleri

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** FSM durum tipi dışındaki enum tiplerinin değerleri büyük harfle yazılır ve `ST_` önekini kullanmaz.
- **Gerekçe:** `ST_` önekinin yalnız FSM durumlarına ait olması dalga formu ve kod incelemesinde durum değişkenlerini ayırt ettirir.

**Doğru:**

```vhdl
type t_parity_mode is (PARITY_NONE, PARITY_EVEN, PARITY_ODD);
```

## 6. Kod Biçimi ve Okunabilirlik

### VHDL-ST-FMT-001 — Girinti ve boşluk standardı

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Kodda tab karakteri kullanılmaz; girinti her düzey için 2 boşluktur. Satır sonunda boşluk bırakılmaz.
- **Gerekçe:** Tutarlı girinti code review ve diff okunabilirliğini artırır.

**Uygulama notları:**

- Editor ayarları repo içinde .editorconfig ile sabitlenmelidir.

**Doğru:**

```vhdl
if rising_edge(i_CLK) then
  if s_valid = '1' then
    s_data_r <= i_DATA;
  end if;
end if;
```

### VHDL-ST-FMT-002 — Satır uzunluğu

- **Seviye:** Düşük
- **Denetim:** Otomatik
- **Kural:** Bir satır en çok 120 karakterdir.
- **Gerekçe:** Uzun satırlar review araçlarında ve diff ekranlarında okunabilirliği düşürür.

**Uygulama notları:**

- Uzun port map ve generic map satırları hizalanarak bölünmelidir.
- Uzun boolean koşulları parçalara ayrılarak isimli ara sinyallerle okunabilir hale getirilmelidir.

**Hatalı:**

```vhdl
if s_a = '1' and s_b = '1' and s_c = '0' and s_d = '1' and unsigned(s_counter) = c_TIMEOUT_VALUE then
```

**Doğru:**

```vhdl
s_timeout_reached <= '1' when unsigned(s_counter) = c_TIMEOUT_VALUE else '0';

if s_enable = '1' and s_timeout_reached = '1' then
```

### VHDL-ST-FMT-003 — Bir satırda tek deklarasyon

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Sinyal, constant, variable, generic ve port tanımlarında her satırda tek öğe tanımlanır.
- **Gerekçe:** Her öğenin ayrı satırda olması diff, review ve yorum ekleme süreçlerini kolaylaştırır.

**Hatalı:**

```vhdl
signal s_a, s_b, s_c : std_logic;
```

**Doğru:**

```vhdl
signal s_a : std_logic;
signal s_b : std_logic;
signal s_c : std_logic;
```

### VHDL-ST-COMMENT-001 — Yorum kalitesi

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Yorumlar kodun ne yaptığını tekrar etmek yerine neden öyle yazıldığını açıklamalıdır.
- **Gerekçe:** Bakım sürecinde tasarım niyeti, sınırlamalar ve istisnalar koddan anlaşılmalıdır.

**Uygulama notları:**

- Yorumlar güncel tutulmalıdır; yanlış yorum yorum olmamasından daha kötüdür.
- Magic number yerine constant ve yorum birlikte kullanılmalıdır.

**Hatalı:**

```vhdl
s_cnt <= s_cnt + 1; -- counter bir artırılır
```

**Doğru:**

```vhdl
s_cnt <= s_cnt + 1; -- UART bit timer: counts the baud tick interval
```

### VHDL-ST-HEADER-001 — Dosya başlığı

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Her kaynak dosyanın başında, aşağıdaki alanları bu sırayla içeren standart başlık bulunur: `File`, `Entity` (package dosyasında `Package`), `Description`, `Clock`, `Reset`, `Latency`, `CDC`, `Generics`, `Constraints`, `Error flags`, `Notes`. Dosyaya uygulanmayan alana `N/A` yazılır; alan silinmez. Bu kural VHDL-DOC-001'in istediği içeriğin biçimidir.
- **Gerekçe:** Kodun tek başına incelenebilir ve izlenebilir olmasını sağlar.

**Uygulama notları:**

- Header kısa ama anlamlı olmalıdır.
- Kurala verilmiş istisna kararlarının referansı `Notes` alanına yazılır (bkz. 2.3).
- Değişiklik geçmişi versiyon kontrol sisteminde tutuluyorsa dosya içinde uzun changelog zorunlu değildir.

**Doğru:**

```vhdl
-- ============================================================
-- File        : UART_RX.vhd
-- Entity      : UART_RX
-- Description : UART RX byte receiver with valid pulse output.
-- Clock       : i_CLK
-- Reset       : i_RST_N, active-low, asynchronous assert, synchronous release
-- Latency     : 1 clock cycle from last stop bit to o_DATA_VALID
-- CDC         : i_RX is asynchronous; synchronized inside by u_rx_sync (BIT_SYNC)
-- Generics    : g_CLKS_PER_BIT - clock cycles per UART bit
-- Constraints : N/A
-- Error flags : o_FRAME_ERR (pulse)
-- Notes       : N/A
-- ============================================================
```

### VHDL-ST-FMT-004 — VSCode/TerosHDL formatlayıcı uyumluluğu

- **Seviye:** Yüksek
- **Denetim:** Araç (formatter ikinci çalıştırmada değişiklik üretmez)
- **Kural:** Agent tarafından üretilen VHDL kodu, formatlayıcı çalıştırılmadan önce söz dizimi açısından geçerli ve düzenli olmalıdır. Formatlayıcı kodu kurtarmak için değil, yalnızca mevcut düzeni standartlaştırmak için kullanılmalıdır.
- **Gerekçe:** Eksik parantez, eksik noktalı virgül, karışık girinti, satır numarası, markdown artığı veya kopyalanmış literal gibi üretim hataları formatter parserını bozarak kodun tamamen dağılmasına neden olabilir.

**Uygulama notları:**

- VHDL dosyasının içine markdown fence işaretleri, satır numaraları, diff işaretleri veya açıklama amaçlı madde imleri yazılmamalıdır.
- Tab karakteri kullanılmamalı; girinti 2 boşluk ile yapılmalıdır.
- Entity, architecture, package, package body, process, function, procedure ve generate blokları adıyla veya etiketiyle kapatılır (`end entity FIFO;`, `end process P_SEQ;`). `case`, `if` ve `loop` blokları dengeli kapatılır (`end case;`); bunlara etiket zorunlu değildir.
- Formatter'ın harf ayarları bu standardın karma harf düzenini (ör. `i_CLK`, `c_FIFO_DEPTH`) değiştirmeyecek biçimde yapılır; anahtar sözcükler küçük harfe çevrilebilir (VHDL-ST-FMT-008), tanımlayıcıların harfine dokunulmaz.
- Formatter çalıştırıldığında ikinci kez değişiklik üretmeyecek kadar kararlı ve okunabilir bir başlangıç formatı hedeflenmelidir.

**Hatalı:**

````text
```vhdl
1  signal s_data : std_logic_vector(7 7 downto 0);
2  o_VALID <= s_valid;
```

-- Yukarıdaki markdown fence, satır numarası ve kopyalanmış literal
-- VHDL dosyasına yazılmamalıdır.
````

**Doğru:**

```vhdl
signal s_data : std_logic_vector(7 downto 0);
o_VALID <= s_valid;
```

### VHDL-ST-FMT-005 — Port/generic listesi ve map biçimi

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Entity generic/port listeleri ile generic map/port map blokları tek satıra sıkıştırılmamalı; her öğe ayrı satırda, named association ile ve kapanış parantezi kendi satırında yazılmalıdır.
- **Gerekçe:** Dengeli, satır başı belirgin parantez yapısı otomatik formatlayıcıların parse hatası yapma riskini azaltır ve review sırasında bağlantı hatalarını görünür kılar.

**Hatalı:**

```vhdl
entity FIFO is port(i_CLK:in std_logic;i_RST_N:in std_logic;i_DATA:in std_logic_vector(7 downto 0);o_DATA:out std_logic_vector(7 downto 0)); end FIFO;

u_fifo : entity work.FIFO port map(i_CLK=>i_CLK,i_RST_N=>i_RST_N,i_DATA=>s_wr_data,o_DATA=>s_rd_data);
```

**Doğru:**

```vhdl
entity FIFO is
  port (
    i_CLK   : in  std_logic;
    i_RST_N : in  std_logic;
    i_DATA  : in  std_logic_vector(7 downto 0);
    o_DATA  : out std_logic_vector(7 downto 0)
  );
end entity FIFO;

u_fifo : entity work.FIFO
  port map (
    i_CLK   => i_CLK,
    i_RST_N => i_RST_N,
    i_DATA  => s_wr_data,
    o_DATA  => s_rd_data
  );
```

### VHDL-ST-FMT-006 — Parantez, operatör ve literal kararlılığı

- **Seviye:** Yüksek
- **Denetim:** Araç (derleme) + Otomatik (tekrarlanan literal)
- **Kural:** Karmaşık koşullar, aritmetik ifadeler ve range tanımları formatterı zorlayacak şekilde iç içe ve düzensiz yazılmamalıdır. Tekrarlanan rakam/literal üretim hatası kabul edilemez; sabitler constant ile adlandırılmalıdır.
- **Gerekçe:** Kopyalanmış sayı tokenları veya düzensiz kapanan parantezler hem VHDL parserını hem de formatterı bozarak derlenemez kod üretir.

**Hatalı:**

```vhdl
signal s_word : std_logic_vector(15 15 downto 0);

if ((s_valid = '1') and
(s_ready = '1'
)) then
  s_fire <= '1';
end if;
```

**Doğru:**

```vhdl
constant c_WORD_WIDTH : positive := 16;

signal s_word : std_logic_vector(c_WORD_WIDTH - 1 downto 0);
signal s_fire : std_logic;

s_fire <= '1' when s_valid = '1' and s_ready = '1' else '0';
```

### VHDL-ST-FMT-007 — Agent teslim öncesi format güvenliği kontrolü

- **Seviye:** Yüksek
- **Denetim:** Otomatik + Araç (derleme)
- **Kural:** Agent kod üretirken teslimden önce dosyanın saf VHDL içerdiğini, construct kapatmalarının dengeli olduğunu, parantez/noktalı virgül eksikliği bulunmadığını ve aynı numeric literalın yanlışlıkla kopyalanmadığını kontrol etmelidir.
- **Gerekçe:** TerosHDL gibi editör formatlayıcıları geçersiz veya artefakt içeren kodda doğru davranmak zorunda değildir; sorumluluk önce geçerli ve temiz VHDL üretimindedir.

Teslim Öncesi Mini Kontrol:

- Dosyada yalnızca VHDL kodu ve VHDL yorumları bulunuyor mu?
- Her opening parantezin karşılığı var mı ve kapanış `);` satırı doğru yerde mi?
- Her statement noktalı virgül ile bitiyor mu?
- Entity, architecture ve process kapanışlarında isim etiketi kullanıldı mı?
- Sayısal literallarda tekrar/kopya token var mı: örn. `7 7`, `15 15`, `1000 1000`?

### VHDL-ST-FMT-008 — Anahtar sözcük harfi

- **Seviye:** Düşük
- **Denetim:** Otomatik
- **Kural:** VHDL anahtar sözcükleri (`entity`, `signal`, `process`, `if`, `downto` …), standart kütüphane ve paket adları (`ieee`, `std_logic_1164`) ve standart tip adları (`std_logic`, `unsigned`) küçük harfle yazılır.
- **Gerekçe:** Tanımlayıcıların karma harf düzeni ancak anahtar sözcükler sabit biçimdeyse ayırt edici olur.

### VHDL-ST-COMMENT-002 — Yorum dili

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Kod yorumları ve dosya başlığı proje genelinde tek dilde yazılır. Proje kaynakları dil belirtmiyorsa dil İngilizcedir. Yorumlarda ASCII dışı karakter kullanılmaz.
- **Gerekçe:** Tek dil arama ve incelemeyi kolaylaştırır; ASCII dışı karakterler bazı araçlarda kodlama hatasına yol açar.

## 7. Kütüphane, Tip ve Paket Kullanımı

### VHDL-LIB-001 — Standart kütüphane kullanımı

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** RTL kodlarında ieee.std_logic_1164.all ve ieee.numeric_std.all kullanılmalı; std_logic_arith, std_logic_unsigned ve std_logic_signed kullanılmamalıdır.
- **Gerekçe:** numeric_std kullanımı signed/unsigned aritmetiği açık hale getirir ve araçlar arası taşınabilirliği artırır.

**Hatalı:**

```vhdl
use ieee.std_logic_arith.all;
use ieee.std_logic_unsigned.all;
```

**Doğru:**

```vhdl
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
```

### VHDL-LIB-002 — Açık tip dönüşümü

- **Seviye:** Yüksek
- **Denetim:** Araç
- **Kural:** std_logic_vector üzerinde aritmetik yapılmamalı; signed/unsigned dönüşümleri açıkça yazılmalıdır.
- **Gerekçe:** Implicit dönüşüm beklentileri simülasyon/sentez uyumsuzluğuna ve bakım zorluğuna neden olur.

**Hatalı:**

```vhdl
s_sum <= s_a + s_b; -- s_a/s_b std_logic_vector
```

**Doğru:**

```vhdl
s_sum <= std_logic_vector(unsigned(s_a) + unsigned(s_b));
```

### VHDL-LIB-003 — Integer range sınırlandırması

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** `integer` ve `natural` tipli sinyal, variable ve portlarda `range` her zaman açıkça tanımlanır. Döngü indeksleri ve generic'ler bu kuralın dışındadır.
- **Gerekçe:** Sentez aracının gereksiz genişlikte register üretmesini ve beklenmeyen overflow riskini azaltır.

**Hatalı:**

```vhdl
signal s_index : integer;
```

**Doğru:**

```vhdl
signal s_index : natural range 0 to g_FIFO_DEPTH-1;
```

### VHDL-LIB-004 — Magic number yasağı

- **Seviye:** Yüksek
- **Denetim:** Otomatik (0 ve 1 dışındaki sayısal literal) + İnceleme
- **Kural:** Kod içerisinde anlamı belirsiz sabit sayılar kullanılmamalı; constant veya generic ile isimlendirilmelidir.
- **Gerekçe:** Sabitin anlamı, birimi ve değiştirilebilirliği açık hale gelir.

**Uygulama notları:**

- `0` ve `1` literalleri, `(others => '0')` gibi toplu atamalar ve `g_DATA_WIDTH - 1 downto 0` gibi sınır ifadeleri magic number sayılmaz. Diğer sayısal literaller constant veya generic ile adlandırılır.
- Testbench'te bir test durumu procedure'ünün içinde yalnız o test durumunun uyaranı veya beklenen değeri olan veri literalleri (kaynak maddesinin verdiği adres, veri sözcüğü, alan değeri, uzunluk) magic number sayılmaz: anlamlarını test durumunun açıklama bloğu verir (`Scenario`, `Expected`; VHDL-TB-009). Birden çok test durumunun kullandığı değerler, bekleme ve zaman aşımı süreleri, clock periyodu, genişlikler ve döngü sınırları testbench'te de adlandırılır.

**Hatalı:**

```vhdl
if s_cnt = 999 then
  s_tick <= '1';
end if;
```

**Doğru:**

```vhdl
constant c_BAUD_TICK_MAX : natural := 999;

if s_cnt = c_BAUD_TICK_MAX then
  s_tick <= '1';
end if;
```

### VHDL-LIB-005 — Package kullanım disiplini

- **Seviye:** Orta
- **Denetim:** Araç (döngüsel bağımlılık derlemede) + İnceleme
- **Kural:** Ortak type, subtype, record, constant ve utility fonksiyonlar package içinde toplanmalıdır; package bağımlılıkları döngüsel olmamalıdır.
- **Gerekçe:** Tekrarlı tanımlar azalır ve arayüzler proje genelinde standardize edilir.

**Uygulama notları:**

- Her modülün package bağımlılığı minimum tutulmalıdır.
- Genel proje paketi her modüle gereksizce dahil edilmemelidir; sadece gereken paket kullanılmalıdır.

**Doğru:**

```vhdl
package UART_PKG is
  subtype t_uart_byte is std_logic_vector(7 downto 0);
  constant c_UART_DATA_BITS : natural := 8;
end package UART_PKG;
```

### VHDL-LIB-006 — RTL/pkg ve testbench VHDL standardı ayrımı

- **Seviye:** Yüksek
- **Denetim:** Araç (sentezlenebilir kaynaklar VHDL-93/2002 kipinde derlenir)
- **Kural:** Sentezlenebilir kaynaklar (RTL modülleri ve onların kullandığı paketler) VHDL-93/2002 uyumlu alt küme ile yazılır ve bu kipte derlenir. VHDL-2008 özellikleri yalnızca doğrulama kaynaklarında (testbench, BFM, checker, simülasyon yardımcı paketleri) kullanılır.
- **Gerekçe:** RTL ve package kodlarının farklı sentez araçlarıyla taşınabilir kalması gerekir. Testbenchlerde ise doğrulama verimliliği için VHDL-2008 kullanılabilir.

**Uygulama notları:**

- Simülasyonda sentezlenebilir kaynaklar testbench ile birlikte VHDL-2008 kipinde derlenebilir; 93/2002 uyumu ayrı bir derleme denetimiyle (yalnızca sentezlenebilir kaynaklar, 93/2002 kipinde) gösterilir.

RTL/pkg içinde kaçınılacak VHDL-2008 örnekleri:

```vhdl
-- RTL/pkg içinde kullanma:
P_COMB : process(all)
begin
  s_next <= i_A and i_B;
end process P_COMB;

-- RTL/pkg içinde std.env.stop, external name, force/release,
-- protected type veya generic package kullanma.
```

RTL/pkg için doğru yaklaşım:

```vhdl
P_COMB : process(i_A, i_B)
begin
  s_next <= i_A and i_B;
end process P_COMB;

package UART_PKG is
  subtype t_uart_byte is std_logic_vector(7 downto 0);
  constant c_UART_DATA_BITS : natural := 8;
end package UART_PKG;
```

## 8. Entity/Architecture ve Hiyerarşi Kuralları

### VHDL-ENT-PORTMAP-001 — Named association zorunluluğu

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Port map ve generic map işlemlerinde named association kullanılmalıdır; positional association kullanılmamalıdır.
- **Gerekçe:** Port sırası değişikliklerinde sessiz bağlantı hatalarını önler.

**Hatalı:**

```vhdl
u_fifo : entity work.FIFO
  port map (i_CLK, i_RST_N, s_wr_en, s_data, o_data);
```

**Doğru:**

```vhdl
u_fifo : entity work.FIFO
  port map (
    i_CLK    => i_CLK,
    i_RST_N  => i_RST_N,
    i_WR_EN  => s_wr_en,
    i_DATA   => s_wr_data,
    o_DATA   => o_data
  );
```

### VHDL-ENT-INST-001 — Doğrudan entity instance'ı

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Alt modüller doğrudan entity instance'ıyla bağlanır: `u_<ad> : entity work.<ENTITY_ADI>`; proje kütüphanesinin adı `work` değilse o ad yazılır. Component bildirimi yalnızca kaynak kodu projede bulunmayan vendor primitifleri, şifreli veya derlenmiş IP'ler ve black-box modüller için kullanılır; bildirimin üstündeki yorum bunun nedenini yazar.
- **Gerekçe:** Port uyuşmazlığı derleme anında yakalanır. Component bildirimi entity'nin ikinci bir kopyasıdır ve entity değiştiğinde ondan ayrışabilir.

**Hatalı:**

```vhdl
component UART_RX_CORE is
  port (
    i_CLK  : in  std_logic;
    o_DATA : out std_logic_vector(7 downto 0)
  );
end component UART_RX_CORE;

u_uart_rx : UART_RX_CORE
  port map (
    i_CLK  => i_CLK,
    o_DATA => s_rx_data
  );
```

**Doğru:**

```vhdl
u_uart_rx : entity work.UART_RX_CORE
  port map (
    i_CLK  => i_CLK,
    o_DATA => s_rx_data
  );
```

### VHDL-ENT-GENERIC-001 — Generic doğrulama ve varsayılan değer

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Generic varsayılan değerleri anlamlı olmalı; geçersiz kombinasyonlar assertion ile simülasyonda yakalanmalıdır.
- **Gerekçe:** Parametrelenebilir modüllerde hatalı genişlik/derinlik kullanımı erken yakalanır.

**Doğru:**

```vhdl
assert g_DATA_WIDTH > 0
  report "g_DATA_WIDTH must be greater than zero"
  severity failure;
```

### VHDL-ENT-ARCH-001 — Architecture isimlendirme

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Sentezlenebilir architecture adı `rtl`, testbench architecture adı `tb`, yalnızca simülasyon için yazılmış davranışsal modellerin architecture adı `sim` olur. `behav`, `Behavioral` ve diğer adlar kullanılmaz.
- **Gerekçe:** Kodun sentezlenebilirlik niyeti isimden anlaşılır.

**Hatalı:**

```vhdl
architecture Behavioral of FIFO is
```

**Doğru:**

```vhdl
architecture rtl of FIFO is
```

### VHDL-ENT-INOUT-001 — Internal tri-state yasağı

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** FPGA iç hiyerarşisinde tri-state bus kullanılmamalı; tri-state yalnızca top-level fiziksel IO pinlerinde kullanılmalıdır.
- **Gerekçe:** Modern FPGA iç yapısında tri-state kaynakları genellikle mux olarak sentezlenir; davranış belirsizliği ve kaynak israfı doğurabilir.

**Hatalı:**

```vhdl
s_bus <= s_data_a when s_sel = '0' else (others => 'Z');
```

**Doğru:**

```vhdl
s_bus <= s_data_a when s_sel = '0' else s_data_b;
```

## 9. Process, Reset ve Clock Kuralları

Process, reset ve clock kuralları sentez sonucunun öngörülebilir olması için en kritik kural grubudur. Bu bölümdeki kurallar ihlal edildiğinde latch, gated clock, metastability, timing ve reset belirsizliği riskleri oluşabilir.

### VHDL-PRC-EDGE-001 — Clock edge fonksiyonu

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Senkron processlerde rising_edge(i_CLK) veya falling_edge(i_CLK) kullanılmalıdır. clk'event and clk = '1' kullanılmamalıdır.
- **Gerekçe:** Standart edge fonksiyonları X/Z durumlarını daha güvenli ele alır ve okunabilirliği artırır.

**Hatalı:**

```vhdl
if i_CLK'event and i_CLK = '1' then
  s_cnt <= s_cnt + 1;
end if;
```

**Doğru:**

```vhdl
if rising_edge(i_CLK) then
  s_cnt <= s_cnt + 1;
end if;
```

### VHDL-PRC-COMB-001 — Combinational process sensitivity

- **Seviye:** Yüksek
- **Denetim:** Araç (lint/sentez uyarısı)
- **Kural:** RTL ve package kodlarındaki combinational processlerde tüm okunan sinyaller explicit sensitivity list içinde bulunmalıdır. VHDL-2008 process(all) yalnızca testbench kodlarında kullanılabilir.
- **Gerekçe:** Eksik sensitivity list simülasyon davranışını sentezden farklı hale getirebilir.

**Hatalı:**

```vhdl
P_MUX : process(i_SEL, i_D0)
begin
  if i_SEL = '0' then
    s_y <= i_D0;
  else
    s_y <= i_D1; -- i_D1 listede yok
  end if;
end process;
```

**Doğru:**

```vhdl
P_MUX : process(i_SEL, i_D0, i_D1)
begin
  if i_SEL = '0' then
    s_y <= i_D0;
  else
    s_y <= i_D1;
  end if;
end process P_MUX;
```

### VHDL-PRC-LATCH-001 — Latch önleme

- **Seviye:** Yüksek
- **Denetim:** Araç (sentez uyarısı)
- **Kural:** Combinational processlerde tüm çıkışlara tüm dallarda değer atanmalı veya process başında varsayılan değer verilmelidir.
- **Gerekçe:** Eksik atama latch çıkarımına neden olabilir.

**Hatalı:**

```vhdl
P_DEC : process(i_EN)
begin
  if i_EN = '1' then
    s_valid <= '1';
  end if;
end process P_DEC;
```

**Doğru:**

```vhdl
P_DEC : process(i_EN)
begin
  s_valid <= '0';

  if i_EN = '1' then
    s_valid <= '1';
  end if;
end process P_DEC;
```

### VHDL-PRC-DRIVER-001 — Tek sürücü kuralı

- **Seviye:** Yüksek
- **Denetim:** Araç (elaborasyon/sentez)
- **Kural:** Bir sinyal yalnızca bir process veya bir eşzamanlı atama tarafından sürülür. Top-level IO wrapper'daki tri-state pinler (VHDL-INTF-004) bu kuralın dışındadır.
- **Gerekçe:** Çoklu sürücüler resolved logic ile simülasyonda gizlenebilir, sentezde hata veya istenmeyen mux/tri-state oluşabilir.

**Hatalı:**

```vhdl
P_A : process(i_CLK) begin ... s_flag <= '1'; end process;
P_B : process(i_CLK) begin ... s_flag <= '0'; end process;
```

**Doğru:**

```vhdl
P_FLAG : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    if s_set = '1' then
      s_flag <= '1';
    elsif s_clear = '1' then
      s_flag <= '0';
    end if;
  end if;
end process P_FLAG;
```

### VHDL-PRC-VAR-001 — Variable kullanım sınırı

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Variable kullanımı ancak signal/register/FSM ile gereksinim karşılanamıyorsa tercih edilebilir. Doğrudan çıkış üretmek, state/register niyetini gizlemek veya aynı cycle içinde karmaşık akışı zorlamak için variable kullanılmamalıdır.
- **Gerekçe:** Variable atamaları aynı delta cycle içinde etkili olduğu için tasarım niyetini gizleyebilir; register ve clock cycle davranışı kodda açık görünmelidir.

**Doğru:**

```vhdl
-- Acceptable exception: narrow-scope helper function without side effects.
function fn_xor_reduce(i_value : std_logic_vector) return std_logic is
  variable v_result : std_logic;
begin
  v_result := '0';

  for i in i_value'range loop
    v_result := v_result xor i_value(i);
  end loop;

  return v_result;
end function fn_xor_reduce;
```

### VHDL-PRC-VAR-002 — Variable yerine register/FSM önceliği

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Bir iş akışı signal/register veya FSM ile açıkça ifade edilebiliyorsa variable kullanılmamalıdır. Gerekirse işlem bir sonraki clock cycle içine taşınmalı ve state/register davranışı görünür yazılmalıdır.
- **Gerekçe:** Variable ile aynı cycle içinde çok adımlı davranış kurmak donanımın gerçek register sınırlarını gizler; FSM ve register kullanımı timing, debug ve review açısından daha nettir.

**Hatalı:**

```vhdl
P_CTRL : process(i_CLK)
  variable v_done  : std_logic;
  variable v_count : unsigned(7 downto 0);
begin
  if rising_edge(i_CLK) then
    v_done  := '0';
    v_count := s_count;

    if i_START = '1' then
      v_count := v_count + 1;
      if v_count = c_LAST_COUNT then
        v_done := '1';
      end if;
    end if;

    s_count <= v_count;
    o_DONE  <= v_done;
  end if;
end process P_CTRL;
```

**Doğru:**

```vhdl
type t_ctrl_state is (ST_IDLE, ST_COUNT, ST_DONE);

signal s_state : t_ctrl_state;
signal s_count : unsigned(7 downto 0);
signal s_done  : std_logic;

P_CTRL : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    s_done <= '0';

    case s_state is
      when ST_IDLE =>
        if i_START = '1' then
          s_count <= (others => '0');
          s_state <= ST_COUNT;
        end if;

      when ST_COUNT =>
        if s_count = c_LAST_COUNT then
          s_state <= ST_DONE;
        else
          s_count <= s_count + 1;
        end if;

      when ST_DONE =>
        s_done  <= '1';
        s_state <= ST_IDLE;

      when others =>
        s_state <= ST_IDLE;
    end case;
  end if;
end process P_CTRL;

o_DONE <= s_done;
```

### VHDL-PRC-VAR-003 — Variable ile doğrudan çıkış üretme yasağı

- **Seviye:** Yüksek
- **Denetim:** Otomatik + İnceleme
- **Kural:** Variable modül çıkışını doğrudan üretmek için kullanılmamalıdır. Çıkış combinational ise concurrent assignment veya combinational process içindeki signal ile; registered ise clocked process içindeki register signal ile sürülmelidir.
- **Gerekçe:** Çıkış davranışının register mı combinational mı olduğu koddan açıkça okunmalıdır. Variable bu ayrımı gizlediğinde simülasyon dalga formu ve sentezlenen donanım niyeti zor takip edilir.

**Hatalı:**

```vhdl
P_READY : process(i_CLK)
  variable v_ready : std_logic;
begin
  if rising_edge(i_CLK) then
    v_ready := not s_fifo_full;
    o_READY <= v_ready;
  end if;
end process P_READY;
```

**Doğru:** combinational çıkış

```vhdl
o_READY <= not s_fifo_full;
```

**Doğru:** registered çıkış

```vhdl
P_READY : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    if s_rst = '1' then
      s_ready_r <= '0';
    else
      s_ready_r <= not s_fifo_full;
    end if;
  end if;
end process P_READY;

o_READY <= s_ready_r;
```

### VHDL-RST-001 — Reset politikası

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Her modülde reset tipi açıkça belirlenmelidir: senkron reset veya asynchronous assert/synchronous release. Aynı clock domain içinde tutarlı reset yaklaşımı kullanılmalıdır.
- **Gerekçe:** Reset belirsizliği power-up davranışı, CDC ve timing analizinde ciddi risk oluşturur.

**Uygulama notları:**

- Sadece gerekli registerlar resetlenmelidir.
- Datapath pipeline registerları gerekmiyorsa resetlenmeyebilir; valid bit resetlenmelidir.
- Reset polaritesi isimde açık olmalıdır.

**Doğru:**

```vhdl
P_SEQ : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    if s_rst = '1' then
      s_valid_r <= '0';
    else
      s_valid_r <= i_VALID;
      s_data_r  <= i_DATA;
    end if;
  end if;
end process P_SEQ;
```

### VHDL-RST-002 — Asenkron reset şablonu

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Asenkron reset kullanılacaksa assertion asenkron, deassertion ilgili clock domain içinde senkron hale getirilmelidir.
- **Gerekçe:** Reset çıkışındaki metastability riskini azaltır.

**Uygulama notları:**

- External reset doğrudan çok sayıda registerın async reset pinine verilmeden önce reset synchronizer ile değerlendirilmelidir.
- Asenkron resetin timing/CDC raporları ayrıca incelenmelidir.

**Doğru:**

```vhdl
P_RST_SYNC : process(i_CLK, i_RST_N)
begin
  if i_RST_N = '0' then
    s_rst_meta <= '1';
    s_rst_sync <= '1';
  elsif rising_edge(i_CLK) then
    s_rst_meta <= '0';
    s_rst_sync <= s_rst_meta;
  end if;
end process P_RST_SYNC;
```

### VHDL-CLK-001 — Gated clock yasağı

- **Seviye:** Yüksek
- **Denetim:** Araç + İnceleme
- **Kural:** RTL içinde clock sinyali LUT/mantık ile kapılanmamalıdır. Clock enable kullanılmalıdır.
- **Gerekçe:** Gated clock glitch, skew, timing ve clock tree problemleri oluşturur.

**Hatalı:**

```vhdl
s_clk_gated <= i_CLK and s_enable;

process(s_clk_gated) begin
  if rising_edge(s_clk_gated) then
    s_data_r <= i_DATA;
  end if;
end process;
```

**Doğru:**

```vhdl
P_DATA_REG : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    if s_enable = '1' then
      s_data_r <= i_DATA;
    end if;
  end if;
end process P_DATA_REG;
```

### VHDL-CLK-002 — Generated clock kullanımı

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** RTL ile clock bölücü oluşturup yeni clock domain gibi kullanmak yerine clock enable veya FPGA clocking kaynakları kullanılmalıdır.
- **Gerekçe:** Sıradan logic ile üretilen clocklar timing closure ve CDC açısından risklidir.

**Uygulama notları:**

- Gerçek yeni clock gerekiyorsa PLL/MMCM/BUFG gibi cihaz kaynakları kullanılmalı ve constraint dosyasında tanımlanmalıdır.
- Düşük hızda işlem için tick/enable sinyali tercih edilmelidir.

**Hatalı:**

```vhdl
s_slow_clk <= s_counter(7);
process(s_slow_clk) begin ... end process;
```

**Doğru:**

```vhdl
s_tick <= '1' when s_counter = c_DIV_MAX else '0';

P_SLOW_LOGIC : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    if s_tick = '1' then
      -- low-rate processing
    end if;
  end if;
end process P_SLOW_LOGIC;
```

## 10. FSM Tasarım Kuralları

### VHDL-FSM-001 — Process başına tek FSM

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Her process içinde en fazla bir FSM bulunmalıdır. İç içe FSM veya aynı process içinde iki bağımsız FSM kullanılmamalıdır.
- **Gerekçe:** Kontrol akışını okunabilir, test edilebilir ve timing açısından yönetilebilir tutar.

**Uygulama notları:**

- Alt iş akışı gerekiyorsa ayrı FSM ve açık handshake sinyalleri kullanılmalıdır.
- FSM state register ve next-state mantığı tek veya iki process stilinden biriyle tutarlı yazılmalıdır.

**Doğru:**

```vhdl
-- Ana FSM
P_MAIN_FSM : process(i_CLK) begin ... end process P_MAIN_FSM;

-- Alt FSM
P_SUB_FSM  : process(i_CLK) begin ... end process P_SUB_FSM;
```

### VHDL-FSM-002 — Eksiksiz state tanımı

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** FSM içindeki tüm state değerleri case içinde açıkça ele alınmalıdır.
- **Gerekçe:** Eksik state tanımı simülasyonda görünmeyen latch veya kilitlenme riskini artırır.

**Hatalı:**

```vhdl
case s_state is
  when ST_IDLE => ...
  when ST_RUN  => ...
  -- ST_DONE yok
end case;
```

**Doğru:**

```vhdl
case s_state is
  when ST_IDLE => ...
  when ST_RUN  => ...
  when ST_DONE => ...
  when others  =>
    s_state <= ST_ERROR;
end case;
```

### VHDL-FSM-003 — when others kurtarma davranışı

- **Seviye:** Yüksek
- **Denetim:** Otomatik (`when others => null` yasağı) + İnceleme
- **Kural:** FSM case ifadesinde when others dalı null bırakılmamalı; güvenli başlangıç veya hata state değerine yönlendirilmelidir.
- **Gerekçe:** Illegal state oluştuğunda tasarımın deterministik şekilde toparlanmasını sağlar.

**Uygulama notları:**

- Sayım tipli (enum) FSM'de bütün değerler kodlanmışsa sentez aracı `when others` dalını kaldırabilir; bu dal tek başına donanımda geçersiz durumdan toparlanmayı garanti etmez. Gereksinim geçersiz durumdan toparlanmayı istiyorsa hedef aracın güvenli FSM özniteliği (ör. Vivado `fsm_safe_state`) kullanılır ve VHDL-SYN-004'e göre belgelenir.
- Hata durumu ve hata bayrağı mimaride tanımlı değilse 2.4 uygulanır: tasarımcı yeni durum veya bayrak eklemez; `when others` dalı mevcut güvenli başlangıç durumuna döner.

**Hatalı:**

```vhdl
when others => null;
```

**Doğru:**

```vhdl
when others =>
  s_state      <= ST_ERROR;
  s_error_flag <= '1';
```

### VHDL-FSM-004 — FSM çıkışlarının kayıtlanması

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Dış arayüze (modül portuna) çıkan FSM çıkışları register'lıdır. Kombinasyonel (Mealy) çıkış kullanılan her yer ve gerekçesi dosya başlığının `Notes` alanında belirtilir.
- **Gerekçe:** Combinational FSM çıkışları glitch üretebilir ve timing yolunu uzatabilir.

**Uygulama notları:**

- Protokol valid/ready sinyallerinde registered valid çoğu zaman daha güvenlidir.

**Doğru:**

```vhdl
if rising_edge(i_CLK) then
  o_VALID <= '0';
  case s_state is
    when ST_SEND =>
      o_VALID <= '1';
    when others =>
      o_VALID <= '0';
  end case;
end if;
```

### VHDL-FSM-005 — Timeout ve hata yönetimi

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Dış koşulu veya başka bir modülün cevabını bekleyen her FSM durumu için ya bir timeout geçişi bulunur ya da timeout gerekmediğinin gerekçesi (ör. arayüz sözleşmesi cevabı garanti ediyor) dosya başlığının `Notes` alanında yazılır. Timeout süresi ve timeout sonrası davranış mimaride tanımlı değilse 2.4 uygulanır.
- **Gerekçe:** Beklenen sinyal hiç gelmezse FSM sonsuza kadar kilitlenmemelidir.

**Doğru:**

```vhdl
when ST_WAIT_RESP =>
  if i_RESP_VALID = '1' then
    s_state <= ST_DONE;
  elsif s_timeout = '1' then
    s_state <= ST_ERROR;
  end if;
```

## 11. CDC ve Reset Domain Crossing Kuralları

CDC kuralları, farklı clock domainleri arasındaki sinyal geçişlerini güvenli hale getirmek için zorunludur. Her CDC yapısı tasarımda açıkça görünmeli ve doğrulama/timing akışında izlenebilir olmalıdır.

### VHDL-CDC-001 — CDC sinyali doğrudan kullanılmamalıdır

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Bir clock domaininden gelen sinyal başka clock domaininde doğrudan kullanılmamalıdır.
- **Gerekçe:** Metastability ve veri tutarsızlığı riskini azaltmak için CDC yapısı açıkça tasarlanmalıdır.

**Uygulama notları:**

- CDC sinyalleri isimde veya yorumda belirtilmelidir.
- CDC raporları review çıktısına eklenmelidir.

**Hatalı:**

```vhdl
-- i_ASYNC_FLAG farklı clock domaininden geliyor
if rising_edge(i_CLK) then
  s_flag_r <= i_ASYNC_FLAG;
end if;
```

**Doğru:**

```vhdl
-- i_ASYNC_FLAG is synchronized with two flip-flops in the i_CLK domain
P_FLAG_SYNC : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    s_flag_meta <= i_ASYNC_FLAG;
    s_flag_sync <= s_flag_meta;
  end if;
end process P_FLAG_SYNC;
```

### VHDL-CDC-002 — Tek bit seviye senkronizer

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Tek bit seviye sinyalleri için en az iki flip-floplu synchronizer kullanılmalıdır.
- **Gerekçe:** Metastability olasılığını pratik olarak azaltır.

**Uygulama notları:**

- Senkronizer registerlarına vendor attribute eklenebilir; attribute kullanımı dokümante edilmelidir.
- Senkronizer çıkışı edge detect yapılacaksa çıkış bir register daha geciktirilebilir.

**Doğru:**

```vhdl
signal s_async_meta : std_logic;
signal s_async_sync : std_logic;

P_SYNC : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    s_async_meta <= i_ASYNC_IN;
    s_async_sync <= s_async_meta;
  end if;
end process P_SYNC;
```

### VHDL-CDC-003 — Pulse CDC

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Tek clockluk pulse sinyalleri doğrudan diğer domaine geçirilmemeli; toggle synchronizer, handshake veya pulse stretcher kullanılmalıdır.
- **Gerekçe:** Hedef clock pulse süresini yakalayamayabilir; event kaybı oluşabilir.

**Hatalı:**

```vhdl
-- kaynak domainde 1 clock pulse
o_start_pulse <= s_start;
```

**Doğru:**

```vhdl
-- Source domain (i_CLK_SRC): toggle on each event
P_TOGGLE_SRC : process(i_CLK_SRC)
begin
  if rising_edge(i_CLK_SRC) then
    if s_event_pulse = '1' then
      s_toggle_src <= not s_toggle_src;
    end if;
  end if;
end process P_TOGGLE_SRC;

-- Destination domain (i_CLK_DST): synchronize, then detect the edge
P_TOGGLE_DST : process(i_CLK_DST)
begin
  if rising_edge(i_CLK_DST) then
    s_toggle_meta <= s_toggle_src;
    s_toggle_sync <= s_toggle_meta;
    s_toggle_sync_r <= s_toggle_sync;
  end if;
end process P_TOGGLE_DST;

s_event_dst_pulse <= s_toggle_sync xor s_toggle_sync_r;
```

### VHDL-CDC-004 — Çok bitli veri CDC

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Çok bitli bus sinyalleri iki FF ile ayrı ayrı senkronize edilmemelidir. Handshake, gray counter veya async FIFO kullanılmalıdır.
- **Gerekçe:** Bitler farklı cyclelarda oturabilir ve geçersiz veri kombinasyonları oluşabilir.

**Hatalı:**

```vhdl
for i in 0 to 7 loop
  s_bus_sync(i) <= s_bus_meta(i);
end loop;
```

**Doğru:**

```vhdl
-- Multi-bit data crosses through an async FIFO or a valid/ack handshake.
u_async_fifo : entity work.ASYNC_FIFO
  port map (...);
```

### VHDL-CDC-005 — Reset domain crossing

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Bir reset sinyali birden fazla clock domaini etkiliyorsa her domain için ayrı reset synchronizer kullanılmalıdır.
- **Gerekçe:** Reset release anında domainler arası kontrol sinyalleri metastable olabilir.

**Doğru:**

```vhdl
u_rst_sync_a : entity work.RESET_SYNC
  port map (
    i_CLK   => i_CLK_A,
    i_RST_N => i_RST_N,
    o_RST   => s_rst_a
  );

u_rst_sync_b : entity work.RESET_SYNC
  port map (
    i_CLK   => i_CLK_B,
    i_RST_N => i_RST_N,
    o_RST   => s_rst_b
  );
```

## 12. Aritmetik, Fixed-Point ve Bit Genişliği Kuralları

### VHDL-ARITH-001 — signed/unsigned ayrımı

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Aritmetik niyet signed veya unsigned tipiyle açıkça belirtilmelidir.
- **Gerekçe:** İşaretli/işaretsiz karışıklık sayısal hatalara yol açar.

**Hatalı:**

```vhdl
signal s_value : std_logic_vector(15 downto 0); -- aritmetik yapılıyor ama signed mı unsigned mı belirsiz
```

**Doğru:**

```vhdl
signal s_phase_error : signed(15 downto 0);
signal s_sample_cnt   : unsigned(15 downto 0);
```

### VHDL-ARITH-002 — Bit genişliği ve resize

- **Seviye:** Yüksek
- **Denetim:** Araç (genişlik uyarıları) + İnceleme
- **Kural:** Toplama, çıkarma, çarpma ve karşılaştırmalarda operand genişlikleri açıkça yönetilmeli; resize kullanılmalıdır.
- **Gerekçe:** Taşma, truncation ve tool uyarıları önlenir.

**Hatalı:**

```vhdl
s_sum <= s_a + s_b; -- genişlik ve carry belirsiz
```

**Doğru:**

```vhdl
s_sum_ext <= resize(s_a, s_sum_ext'length) + resize(s_b, s_sum_ext'length);
s_sum     <= s_sum_ext(s_sum'range);
s_carry   <= s_sum_ext(s_sum_ext'high);
```

### VHDL-ARITH-003 — Overflow politikası

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Her aritmetik blok için overflow davranışı tanımlanmalıdır: wrap, saturate, clip, flag veya hata state.
- **Gerekçe:** Sayısal algoritmalarda beklenmeyen wrap davranışı sistem seviyesinde ciddi hatalara yol açabilir.

**Uygulama notları:**

- Kontrol algoritmalarında saturation çoğu zaman wrap davranışından daha güvenlidir.
- Overflow flag register map veya BIT mekanizmasına bağlanabilir.

**Doğru:**

```vhdl
if s_sum_ext > c_MAX_VALUE then
  s_result <= c_MAX_VALUE;
  s_ovf    <= '1';
else
  s_result <= s_sum_ext(s_result'range);
  s_ovf    <= '0';
end if;
```

### VHDL-ARITH-004 — Fixed-point ölçek dokümantasyonu

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Fixed-point sinyallerin Q formatı, ölçek katsayısı, rounding ve saturation davranışı isimde veya yorumda dokümante edilmelidir.
- **Gerekçe:** Algoritma doğrulama, MATLAB/Python model karşılaştırması ve bakım için ölçek bilgisi kritiktir.

**Uygulama notları:**

- Örnek isim: s_gain_q1_15, s_angle_q3_13.
- Package içinde subtype ve yorum kullanılması tavsiye edilir.

**Doğru:**

```vhdl
subtype t_q1_15 is signed(15 downto 0); -- 1 sign/integer bit + 15 fractional bit
signal s_gain_q1_15 : t_q1_15;
```

### VHDL-ARITH-005 — Division/modulo kontrollü kullanım

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** RTL içinde bölme ve modulo işlemleri yalnızca sabit ve analiz edilmiş durumlarda veya özel IP/pipeline ile kullanılmalıdır.
- **Gerekçe:** Genel bölme operatörü yüksek kaynak ve uzun timing yolu oluşturabilir.

**Uygulama notları:**

- 2^N bölme için shift kullanılmalıdır.
- Sabit bölme gerekiyorsa çarpma/shift yaklaşımı veya IP değerlendirilmelidir.
- Modulo sayaçlarda karşılaştırma ve reset yaklaşımı tercih edilmelidir.

**Hatalı:**

```vhdl
s_q <= s_a / s_b; -- s_b değişken
```

**Doğru:**

```vhdl
if s_cnt = c_MOD_VALUE-1 then
  s_cnt <= (others => '0');
else
  s_cnt <= s_cnt + 1;
end if;
```

### VHDL-ARITH-006 — Çarpma/DSP kullanımı

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Çarpma içeren datapathlerde bit genişliği, pipeline derinliği ve DSP kullanımı tasarım dokümanında belirtilmelidir.
- **Gerekçe:** DSP çıkarımı ve timing closure araç ayarlarına bağlı olabilir.

**Uygulama notları:**

- Geniş çarpımlar pipeline edilmelidir.
- Sabit katsayılı çarpımlarda shift-add veya DSP kullanımı karşılaştırılmalıdır.

**Doğru:**

```vhdl
-- 16x16 multiply, 2-stage pipeline, DSP inference expected
s_mul_p0 <= signed(i_A) * signed(i_B);
s_mul_p1 <= s_mul_p0;
```

## 13. Bellek, FIFO ve Buffer Kuralları

### VHDL-MEM-001 — RAM inference şablonu

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** BRAM/URAM/LUTRAM çıkarımı için hedef araç tarafından önerilen standart RAM şablonları kullanılmalıdır.
- **Gerekçe:** RAM inference araç ve yazım stiline duyarlıdır; yanlış stil kaynak ve timing problemleri doğurabilir.

**Uygulama notları:**

- Senkron read port tercih edilmelidir.
- RAM tipi attribute ile zorlanıyorsa gerekçe yazılmalıdır.

**Doğru:**

```vhdl
type t_ram is array (0 to g_DEPTH - 1) of std_logic_vector(g_WIDTH - 1 downto 0);
signal s_ram : t_ram;

P_RAM : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    if i_WR_EN = '1' then
      s_ram(to_integer(unsigned(i_WR_ADDR))) <= i_WR_DATA;
    end if;
    o_RD_DATA <= s_ram(to_integer(unsigned(i_RD_ADDR)));
  end if;
end process P_RAM;
```

### VHDL-MEM-002 — Read-during-write davranışı

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Aynı adrese aynı cycle içinde read/write yapılırsa davranış açıkça tanımlanmalıdır: write-first, read-first veya no-change.
- **Gerekçe:** Farklı FPGA aileleri ve sentez araçları varsayılan davranışta farklılık gösterebilir.

**Uygulama notları:**

- Bu davranış testbench ile doğrulanmalıdır.
- Vendor primitive kullanılıyorsa ilgili mode dokümante edilmelidir.

> Kontrol: Kod review sırasında RAM için aynı adrese read/write senaryosu mutlaka sorulmalıdır.

### VHDL-MEM-003 — FIFO kullanımı

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Farklı hızdaki üretici/tüketici bloklar arasında FIFO veya açık backpressure mekanizması kullanılmalıdır.
- **Gerekçe:** Veri kaybı, overflow ve underflow riskini azaltır.

**Uygulama notları:**

- FIFO full/empty/valid/ready davranışı net olmalıdır.
- Overflow/underflow flagleri gerekiyorsa sticky yapılmalıdır.

**Doğru:**

```vhdl
-- Producer side: write only when the FIFO has room
s_fifo_wr_en <= s_src_valid and not s_fifo_full;
s_src_ready  <= not s_fifo_full;
-- Consumer side: read only when data is available
s_fifo_rd_en <= s_dst_ready and not s_fifo_empty;
```

### VHDL-MEM-004 — Array sınırları ve index güvenliği

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Array indexleri range kontrollü olmalı; to_integer dönüşümlerinde genişlik ve sınır güvenliği değerlendirilmelidir.
- **Gerekçe:** Simulation range error ile synthesis davranışı arasında fark oluşması önlenir.

**Doğru:**

```vhdl
if unsigned(i_ADDR) < g_DEPTH then
  s_data <= s_ram(to_integer(unsigned(i_ADDR)));
else
  s_data <= (others => '0');
end if;
```

## 14. Arayüz ve Protokol Kuralları

### VHDL-INTF-001 — Valid/ready handshake standardı

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Stream veri arayüzlerinde valid/ready handshake açık ve tutarlı kullanılmalıdır. Transfer, valid=1 ve ready=1 olduğu cycle gerçekleşir.
- **Gerekçe:** Backpressure ve veri kaybı yönetimi standartlaşır.

**Uygulama notları:**

- valid, veri geçerli olduğu sürece asserted kalmalıdır.
- ready combinational olabilir ancak timing riski varsa registerlanmalıdır.
- Payload, valid=1 iken transfer gerçekleşene kadar stabil kalmalıdır.

**Hatalı:**

```vhdl
-- valid bir cycle pulse, ready gelmezse veri kaybolur
o_VALID <= s_new_data;
```

**Doğru:**

```vhdl
-- Output register: o_VALID and o_DATA are driven from s_valid_r and s_data_r.
-- An out port is never read inside the entity (VHDL-93/2002, VHDL-LIB-006).
P_OUT_REG : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    if s_rst = '1' then
      s_valid_r <= '0';
    elsif s_valid_r = '1' and i_READY = '0' then
      null;  -- hold valid and data until the transfer happens
    elsif s_new_data = '1' then
      s_data_r  <= s_next_data;
      s_valid_r <= '1';
    else
      s_valid_r <= '0';
    end if;
  end if;
end process P_OUT_REG;

o_VALID <= s_valid_r;
o_DATA  <= s_data_r;
```

### VHDL-INTF-002 — Pulse sinyali standardı

- **Seviye:** Orta
- **Denetim:** Otomatik (son ek) + İnceleme
- **Kural:** Tek cycle pulse sinyalleri isimde _pulse veya _stb suffixiyle belirtilmeli ve hangi clock domainine ait olduğu açık olmalıdır.
- **Gerekçe:** Pulse süresi ve domain bilgisi tasarım entegrasyonunda kritiktir.

**Doğru:**

```vhdl
signal s_cmd_start_pulse : std_logic; -- i_CLK domain, one-cycle pulse
```

### VHDL-INTF-003 — Register map güvenli güncelleme

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Çalışan algoritmayı etkileyen register/RAM parametreleri güvenli update noktasında commit edilmelidir; mid-frame değişim engellenmelidir.
- **Gerekçe:** Algoritma girişlerinin frame ortasında değişmesi deterministik olmayan sonuç üretir.

**Uygulama notları:**

- Shadow register + commit pulse yaklaşımı tercih edilebilir.
- Update kabul/ret durumu status flag ile raporlanmalıdır.

**Doğru:**

```vhdl
if s_frame_idle = '1' and s_cfg_commit = '1' then
  s_active_gain <= s_shadow_gain;
end if;
```

### VHDL-INTF-004 — Top-level IO ayrımı

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Fiziksel pinlere giden sinyaller top-level veya IO wrapper içinde toplanmalıdır.
- **Gerekçe:** IO standard, tri-state, delay primitive ve pin constraint yönetimi merkezi hale gelir.

**Doğru:**

```vhdl
-- Core: separate output, output-enable and input ports
o_SDA_OUT <= s_sda_out;
o_SDA_OE  <= s_sda_oe;
s_sda_in  <= i_SDA_IN;

-- Top-level IO wrapper: the only tri-state, on the physical pin
io_SDA        <= s_core_sda_out when s_core_sda_oe = '1' else 'Z';
s_core_sda_in <= io_SDA;
```

## 15. Güvenlik, Güvenilirlik ve Hata Yönetimi

### VHDL-SAFE-001 — Güvenli varsayılan değerler

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Reset, illegal state, invalid command ve default dallarda çıkışlar güvenli değerlere çekilmelidir.
- **Gerekçe:** Beklenmeyen durumda sistemin tehlikeli çıkış üretmesi engellenir.

**Doğru:**

```vhdl
o_DAC_EN     <= '0';
o_TX_VALID   <= '0';
s_error_flag <= '1';
```

### VHDL-SAFE-002 — Hata flag davranışı

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Hata flaglerinin sticky mi yoksa pulse mı olduğu isimde, yorumda veya register map dokümanında açıkça belirtilmelidir.
- **Gerekçe:** Hata olaylarının host veya üst kontrol tarafından kaçırılmasını önler.

**Uygulama notları:**

- Kritik hatalar sticky flag olmalıdır.
- Clear mekanizması kontrollü ve izlenebilir olmalıdır.

**Doğru:**

```vhdl
-- Sticky until host writes clear bit
if s_fifo_overflow = '1' then
  s_fifo_overflow_sticky <= '1';
elsif s_clear_errors = '1' then
  s_fifo_overflow_sticky <= '0';
end if;
```

### VHDL-SAFE-003 — Assertion kullanımı

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Simülasyonda yakalanması gereken geçersiz generic, protokol ihlali ve illegal durumlar için assert kullanılmalıdır.
- **Gerekçe:** Hatalar erken aşamada, waveform incelemesine gerek kalmadan görünür olur.

**Uygulama notları:**

- Sentez dışı assertionlar synthesis translate_off/on ile ayrılabilir.
- Severity seviyesi failure, error, warning veya note olarak bilinçli seçilmelidir.

**Doğru:**

```vhdl
assert not (i_VALID = '1' and s_fifo_full = '1')
  report "Input valid while FIFO is full"
  severity error;
```

### VHDL-SAFE-004 — X/U gizlememe

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Testbench veya RTL, X/U durumlarını gereksiz defaultlarla gizlememeli; simülasyonda bilinmeyen değerler mümkün olduğunca yakalanmalıdır.
- **Gerekçe:** Başlatılmamış sinyal veya eksik reset problemleri erken görünür olur.

**Uygulama notları:**

- Testbench reset sequence net olmalıdır.
- RTL defaultları güvenli davranış için verilmeli, simülasyon hatalarını saklamak için verilmemelidir.

> Kontrol: Waveformda X/U görülmesi otomatik olarak kötü değildir; çoğu zaman reset veya initialization eksikliğini işaret eder.

## 16. Sentez, Timing ve Kaynak Kullanımı

### VHDL-SYN-001 — Sentezlenebilir RTL subset

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** RTL dosyalarında after, wait for, file I/O, textio ve gerçek zaman gecikmeleri kullanılmamalıdır. Bunlar yalnızca testbench içinde kullanılabilir.
- **Gerekçe:** Sentezlenemeyen yapıların RTL içine karışması build kırılmasına veya simülasyon/sentez ayrışmasına neden olur.

**Hatalı:**

```vhdl
s_data <= i_DATA after 10 ns;
```

**Doğru:**

```vhdl
if rising_edge(i_CLK) then
  s_data_r <= i_DATA;
end if;
```

### VHDL-SYN-002 — Loop sınırları

- **Seviye:** Yüksek
- **Denetim:** Araç
- **Kural:** Sentezlenebilir for loop sınırları statik veya generic ile belirlenmiş olmalıdır. Veri bağımlı sınırsız while loop kullanılmamalıdır.
- **Gerekçe:** Sentez aracı donanımı elaboration sırasında açar; sınırı belirsiz loop donanıma çevrilemez.

**Hatalı:**

```vhdl
while s_data /= 0 loop
  s_data <= s_data - 1;
end loop;
```

**Doğru:**

```vhdl
P_SHIFT : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    for i in 1 to g_DATA_WIDTH - 1 loop
      s_shift_reg(i) <= s_shift_reg(i - 1);
    end loop;
    s_shift_reg(0) <= i_SERIAL_IN;
  end if;
end process P_SHIFT;
```

### VHDL-SYN-003 — Pipeline ve timing closure

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Geniş combinational aritmetik, uzun mux zinciri veya çok katmanlı karşılaştırma yolları pipeline edilmelidir.
- **Gerekçe:** Timing slack problemlerinin erken tasarım aşamasında önlenmesini sağlar.

**Uygulama notları:**

- Kritik modüller için hedef clock frekansı header veya tasarım dokümanında belirtilmelidir.
- Pipeline latency arayüz sözleşmesinde dokümante edilmelidir.

**Doğru:**

```vhdl
-- Stage 0: input register
s_a_r <= i_A;
s_b_r <= i_B;

-- Stage 1: multiply
s_mul_r <= signed(s_a_r) * signed(s_b_r);

-- Stage 2: accumulate
s_acc_r <= resize(s_acc_r, 32) + resize(s_mul_r, 32);
```

### VHDL-SYN-004 — Tool/vendor attribute yönetimi

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Vendor-specific attribute ve primitive kullanımı merkezi, yorumlu ve gerekçeli olmalıdır.
- **Gerekçe:** Taşınabilirlik kaybı bilinçli hale gelir ve porting sırasında neyin değişeceği anlaşılır.

**Uygulama notları:**

- ASYN_REG, ram_style, keep, dont_touch gibi attribute kullanımları review edilmelidir.
- Attribute gereksizse kaldırılmalıdır; hataları gizlemek için kullanılmamalıdır.

**Doğru:**

```vhdl
attribute ASYNC_REG : string;
attribute ASYNC_REG of s_async_meta : signal is "TRUE";
attribute ASYNC_REG of s_async_sync : signal is "TRUE";
```

### VHDL-SYN-005 — Constraint uyumluluğu

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Yeni clock, false path, multicycle path, async input veya generated clock oluşturan her RTL değişikliği constraint dosyasıyla birlikte değerlendirilmelidir.
- **Gerekçe:** RTL ve timing constraint ayrışırsa timing raporu yanıltıcı olur.

**Uygulama notları:**

- CDC modülleri false path/async reg constraintleri açısından kontrol edilmelidir.
- Multicycle path yalnızca gerçek protokol garantisi varsa kullanılmalıdır.

> Kontrol: Kod review checklistinde “constraint etkisi var mı?” sorusu zorunlu olmalıdır.

## 17. Testbench ve Doğrulama Kuralları

### VHDL-TB-001 — Self-checking testbench

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Testbench yalnızca waveform üretmemeli; beklenen çıktıyı kontrol eden assertion veya scoreboard içermelidir.
- **Gerekçe:** Regresyon testleri otomatik pass/fail sonucu üretmelidir.

**Doğru:**

```vhdl
assert o_DATA = c_EXPECTED_DATA
  report "DATA mismatch"
  severity error;
```

### VHDL-TB-002 — Clock/reset generator standardı

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Testbenchlerde clock ve reset üretimi standart procedure veya process ile yapılmalıdır.
- **Gerekçe:** Tüm testlerde tutarlı başlangıç koşulu sağlar.

**Doğru:**

```vhdl
P_CLK_GEN : process
begin
  s_clk <= '0';
  wait for c_CLK_PERIOD / 2;
  s_clk <= '1';
  wait for c_CLK_PERIOD / 2;
end process P_CLK_GEN;
```

### VHDL-TB-003 — Stimulus ve checker ayrımı

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Testbenchte stimulus üretimi, DUT instantiation ve checker/scoreboard mantığı mümkün olduğunca ayrılmalıdır.
- **Gerekçe:** Testbench bakımını ve yeni senaryo eklemeyi kolaylaştırır.

**Uygulama notları:**

- Büyük testbenchlerde transaction procedureleri package içine alınabilir.
- Test senaryoları VHDL-TB-008'e göre test durumu olarak yazılır ve adlandırılır.

> Kontrol: Stimulus karmaşık hale gelirse testbench de tasarım kadar disiplin gerektirir.

### VHDL-TB-004 — Golden model ve tolerans

- **Seviye:** Orta
- **Denetim:** İnceleme
- **Kural:** Sayısal algoritma testlerinde beklenen sonuç golden modelden alınmalı; fixed-point toleransları açıkça belirtilmelidir.
- **Gerekçe:** Bit-true doğrulama ve algoritma/RTL ayrışmasını yakalamak için gereklidir.

**Uygulama notları:**

- Golden model Python/MATLAB olabilir; test vektörleri versiyon kontrolünde tutulmalıdır.
- Floating/fixed dönüşümlerde tolerans veya exact match kriteri dokümante edilmelidir.

**Doğru:**

```vhdl
assert abs(to_integer(s_rtl_out) - v_expected) <= c_ALLOWED_ERROR_LSB
  report "Fixed-point error exceeds tolerance"
  severity error;
```

### VHDL-TB-005 — File I/O yalnızca testbench

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** textio/file I/O yapıları RTL içinde değil yalnızca testbench veya simülasyon yardımcı paketlerinde kullanılmalıdır.
- **Gerekçe:** Sentezlenebilir kod ile simülasyon kodunun ayrılmasını sağlar.

**Hatalı:**

```vhdl
-- RTL içinde
file f_in : text open read_mode is "data.txt";
```

**Doğru:**

```vhdl
-- Testbench içinde
file f_in : text open read_mode is "stimulus.txt";
```

### VHDL-TB-006 — Testbenchlerde VHDL-2008 kullanımı

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Testbench, bus functional model, checker, scoreboard ve simülasyon yardımcı package kodları VHDL-2008 ile yazılabilir. Bu izin sentezlenebilir kaynaklara (VHDL-LIB-006) taşınmaz.
- **Gerekçe:** VHDL-2008 testbenchlerde daha okunabilir self-checking yapı, std.env.stop/finish, process(all) ve gelişmiş doğrulama yardımcıları sağlar; ancak sentezlenebilir kaynakların taşınabilirliği korunmalıdır.

**Doğru:**

```vhdl
library std;
use std.env.all;

-- ...
-- End of the test case: stop the simulation (VHDL-2008 std.env).
s_sim_done <= true;
stop;
```

Tam testbench iskeleti: Ek A.5.

### VHDL-TB-007 — Testbench iskeleti ve dosya düzeni

- **Seviye:** Orta
- **Denetim:** Otomatik (sıra, process etiketleri) + İnceleme
- **Kural:** Her DUT için bir testbench iskeleti yazılır ve şu sırayı izler: (1) dosya başlığı; `Entity` alanı testbench'i, `Description` alanı DUT'u ve dosyadaki bütün test durumlarının listesini, `Notes` alanı sürekli checker kontrollerini yazar; (2) kütüphaneler; (3) portsuz testbench entity'si; ilk generic'i `g_TEST_ID : string`'tir, bir test durumunun koşumu başka değer gerektirdiğinde (DUT generic değeri, negatif elaboration, beklenen assertion) varsayılan değeri olan koşum generic'leri eklenebilir; (4) bildirimler: constant'lar (saat periyodu, reset süresi, test süre sınırı, DUT generic değerleri), DUT sinyalleri DUT port gruplarıyla aynı sırada ve aynı grup yorumlarıyla, testbench kontrol sinyalleri; (5) gövde bölümleri bu sırayla: `Device under test` (`u_dut`), `Clock and reset` (`P_CLK_GEN`, `P_RST_GEN`), `Test cases` (`P_STIMULUS`), `Checkers` (`P_CHECKER` veya scoreboard), `Watchdog` (`P_WATCHDOG`). Saat, reset, sürücü, checker ve watchdog iskelette bir kez yazılır; test durumları bunları paylaşır. Test durumu procedure'leri ve `pr_check` procedure'ü `P_STIMULUS` process'inin bildirim bölümünde tanımlanır.
- **Gerekçe:** Ortak iskelet tekrarı ve kopyalanmış checker hatalarını önler; her testbench aynı yerden okunur.

**Uygulama notları:**

- Tam örnek: Ek A.5.
- Testbench generic'lerinin her birinin varsayılan değeri vardır: `g_TEST_ID : string := ""` (Ek A.5) ve koşum generic'leri. Testbench hiçbir generic verilmeden derlenip elaborate olur; yalnız `g_TEST_ID` verilen koşum da elaborate olur. Boş ya da tanınmayan kimlik `TEST_RESULT FAIL` verir. Bir test durumunun kullandığı koşum generic değerleri doğrulama planında (doğrulama matrisinde) o test durumunun kaydında yazılır.
- Birden fazla testbench'in kullandığı sürücü ve checker procedure'leri `<DUT>_TB_PKG` veya proje testbench paketinde toplanabilir.

### VHDL-TB-008 — Gereksinim başına test durumu ve ayrı simülasyon

- **Seviye:** Yüksek
- **Denetim:** Otomatik (kapsam, çalıştırma kaydı) + İnceleme
- **Kural:** Simülasyonla doğrulanan her gereksinim için en az bir test durumu bulunur. Test durumu kimliği `TC_<GEREKSİNİM>_<NN>` biçimindedir; gereksinim kimliğindeki harf ve rakam dışı karakterler `_` olur (`UART-REQ-012` → `TC_UART_REQ_012_01`). Her test durumu `pr_tc_<kimliğin TC_ sonrası, küçük harfle>` adlı bir procedure'dür (`pr_tc_uart_req_012_01`) ve ayrı bir simülasyon çalıştırmasıyla, `g_TEST_ID` generic'i test durumu kimliğine ayarlanarak çalışır. Bilinmeyen veya boş `g_TEST_ID` ile testbench `TEST_RESULT FAIL` üretir. Gereksinimin normal, sınır ve hata durumları ayrı test durumlarıdır. Bir test durumu birden fazla gereksinimi doğrulayabilir; yine de her gereksinim, `Verifies` satırında ilk kimlik olarak yazıldığı en az bir test durumuna sahiptir.
- **Gerekçe:** Her gereksinimin ayrı çalıştırması, ayrı log'u ve ayrı sonucu olur; bir test durumunun çökmesi diğerlerini gizlemez ve sonuç gereksinim bazında izlenir.

**Uygulama notları:**

- Gereksinimin test durumu, gereksinimin ait olduğu seviyenin testbench'inde bulunur (ör. top-level gecikme gereksinimi top testbench'inde).
- Simülasyonla doğrulanamayan gereksinimler (zamanlama kapanması, kaynak kullanımı, belge içeriği) testbench'e zorlanmaz; doğrulama yöntemleri doğrulama planında yazılır.
- Testbench'i bir kez derleyip her test durumunu ayrı çalıştırmak yeterlidir (ör. GHDL: `ghdl -r --std=08 FIFO_tb -gg_TEST_ID=TC_FIFO_REQ_003_01`). Koşum generic'i gerektiren test durumu aynı komuta `-g<ad>=<değer>` eklenerek çalışır (VHDL-TB-007).
- Doğrulama planının bir gereksinime değil birden çok çıktının paylaştığı bir sabite bağladığı kontrolün test durumu, planın verdiği kontrol kimliğini taşır (`SC-006` → `TC_SC_006_01`, `pr_tc_sc_006_01`); hangi gereksinime hizmet ettiğini `Verifies` alanı gösterir.

### VHDL-TB-009 — Test durumu açıklama bloğu

- **Seviye:** Yüksek
- **Denetim:** Otomatik (alanların varlığı ve sırası) + İnceleme (içerik)
- **Kural:** Her test durumu procedure'ünün hemen üstünde şu alanları bu sırayla içeren bir yorum bloğu bulunur: `Test case` (test durumu kimliği); `Verifies` (VHDL-DOC-008 biçiminde gereksinim kimlikleri, her biri için parantez içinde kaynak belge ve bölüm); `Requirement` (gereksinimin kısa açıklaması); `Scenario` (başlangıç durumu ve uyaran); `Expected` (beklenen davranış ve parantez içinde kaynak referansı; referans beklenti metninin sonunda ya da başında durur, metnin ortasına yazılmaz); `Pass criteria` (test durumunun yaptığı `CHECK` kimlikleri). Alan bir satıra sığmazsa sonraki satırlar alan değerinin hizasından devam eder.
- **Gerekçe:** Testbench'i okuyan gereksinimi ve beklentiyi kaynağa dönmeden anlar; kaynak referansı gereksinim değiştiğinde etkilenen test durumunun bulunmasını sağlar.

**Uygulama notları:**

- `Requirement` açıklaması kaynağın yerine geçmez; kaynakla çelişirse kaynak geçerlidir ve açıklama düzeltilir.
- `Expected` alanındaki beklenen davranış DUT kodundan değil yetkili kaynaktan çıkarılır.

**Doğru:**

```vhdl
    -- Test case     : TC_UART_REQ_012_01
    -- Verifies      : UART-REQ-012 (architecture/uart.md, 4.2)
    -- Requirement   : The receiver samples each data bit at the middle of the bit period.
    -- Scenario      : Send 0x55 at the nominal baud rate with no idle gap between frames.
    -- Expected      : o_RX_DATA = 0x55 and o_RX_VALID is a one-cycle pulse after the stop bit
    --                 (architecture/uart.md, 4.3).
    -- Pass criteria : CHECK UART_REQ_012_DATA, CHECK UART_REQ_012_VALID_PULSE
    procedure pr_tc_uart_req_012_01 is
```

### VHDL-TB-010 — Makine tarafından okunabilir test çıktısı

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Testbench `report` ile şu satırları tam bu biçimde basar: test durumunun başında `SCENARIO_START <TC>`, sonunda `SCENARIO_END <TC>` (severity `note`); her kontrolde `CHECK <CHECK_ID> PASS` (severity `note`) veya `CHECK <CHECK_ID> FAIL <açıklama>` (severity `error`); simülasyonun sonunda tek bir `TEST_RESULT PASS test=<TC> checks=<n> errors=0` (severity `note`) ya da `TEST_RESULT FAIL test=<TC> ...` (severity `failure`). Hiç kontrol yapmayan test durumu `reason=no_checks`, bilinmeyen test kimliği `reason=unknown_test`, süre aşımı `reason=timeout` ile `TEST_RESULT FAIL` üretir. `CHECK` kimlikleri test durumunun `Pass criteria` alanındakilerle aynıdır; iskeletin sürekli checker kontrolleri `CHK_` önekini taşır ve dosya başlığının `Notes` alanında listelenir. Kontroller iskeletin `pr_check` procedure'üyle yapılır.
- **Gerekçe:** Kontrolün gerçekten çalıştığı ve sonucu, simülatörün çıkış koduna ve log'un serbest metnine bakılmadan, satır biçiminden denetlenir. `severity failure` simülasyonu sıfırdan farklı çıkış koduyla sonlandırır.

**Uygulama notları:**

- Simülatörler `report` satırlarının başına dosya, zaman ve önem bilgisi ekler; denetim aracı satırın bu önekten sonraki kısmını okur.

### VHDL-TB-011 — Watchdog

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Her testbench `P_WATCHDOG` process'ini içerir. Test durumu başına süre sınırı `c_TEST_TIMEOUT` constant'ıyla tanımlanır; süre dolarsa watchdog `TEST_RESULT FAIL test=<TC> reason=timeout` satırını `severity failure` ile basar.
- **Gerekçe:** Beklenen bir olay hiç gelmezse simülasyon sonsuza kadar sürmez; zaman aşımı sessiz bir askıda kalma yerine açık bir başarısızlık olur.

## 18. Dokümantasyon ve Kod İnceleme

### VHDL-DOC-001 — Modül header dokümantasyonu

- **Seviye:** Orta
- **Denetim:** Otomatik
- **Kural:** Her modülün dosya başlığı amaç, latency, clock/reset, CDC, generic'ler, özel timing/constraint notları ve hata davranışını özetler. Alanların biçimi ve sırası VHDL-ST-HEADER-001'dedir.
- **Gerekçe:** Modülün başka projede yeniden kullanılabilmesi için minimum bilgi sağlar.

**Doğru:**

```vhdl
-- Latency     : 3 clock cycles from i_VALID handshake to o_VALID
-- CDC         : None; all ports are i_CLK domain
-- Constraints : None
-- Error flags : s_overflow_sticky
```

### VHDL-DOC-002 — Arayüz sözleşmesi

- **Seviye:** Yüksek
- **Denetim:** İnceleme
- **Kural:** Modül giriş/çıkışlarının timing, geçerlilik koşulu, reset sonrası değeri ve handshake davranışı açıkça belirtilmelidir.
- **Gerekçe:** Entegrasyon hataları çoğunlukla arayüz varsayımlarından kaynaklanır.

**Uygulama notları:**

- o_VALID reset sonrası 0 mı?
- i_DATA ne zaman sample edilir?
- o_READY combinational mı registered mı?
- Latency sabit mi değişken mi?

> Kontrol: Arayüz sözleşmesi yoksa modül tamamlanmış kabul edilmemelidir.

### VHDL-DOC-003 — Review ve lint zorunluluğu

- **Seviye:** Yüksek
- **Denetim:** Araç
- **Kural:** Kod merge edilmeden önce lint/sentez uyarıları ve manuel review checklist tamamlanmalıdır.
- **Gerekçe:** Kodlama standardının uygulanabilirliği ancak otomatik ve manuel kontrolle sağlanır.

**Uygulama notları:**

- Yeni warning eklenmemelidir; kaldırılamayan bir warning için waiver, 2.3'teki istisna kararıyla verilir.
- CDC ve timing raporu ilgili değişikliklerde incelenmelidir.

> Kontrol: Bu dokümanın Ek B bölümündeki checklist her merge/release öncesi kullanılmalıdır.

### VHDL-DOC-004 — Generic, port ve constant yorumları

- **Seviye:** Orta
- **Denetim:** Otomatik (yorumun varlığı) + İnceleme (içerik)
- **Kural:** Her generic, port ve constant bildiriminin satır sonunda bir yorum bulunur. Yorum öğenin anlamını ve geçerli olduğu ölçüde birimini, aktif seviyesini, saat alanını ve değerin kaynağını yazar. Satır 120 karakteri aşacaksa (VHDL-ST-FMT-002) yorum bildirimin hemen üstündeki satıra yazılır.
- **Gerekçe:** Arayüzün ve sabitlerin anlamı instance yerinde ve kod incelemesinde kaynağa dönmeden anlaşılır.

**Doğru:**

```vhdl
i_RST_N    : in  std_logic;                       -- Active-low reset, synchronous to i_CLK
o_RX_VALID : out std_logic;                       -- One-cycle pulse per received byte, i_CLK domain
constant c_CLKS_PER_BIT : positive := 868;        -- 100 MHz / 115200 baud (architecture/uart.md, 3.1)
```

### VHDL-DOC-005 — Process yorumları

- **Seviye:** Orta
- **Denetim:** Otomatik (yorumun varlığı, `Implements` biçimi) + İnceleme (içerik)
- **Kural:** Her process'in etiket satırının hemen üstünde, process'in amacını anlatan en az bir satırlık bir yorum bloğu bulunur. Process bir veya daha fazla gereksinimi gerçekleştiriyorsa blok `-- Implements: <ID>[, <ID>…]` satırını içerir (VHDL-DOC-008). Clocked process'te resetlenmeyen register'lar varsa blok bunu ve nedenini yazar.
- **Gerekçe:** Process'in neden var olduğu ve hangi gereksinime hizmet ettiği koddan çıkarılmak zorunda kalmaz.

### VHDL-DOC-006 — FSM durum açıklamaları

- **Seviye:** Orta
- **Denetim:** Otomatik (her durum için bir satır) + İnceleme (içerik)
- **Kural:** FSM durum tipi bildiriminin hemen üstünde, tipin her değeri için `-- <DURUM> : <açıklama>` biçiminde bir satır bulunur. Açıklama durumda ne yapıldığını veya ne beklendiğini ve durumdan çıkış koşulunu yazar.
- **Gerekçe:** FSM'nin davranışı dalga formu veya kodun tamamı okunmadan anlaşılır.

**Doğru:**

```vhdl
-- ST_IDLE      : Waits for i_START.
-- ST_WAIT_RESP : Waits for i_RESP_VALID; leaves on response or timeout.
-- ST_DONE      : Pulses s_done for one cycle, then returns to ST_IDLE.
type t_ctrl_state is (ST_IDLE, ST_WAIT_RESP, ST_DONE);
```

### VHDL-DOC-007 — Yasak yorum içerikleri

- **Seviye:** Orta
- **Denetim:** Otomatik (işaretler) + İnceleme (yoruma alınmış kod)
- **Kural:** Teslim edilen kodda yoruma alınmış kod, `TODO`, `FIXME`, `XXX` ve `HACK` işaretleri ve kodu kelimesi kelimesine tekrar eden yorumlar bulunmaz.
- **Gerekçe:** Teslim edilen kodda eksik iş kalmaz; eksik iş kodda değil, bulgu ve tasarım sorusu kayıtlarında tutulur. Yoruma alınmış kod hangi davranışın geçerli olduğunu belirsizleştirir.

### VHDL-DOC-008 — Gereksinim referansları

- **Seviye:** Yüksek
- **Denetim:** Otomatik
- **Kural:** Koddaki gereksinim referansları yalnızca şu iki biçimde yazılır: gerçekleştirme kodunda `-- Implements: <ID>[, <ID>…]`, doğrulama kodunda `-- Verifies: <ID>[, <ID>…]`; anahtar sözcük ile iki nokta arasında hizalama boşlukları olabilir. `<ID>` gereksinimin kaynak belgedeki kimliğidir; kaynakta kimlik yoksa projenin izlenebilirlik kaydındaki yerel referans kullanılır. Kimliğin ardından parantez içinde kaynak belge ve bölüm yazılabilir. Yazılan her kimlik geçerli kaynak baseline'ında bulunur.
- **Gerekçe:** Gereksinimden koda ve teste izlenebilirlik kodun içinde de kurulur; denetim aracı kaynakta bulunmayan veya değişmiş kimlikleri yakalar.

## Ek A. Standart Şablonlar (RTL ve testbench)

Bu bölümde yeni modüller oluşturulurken kopyalanabilecek temel VHDL şablonları verilmiştir. Şablonlar proje ihtiyaçlarına göre sadeleştirilebilir; ancak isimlendirme, reset ve port map prensipleri korunmalıdır.

### A.1. Standart sentezlenebilir modül şablonu

```vhdl
-- ============================================================
-- File        : MODULE_NAME.vhd
-- Entity      : MODULE_NAME
-- Description : <short purpose of the module>
-- Clock       : i_CLK
-- Reset       : i_RST_N, active-low, synchronized to i_CLK upstream; synchronous reset
-- Latency     : 1 clock cycle from accepted input to o_VALID
-- CDC         : None; all ports are in the i_CLK domain
-- Generics    : g_DATA_WIDTH - data width in bits
-- Constraints : N/A
-- Error flags : N/A
-- Notes       : Valid-only output; this template has no downstream backpressure.
-- ============================================================

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity MODULE_NAME is
  generic (
    g_DATA_WIDTH : positive := 16                                  -- Data width in bits
  );
  port (
    -- Clock and reset
    i_CLK   : in  std_logic;                                       -- System clock
    i_RST_N : in  std_logic;                                       -- Active-low reset, synchronous to i_CLK
    -- Input stream
    i_VALID : in  std_logic;                                       -- Input word is valid
    i_DATA  : in  std_logic_vector(g_DATA_WIDTH - 1 downto 0);     -- Input word
    o_READY : out std_logic;                                       -- Always ready to accept a word
    -- Output stream
    o_VALID : out std_logic;                                       -- One-cycle pulse per output word
    o_DATA  : out std_logic_vector(g_DATA_WIDTH - 1 downto 0)      -- Output word, valid while o_VALID = '1'
  );
end entity MODULE_NAME;

architecture rtl of MODULE_NAME is

  -- Reset
  signal s_rst     : std_logic;
  -- Output register
  signal s_valid_r : std_logic;
  signal s_data_r  : std_logic_vector(g_DATA_WIDTH - 1 downto 0);

begin

  ------------------------------------------------------------
  -- Reset
  ------------------------------------------------------------
  s_rst <= not i_RST_N;

  ------------------------------------------------------------
  -- Input register
  ------------------------------------------------------------
  -- Registers each accepted input word for one clock cycle.
  -- s_data_r is not reset; it is only read while s_valid_r = '1'.
  -- Implements: MOD-REQ-001
  P_INPUT_REG : process(i_CLK)
  begin
    if rising_edge(i_CLK) then
      if s_rst = '1' then
        s_valid_r <= '0';
      else
        s_valid_r <= i_VALID;
        if i_VALID = '1' then
          s_data_r <= i_DATA;
        end if;
      end if;
    end if;
  end process P_INPUT_REG;

  ------------------------------------------------------------
  -- Outputs
  ------------------------------------------------------------
  o_READY <= '1';
  o_VALID <= s_valid_r;
  o_DATA  <= s_data_r;

end architecture rtl;
```

### A.2. Combinational process şablonu

A.2 ve A.3 bir architecture gövdesinden alınmış parçalardır; tam dosya düzeni için A.1'e bakılır.

```vhdl
-- Next-state logic of the control FSM; outputs are decoded from the current state.
P_COMB : process(s_state, i_START, i_DONE, i_ACK)
begin
  -- Default assignments prevent latch inference.
  s_state_next <= s_state;
  s_out_valid  <= '0';

  case s_state is
    when ST_IDLE =>
      if i_START = '1' then
        s_state_next <= ST_RUN;
      end if;

    when ST_RUN =>
      s_out_valid <= '1';
      if i_DONE = '1' then
        s_state_next <= ST_DONE;
      end if;

    when ST_DONE =>
      if i_ACK = '1' then
        s_state_next <= ST_IDLE;
      end if;

    when others =>
      s_state_next <= ST_ERROR;
  end case;
end process P_COMB;
```

### A.3. Güvenli FSM şablonu

```vhdl
-- ST_IDLE  : Waits for i_START.
-- ST_RUN   : Runs until i_DONE; leaves for ST_ERROR on s_timeout.
-- ST_DONE  : Waits for i_ACK, then returns to ST_IDLE.
-- ST_ERROR : Holds s_error_flag until i_CLEAR (only when the architecture defines an error state, 2.4).
type t_state is (ST_IDLE, ST_RUN, ST_DONE, ST_ERROR);
signal s_state      : t_state;
signal s_error_flag : std_logic;

-- Control FSM state register and transitions.
P_FSM : process(i_CLK)
begin
  if rising_edge(i_CLK) then
    if s_rst = '1' then
      s_state      <= ST_IDLE;
      s_error_flag <= '0';
    else
      case s_state is
        when ST_IDLE =>
          s_error_flag <= '0';
          if i_START = '1' then
            s_state <= ST_RUN;
          end if;

        when ST_RUN =>
          if i_DONE = '1' then
            s_state <= ST_DONE;
          elsif s_timeout = '1' then
            s_state <= ST_ERROR;
          end if;

        when ST_DONE =>
          if i_ACK = '1' then
            s_state <= ST_IDLE;
          end if;

        when ST_ERROR =>
          s_error_flag <= '1';
          if i_CLEAR = '1' then
            s_state <= ST_IDLE;
          end if;

        when others =>
          s_state      <= ST_ERROR;
          s_error_flag <= '1';
      end case;
    end if;
  end if;
end process P_FSM;
```

### A.4. Tek bit CDC synchronizer şablonu

```vhdl
-- ============================================================
-- File        : BIT_SYNC.vhd
-- Entity      : BIT_SYNC
-- Description : Two flip-flop synchronizer for a single-bit level signal.
-- Clock       : i_CLK
-- Reset       : N/A (no reset; output settles within two clock cycles)
-- Latency     : 2 clock cycles
-- CDC         : i_ASYNC_IN is asynchronous to i_CLK; this module is the crossing point
-- Generics    : N/A
-- Constraints : ASYNC_REG on s_meta and s_sync; false path or max delay to s_meta
-- Error flags : N/A
-- Notes       : N/A
-- ============================================================

library ieee;
use ieee.std_logic_1164.all;

entity BIT_SYNC is
  port (
    -- Clock
    i_CLK      : in  std_logic;   -- Destination clock
    -- Asynchronous input
    i_ASYNC_IN : in  std_logic;   -- Level signal from another clock domain or a pin
    -- Synchronized output
    o_SYNC_OUT : out std_logic    -- i_ASYNC_IN synchronized to i_CLK, two-cycle latency
  );
end entity BIT_SYNC;

architecture rtl of BIT_SYNC is
  signal s_meta : std_logic;
  signal s_sync : std_logic;

  attribute ASYNC_REG : string;
  attribute ASYNC_REG of s_meta : signal is "TRUE";
  attribute ASYNC_REG of s_sync : signal is "TRUE";
begin

  -- Two flip-flop synchronizer; s_meta may go metastable and is never used elsewhere.
  P_SYNC : process(i_CLK)
  begin
    if rising_edge(i_CLK) then
      s_meta <= i_ASYNC_IN;
      s_sync <= s_meta;
    end if;
  end process P_SYNC;

  o_SYNC_OUT <= s_sync;

end architecture rtl;
```

### A.5. Testbench iskeleti şablonu

Gereksinim başına test durumu ve her test durumu için ayrı simülasyon (VHDL-TB-007…011). Ek A.1'deki modül için yazılmıştır; GHDL 4.1 ile derlenip her test durumu ayrı çalıştırılarak ve DUT'a bilerek hata eklenerek `TEST_RESULT FAIL` ve sıfırdan farklı çıkış kodu üretildiği doğrulanmıştır.

```vhdl
-- ============================================================
-- File        : MODULE_NAME_tb.vhd
-- Entity      : MODULE_NAME_tb
-- Description : Testbench skeleton for MODULE_NAME. One test case per simulation run.
--               Test cases: TC_MOD_REQ_001_01, TC_MOD_REQ_002_01
-- Clock       : s_clk, period c_CLK_PERIOD
-- Reset       : s_rst_n, active-low, released after c_RESET_CYCLES clock cycles
-- Latency     : N/A
-- CDC         : N/A
-- Generics    : g_TEST_ID - test case to run
-- Constraints : N/A
-- Error flags : N/A
-- Notes       : Continuous checks: CHK_VALID_KNOWN (P_CHECKER)
-- ============================================================

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

library std;
use std.env.all;

entity MODULE_NAME_tb is
  generic (
    g_TEST_ID : string := ""                                       -- Test case to run, e.g. "TC_MOD_REQ_001_01"
  );
end entity MODULE_NAME_tb;

architecture tb of MODULE_NAME_tb is

  constant c_CLK_PERIOD   : time     := 10 ns;                     -- 100 MHz test clock
  constant c_RESET_CYCLES : positive := 4;                         -- Reset length in clock cycles
  constant c_TEST_TIMEOUT : time     := 100 us;                    -- Watchdog limit per test case
  constant c_DATA_WIDTH   : positive := 16;                        -- DUT g_DATA_WIDTH under test

  -- DUT clock and reset
  signal s_clk       : std_logic := '0';
  signal s_rst_n     : std_logic := '0';
  -- DUT input stream
  signal s_valid_in  : std_logic := '0';
  signal s_data_in   : std_logic_vector(c_DATA_WIDTH - 1 downto 0) := (others => '0');
  signal s_ready     : std_logic;
  -- DUT output stream
  signal s_valid_out : std_logic;
  signal s_data_out  : std_logic_vector(c_DATA_WIDTH - 1 downto 0);
  -- Testbench control
  signal s_sim_done       : boolean := false;
  signal s_checker_errors : natural := 0;

begin

  ------------------------------------------------------------
  -- Device under test
  ------------------------------------------------------------
  u_dut : entity work.MODULE_NAME
    generic map (
      g_DATA_WIDTH => c_DATA_WIDTH
    )
    port map (
      i_CLK   => s_clk,
      i_RST_N => s_rst_n,
      i_VALID => s_valid_in,
      i_DATA  => s_data_in,
      o_READY => s_ready,
      o_VALID => s_valid_out,
      o_DATA  => s_data_out
    );

  ------------------------------------------------------------
  -- Clock and reset
  ------------------------------------------------------------
  -- Free-running test clock; stops when the test case ends.
  P_CLK_GEN : process
  begin
    while not s_sim_done loop
      s_clk <= '0';
      wait for c_CLK_PERIOD / 2;
      s_clk <= '1';
      wait for c_CLK_PERIOD / 2;
    end loop;
    wait;
  end process P_CLK_GEN;

  -- Holds reset for c_RESET_CYCLES clock cycles, then releases it.
  P_RST_GEN : process
  begin
    s_rst_n <= '0';
    for i in 1 to c_RESET_CYCLES loop
      wait until rising_edge(s_clk);
    end loop;
    s_rst_n <= '1';
    wait;
  end process P_RST_GEN;

  ------------------------------------------------------------
  -- Test cases
  ------------------------------------------------------------
  -- Runs the test case selected by g_TEST_ID and reports the result (VHDL-TB-010).
  P_STIMULUS : process
    variable v_checks : natural := 0;
    variable v_errors : natural := 0;

    -- Reports one check in the machine-readable format and counts it.
    procedure pr_check(i_check_id : string; i_ok : boolean; i_detail : string) is
    begin
      v_checks := v_checks + 1;
      if i_ok then
        report "CHECK " & i_check_id & " PASS" severity note;
      else
        v_errors := v_errors + 1;
        report "CHECK " & i_check_id & " FAIL " & i_detail severity error;
      end if;
    end procedure pr_check;

    -- Test case     : TC_MOD_REQ_001_01
    -- Verifies      : MOD-REQ-001 (architecture/module.md, 2.1)
    -- Requirement   : An accepted input word appears on the output one clock cycle later.
    -- Scenario      : After reset, drive one word with i_VALID high for one clock cycle.
    -- Expected      : o_VALID is high for exactly one clock cycle and o_DATA equals the input
    --                 word (architecture/module.md, 2.1).
    -- Pass criteria : CHECK MOD_REQ_001_VALID, CHECK MOD_REQ_001_DATA, CHECK MOD_REQ_001_PULSE
    procedure pr_tc_mod_req_001_01 is
      constant c_WORD : std_logic_vector(c_DATA_WIDTH - 1 downto 0) := x"A5C3";
    begin
      wait until rising_edge(s_clk) and s_rst_n = '1';
      s_valid_in <= '1';
      s_data_in  <= c_WORD;
      wait until rising_edge(s_clk);
      s_valid_in <= '0';
      wait until falling_edge(s_clk);
      pr_check("MOD_REQ_001_VALID", s_valid_out = '1', "o_VALID not asserted");
      pr_check("MOD_REQ_001_DATA", s_data_out = c_WORD, "o_DATA mismatch");
      wait until falling_edge(s_clk);
      pr_check("MOD_REQ_001_PULSE", s_valid_out = '0', "o_VALID longer than one cycle");
    end procedure pr_tc_mod_req_001_01;

    -- Test case     : TC_MOD_REQ_002_01
    -- Verifies      : MOD-REQ-002 (architecture/module.md, 2.2)
    -- Requirement   : The output is not valid while no input word is accepted.
    -- Scenario      : After reset, keep i_VALID low for c_IDLE_CYCLES clock cycles.
    -- Expected      : o_VALID stays low in every cycle (architecture/module.md, 2.2).
    -- Pass criteria : CHECK MOD_REQ_002_IDLE
    procedure pr_tc_mod_req_002_01 is
      constant c_IDLE_CYCLES : positive := 8;
    begin
      wait until rising_edge(s_clk) and s_rst_n = '1';
      for i in 1 to c_IDLE_CYCLES loop
        wait until falling_edge(s_clk);
        pr_check("MOD_REQ_002_IDLE", s_valid_out = '0', "o_VALID asserted without input");
      end loop;
    end procedure pr_tc_mod_req_002_01;

  begin
    report "SCENARIO_START " & g_TEST_ID severity note;
    if g_TEST_ID = "TC_MOD_REQ_001_01" then
      pr_tc_mod_req_001_01;
    elsif g_TEST_ID = "TC_MOD_REQ_002_01" then
      pr_tc_mod_req_002_01;
    else
      report "TEST_RESULT FAIL test=" & g_TEST_ID & " reason=unknown_test" severity failure;
    end if;
    report "SCENARIO_END " & g_TEST_ID severity note;

    v_errors := v_errors + s_checker_errors;
    if v_checks = 0 then
      report "TEST_RESULT FAIL test=" & g_TEST_ID & " checks=0 errors=" & integer'image(v_errors)
        & " reason=no_checks" severity failure;
    elsif v_errors /= 0 then
      report "TEST_RESULT FAIL test=" & g_TEST_ID & " checks=" & integer'image(v_checks)
        & " errors=" & integer'image(v_errors) severity failure;
    else
      report "TEST_RESULT PASS test=" & g_TEST_ID & " checks=" & integer'image(v_checks)
        & " errors=0" severity note;
    end if;
    s_sim_done <= true;
    stop;
    wait;
  end process P_STIMULUS;

  ------------------------------------------------------------
  -- Checkers
  ------------------------------------------------------------
  -- Continuous check in every test case: o_VALID is never unknown after reset.
  P_CHECKER : process(s_clk)
  begin
    if rising_edge(s_clk) then
      if s_rst_n = '1' and is_x(s_valid_out) then
        s_checker_errors <= s_checker_errors + 1;
        report "CHECK CHK_VALID_KNOWN FAIL o_VALID is unknown" severity error;
      end if;
    end if;
  end process P_CHECKER;

  ------------------------------------------------------------
  -- Watchdog
  ------------------------------------------------------------
  -- Stops the simulation if the test case does not finish within c_TEST_TIMEOUT.
  P_WATCHDOG : process
  begin
    wait for c_TEST_TIMEOUT;
    report "TEST_RESULT FAIL test=" & g_TEST_ID & " reason=timeout" severity failure;
    wait;
  end process P_WATCHDOG;

end architecture tb;
```

Çalıştırma (GHDL):

```bash
ghdl -a --std=08 MODULE_NAME.vhd MODULE_NAME_tb.vhd
ghdl -e --std=08 MODULE_NAME_tb
ghdl -r --std=08 MODULE_NAME_tb -gg_TEST_ID=TC_MOD_REQ_001_01
ghdl -r --std=08 MODULE_NAME_tb -gg_TEST_ID=TC_MOD_REQ_002_01
```

## Ek B. Kod İnceleme Checklist

| Kategori | Kontrol Sorusu | Sonuç/Not |
|---|---|---|
| Dosya/Entity | Dosya adı, entity adı ve architecture adı standarda uygun mu? |  |
| Portlar | Port yönleri prefixlerden anlaşılabiliyor mu? buffer/linkage kullanılmamış mı? |  |
| Reset | Reset polaritesi, tipi ve resetlenen registerlar açık mı? |  |
| Clock | Gated clock veya logic ile üretilmiş clock var mı? |  |
| CDC | Farklı clock domaininden gelen tüm sinyaller güvenli CDC yapısından geçiyor mu? |  |
| FSM | Tüm state değerleri tanımlı mı, when others güvenli mi, timeout gerekiyor mu? |  |
| Combinational | RTL/pkg için explicit sensitivity list eksiksiz mi? Latch çıkarımı riski var mı? |  |
| Aritmetik | signed/unsigned ve resize kullanımı açık mı? Overflow davranışı tanımlı mı? |  |
| Bellek/FIFO | RAM read/write collision ve FIFO overflow/underflow davranışı açık mı? |  |
| Interface | valid/ready veya pulse sözleşmesi net mi? Payload stabilite kuralı sağlanıyor mu? |  |
| Safety | Invalid command, illegal state ve hata flag davranışı güvenli mi? |  |
| Sentez | Sentezlenmeyen yapı RTL içinde yok mu? |  |
| Timing | Yeni clock/constraint/multicycle/false path ihtiyacı değerlendirildi mi? |  |
| Testbench | Self-checking testbench ve temel corner-case testleri var mı? |  |
| Lint/Warning | Yeni lint/sentez warning yok mu veya waiver gerekçesi var mı? |  |
| Dokümantasyon | Header, latency, CDC, reset ve interface notları güncel mi? |  |
| Format | Kod TerosHDL/VSCode formatter öncesinde geçerli VHDL mi; markdown fence, satır numarası, diff işareti veya kopyalanmış literal yok mu? |  |
| Format | Port/generic listeleri ve map blokları tek öğe/tek satır, named association ve dengeli parantez düzeniyle yazılmış mı? |  |
| VHDL Standardı | Sentezlenebilir kaynaklar VHDL-93/2002 kipinde derleniyor mu; VHDL-2008 kullanımı doğrulama kaynaklarıyla sınırlı mı? |  |
| Variable | Variable kullanılan her yerde signal/register/FSM alternatifi değerlendirilmiş ve kullanım gerçekten zorunlu mu? |  |
| Variable | Variable ile doğrudan modül çıkışı veya gizli register davranışı üretilmemiş mi? |  |
| Testbench | Testbenchler VHDL-2008 özelliklerini RTL kaynaklarına taşırmadan kullanıyor mu? |  |
| Adlandırma | Testbench sinyalleri, generate etiketleri, alt program parametreleri, record alanları ve enum değerleri standarda uygun mu (NC-SIG-004, NC-GEN-001, NC-PARAM-001, NC-REC-001, NC-ENUM-001)? |  |
| Ad eşleme | Mimari belgelerdeki adlar kodda standarda uygun yazılmış ve eşlemesi kaydedilmiş mi (2.5)? |  |
| Başlık | Başlık bütün alanları sırasıyla içeriyor mu; uygulanmayan alanda `N/A` var mı (ST-HEADER-001)? |  |
| Yorum dili | Yorumlar proje dilinde mi (belirtilmemişse İngilizce) ve ASCII mi (ST-COMMENT-002)? |  |
| Davranış | Standarda uymak için mimaride tanımlanmamış bir durum, timeout, bayrak veya port eklenmiş mi (2.4)? |  |
| İstisna | Yüksek/Orta kuraldan her sapmanın istisna kararı var ve başlıkta referansı yazılı mı (2.3)? |  |
| Dosya düzeni | Dosya, bildirim ve gövde sırası ORG-001…004'e uygun mu; çıkış atamaları `Outputs` bölümünde mi? |  |
| Instance | Alt modüller `entity work.<AD>` ile mi bağlanmış; component bildirimi yalnızca izin verilen durumda mı (ENT-INST-001)? |  |
| Yorum yerleri | Her generic, port ve constant satır sonu yorumlu mu; her process ve FSM durum tipi açıklanmış mı (DOC-004…006)? |  |
| Yasak yorumlar | Yoruma alınmış kod veya `TODO`/`FIXME`/`XXX`/`HACK` var mı (DOC-007)? |  |
| Gereksinim referansı | `Implements`/`Verifies` satırları doğru biçimde mi ve kimlikler baseline'da var mı (DOC-008)? |  |
| Test durumları | Simülasyonla doğrulanan her gereksinimin en az bir test durumu var mı; her test durumu ayrı çalıştırılıyor mu (TB-008)? |  |
| Test açıklaması | Her test durumunun açıklama bloğu bütün alanları sırasıyla içeriyor mu (TB-009)? |  |
| Test çıktısı | `SCENARIO_START/END`, `CHECK` ve `TEST_RESULT` satırları biçime uygun mu; watchdog var mı (TB-010, TB-011)? |  |

## Ek C. Terimler ve Kısaltmalar

| Kısaltma | Açıklama |
|---|---|
| ASIC | Application-Specific Integrated Circuit |
| BRAM | Block RAM |
| CDC | Clock Domain Crossing |
| CE | Clock Enable |
| CRC | Cyclic Redundancy Check |
| DAC | Digital to Analog Converter |
| DSP | Digital Signal Processing / DSP slice |
| FIFO | First In First Out |
| FSM | Finite State Machine |
| GUI | Graphical User Interface |
| IP | Intellectual Property core |
| LSB | Least Significant Bit |
| MSB | Most Significant Bit |
| RTL | Register Transfer Level |
| SPI | Serial Peripheral Interface |
| UART | Universal Asynchronous Receiver Transmitter |
| XDC/SDC | Timing ve fiziksel constraint dosyaları |

## Ek D. Proje Repo Önerileri

- rtl/: sentezlenebilir VHDL kaynakları.
- tb/: testbench ve simülasyon yardımcıları.
- pkg/: ortak package dosyaları.
- constraints/: XDC/SDC constraint dosyaları.
- scripts/: simülasyon, lint, sentez ve raporlama scriptleri.
- docs/: tasarım dokümanı, register map, arayüz sözleşmeleri ve bu kodlama standardı.
- Bu dizin yapısı bir öneridir; kurallar dizin adına değil kaynağın türüne (sentezlenebilir/doğrulama) bağlıdır.

Örnek repo dizin yapısı

```vhdl
project_root/
  rtl/
    UART_RX.vhd
    UART_TX.vhd
  pkg/
    UART_PKG.vhd
  tb/
    UART_RX_tb.vhd
  constraints/
    top.xdc
  scripts/
    run_sim.tcl
    run_lint.tcl
  docs/
    VHDL_KOD_YAZIM_STANDARDI.md
```

## Ek E. Değişiklik listesi

### v1.2

| Konu | v1.1 | v1.2 |
|---|---|---|
| Biçim | Word belgesi | Markdown; kural kimlikleri korundu; her kurala `Denetim` sınıfı eklendi (2.2) |
| Seviyeler | Orta "proje özelinde sapma yapılabilir", Düşük "tavsiye" | Yüksek ve Orta zorunlu, Düşük raporlanır; sapma yalnızca istisna kararıyla (2.1, 2.3) |
| Davranış getiren kurallar | Koşulsuz | Yalnızca mimarinin serbest bıraktığı alanda; yeni davranış gerekiyorsa tasarım sorusu (2.4) |
| Mimari adlar | Tanımsız | Kodda standarda uygun yazılır, eşleme kaydedilir (2.5) |
| VHDL-ST-FMT-001 | 2 veya 4 boşluk | 2 boşluk; satır sonu boşluğu yok (FMT-004 ile uyumlu) |
| VHDL-ST-FMT-002 | Tercihen 100–120 karakter | En çok 120 karakter |
| VHDL-ST-FMT-003 | "Mümkünse" tek öğe | Her satırda tek öğe, generic dahil |
| VHDL-NC-SIG-002 | Bütün register'lar `_r/_rr/_reg` | Kapsam: gecikme, pipeline ve senkronizer kopyaları; `_d<N>`, `_p<N>`, `_meta`, `_sync`, `_next` tanımlandı; durum tutan register'lar eksiz |
| VHDL-NC-CONS-001 / GENERIC-001 | Örnekte derinlik ve timeout constant, notta generic | Örnekten örneğe değişen parametre generic; protokol/algoritma sabiti ve türetilmiş değer constant |
| VHDL-NC-PORT-003 | İç sinyalde `_n` "kullanılabilir" | İç sinyalde `_n` zorunlu |
| VHDL-NC-SIG-003 | Örnek listesi | Denetlenebilir yasak ad listesi |
| VHDL-NC-FSM-001 | — | FSM durum tipi adı `_state` ile biter; `ST_` yalnız FSM değerlerinde |
| VHDL-NC-PKG-001 | Uyumlu ad; body "aynı isimle" | `_PKG` son eki zorunlu; body dosyası `<PAKET>_BODY.vhd` |
| VHDL-ST-HEADER-001 / DOC-001 | Üç ayrı alan kümesi | Tek alan listesi ve sıra; uygulanmayan alan `N/A` |
| VHDL-ST-FMT-004 | `case` bloğu "isimli" kapanır | Tasarım birimleri ve process/generate etiketle kapanır; `case/if/loop` dengeli kapanır; formatter tanımlayıcı harfini değiştirmez |
| VHDL-ENT-ARCH-001 | `rtl`, `sim`, `behav` | `rtl`, `tb`, `sim` |
| VHDL-LIB-003 / LIB-006 / PRC-DRIVER-001 / FSM-004 / FSM-005 | "Mümkün olduğunca", "değerlendirilmelidir", dizin adına bağlı | Kesin koşullar; kaynağın türüne bağlı |
| VHDL-LIB-004 | — | Magic number sayılmayan literaller tanımlandı |
| VHDL-PRC-VAR-001 | Matriste Orta, gövdede Yüksek | Yüksek (matris gövdeden üretilir) |
| VHDL-FSM-003 | `when others` toparlanmayı sağlar | Enum FSM'de güvenli FSM özniteliği notu; 2.4 bağlantısı |
| Hatalı doğru örnekler | CDC-001 (process dışında senkronizer), CDC-003 (kombinasyonel geri besleme), INTF-001 (çıkış portu okuma), INTF-004 ve MEM-003 (giriş önekli ada atama), Ek A.1 (başlık ile reset kodu uyuşmazlığı), FMT-005 (`o_data`), CDC-005 (tek satır port map), CLK-001/002 ve TB-002 (etiketsiz process, port önekli TB sinyali) | Düzeltildi |
| Yeni kurallar | — | NC-SIG-004, NC-GEN-001, NC-PARAM-001, NC-REC-001, NC-ENUM-001, ST-FMT-008, ST-COMMENT-002 |
| Yorum dili | Örneklerde karışık | Doğru örnekler ve şablonlarda İngilizce; hatalı örneklerdeki açıklayıcı Türkçe notlar okuyucu içindir |

### v1.3

| Konu | Değişiklik |
|---|---|
| Dosya düzeni | VHDL-ORG-001 (dosya sırası), ORG-002 (port ve generic grupları, grup yorumları), ORG-003 (bildirim sırası), ORG-004 (işlevsel bölümler, bölüm başlığı biçimi, `Outputs` bölümü) |
| Instance | VHDL-ENT-INST-001: doğrudan entity instance'ı; component yalnızca vendor primitifi, derlenmiş IP ve black-box için. Bütün örnekler `entity work.<AD>` biçimine çevrildi |
| Yorum yerleri | VHDL-DOC-004 (generic/port/constant satır sonu yorumu), DOC-005 (process yorumu ve `Implements`), DOC-006 (FSM durum açıklamaları), DOC-007 (yasak yorum içerikleri), DOC-008 (`Implements`/`Verifies` biçimi) |
| Testbench | VHDL-TB-007 (iskelet ve sıra), TB-008 (gereksinim başına test durumu, `g_TEST_ID` ile ayrı simülasyon), TB-009 (açıklama bloğu), TB-010 (makine tarafından okunabilir çıktı), TB-011 (watchdog); TB-006 örneği sadeleştirildi |
| VHDL-NC-GENERAL-003 | Yapılandırmaya özel testbench adı `<MODÜL>_<YAPILANDIRMA>_tb` |
| VHDL-NC-SIG-004 | Öneksiz adları çakışan portlar için `_in`/`_out` son ekleri |
| Örneklerin kapsamı | 2.6: kural örnekleri yalnızca kendi kuralını gösterir; tam uyumun başlangıç noktası Ek A |
| Ek A | A.1 yeni kurallara göre yeniden yazıldı; A.2–A.4'e yorumlar eklendi; A.5 testbench iskeleti eklendi. A.1 ve A.5, GHDL 4.1 ile derlenip çalıştırılarak doğrulandı |
| Ek B | Yeni kurallar için kontrol maddeleri |

### v1.4

| Konu | v1.3 | v1.4 |
|---|---|---|
| VHDL-TB-007 testbench generic'leri | Tek generic `g_TEST_ID : string` | İlk generic `g_TEST_ID : string`; varsayılan değerli koşum generic'leri eklenebilir. Gerekçe: mimarinin istediği negatif elaboration, DUT generic'i değişen koşum ve beklenen assertion koşumları başka türlü yapılamıyor; her biri için istisna kararı gerekiyordu. |
| VHDL-TB-008 çalıştırma | Yalnız `-gg_TEST_ID=<TC>` | Koşum generic'i gerektiren test durumu aynı komuta `-g<ad>=<değer>` ekler |
| VHDL-TB-009 `Expected` | Kaynak referansının yeri belirsiz | Referans beklenti metninin sonunda ya da başında durur |

### v1.5

| Konu | v1.4 | v1.5 |
|---|---|---|
| VHDL-LIB-004 testbench veri literalleri | Ayrım yok; her sayısal literal adlandırılır | Bir test durumunun yalnız kendi uyaranı veya beklenen değeri olan veri literalleri magic number sayılmaz (anlamı açıklama bloğu verir). Paylaşılan değerler, süreler, clock periyodu, genişlikler ve döngü sınırları adlandırılır. Gerekçe: 6.000 satırlık bir testbench'te yüzlerce tek kullanımlık sabit, kontrol ile kaynak maddesi arasındaki bağı örtüyordu; kuralın amacı (anlamın açık olması) açıklama bloğuyla karşılanır. |
| VHDL-TB-008 ortak sabit kontrolü | Kimlik yalnız gereksinimden türetilir | Doğrulama planının paylaşılan bir sabite bağladığı kontrolün test durumu planın kontrol kimliğini taşır (`TC_SC_006_01`); gereksinimi `Verifies` alanı gösterir. Gerekçe: kimliği plan verir, testbench yazarı değiştiremez; izlenebilirlik `Verifies` ile korunur. |

### v1.6

| Konu | v1.5 | v1.6 |
|---|---|---|
| VHDL-ORG-003 dilin zorladığı sıra | Durum yazılmamıştı; her dosyada istisna gerekiyordu | İlk değeri aynı bölümdeki bir fonksiyonu çağıran constant fonksiyon gövdesinden sonra, sinyal okuyan `impure function` sinyallerden sonra yazılır. Gerekçe: VHDL, gövdesi henüz elaborate edilmemiş fonksiyonun çağrılmasına ve bildirilmemiş sinyalin okunmasına izin vermez; mimari, elaboration sırasında denetimli hesapla türetilen sabitler ister. |

### v1.7

| Konu | v1.6 | v1.7 |
|---|---|---|
| VHDL-ORG-003 zorlanan constant'ı okuyan constant | Yalnız fonksiyonu doğrudan çağıran constant kural dışıydı; ona dayanan sonraki constant'lar ihlal sayılıyordu | İlk değeri, fonksiyon gövdesinden sonraya zorlanan bir constant'ı okuyan constant da o constant'tan sonra yazılır. Gerekçe: VHDL bir constant'ın bildiriminden önce okunmasına izin vermez; denetim bunu ihlal sayınca düzeltme adımı referans fonksiyonunu silip değeri okunması zor aritmetikle yeniden yazıyordu. |

### v1.8

| Konu | v1.7 | v1.8 |
|---|---|---|
| VHDL-TB-007 `g_TEST_ID` varsayılanı | Yalnız koşum generic'leri için varsayılan isteniyordu; şablon (Ek A.5) `g_TEST_ID : string := ""` gösterse de kural yazmıyordu | `g_TEST_ID` de varsayılan değerlidir. Gerekçe: testbench tek başına derlenip elaborate edilir (araç derleme kontrolü, başka simülatörler); varsayılansız `g_TEST_ID` bunu engelliyor ve hata ancak derleme vakası olarak görülüyordu. Boş kimlik zaten `TEST_RESULT FAIL` verir. |

### v1.9

| Konu | v1.8 | v1.9 |
|---|---|---|
| VHDL-NC-GENERAL-002 küçük harfli modül adı | Entity adı hem dosya adıyla aynı hem büyük harfli olmalıydı; kaynağın küçük harfle adlandırdığı modülde (dosya `communication.vhd`) iki koşul birlikte sağlanamıyordu | Entity adı dosya adıyla aynıysa büyük harf aranmaz. Gerekçe: dosya adını plan kaynaktaki modül adından alır ve takım değiştiremez; kaynaktaki ad bağlayıcıdır. Denetim iki yazımı da ihlal sayıyor, düzeltme çağrıları adı ileri geri çeviriyordu. Dosya adından farklı yazılmış küçük harfli entity adı yine ihlaldir. |
