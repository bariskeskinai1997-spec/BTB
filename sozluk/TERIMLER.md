# Sade dil sözlüğü (kullanıcı onayladı, 23 Kasım 2026; 79 terim)

Karar `değiştir`: terim düz metinde kalmaz; sade karşılığı yazılır. Port, sinyal, durum, sabit adları ve kod blokları kapsam dışıdır.
Karar `açıkla`: terim kalabilir, ama belgede ilk geçtiği yerde verilen anlamla açıklanır ya da yerine davranış yazılır.
Karar `koru`: yerleşik terim; çevrilmez.

| Terim | Karar | Sade karşılık veya anlam |
|---|---|---|
| pre-edge | değiştir | kenar öncesi |
| edge | değiştir | kenar (clock kenarı) |
| next-value | değiştir | sonraki değer |
| next-state | değiştir | sonraki durum |
| release | değiştir | serbest bırakma |
| eligible | değiştir | seçilebilir |
| opaque | değiştir | içeriği yorumlanmayan |
| ownership | değiştir | sahiplik |
| accepted | değiştir | kabul edilmiş |
| local | değiştir | yerel |
| current | değiştir | mevcut |
| first | değiştir | ilk |
| non-last | değiştir | son olmayan |
| writer | değiştir | yazıcı (yazma tarafı) |
| reader | değiştir | okuyucu (okuma tarafı) |
| write | değiştir | yazma |
| read | değiştir | okuma |
| packet | değiştir | paket |
| queue | değiştir | kuyruk |
| head | değiştir | kuyruk başı |
| entry | değiştir | kayıt |
| event | değiştir | olay |
| length | değiştir | uzunluk |
| abort | değiştir | iptal |
| discard | değiştir | atma |
| terminal | açıkla | PSB: Bir paketi veya işlemi bitiren olay. PSB yazma tarafında: `LAST` işaretli byte'ın kabulü ya da `i_WR_DROP_P` iptali. Scheduler/Engine/Writer: Bir işin, isteğin veya mesajın sonucunu kesinleştiren ve borcunu kapatan gerçek son olay. Engine: job terminali JOB_DONE_P/JOB_ERROR_P'dir. Native terminal REG'de son DATA_LAST handshake'i veya RD_ERROR_P, BRAM'de child DONE'dur. Writer: message terminali COMMITTED_P'dir (ABORT yolunda ABORTED_P); "terminal PSB handshake" final LAST'lı yazmadır, COMMIT_VALID/READY terminal değildir. Scheduler: Engine terminali, PSB bank release ve fiziksel packet/wire terminali (`TX_PACKET_TERMINAL_P`) ayrı ayrı izlenir. Sahte terminal üretilmez. Guard'daki "Terminal kontrolü" (taranan son giriş) farklı anlamdadır. |
| admission | açıkla | PSB: Bir paketin başlamasına izin verilip verilmediği kararı. PSB'de iki anlamı var: tamponun boş bank denetimi (`o_WR_READY`) ve üreticinin yazmaya başlamadan önce tamamladığı kendi kabul koşulları; hangisi kastedildiği yazılır. Scheduler/Engine/Writer: Scheduler'ın bir işi (host sınıfı head'i veya telemetry) Engine'e teklif etmeden önce o anki koşullarla yaptığı kabul denetimi. Denetlenen koşullar: Engine READY, WINDOWED'da `remaining_window >= 1+J(+W)+window_guard`, RAM işinde `ram_safe` ve Q payı, telemetry'de seçilmiş fırsat, `start_deadline` ve iki host rezerv eşiği, mesaj işinde TX ledger'ın boş olması ve PSB writer'ın hazır olması. A admission edge'i, H=A+1 iş kabul (JOB_FIRE) edge'idir. Statik LIMIT(K) kontrolü ve cleanup sonrası S seçimi admission değildir. REG_MAP'teki "generic admission taraması" RX Parser'ın statik span kontrolünü kasteder (farklı anlam). |
| context | açıkla | PSB: Bir olayın uygulandığı durum bilgisi: hangi bank, hangi offset, hangi paket. Scheduler/Engine/Writer: Engine'de: kabul edilen işin/access'in tamamlanana kadar saklanan bilgileri (`job_type`, `job_addr`, `job_length`; telemetry'de `telem_total`, `telem_bytes_done`; access'te kaynak, adres, uzunluk, last; iptal bayrakları). Kaynak/access context'i native terminal ve korunan teklif kapanana kadar değişmez. Aynı sözcük şu anlamlarda da kullanılır: `MESSAGE_CONTEXT`, TX başlığının 2 byte'lık alanıdır (GET'te özgün job_addr, telemetry'de 0000); `REG_RD_CONTEXT`, REG okumasının HOST mu INTERNAL_TELEMETRY mi olduğunu belirtir; Telemetry/Scheduler'da "prepared context" hazırlık durumudur. |
| issue | açıkla | PSB'de RAM'den bir byte okumasının başlatılması (`rd_issue`). |
| commit | açıkla | Paketin `LAST` ile ve taşma olmadan bitip okunmak üzere kuyruğa alınması. |
| holding | açıkla | Okuma çıkışındaki bir byte'lık register katmanı; sıradaki byte'ı RAM'den önceden okuyup tüketici alana kadar tutar (prefetch). |
| prefetch | açıkla | Sıradaki byte'ın tüketici istemeden RAM'den önceden okunması. |
| fallback | açıkla | Geçersiz bir duruma (`when others`) düşüldüğünde uygulanan, reset eşdeğeri yerel temizleme. |
| drop | açıkla | `WR_DROP`: yazılmakta olan paketin iptali. `RD_DROP`: okunmakta olan paketin kalanının atılması. |
| handshake | koru | |
| clock | koru | |
| reset | koru | |
| FIFO | koru | |
| RAM | koru | |
| bank | koru | |
| pulse | koru | |
| assertion | koru | |
| valid | koru | |
| ready | koru | |
| register | koru | |
| byte | koru | |
| stall | koru | |
| backpressure | koru | |
| push | koru | |
| pop | koru | |
| offset | koru | |
| combinational | koru | |
| bypass | koru | |
| native | açıkla | Engine'de: kaynağın (REG_MAP veya BRAM controller) kendi düzeyindeki adres ve erişim. "native adres", REG için SOURCE−0xFC00 (1 KiB REG penceresinde alt 10 bit), RAM için 16-bit COMM byte adresidir. "native request/read", Engine'in bu kaynağa doğrudan verdiği okuma/yazma isteğidir; "native terminal" bu isteğin bitiş olayıdır (REG'de son DATA_LAST handshake'i veya RD_ERROR_P, BRAM'de child DONE). `NATIVE_REQUEST` ve `NATIVE_TERMINAL_WAIT` durum adlarıyla bağlantılıdır. communication.md'de bir yerde "native primitive" ayrıca bellek primitive'inin kendi lane sırası anlamında geçer. |
| child | açıkla | Bir entity'nin içinde instance edilen alt entity (ör. Engine'in child'ları BRAM access controller ve Writer, PTF'nin child'ı PSB, Dispatcher'ın child'ı Guard). Engine başarı sıralarındaki "child WRITE/READ request", "child stream" ve "child DONE" yalnız BRAM access controller'ı kasteder; Writer bu ifadelerde ayrıca adıyla anılır. |
| borç | açıkla | Sunulmuş veya kabul edilmiş bir aktarımın/işin, kendi gerçek handshake'i ya da terminali gelene kadar açık kalan kapatma yükümlülüğü (ör. descriptor REQ/RSP borcu, native borç, Writer OPEN/ABORT borcu, TX ledger/bank/wire borcu). Scheduler'da "hazırlık/cleanup borcu", önceki telemetry context'inin kapanmasının hâlâ beklendiğini anlatır. Borcu skip, mode/window geçişi, yeni due veya sahte pulse kapatmaz; yalnız gerçek kapanış olayı kapatır. |
| teklif | açıkla | VALID ile (veri/LAST/context ile birlikte) sunulmuş, henüz READY ile kabul edilmemiş aktarım. Teklif kabul edilene kadar kararlı tutulur ve geri çekilmez. Engine'deki "korunan teklif", iptal veya RD_ERROR_P sırasında hâlâ bekleyen PAYLOAD byte'ıdır: kaynak ve Writer onu aynı edge'de bir kez kabul edene kadar korunur. Scheduler'daki "registered offer" JOB tekliflerinin register'dan çıktığı anlamındadır (H=A+1). `PREPARE_OFFER`, `SUMMARY_OFFER`, `ACCESS_OFFER`, `HOST/OFFER` faz adlarıyla bağlantılıdır. |
| due | açıkla | Scheduler'da telemetry periyodunun (cadence) her vuruşu: resetten sonraki ilk normal edge R'den itibaren ilk due R+1000000'da, sonrakiler 1000000 clock (10 ms) arayla gelir. "Uygun due" WINDOWED'da yeni fırsatı açar ve `remaining_window`, `selected_age` ve sınıf kotalarını yükler. İzinli FREE→WINDOWED gözlemiyle aynı edge'deki veya ondan önceki due uygun değildir. `WAIT_DUE` faz adıyla bağlantılıdır. |
| cadence | değiştir | telemetry periyodu (due üreten 10 ms'lik periyodik sayaç; FREE boyunca da ilerler ve mode geçişi fazını değiştirmez) |
| inhibit | açıkla | "DESC inhibit" / "descriptor commit inhibit": Scheduler `o_DESC_COMMIT_ALLOWED`'ı 0 tutarak REG_MAP'in bekleyen descriptor shadow değişikliklerini LIVE tabloya yayınlamasını engeller. Böylece Telemetry hazırlık ve yürütme boyunca aynı canlı tabloyu okur. Inhibit yalnız descriptor domain'ine uygulanır (host shadow yazmasını engellemez). Aktif telemetry'de JOB terminali ve RELEASED_P'nin ikisi de görülmeden, jobsız yollarda RELEASED_P görülmeden çözülmez. `DESC_INHIBIT_SETTLE` faz adıyla bağlantılıdır. |
| ledger | açıkla | Scheduler'ın "TX ledger"ı: mesaj üreten tek açık işin (GET_RAM, GET_REG veya telemetry) kayıt defteri. Rezervasyon JOB_FIRE'da açılır. En az şu alanları tutar: outstanding, engine-terminal-seen, bank-release-seen, wire-terminal-seen, completion bound, is-telemetry, diagnostic-reported. Engine ERROR ile kapanır; DONE'da ise bank release ve wire/packet terminali ayrıca beklenir. Ledger boş değilken yeni mesaj üreten iş kabul edilmez. |
| cleanup | açıkla | Bir işin veya iptal edilmiş işin kalan bütün borçlarının gerçek handshake ve terminallerle kapatılması. Engine/Writer'da: kalan native byte'ların discard/drain edilmesi, ardından açık ABORT handshake'i ve gerçek ABORTED_P (Writer context'i ve FINAL_HOLD temizlenir). Scheduler'da: önceki telemetry context'inin kapanış gözlemlerinin tamamlanması (jobsız yolda RELEASED; accepted telemetry'de JOB terminali ve RELEASED; committed mesajda ayrıca bank ve wire gözlemleri). Bu son gerekli gözlem E edge'inde ise yeni S en erken E+1'de seçilir. |
| epoch | açıkla | "Duplicate epoch": Scheduler'daki resetten başlayan, bağımsız 1000000 clock (10 ms) periyotlu sayacın her periyodu. Her periyotta bir clock'luk `EPOCH_CLEAR_P` üretilir ve GET_RAM_DUPLICATE_GUARD'ın seen listesini mantıksal olarak boşaltır (count=0). Fazı cadence, window, mode veya trafikle bağlı değildir. Reset sonrası ilk EPOCH_CLEAR_P anı belirlenmemiştir. |
| prepared | açıkla | Telemetry'de PREPARE taramasından ve SUMMARY (K/L) kabulünden sonra, Engine START'ı veya Scheduler CANCEL'ı gelene kadar saklanan hazırlık context'i ("prepared context", `PREPARED_WAIT` durumu). "Prepared CANCEL", execution başlamamış bu context'in Scheduler tarafından iptalidir. JOB_FIRE'dan sonra prepared CANCEL kullanılmaz. |
| candidate | açıkla | REG_MAP'te: SET_REG akışı tamamen alınıp içerik doğrulandıktan sonra hazırlanan, shadow tabloya henüz uygulanmamış aday değer kümesi ("transaction candidate"). Geçerliyse atomik olarak shadow/pending'e uygulanır, geçersizse bütünüyle reddedilir. Protokol belgelerinde ayrıca host decoder'ın resync sırasında aradığı "candidate header" (aday paket başlığı) anlamında geçer. Bölüm başlığı/çapa adında da kullanılır (`#set-alımı-ve-candidate-uygulama`). |
| slot | açıkla | Modüle göre farklı anlamları vardır. (1) Telemetry/REG_MAP: DESC_0..7 descriptor tablosundaki sekiz kayıttan biri. (2) Diagnostic: 26 elemanlı event vektöründe/snapshot bankında bir sayaç konumu (slot14, slot24 …). (3) Engine/communication: PTF'de bir paketin metadata yeri ("META_FIRE metadata slotunu bırakır"). (4) Scheduler: `C_UART_BYTE_SLOT`, bir UART byte'ının hat süresi (≈1087 clock). (5) Guard: seen listesinde bir giriş (Slot0). (6) PSB: bank içinde bir byte konumu. |
| session | açıkla | Telemetry'de kabul edilmiş tek telemetry işinin yürütme oturumu: Engine START'ıyla başlar, SESSION metadata'sı (toplam uzunluk) ve sıralı ACCESS'lerle sürer, Engine SESSION_DONE veya SESSION_ERROR ile biter. SESSION_DONE↔JOB_DONE, SESSION_ERROR↔JOB_ERROR eşliği zorunludur. `TELEM_SESSION_*` portları ve `SESSION_OFFER`/`TELEM_SESSION` durum adlarıyla bağlantılıdır. |
| job | açıkla | Scheduler'ın JOB_VALID/JOB_TYPE ile Engine'e verdiği tek iş birimi: `JOB_SET_RAM`, `JOB_GET_RAM`, `JOB_GET_REG` veya `JOB_TELEMETRY`. JOB_FIRE ile kabul edilir, JOB_DONE_P veya JOB_ERROR_P terminaliyle biter. Engine aynı anda tek job yürütür; SET_REG bir Engine job'u değildir. Metinde Türkçe "iş" ile dönüşümlü kullanılır. |
| settle | açıkla | Scheduler'ın registered izin çıkışını (DESC_COMMIT_ALLOWED / MODE_COMMIT_ALLOWED) değiştirdikten sonra, karşı uçta örneklenip geçerli olması için beklediği edge'ler. İzin F'te değişirse REG_MAP F+1'de örnekler; Scheduler ona bağlı işi (PREPARE veya canlı MODE gözlemi) en erken F+2'de yapar. "Eşdeğer belgelenmiş settle" kullanılabilir. `DESC_INHIBIT_SETTLE` ve `MODE_OPEN/SETTLE` faz adlarıyla bağlantılıdır. |
| outstanding | değiştir | tamamlanmamış (sunulmuş/kabul edilmiş ama sonucu henüz gelmemiş); ör. "tek outstanding request" → "aynı anda en çok bir tamamlanmamış istek" |
| freeze | değiştir | dondurma (değiştirilmeden sabit tutma); ör. "descriptor freeze" → "descriptor tablosunun dondurulması", "frozen tutulur" → "dondurulmuş tutulur" |
| WINDOWED | açıkla | WINDOWED: MODE register'ının 0 değeri ve reset varsayılanıdır. Telemetry bu modda çalışır, GET_RAM duplicate denetimi bu modda uygulanır. window: WINDOWED'da her uygun due ile başlayan, uzunluğu telemetry periyoduna (1000000 clock) eşit zaman aralığı. Sıra şöyledir: telemetry → descriptor apply → SET_RAM → GET_REG → GET_RAM → bekleme. Her sınıftan en çok bir iş kabul edilir. `remaining_window` bu aralıkta kalan clock sayısıdır. Algoritma periyodu window değildir. Engine/REG_MAP'teki Türkçe "pencere" (FC00 RAM penceresi, 1 KiB REG penceresi) ayrı bir adres aralığı anlamındadır. |
| FREE | açıkla | MODE register'ının 1 değeri. Yeni telemetry başlatılmaz, global window koşulu uygulanmaz, Guard her GET_RAM'e ACCEPT verir (seen listesi değişmez). Scheduler sınırlı kotalı turlarla descriptor apply → SET_RAM → GET_REG → GET_RAM → MODE poll sırasını izler. Telemetry periyodu ilerlemeye devam eder; RAM koruması sürer. Writer/PSB'deki küçük harfli "free-bank" ve `BANK_FREE` bu modla ilgisizdir. |
| live-apply | açıkla | Scheduler'ın WINDOWED sırasında telemetry adımından sonraki "descriptor / SET_REG live-apply" adımı. Bu adımda `o_DESC_COMMIT_ALLOWED` açılır ve REG_MAP, tamamlanmış pending shadow descriptor güncellemesini LIVE tabloya atomik olarak yayınlayabilir. O anda gelen host paketinin uygulandığı anlamına gelmez. DESC inhibit sürüyorsa yayın sonraki uygun apply adımına kalır. FREE'deki karşılığı "descriptor apply adımı"dır (`APPLY` fazı). |
| snapshot | açıkla | Bir olay edge'inde değerlerin kopyasının alınıp işlem boyunca o kopyanın kullanılması. Engine'de JOB_FIRE'da PTF head adres/uzunluğu, Guard'da CHECK_FIRE'da key ve mode, REG_MAP'te read request kabulünde okunan span (bütün byte'lar bu kopyadan çıkar). Ayrıca REG_MAP'te adı konmuş "diagnostic snapshot bankı" vardır: `SNAPSHOT_CLEAR` komutuyla LIVE sayaçlardan kopyalanan 26-slot sayaç alanı (0300..0367). |
| seen | açıkla | (1) Guard: `r_SEEN_LIST`/`r_SEEN_COUNT`, WINDOWED'da bu epoch içinde ACCEPT almış tekil GET_RAM key'lerinin listesi. Aynı key yeniden gelirse DUPLICATE döner; EPOCH_CLEAR listeyi boşaltır. (2) Scheduler TX ledger'ındaki "-seen" alanları (engine-terminal-seen, bank-release-seen, wire-terminal-seen): ilgili gerçek terminal olayının gözlendiğini kaydeden bayraklar. |
| query | açıkla | Guard'da: Dispatcher'ın CHECK_VALID/READY handshake'iyle gönderdiği tek duplicate kontrol isteği (GET_RAM block-base key'i ve o anki mode). Her kabul edilen query tek RESULT_VALID pulse'ı üretir. Dispatcher sonuç gelene kadar yeni query göndermez. `r_QUERY_KEY` ve `r_QUERY_WINDOWED_MODE` register adlarıyla bağlantılıdır. |
| guard | açıkla | İki ayrı anlamı vardır. (1) "Guard": GET_RAM_DUPLICATE_GUARD modülü (Dispatcher'ın child'ı; WINDOWED'da aynı alias'a epoch içindeki tekrar GET_RAM'i reddeder). (2) Scheduler'da `window_guard` ve `ram_guard`: admission eşitsizliklerine eklenen, gerçek bileşimden ölçülen/türetilen negatif olmayan clock pay sınırları (ör. `remaining_window >= 1+J+window_guard`, `ram_safe` için `remaining_to_protection > ram_guard`). |
| RELEASED | açıkla | Telemetry'nin `o_RELEASED_P` bir-clock pulse'ı (`i_TELEM_RELEASED_P`). Telemetry, bir hazırlık veya session context'inin bütün yerel descriptor REQ/RSP/holding borçlarını kapatıp prepared/session state'ini temizlediğinde üretir. Üç yolu vardır: prepared CANCEL sonrası, PREPARE_ERROR'da kendiliğinden, aktif session'da SESSION terminalinden sonra. Aktif telemetry'de Engine JOB terminaliyle göreli sırası garanti değildir. Scheduler DESC inhibit'i çözmek için onu bekler. PSB "bank release" ile ilgisizdir. |
