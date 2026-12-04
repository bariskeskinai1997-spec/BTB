# Haberleşme sistemi — Genel mimari

Haberleşme sistemi, Host UART üzerinden RAM'e ve native register'lara erişim ile telemetry aktarımı sağlar: host paketleri REG_MAP'e veya PTF'lerle COMM_TRANSACTION_ENGINE'e gider, yanıtlar `GENERIC_TX_MESSAGE_WRITER` ve TX PSB üzerinden Host UART'a çıkar; işleri ve izinleri COMM_SCHEDULER verir. `communication_artifact_generator.py` yapılandırmaya bağlı VHDL package'larını, host JSON dosyasını ve Word/Excel ICD'yi üretir.

## Sistem sınırı ve bileşenler

Sistem tek bir FPGA sistem clock'u ile çalışır. RTL VHDL-93/2002 uyumludur. Gereken birim denemelerinde VHDL-2008 kullanılır.

| Öğe | Sözleşme |
|---|---|
| `i_RST_N` | Ortak, senkron, active-low reset |
| UART | Üretim baud profili 921600; 8N1; her karakterde D0 önce gönderilir |
| Algorithm RAM portu | 64-bit; 1 adres = 8 byte |
| COMM RAM portu | 8-bit; 1 adres = 1 byte |

Algorithm ve COMM aynı fiziksel asimetrik TDPRAM'e erişir. REG_MAP, Algorithm RAM'e yerleştirilmeyen ayrı bir native register kaynağıdır; native, kaynağın kendi düzeyindeki adres ve erişim demektir.

Host ile bridge alım tamponları ve host decoder'ın yanıt eşleştirme bağlamı eski yanıtları dışlamalıdır; ortak senkron FPGA reseti bu önkoşulun sağlandığını kanıtlamaz. Reset sonrasında yeni GET ve pending isteklerin açılması ve yanıt eşleştirmenin yeniden başlaması [paket toparlanma sözleşmesine](../03_PROTOCOL_ICD/packet_and_command_spec.md#hata-ret-timeout-ve-toparlanma) bağlıdır.

### Modüller ve hiyerarşi

```text
Host UART
  -> UART_RX_DRIVER (RX_PARSER ⊃ RX_CONTROLLER ⊃ UART_RX_DRIVER)
  -> RX_CONTROLLER byte FIFO (RX_PARSER içi aşama)
  -> RX_PARSER (RX_PARSER içi aşama: parser çekirdeği)
  -> RX PSB
  -> RX_TRANSACTION_DISPATCHER
       |-- SET_REG -----------------------------> REG_MAP shadow/command
       |-- SET_RAM -> SET_RAM PTF --|
       |-- GET_REG -> GET_REG PTF --|-> COMM_TRANSACTION_ENGINE
       |-- GET_RAM -> duplicate guard -> GET_RAM PTF --|

COMM_SCHEDULER -- JOB_VALID/READY/TYPE --> ENGINE
  |-- MODE/DESC commit izinleri -------> REG_MAP
  |-- PREPARE/SUMMARY/CANCEL ----------> TELEMETRY_MODULE
  |-- EPOCH_CLEAR --------------------> Dispatcher child duplicate guard

REG_MAP indexed live descriptors -> TELEMETRY_MODULE -> ENGINE access stream
ENGINE -- native read --> REG_MAP
ENGINE -- child ALGORITHM_BRAM_ACCESS_CONTROLLER --> Algorithm RAM COMM port
ENGINE -- child GENERIC_TX_MESSAGE_WRITER --> TX PSB --> TX_PARSER
        --> UART_TX_DRIVER (TX_PARSER child; kaynak dosya adı tx_driver.md) --> Host UART
```

Alt sistem entity'si [`communication`](../02_RTL_MODULES/communication.md) doğrudan 12 instance içerir: RX_PARSER, RX PSB, RX_TRANSACTION_DISPATCHER, SET_RAM PTF, GET_REG PTF, GET_RAM PTF, REG_MAP, COMM_SCHEDULER, TELEMETRY_MODULE, COMM_TRANSACTION_ENGINE, TX PSB ve TX_PARSER.

Yapı kuralları:

- COMM_SCHEDULER, paket taşıyan bir veri yolu aşaması değildir.
- SET_REG bir Engine job'u (Scheduler'ın Engine'e verdiği tek iş birimi) değildir: Dispatcher onu PTF'ye değil, doğrudan REG_MAP'e verir.
- COMM_TRANSACTION_ENGINE'in içinde instance edilen child entity'ler yalnız ALGORITHM_BRAM_ACCESS_CONTROLLER ve `GENERIC_TX_MESSAGE_WRITER`'dır.
- Fiziksel RAM ve dış TX PSB çoğaltılmaz.

Uç bağlantılar [Veri akışı ve modüller arası sınırlar](veri_akisi_ve_modul_iliskileri.md) belgesinde tanımlanır.

## Veri biçimleri ve adresleme

| Sınır | İçerik | Metadata boyu |
|---|---|---:|
| RX Parser → RX PSB → Dispatcher | TYPE, DUPLICATE_KEY, INTERNAL_ADDR, SERVICE_SIZE | 7 byte |
| Dispatcher → PTF | INTERNAL_ADDR, SERVICE_SIZE | 4 byte |
| Engine → `GENERIC_TX_MESSAGE_WRITER` → TX PSB | `MESSAGE_TYPE`, `MESSAGE_CONTEXT`, `PAYLOAD_LENGTH` | 5 byte |
| Wire | `ABC`, `DIRECTION`, `CMD`, `REGION`, `ALIAS`, `OFFSET`, `LENGTH`, varsa `PAYLOAD`, `CRC` | Payload hariç 13 byte |

| Alan veya işlem | Kural |
|---|---|
| Çok byte'lı protokol alanları | En anlamlı byte önce gelir; 16-bit alanlar big-endian'dır |
| SET | RX ve PTF payload taşır |
| GET isteği | Payload taşımaz |
| `WIRE_CONTEXT` | 32-bit; RX normalize metadata'sına eklenmez |
| GET_RAM TX | Aynı generated RAM tablosundan ters eşleme yalnız bu işlemde yapılır |
| RAM `LENGTH` | Pozitiftir, 8 byte'ın katıdır ve servis boyutu limitine uyar |
| RAM `OFFSET` | 8 byte'ın katıdır; RX yalnız host'un `OFFSET` değerini nihai block base'e ekler |
| RAM erişimi | Tek bir alias içinde kalır |
| `CMD` | REG hedefini seçer |
| GET_REG ve SET_REG `REGION`, `ALIAS` | `REGION`=`ALIAS`=0 zorunludur |
| GET_REG ve SET_REG `OFFSET` | Native register byte adresidir |
| V1 concrete cell'ler | Hepsine yalnız cell'in tamamı erişilir; yan yana uygun cell'ler tek transaction'da erişilebilir |
| Yan etkili işlem | Tek bir cell ile sınırlıdır |
| Descriptor ve MODE | Farklı commit domain'leridir |

RAM region'larında alias adları, boyutları ve region içindeki başlangıç adresleri aynıdır, fiziksel değerleri ise ayrıdır. Alias ile block aynı nesnedir. Kodlar okunabilir, sabit, tek byte'lık ASCII değerleridir. Nihai block base'i Python hesaplar. Adres birimleri [Adresleme ve namespace sözleşmesi](adresleme_ve_namespace_mimarisi.md) belgesinde tanımlanır.

## Package ve yapılandırma sahipliği

Generator yalnız dört VHDL package dosyası üretir: COMM_ADDRESS_CONFIG_PKG, MEM_LAYOUT_PKG, RAM_ADDRESS_MAP_PKG ve REG_ADDRESS_MAP_PKG.

Ortak sabitlerin, tiplerin ve elle yazılan RTL adapter package'larının kapsamı [Ortak RTL package sahipliği ve bağlama sözleşmesi](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md) belgesinde tanımlanır. Adapter'lar ikinci, bağımsız bir map veya protokol literal'i tanımlamaz. INTERNAL_ADDRESS_MAP_PKG yoktur. Tek kaynak akışı [Tek kaynak ve çıktı üretimi](source_of_truth_ve_artifact_uretimi.md) belgesinde tanımlanır.

## Telemetry hazırlığı ve yürütmesi

İki tarama yapılır:

1. Scheduler `o_DESC_COMMIT_ALLOWED`'ı 0 tutarak REG_MAP'in bekleyen descriptor shadow değişikliklerini LIVE tabloya yayınlamasını engeller (descriptor inhibit) ve iznin karşı uçta örneklenip geçerli olmasını bekler (settle); sonra TELEMETRY_MODULE DESC_0..7 slotlarının hepsini tarar ve yalnız bu session'a ait bir özet üretir. Scheduler özeti kaydeder ve işi Engine'e teklif etmeden önce statik ve dinamik admission denetimini (o anki koşullarla kabul denetimi) yapar.
2. İş kabul edilirse Engine, hazırlanmış session'ı (kabul edilmiş tek telemetry işinin yürütme oturumu) mevcut START handshake'i ile yürütür. İkinci tarama etkin descriptor'ları artan slot sırasıyla sunar. Bir native kaynak erişimi bitmeden sonraki erişim başlamaz. Payload byte'ları boşluksuz birleştirilir.

Prepared context, PREPARE taramasından ve özetin (K/L) kabulünden sonra, Engine START'ı veya Scheduler CANCEL'ı gelene kadar saklanan hazırlık bilgisidir. `RELEASED`, TELEMETRY_MODULE'ün bu context'in yerel descriptor borçlarını kapatıp hazırlık durumunu temizlediğini bildiren bir clock'luk pulse'tır.

| Alan veya kontrol | Davranış |
|---|---|
| START | Tek sahibi Engine'dir; START verilmemesi tek başına context'i kapatmaz. JOB_FIRE öncesinde sonuç K=0 ve L=0 ise, K>0 ve L>LIMIT(K) nedeniyle statik olarak reddedilirse veya S seçilmiş, statik geçerli ve boş olmayan hazırlanmış fırsat admission sınırları nedeniyle MISSED olarak kapanırsa Scheduler CANCEL gönderir ve gerçek `RELEASED_P`'yi bekler. CANCEL kabulü serbest bırakma sayılmaz; yerel descriptor borçları kapandıktan sonra gerçek `RELEASED_P` beklenir. JOB_FIRE sonrasında Scheduler aynı context için prepared CANCEL kullanmaz. Ayrıntılar için [Scheduler prepared cleanup kuralları](../02_RTL_MODULES/scheduler.md#prepare-summary-ve-cancel) uygulanır. |
| CANCEL ve `RELEASED` | PREPARE ile oluşturulmuş context ret ya da boş sonuçla kapanırken [Scheduler prepared cleanup kuralları](../02_RTL_MODULES/scheduler.md) uygulanır |
| K, L | K etkin descriptor sayısı, L toplam byte sayısıdır; ikisi de REG_MAP'te kalıcı sayaç veya özet olarak saklanmaz |
| K=0 | Normal, boş prepared sonuçtur ve diagnostic üretmez. Scheduler CANCEL gönderir ve gerçek `RELEASED`'ı bekler |
| S seçilmeden kapanış | [WINDOWED skip dalı](../02_RTL_MODULES/scheduler.md) uygulanır: prepared context oluşmaz ve bu fırsat için PREPARE, CANCEL ve `RELEASED` üretilmez |
| SOURCE_TYPE, descriptor ID | Wire'a eklenmez |

Her native REG okumasının bütün byte'ları, okuma isteği kabul edildiğinde alınan span kopyasından (snapshot) çıkar. RAM okumaları seçilmiş tek bir RAM-safe aralıkta tamamlanır. Telemetry'nin tamamı için tek anlık global snapshot garantisi verilmez.

## Hata, diagnostic ve tamamlanma

SET için ACK veya NACK, GET için hata frame'i yoktur. Yapılandırma ve zamanlama retleri ile backend veya kaynak hataları ayrı diagnostic olaylarıdır. Her hatalı paketin veya session'ın kök nedeni tek bir diagnostic sahibi ve yolu üzerinden bir kez raporlanır. Aggregate diagnostic sayaçları, özellikle slot24/INTERNAL_FAULT, her oluşumu sayar; paket veya session sayısını göstermez ([Slot24 aggregate ve occurrence politikası](../02_RTL_MODULES/communication.md)). Kuyrukta bekleme ve backpressure tek başına hata değildir.

`GENERIC_TX_MESSAGE_WRITER`, mesajın son iç byte'ını COMMIT izni gelene kadar tutar. TX Parser yalnız commit edilmiş, yani `LAST` ile ve taşma olmadan bitip okunmak üzere kuyruğa alınmış PSB paketlerini görür. Kaynak hatası olursa veya mesaj commit öncesinde iptal edilirse wire'a paket çıkmaz. UART'a verilmiş byte geri alınamaz, bu yüzden commit sonrasında fiziksel bir arıza veya değişmez ihlali olursa eksik frame oluşabilir. Host, CRC'si geçerli tam bir frame almadan işlemi başarılı saymaz.

Deadline'ın dolması sahte DONE üretmez. Engine, sunulmuş veya kabul edilmiş her aktarımın sahiplik borcu kendi gerçek handshake'i ya da bitiş olayıyla kapanmadan yeni bir job başlatmaz.

## Tutarlılık ve kapasite sınırları

Algorithm ACTIVE durumundayken yapılan RAM işlemleri ile COMM RAM erişimleri çakışmaz. Scheduler, bir işin başlama anını ve son RAM işlemine veya dönüşüne kadar geçen Q sınırını korunan aralıkla karşılaştırır.

| Süre veya sınır | Sözleşme |
|---|---|
| Algoritma başlama periyodu | 100 MHz production profilinde P=100000 clock (1 ms); [Scheduler profiline](../02_RTL_MODULES/scheduler.md) bağlıdır |
| Telemetry periyodu | 100 MHz production profilinde 1000000 clock (10 ms); [başlangıç ve periyot kuralına](../02_RTL_MODULES/scheduler.md) göre ilk due (periyodun ilk vuruşu) resetten sonraki ilk normal yükselen clock kenarından 1000000 clock sonra gelir; periyotlar kesintisiz sürer. WINDOWED'da window, her uygun due ile başlayan periyot uzunluğunda aralıktır ([dinamik admission](../02_RTL_MODULES/scheduler.md#dinamik-admission)). Önceki telemetry'nin henüz gerçek handshake ve bitiş olaylarıyla kapanmamış hazırlık veya cleanup borcu uygun due referansını kaydırmaz; [window ve yaş kuralları](../02_RTL_MODULES/scheduler.md) uygulanır |
| Çalışma zamanı sınırları | Hedef bağlantının garantili gecikmelerinden türetilir |
| PTF kabulü | Her window'da her sınıftan en çok bir iş kabul edilir; borç sürerken de kota uygun due'da yüklenir ve JOB_FIRE'da tüketilir ([kota kuralı](../02_RTL_MODULES/scheduler.md)) |
| Host rezervi | Scheduler, her WINDOWED telemetry admission'ında [iki eşitsizlikle](../02_RTL_MODULES/scheduler.md#dinamik-admission) şu rezervleri birlikte korur: production için bir adet 64 byte'lık normal SET_REG, garantili RAM boyunda (varsayılan 8 byte) bir SET_RAM ve bir GET_RAM için konservatif yürütme rezervi ile aynı GET_RAM yanıtının W TX rezervi. Rezerv anlık trafiğe, READY'ye, pending durumuna veya kuyruk başının doluluğuna göre azaltılmaz |

Yürütme toplamı şunları kapsar: SET_REG alma, doğrulama ve uygulama sınırı; garantili SET_RAM ve GET_RAM J sınırları; registered teklif, sınıf geçişi ve settle giderleri. Bileşenler [Scheduler dinamik admission](../02_RTL_MODULES/scheduler.md#dinamik-admission) bölümünde, profil kaynakları [elle yazılan timing profilinde (COMM_ENGINE_CONFIG_PKG ve Scheduler profil bağları)](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#comm_engine_config_pkg-ve-scheduler-profil-bağları) tanımlanır.

Nominal süreler koşulsuz bir host yanıt SLA'sı değildir. Periyot, bütçe, deadline ve garantili SET_REG boyutu [Scheduler production profilinde](../02_RTL_MODULES/scheduler.md) seçilmiştir. İki production yeterlilik şartını [Scheduler kabul kapısı](../02_RTL_MODULES/scheduler.md) denetler; şartlar üretim profilinde zorlanır, fonksiyon profilinde ihlal `severity warning` ile raporlanır. Gerçek zaman garantisi için tek bir payload limiti yeterli değildir; ayrıca şunlar doğrulanmalıdır: Engine, TX, guard ve gözlem sınırlarını içeren sayısal timing closure profili; garantili SET_REG işleminin normal metadata ve payload alımının başlangıcından doğrulama ve uygulamanın tamamlanmasına kadar sonlu süre sınırı; izinli RX trafiği ([no-burst profilinin üç zorunlu trafik kuralı ve ayrı GET_REG garanti kapsamı notu](../03_PROTOCOL_ICD/packet_and_command_spec.md#işlem-akışları-ve-kullanım-prosedürleri)); paketlerin ve kuyruk başının zamanında hazır olması; kuyruk başı boyutu; RAM-safe aralığı; karşı tarafların sonlu servis sınırları; TX ilerleme koşulları. Host servis hedefi yalnız sayılan bir SET_REG, bir 8-byte SET_RAM ve bir 8-byte GET_RAM işini kapsar; aynı WINDOWED window'undaki GET_REG host servis hedefinin kapsadığı trafiğe dahil değildir. WINDOWED GET_REG, mevcut [Scheduler sırası](../02_RTL_MODULES/scheduler.md#windowed-sırası-ve-ssiz-skip) ve [admission koşullarıyla](../02_RTL_MODULES/scheduler.md#dinamik-admission) desteklenir; GET_REG bulunan window'da sayılan hedef garanti edilmez, koşullu kalır. No-burst profilinin kurallarına uyulması bu sürümde RX FIFO taşmazlığı veya işlem kabul sınırları garantisi vermez.

| Mod | Değerlendirme sırası ve koşullar |
|---|---|
| WINDOWED (MODE=0, reset varsayılanı) | FREE'den dönüşte fırsat, [izinli MODE gözleminden sonraki ilk due](../02_RTL_MODULES/scheduler.md) ile açılır. Gözlemle aynı kenardaki veya daha önceki due kullanılmaz ve telemetry periyodunun fazı sıfırlanmaz. [Seçim ve yaş kuralına](../02_RTL_MODULES/scheduler.md) göre önceki bir borç sürerken window, yaş ve kotalar uygun due'da başlar; yeni S ve PREPARE ise gerçek cleanup gözleminden sonraki kenarı bekler. Süresi dolan veya sonraki due'nun geride bıraktığı S'siz fırsatlar [kapanış kuralıyla](../02_RTL_MODULES/scheduler.md) diagnostic üretmeden atlanır ve birikmez. S seçilmişse sıra: descriptor inhibit settle → PREPARE → özet ve admission → varsa telemetry Engine işi; S seçilmezse skip dalı izlenir. İki dal da şu sırayla ilerler: descriptor ve SET_REG live-apply fırsatı → SET_RAM → GET_REG → GET_RAM. Live-apply fırsatında REG_MAP, tamamlanmış pending shadow descriptor güncellemesini LIVE tabloya atomik olarak yayınlayabilir. S'siz kapanıştan sonra yeni fırsat sonraki due'da aranır; o anki admission ve apply koşulları geçerliliğini korur |
| FREE (MODE=1) | Yeni telemetry işi başlatılmaz; telemetry periyodu ilerlemeyi sürdürür. Aynı sınıflar sınırlı turlarda değerlendirilir; RAM-safe şartları geçerlidir |

Admission koşulunu sağlamayan kuyruk başı pop edilmez; Scheduler sonraki sınıfa geçer.

## Üretim ve bağımlılık sırası

Her RTL modülü ve tek `communication_artifact_generator.py` programı kendi uygulama sözleşmesine göre gerçekleştirilir; program yapılandırılmış USER CONFIG'i kullanır, MD dosyalarını serbest metin veya regex ile yapılandırma olarak okumaz.

Ayrı bir verification klasörü, test orkestratörü veya birden fazla codegen Python aracı oluşturulmaz. Giriş ve çıkış kontrolleri tek generator içinde kalır.

Ürüne özgü ASCII eşlemeleri [Region ve alias kataloglarında](../03_PROTOCOL_ICD/ram_interface_spec.md#region-ve-alias-katalogları) tanımlıdır. Protokol sürümü ve yayın kimliğinin kökeni ve onay durumu [Metadata kaynak kaydında](source_of_truth_ve_artifact_uretimi.md#metadata), teknik giriş kuralı [generator'ın SYSTEM_CONFIG bölümünde](../01_GENERATOR/communication_artifact_generator.md#system_config-servis-tavanları-ve-sürüm) belirtilir. Uygulama payload yorumu [opaque-64 hükmüne](source_of_truth_ve_artifact_uretimi.md#üretim-ve-bağımlılık-sırası) uyar. Seçilmiş periyot, bütçe, deadline ve garantili SET_REG boyutu [Scheduler production profilinde](../02_RTL_MODULES/scheduler.md#yapılandırma-ve-entity-arayüzü) ve [ürün entegrasyon girdilerinde](../02_RTL_MODULES/communication.md#ürün-entegrasyon-girdileri) tanımlıdır. Gerçek bileşimden ölçülecek veya türetilecek sonlu Q/J/W, guard, observation ve normal SET_REG süre sınırları [açık ölçüm ve entegrasyon işlerinde](../02_RTL_MODULES/communication.md#açık-ölçüm-ve-entegrasyon-işleri) belirtilir; sahiplik ve türetme bağları [elle yazılan timing profilinde](../02_RTL_MODULES/ortak_rtl_package_sozlesmesi.md#comm_engine_config_pkg-ve-scheduler-profil-bağları) tanımlıdır. Eksik girdiler için verilen örnekler üretim değeri sayılmaz.
