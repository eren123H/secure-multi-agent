# Güvenli Multi-Agent Veri Analizi Ekibi

Herhangi bir CSV dosyasını otomatik olarak analiz eden çoklu yapay zekâ ajanı (multi-agent) projesi. Kaggle'dan indirdiğin bir veri setini `veri/` klasörüne koyarsın, ajan ekibi veriyi inceler, grafikleri çizer, yorumları kontrol eder ve sonuçları tek bir HTML panoda toplar.

[CrewAI](https://docs.crewai.com) ile yazıldı. Ajanların yazdığı Python kodu, internete kapalı bir **Docker** kutusunda çalışır.

## Nasıl çalışır?

```
CSV → Veri Kâşifi → Görselleştirme Uzmanı → Kalite Kontrol Editörü → Pano Tasarımcısı → pano.html
```

Ajanlar veriyi kendileri okumaz. Her ajan Python kodu yazar, kod Docker kutusunda çalışır, ajan sadece kodun çıktısını (özet istatistikler, hata mesajları) görür. Böylece:

- Hesaplamaları dil modeli değil Python yapar, sayılar doğru olur.
- Büyük veri setleri de modelin token limitine sığar.
- Ham veri bilgisayardan dışarı çıkmaz, modele sadece özetler gider.

## Ekip

| Ajan | Görevi | Model |
|---|---|---|
| Veri Kâşifi | Sütunları, veri tiplerini, eksik değerleri ve temel istatistikleri çıkarır | Gemini 3.5 Flash-Lite |
| Görselleştirme Uzmanı | Verideki en anlamlı 4-6 grafiği seçip çizer | Gemini 3.5 Flash-Lite |
| Kalite Kontrol Editörü | Yorumları gerçek sayılarla karşılaştırır, abartıları ve atlanan bulguları düzeltir | Gemini 3.6 Flash |
| Pano Tasarımcısı | Sonuçları ve grafikleri tek dosyalık bir HTML panoya dönüştürür | Gemini 3.5 Flash-Lite |

Hafif modeller çok istek atılan işlere, güçlü model ise az ama önemli karar veren kalite kontrol rolüne verildi. Bu dağılım Gemini API'nin ücretsiz katmanındaki günlük istek limitlerine göre yapıldı.

## Güvenlik

Ajanların yazdığı kod yapay zekâ tarafından üretildiği için doğrudan bilgisayarda çalıştırılmaz:

- **Docker kutusu:** Kod, bilgisayardaki diğer dosyalardan yalıtılmış bir kutuda çalışır.
- **İnternet kapalı:** Kutunun ağ bağlantısı yoktur (`--network none`).
- **Veri salt okunur:** `veri/` klasörü kutuya sadece okunabilir olarak bağlanır. Ajanlar CSV dosyalarını değiştiremez ya da silemez.
- **Tek yazma alanı:** Kod sadece `cikti/` klasörüne yazabilir.
- **Kaynak sınırları:** Her kod en fazla 60 saniye, 1 GB RAM ve 1 işlemci kullanabilir.
- **Kısıtlı kullanıcı:** Kod kutunun içinde yönetici (root) olarak değil, sıradan bir kullanıcı olarak çalışır.

## Kurulum

Gerekenler: [Docker Desktop](https://www.docker.com/products/docker-desktop/), [uv](https://docs.astral.sh/uv/) ve bir [Gemini API anahtarı](https://aistudio.google.com).

```bash
# 1. Projeyi indir ve klasöre gir
git clone https://github.com/eren123H/secure-multi-agent.git
cd secure-multi-agent

# 2. Kodun çalışacağı Docker kutusunu kur (bir kere yeterli)
docker build -t veri-kutusu .

# 3. Python ortamını kur
uv venv --python 3.12
source .venv/bin/activate
uv pip install "crewai[google-genai]" python-dotenv

# 4. API anahtarını ekle
cp .env.ornek .env
# .env dosyasını açıp GEMINI_API_KEY satırına kendi anahtarını yaz
```

## Kullanım

Docker Desktop açıkken:

```bash
# CSV dosyasını veri/ klasörüne koy, sonra:
python ekip/main.py dosya_adi.csv
```

Program başlamadan önce Docker'ın açık olduğunu, kutunun kurulu olduğunu ve API anahtarının girildiğini kontrol eder. Bir sorun varsa ajanlar hiç çalışmadan ne yapılması gerektiğini söyler.

## Çıktılar

- **`cikti/pano.html`:** Veri özeti, en önemli bulgular, grafikler ve yorumları, kalite kontrol notları.
- **`kullanim_raporu.csv`:** Her çalıştırmada her ajanın kaç istek attığı, kaç token harcadığı, kaç kez kod çalıştırdığı ve kaçının hata verdiği. Dosya her çalıştırmada üzerine yazılmaz, altına eklenir.

## Örnek çıktı

Kaggle'daki Netflix veri setiyle (7.787 içerik) yapılan bir çalıştırmada ekibin kendi seçip çizdiği grafiklerden üçü. Grafik türlerini, başlıkları ve eksen adlarını ajanlar belirledi; kalite kontrol ajanı yorumları gerçek sayılarla karşılaştırıp onayladı.

| Yayın yılı dağılımı | İlk 10 ülke | Yaş sınıflandırması |
|---|---|---|
| ![Yayın yılı dağılımı](docs/ornek-cikti/yayin-yili.png) | ![En çok içerik üreten ülkeler](docs/ornek-cikti/ulkeler.png) | ![Yaş sınıflandırmaları](docs/ornek-cikti/yas-siniflandirmasi.png) |

## Proje yapısı

```
secure-multi-agent/
├── Dockerfile           # Kodun çalıştığı Python kutusunun tarifi
├── requirements.txt     # Kutuya kurulan kütüphaneler
├── .env.ornek           # API anahtarı için örnek dosya
├── ekip/
│   ├── main.py          # Ajanlar, görevler, ekip ve kullanım raporu
│   └── python_araci.py  # Ajanların kodunu Docker'da çalıştıran araç
├── veri/                # CSV dosyaları (GitHub'a yüklenmez)
├── cikti/               # Grafikler ve pano (GitHub'a yüklenmez)
└── docs/ornek-cikti/    # README'deki örnek grafikler
```

## Yol haritası

- [x] Veri keşfi, otomatik grafikler ve HTML pano
- [x] Kalite kontrol ajanı ve ajan bazında kullanım raporu
- [ ] Makine öğrenmesi ajanı (scikit-learn ile model kurup sonuçları yorumlama)
- [ ] Etkileşimli pano ve dosya yükleme arayüzü
- [ ] Derin öğrenme ile klasik makine öğrenmesinin karşılaştırılması
