# OpenDrop

**OpenDrop — Fast, local and open-source file sharing.**

OpenDrop, aynı yerel ağdaki (LAN/Wi-Fi) bilgisayarların birbirlerini otomatik olarak keşfetmesini ve kullanıcı onayıyla hızlı, güvenli ve kolay biçimde dosya paylaşmasını sağlayan açık kaynaklı bir masaüstü uygulamasıdır. AirDrop benzeri bir deneyim sunar, ancak Apple ekosisteminden tamamen bağımsızdır ve yerel ağınızda doğrudan çalışır.

---

## 📸 Ekran Görüntüsü

```text
+-------------------------------------------------------------+
|  OpenDrop                               📁 İndirilenler 🕒 |
+-------------------------------------------------------------+
|  Yakındaki Cihazlar                                         |
|  +-------------------------------------------------------+  |
|  | 💻  DESKTOP-ABC                                        |  |
|  |     192.168.1.25:52525                 [Dosya Gönder] |  |
|  +-------------------------------------------------------+  |
|                                                             |
|  Aktif Transferler                                          |
|  +-------------------------------------------------------+  |
|  | project.zip                                TRANSFERRING |  |
|  | [████████████████████░░░░░░░░░░] 67%                     |  |
|  | 93.0 MB / 138.4 MB                             32.0 MB/s |  |
|  +-------------------------------------------------------+  |
|                                                             |
|  ● Bu cihaz ağda görünür       Nazmican-PC (192.168.1.15)    |
+-------------------------------------------------------------+
```

---

## 🚀 Özellikler (v0.1 MVP)

- **Otomatik Cihaz Keşfi (mDNS / Zeroconf):** Manuel IP girmeye gerek kalmadan, aynı ağdaki diğer OpenDrop kullanıcılarını anında bulur.
- **Kullanıcı Onaylı Transfer:** Karşı taraf kabul etmedikçe hiçbir dosya transferi başlamaz.
- **Tek Kullanımlık Transfer Tokenları:** Her transfer için `secrets` modülüyle cryptographically secure, tek kullanımlık ve süre kısıtlı token üretilir.
- **HTTP Streaming Upload:** Büyük dosyalar RAM'e yüklenmez; 1 MB'lık parçalar halinde akıtılır.
- **SHA-256 Bütünlük Doğrulaması:** Dosya aktarımı tamamlandığında hash kontrol edilir. Uyuşmazlık varsa dosya otomatik silinir.
- **Path Traversal Koruması:** `../../` veya sistem kök dizini gibi saldırı içeren dosya yolları temizlenir, güvenli basename kullanılır.
- **Çakışma Yönetimi:** Mevcut bir dosyanın üzerine yazılmaz; otomatik olarak `dosya (1).zip` gibi yeni isim verilir.
- **Geçici `.part` Dosyaları:** Aktarım sırasında dosya `.part` olarak saklanır, doğrulama başarılı olunca kalıcı ismine taşınır.
- **Transfer Geçmişi:** Başarılı, reddedilmiş ve başarısız tüm işlemler `%APPDATA%/OpenDrop/history.json` dosyasında tutulur.
- **Modern ve Sade PySide6 Arayüzü:** Koyu tema, canlı transfer ilerlemesi, anlık hız ve dosya boyutu gösterimi.

---

## 🛠 Gereksinimler

- **Python:** 3.11 veya üzeri (Python 3.11, 3.12, 3.13+)
- **İşletim Sistemleri:** Windows 10/11, Linux (Ubuntu, Debian, Fedora, Arch vb.), macOS (Intel & Apple Silicon)
- **Yerel Ağ:** Cihazların aynı yerel ağda (Wi-Fi veya Ethernet) bulunması gerekir. (Varsayılan TCP portu: `52525`, mDNS UDP portu: `5353`)

---

## 📦 Platformlara Göre Kurulum Kılavuzu

Repoyu bilgisayarınıza indirin veya klonlayın:

```bash
git clone https://github.com/your-username/OpenDrop.git
cd OpenDrop
```

### 🪟 1. Windows Kurulumu

1. **Python Kontrolü:** Python 3.11+ yüklü olduğundan emin olun (`python --version`). Kurulum sırasında *"Add python.exe to PATH"* seçeneğinin işaretli olduğundan emin olun.
2. **Sanal Ortam Oluşturma ve Aktifleştirme:**
   ```powershell
   # PowerShell veya CMD üzerinde:
   python -m venv .venv
   .venv\Scripts\activate
   ```
3. **Bağımlılıkları Yükleme:**
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
4. **Çalıştırma:**
   ```powershell
   python -m opendrop.main
   ```
> **Windows Güvenlik Duvarı İpucu:** İlk çalıştırmada Windows Güvenlik Duvarı onay penceresi çıkarsa *"Özel ağlar (Private networks)"* için izin verin.

---

### 🐧 2. Linux Kurulumu (Ubuntu / Debian / Fedora / Arch)

Linux dağıtımlarında PySide6 (Qt) ve sanal ortam paketlerinin kurulu olması gerekir.

#### Adım 1: Sistem Paketlerini Yükleyin

* **Ubuntu / Debian / Linux Mint:**
  ```bash
  sudo apt update
  sudo apt install -y python3 python3-venv python3-pip libgl1 libegl1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 libxcb-xfixes0
  ```
* **Fedora / RHEL:**
  ```bash
  sudo dnf install -y python3 python3-pip mesa-libGL mesa-libEGL libxkbcommon-x11 libxcb
  ```
* **Arch Linux / Manjaro:**
  ```bash
  sudo pacman -S --needed python python-pip libxkbcommon-x11 xcb-util-cursor xcb-util-image xcb-util-keysyms xcb-util-renderutil xcb-util-wm
  ```

#### Adım 2: Sanal Ortam ve Bağımlılıklar

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

#### Adım 3: Çalıştırma

```bash
python3 -m opendrop.main
```
> **Linux Güvenlik Duvarı (UFW / firewalld):**
> Eğer UFW aktifse yerel portlara izin verin:
> ```bash
> sudo ufw allow 52525/tcp comment 'OpenDrop Transfer'
> sudo ufw allow 5353/udp comment 'OpenDrop mDNS Discovery'
> ```

---

### 🍎 3. macOS Kurulumu (Intel & Apple Silicon M1/M2/M3)

1. **Gereksinimler:** [Homebrew](https://brew.sh) ile güncel Python kurabilirsiniz:
   ```bash
   brew install python
   ```
2. **Sanal Ortam ve Bağımlılıklar:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
3. **Çalıştırma:**
   ```bash
   python3 -m opendrop.main
   ```
> **macOS İzinleri:** macOS, uygulamanın yerel ağdaki cihazları taraması için *"Yerel Ağ Erişimi (Local Network Access)"* izni isteyebilir. Bu izni onaylayın.

---

## 💻 Çalıştırma ve Özel Parametreler

Uygulamayı dilediğiniz özel parametrelerle başlatabilirsiniz:

```bash
# Özel cihaz adı ve port belirterek başlatma:
python -m opendrop.main --name "Ofis-Bilgisayari" --port 52526

# İndirme dizinini değiştirerek başlatma:
python -m opendrop.main --download-dir "/path/to/my/folder"

# Ayrıntılı hata ayıklama (debug) günlükleriyle çalıştırma:
python -m opendrop.main --debug
```

---

## 🏛 Mimari Yapı

Ağ mimarisi ile kullanıcı arayüzü (PySide6) birbirinden kesin çizgilerle ayrılmıştır. GUI, ağ ve dosya işlemlerini doğrudan ana thread'de çalıştırmaz; `SignalBridge` ve arka plan worker thread'leri aracılığıyla iletişim kurulur:

```text
OpenDrop/
├── opendrop/
│   ├── __init__.py
│   ├── main.py             # Uygulama giriş noktası ve argüman ayrıştırma
│   ├── config.py           # Dizin yolları ve logging yapılandırması
│   ├── constants.py        # Sabitler, portlar, chunk boyutu ve Enum'lar
│   ├── models.py           # Pydantic v2 veri modelleri
│   │
│   ├── network/
│   │   ├── __init__.py
│   │   ├── discovery.py    # Zeroconf mDNS servis yayınlama ve keşif
│   │   ├── server.py       # FastAPI + Uvicorn yerel transfer sunucusu
│   │   ├── client.py       # httpx streaming HTTP istemcisi
│   │   └── transfer.py     # Giden transfer orkestrasyonu ve hız takibi
│   │
│   ├── security/
│   │   ├── __init__.py
│   │   ├── hashing.py      # SHA-256 doğrulama, sanitization ve collision
│   │   └── tokens.py       # Kriptografik tek kullanımlık token yöneticisi
│   │
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── settings.py     # %APPDATA%/OpenDrop/settings.json
│   │   └── history.py      # %APPDATA%/OpenDrop/history.json
│   │
│   └── ui/
│       ├── __init__.py
│       ├── main_window.py  # PySide6 ana penceresi ve SignalBridge
│       ├── device_card.py  # Keşfedilen peer kart bileşeni
│       ├── transfer_card.py# Canlı progress ve hız gösterge kartı
│       └── receive_dialog.py# Gelen dosya onay/red modal penceresi
│
├── tests/
│   ├── test_discovery.py
│   ├── test_hashing.py
│   ├── test_security.py
│   └── test_transfer.py
│
├── requirements.txt
├── pyproject.toml
├── README.md
├── LICENSE
└── .gitignore
```

### Transfer Akış Şeması

```text
Gönderen Cihaz                                 Alıcı Cihaz
      │                                             │
      ├──── Zeroconf mDNS ile alıcıyı keşfet ───────┤
      │                                             │
      ├──── POST /api/v1/transfer/request ─────────►│
      │     (Dosya adı, boyut, SHA-256)             │
      │                                             ├─► UI: ReceiveDialog açılır
      │                                             │   (Kullanıcı Onayı)
      │◄─── TransferDecisionResponse ───────────────┤
      │     (accepted=True, token, transfer_id)     │
      │                                             │
      ├──── POST /api/v1/transfer/{id} ────────────►│
      │     (HTTP Streaming Chunks + Token)         ├─► .part dosyasına yazar
      │                                             ├─► SHA-256 hesaplar
      │                                             │
      │                                             ├─► Hash doğrulaması:
      │                                             │   ✓ Eşleşirse: nihai ada taşı
      │                                             │   ✗ Hatalıysa: .part dosyasını sil
      │◄─── 200 OK {"status": "completed"} ─────────┤
```

---

## 🔒 Güvenlik

1. **Path Traversal Engelleme:** Kullanıcı tarafından gönderilen dosya adlarındaki `../`, `..\\`, sürücü harfleri ve sistem ayırıcıları filtrelenir; yalnızca güvenli dosya taban adı (basename) kullanılır. Hedef dizin dışına taşma denemeleri anında engellenir.
2. **Kriptografik Token:** Her transfer için `secrets.token_urlsafe(32)` ile oluşturulan token kullanılır. Token tek kullanımlıktır; transfer tamamlandığında, iptal edildiğinde veya 5 dakikalık süre dolduğunda geçersiz kalır.
3. **RAM Koruması:** Büyük boyutlu dosyalar belleğe alınmaz. Diskten 1 MB'lık parçalarla okunur ve doğrudan HTTP soketine basılır.
4. **Veri Bütünlüğü:** Dosya diske tamamen indikten sonra SHA-256 hash kontrolü yapılır. Bit bozulması veya manipülasyon durumunda dosya diske kaydedilmez.

---

## 🧪 Testlerin Çalıştırılması

Tüm birim ve entegrasyon testlerini çalıştırmak için:

```bash
pytest -v
```

Test kapsamı:
- SHA-256 hesaplama ve büyük dosya streaming
- Path traversal engelleme ve safe destination kontrolü
- Dosya adı çakışmalarında artırımlı isimlendirme
- Tek kullanımlık token doğrulaması, süre aşımı ve iptal mekanizması
- Zeroconf kendi cihazını filtreleme ve duplicate cihaz önleme
- FastAPI sunucusu üzerinden transfer isteği, onay/red, streaming yükleme ve hash doğrulaması

---

## 🗺 Yol Haritası (Roadmap)

- [x] v0.1: LAN Zeroconf keşfi, onaylı transfer, streaming upload, SHA-256, PySide6 GUI
- [ ] v0.2: Klasör (dizin) transfer desteği (otomatik zip veya multipart)
- [ ] v0.3: QR kod ile hızlı cihaz eşleştirme
- [ ] v0.4: TLS / Uçtan Uca Şifreli (E2EE) transfer kanalı
- [ ] v0.5: Linux ve macOS için paketleme (AppImage / dmg)
- [ ] v0.6: Güvenilen cihazlar (Trusted Devices) - otomatik kabul modu
- [ ] v0.7: Kesintiye uğrayan transferleri kaldığı yerden devam ettirme (Resumable transfers)

---

## 🤝 Katkıda Bulunma

1. Bu depoyu Fork edin.
2. Yeni bir özellik dalı oluşturun (`git checkout -b feature/harika-ozellik`).
3. Değişikliklerinizi commit edin (`git commit -m 'feat: Yeni özellik eklendi'`).
4. Dalınıza push yapın (`git push origin feature/harika-ozellik`).
5. Bir Pull Request açın.

---

## 📄 Lisans ve Sorumluluk Reddi (License & Disclaimer)

Bu proje **[PolyForm Noncommercial License 1.0.0](LICENSE)** altında lisanslanmıştır.

- **İzin Verilenler:** Kodu kişisel veya eğitim amaçlı serbestçe indirebilir, inceleyebilir, değiştirebilir ve dağıtabilirsiniz.
- **Yasak Olanlar:** Bu kod veya türevleri **doğrudan veya dolaylı hiçbir ticari amaçla kullanılamaz, satılamaz, ücretli hizmete dönüştürülemez ve üzerinden para kazanılamaz.**
- **Sorumluluk Reddi (As-Is):** Bu yazılım "olduğu gibi" sağlanmaktadır. Yazılımın kullanımından kaynaklanabilecek veri kaybı, ağ kesintisi veya donanım/yazılım hasarı dahil hiçbir durumdan geliştirici/yazar sorumlu tutulamaz. Detaylar için [LICENSE](LICENSE) dosyasına bakınız.
