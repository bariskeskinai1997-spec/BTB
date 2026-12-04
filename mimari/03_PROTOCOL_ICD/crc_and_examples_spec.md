# CRC ve byte düzeyinde örneklerin üretim sözleşmesi

Frame CRC'si CRC-16/CCITT-FALSE ile `DIRECTION` byte'ından payload sonuna kadar hesaplanır ve frame sonunda MSB byte önce gönderilir. Kullanıcı ICD'sinin byte düzeyindeki örnekleri, yayına çıkan üretim modelinin servis tavanlarına göre tam frame hex'iyle ya da `bu profilde uygulanamaz` kaydıyla verilir.

## CRC ve byte düzeyinde örnekler

### CRC parametreleri ve kapsamı

| Parametre | Değer |
|---|---|
| Algoritma | CRC-16/CCITT-FALSE |
| width | 16 |
| poly | 0x1021 |
| init | 0xFFFF |
| refin | false |
| refout | false |
| xorout | 0x0000 |
| Sonuç sırası | uint16, MSB byte önce |
| Standart test | ASCII `123456789` → 29B1 |

| Alan | CRC kapsamı |
|---|---|
| DIRECTION | CRC hesabı bu byte ile başlar |
| CMD, REGION, ALIAS, OFFSET2, LENGTH2 | Dahildir |
| payload | Varsa dahildir |
| ABC, gönderilen CRC | Dahil değildir |

### Bağımsız örnek algoritma

```python
def crc16_ccitt_false(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc
```

[Generator](../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) frame'i kurar ve algoritmaya yalnız CRC kapsamındaki alanları (body) verir. RX ve TX RTL aynı matematiksel tanımı uygular: CRC yalnız kabul edilmiş bir byte ile ve her handshake için bir kez güncellenir. UART'ın bitleri LSB önce göndermesi CRC algoritmasının refin ayarını değiştirmez.

### ICD'de bulunması gereken örnekler

ICD en az şu örnekleri içermelidir: SET_RAM, GET_RAM request ve response, SET_REG, GET_REG request ve response, descriptor tablo yazma, mixed telemetry, semantic olarak geçersiz ve CRC'si geçersiz örnekler.

Her örnek şunları içermelidir: işlem, önkoşullar, alan tablosu, tam hex, CRC kapsamı ve beklenen response veya etki.

### Tam hex uygulanabilirlik koşulları

Üretim örneklerinin frame'leri yayına çıkan üretim modelinden, onun limitlerine göre yeniden hesaplanır; sabit DEMO frame'leri her üretim profiline uygun sayılmaz.

| Örnek | Tam hex uygulanabilirlik koşulu |
|---|---|
| SET_RAM, GET_RAM request/response, MODE SET, PROTOCOL_VERSION GET request/response | [Örnek kapasite tablosundaki dört dal](../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) uygulanır. |
| Mixed telemetry, Full64 diagnostic GET_REG, nonzero-offset RAM | Aynı tablodaki [üç ek uygulanabilirlik dalı](../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) uygulanır. Full64 için `max_get_reg_bytes >= 64` ile etkin diagnostic base'inden başlayan, hole içermeyen ve tam cell sınırlarında biten 64-byte span birlikte gerekir. Yerleşim sağlanmazsa kapasite yeterli olsa da kart korunur; request ve response hex'i birlikte bastırılır. Uygulanamazlık kaydı yerleşim koşulunun adını, span gereğini ve etkin diagnostic base, stride, size ve üye sayısını içerir. Bu diagnostic yerleşim koşulu diğer iki dala uygulanmaz. Küçültülmüş varyant verilmez. |
| Tek 64-byte descriptor tablo SET işlemi | [Generator tek yazma kuralı](../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) uygulanır. `max_set_reg_bytes >= 64` olmalıdır. Ayrıca etkin descriptor yerleşimi hole içermeyen tek 64 byte'lık span olmalıdır ([descriptor yerleşim önkoşulu](telemetry_interface_spec.md#profil-değiştirme-prosedürü)). Yerleşim sağlanmazsa kapasite yeterli olsa da kart korunur ve hex verilmez; uygulanamazlık kaydı yerleşim önkoşulunun adını, hole içermeyen tek 64 byte'lık span gereğini ve etkin descriptor base, stride ve size değerlerini içerir. GET tavanı ek koşul değildir. Küçültülmüş varyant üretilmez. |
| Bağlı tam descriptor kurulumu ve active readback | `max_set_reg_bytes >= 64` ve `max_get_reg_bytes >= 64` olmalıdır. [Profil kurma ve active readback prosedürü](telemetry_interface_spec.md#profil-değiştirme-prosedürü) uygulanır. Etkin descriptor yerleşimi de yerleşim önkoşulunu sağlamalıdır. Tek yazma örneğinin uygulanabilir olması tam kurulumun başarılı olacağı anlamına gelmez. |
| DEMO descriptor kapasitesi | SET_REG ve GET_REG maksimumları 512 byte'tır; tek yazma, bağlı tam kurulum ve readback kapasite önkoşulları sağlanır. |

Dört kapasite dalında uygulanabilir örnekler legal boy kullanır; RAM örneğinin boyu [legal builder ve örnek kapasite kurallarına](../01_GENERATOR/communication_artifact_generator.md#paket-crc-ve-örnek-yardımcıları) göre seçilir.

Koşullar sağlandığında legal tam frame hex'i verilir; SET örneklerine sahte ACK eklenmez. Tavan veya koşul sağlanmıyorsa örnek ICD'de kalır, ancak hex yerine şu bilgilerle bağlantılı `bu profilde uygulanamaz` kaydı verilir: işlem adı, tavan veya koşul adı, gerekli asgari değer ve etkin modeldeki değer. Bir GET örneği uygulanamıyorsa request ve response birlikte bastırılır; payload'sız request ayrıca yayımlanmaz.

### Bağlı tam descriptor kurulumu örneğinin beklenen etkisi

Beklenen etki açıklaması WINDOWED (MODE=0) moduna dönüşün şu kurallarını içermelidir:

- WINDOWED'a dönüş, 10 ms aralıklarla periyodik fırsat üreten ve FREE (MODE=1) boyunca ilerleyen sayacın fazını başlatmaz ve sıfırlamaz.
- İzinli FREE→WINDOWED geçişinin gözlemlenmesinden sonraki ilk periyodik fırsat kullanılır; gözlemle aynı clock kenarındaki veya ondan önceki fırsatlar kullanılmaz.
- SET gönderimi bu gözlemin yerine geçmez.
- Fırsatın zamanı, ilk frame'in o anda teslim edileceğini garanti etmez.

Daha dar bir profilde descriptor örneği başarılı tam kurulum olarak sunulmaz.

### DEMO referans frame'leri

Aşağıdaki sekiz frame DEMO referans alt kümesidir. Descriptor tablo yazma örneği yayına çıkan üretim modelinden, CRC-fault örneği ise [Hata, ret, timeout ve toparlanma](#hata-ret-timeout-ve-toparlanma) kurallarına göre üretilir; bu iki örnek için referans hex verilmez.

- RAM X/A eşlemesi yalnız test içindir. Üretimdeki region ve alias kodları [RAM üretim kataloğunda](ram_interface_spec.md#region-ve-alias-katalogları) belirlenir ve açıkça USER CONFIG'e girilir. DEMO örnekleri eksik üretim girdilerinin yerine kullanılmaz.
- 0.0.0 version response'u üretim sürümü değildir.
- Sabit register request'leri REGION ve ALIAS alanlarında 00 00 kodlamasını kullanır.

#### PROTOCOL_VERSION GET request

```text
41 42 43 50 03 00 00 00 08 00 04 CB FD
```

#### PROTOCOL_VERSION demo0.0.0 response

```text
41 42 43 41 03 00 00 00 08 00 04 00 00 00 00 38 9D
```

#### MODE FREE SET request

```text
41 42 43 50 04 00 00 00 00 00 04 00 00 00 01 A6 89
```

#### GET_RAM X/A, offset 16, uzunluk 8

```text
41 42 43 50 02 58 41 00 10 00 08 9E 3D
```

#### GET_RAM X/A response

```text
41 42 43 41 02 58 41 00 10 00 08 11 22 33 44 55 66 77 88 0A 06
```

#### SET_RAM X/A, offset 16, uzunluk 16

```text
41 42 43 50 01 58 41 00 10 00 10 11 22 33 44 55 66 77 88 AA BB CC DD EE FF 00 11 97 43
```

#### TELEMETRY demo RAM8+VERSION4

```text
41 42 43 41 05 00 00 00 00 00 0C 11 22 33 44 55 66 77 88 00 00 00 00 3B DA
```

#### Geçersiz RAM isteği: offset 4, uzunluk 8, CRC doğru

```text
41 42 43 50 02 58 41 00 04 00 08 01 9E
```

## Hata, ret, timeout ve toparlanma

| Durum | Kural |
|---|---|
| Semantic olarak geçersiz frame | Doğru CRC taşımalıdır. |
| OFFSET4 RAM reddi | CRC hatası örneğinden ayrı tutulmalıdır. |
| CRC hatası örneği | Legal bir frame'in CRC'sinin bir biti değiştirilerek oluşturulur. |
| Eksik frame (truncation) örneği | Byte eksiltilerek veya yanlış `LENGTH` değeriyle oluşturulur; CRC hatası örneğinden ayrıdır. |

Üst katman bu durumların hiçbirini başarılı response olarak kabul etmemelidir.

## Garanti sınırları, içerik kaynakları ve yayın koşulları

Sekiz DEMO referans frame'inin CRC'leri bit döngülü hesapla ve standart kütüphanenin `crc_hqx` hesabıyla karşılaştırılmıştır. Bu karşılaştırma bir RTL veya board golden-test sonucu değildir.

- Generator self-check'i standart test vektörünü ve birkaç bağımsız frame'i yeniden karşılaştırmalıdır; bunun için verification platformu kurması gerekmez.
- Yayınlanan örneklerin alan tablolarındaki byte index'leri gerçek hex ile eşleşmelidir.
- TYPE, LENGTH veya servis tavanı gibi kuralları bypass eden, yalnız test için yazılmış encoder normal host builder arayüzünde bulunmamalıdır.
