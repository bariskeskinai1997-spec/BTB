# BTB — Haberleşme mimarisi gerçekleme çalışması

Bu depo, FPGA haberleşme mimarisinin belge setini, Host–FPGA ICD belgesini (Word ve Excel) ve gereksinimlerini içerir. Mimari belgelerin tanımladığı Python generator'ını ve VHDL kod yazım standardını da içerir; RTL kodu içermez.

## Beklenen çalışma

Belgelerdeki mimariyi gerçekleyen RTL kodunu ve testbench'leri yazın, testleri çalıştırın ve sonuçlarını raporlayın.

## İçerik

| Klasör | İçerik |
|---|---|
| `mimari/` | Mimari belge seti (30 belge). Okumaya [`mimari/README.md`](mimari/README.md) ile başlayın; okuma ve uygulama sırası oradadır. |
| `mimari/00_GENEL_MIMARI/` | Genel mimari, adresleme ve namespace, veri akışı, tek kaynak ve artifact üretimi |
| `mimari/01_GENERATOR/` | Adres/konfigürasyon paketlerini, host JSON'unu ve ICD'yi üreten Python generator'ının sözleşmesi |
| `mimari/02_RTL_MODULES/` | Top-level `communication`, ortak RTL package sözleşmesi ve her RTL modülünün sözleşmesi |
| `mimari/03_PROTOCOL_ICD/` | ICD belgeleri: paket ve komut yapısı, CRC ve örnekler, register, RAM ve telemetry arayüzleri, ICD içerik sözleşmesi, Word ve Excel ICD şablonları |
| `generator/` | `communication_artifact_generator.py`: dört VHDL package'ını (`comm_address_config_pkg`, `mem_layout_pkg`, `ram_address_map_pkg`, `reg_address_map_pkg`), host JSON'unu ve ICD'yi üreten tek Python generator'ı. Sözleşmesi `mimari/01_GENERATOR/`. Kullanım: `python generator/communication_artifact_generator.py --check` veya `--out <yeni_dizin> --icd both` (Word/Excel için `python-docx` ve `openpyxl` gerekir). |
| `standartlar/` | `VHDL_KOD_YAZIM_STANDARDI.md`: RTL ve testbench kodunun uyacağı VHDL kod yazım standardı (VHDL-2008). |
| `icd/` | Host–FPGA arayüz kontrol belgesi (ICD): `Host_FPGA_ICD.docx` (Word) ve `Host_FPGA_ICD.xlsx` (Excel). Profil `HABM_100MHZ_921600_8N1`, harita revizyonu `HABM-MAP-2026-11-01`, protokol sürümü `2.0.0`. Belgeler `mimari/03_PROTOCOL_ICD/` sözleşmelerine göre üretildi. |
| `gereksinimler/` | Mimariden türetilmiş gereksinim seti ve matrisler. Okumaya `OZET.md` ile başlayın. |
| `sozluk/TERIMLER.md` | Belgelerde kullanılan terimlerin sözlüğü |

### `gereksinimler/` dosyaları

| Dosya | İçerik |
|---|---|
| `REQUIREMENTS.md` | Gereksinimler (sistem, alt sistem, modül) |
| `RTM.md` | İzlenebilirlik matrisi: gereksinim ↔ mimari bölüm |
| `VERIFICATION_MATRIX.md` | Doğrulama matrisi: her gereksinimin doğrulama yöntemi |
| `COMPLIANCE_MATRIX.md` | Belgesel karşılama matrisi |
| `INTERFACE_OBLIGATIONS.md` | Arayüz ve dış taraf yükümlülükleri |
| `DERIVA_MATRISLER.xlsx` | Aynı matrislerin Excel çalışma kitabı |
| `TECHNICAL_APPENDIX.md` | Matrislerdeki mimari referansların kaynak kayıtları |
| `CHANGE_RECORDS.md`, `CHANGE_REPORT.md` | Önceki gereksinim sürümüne göre değişiklikler |
| `records/requirements.json` | Gereksinim kayıtlarının makine okunur biçimi |

## Bilinmesi gerekenler

- Gereksinim tablolarındaki ana bölüm aktif gereksinimlerdir. Her dosyanın sonundaki "Adaylar ve uygulanmayan öneriler" bölümü onaylanmamış taslaklardır; bağlayıcı değildir.
- Gereksinimler, mimari setin biraz daha eski bir sürümünden türetildi. Sonradan 5 belgede küçük değişiklik yapıldı: `ortak_rtl_package_sozlesmesi.md`, `communication_artifact_generator.md`, `packet_staging_buffer.md`, `packet_transaction_fifo.md`, `tx_driver.md`. Şu 10 onaylı gereksinimin anlamı mimaride değişti, ama metni güncellenmedi: SUB-PKG-004, SUB-PKG-012, SUB-PKG-013, SUB-PKG-014, SUB-PKG-020, SUB-PKG-022, SUB-PKG-036, MOD-SCH-020, MOD-SCH-025, SUB-INT-059. Bir gereksinim mimari belgeyle çelişirse mimari belge geçerlidir.
- RTL modüllerinin bir kısmı, generator'ın ürettiği VHDL paketlerine bağlıdır (`comm_address_config_pkg`, `mem_layout_pkg`, `ram_address_map_pkg`, `reg_address_map_pkg`). Ayrıntılar `mimari/README.md` ve `mimari/01_GENERATOR/communication_artifact_generator.md` içindedir.
- `mimari/TESLIM_NOTLARI.md` belge setinin dayandığı kaynakları anar (`rtl.zip`, `memcfg(1).py` vb.). Bu kaynaklar depoda yoktur. Gereken değerler mimari belgelere yazılmıştır.
