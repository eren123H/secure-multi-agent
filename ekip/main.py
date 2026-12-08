"""
Veri Analizi Ekibi - 1. Aşama + Kalite Kontrol
Kullanım:  python ekip/main.py dosya_adi.csv
CSV dosyası veri/ klasöründe olmalı.
Sonuçlar:  cikti/pano.html  ve  kullanim_raporu.csv
"""
import csv
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process, LLM

from python_araci import PythonCalistirici, KULLANIM, PROJE, VERI, CIKTI, docker_hazir_mi

load_dotenv(PROJE / ".env")

# --- Modeller ---
# Bu modellerde temperature gibi ayarlar verilmez, Google bunları kaldırdı.
HAFIF = "gemini/gemini-3.5-flash-lite"  # günde 500 istek
GUCLU = "gemini/gemini-3.6-flash"       # günde 20 istek: sadece kalite kontrolde

RAPOR = PROJE / "kullanim_raporu.csv"   # ajanların erişemediği yerde durur

# --- Başlamadan önce kontroller ---
# Ajanlar çalışmaya başlamadan sorunları yakalarsak tek bir istek bile boşa gitmez.
VERI.mkdir(exist_ok=True)
CIKTI.mkdir(exist_ok=True)

hazir, mesaj = docker_hazir_mi()
if not hazir:
    print(mesaj)
    sys.exit(1)

anahtar = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
if not anahtar or anahtar.startswith("buraya"):
    print("Gemini API anahtarı bulunamadı. .env dosyasına GEMINI_API_KEY=... satırını ekle.")
    sys.exit(1)

# --- Hangi CSV analiz edilecek? ---
if len(sys.argv) < 2:
    print("Kullanım: python ekip/main.py dosya_adi.csv")
    sys.exit(1)
csv_adi = sys.argv[1]
if not (VERI / csv_adi).exists():
    print(f"'{csv_adi}' bulunamadı. Dosyayı veri/ klasörüne koy.")
    sys.exit(1)

ORTAK_KURALLAR = (
    " Python kodunu sadece python_calistir aracıyla çalıştırırsın. "
    "Veri /veri klasöründedir ve salt okunurdur. Bütün dosyaları /cikti klasörüne kaydet. "
    "Verinin satırlarını asla tek tek yazdırma, sadece özet bilgiler yazdır. "
    "Kodun hata verirse hata mesajını oku, kodu düzelt ve tekrar dene."
)

# Her ajana ayrı model nesnesi ve ayrı araç veriyoruz.
# Böylece hangi ajanın ne kadar kullandığı ayrı ayrı ölçülebiliyor.
EKIP_KAYDI = []  # (ajan, model adı, llm nesnesi, araç)


def ajan_olustur(rol, hedef, hikaye, model_adi, max_iter=8, max_rpm=10):
    llm = LLM(model=model_adi)
    arac = PythonCalistirici(etiket=rol)
    ajan = Agent(
        role=rol, goal=hedef, backstory=hikaye + ORTAK_KURALLAR,
        tools=[arac], llm=llm, max_iter=max_iter, max_rpm=max_rpm, verbose=True,
    )
    EKIP_KAYDI.append((ajan, model_adi, llm, arac))
    return ajan


# --- Ajanlar ---
kasif = ajan_olustur(
    "Veri Kâşifi",
    "CSV dosyasının yapısını ve veri kalitesini ortaya çıkarmak",
    "Yeni bir veri setini ilk inceleyen, dikkatli bir veri analistisin.",
    HAFIF,
)
gorsellestirici = ajan_olustur(
    "Görselleştirme Uzmanı",
    "Verideki en önemli örüntüleri anlaşılır grafiklerle göstermek",
    "matplotlib ve seaborn ile sade, okunaklı grafikler çizen bir uzmansın.",
    HAFIF,
)
editor = ajan_olustur(
    "Kalite Kontrol Editörü",
    "Analiz yorumlarının gerçek sayılarla uyuştuğundan ve önemli bulguların atlanmadığından emin olmak",
    "Titiz, kanıta dayalı çalışan kıdemli bir veri bilimcisin. Abartılı ve dayanaksız ifadelere izin vermezsin.",
    GUCLU, max_iter=5, max_rpm=4,  # günde 20 istek hakkı var, idareli kullan
)
pano_tasarimcisi = ajan_olustur(
    "Pano Tasarımcısı",
    "Analiz sonuçlarını ve grafikleri tek bir HTML panoda toplamak",
    "İş dünyası için temiz ve anlaşılır raporlar hazırlayan bir tasarımcısın.",
    HAFIF,
)

# --- Görevler ---
kesif_gorevi = Task(
    description=(
        f"/veri/{csv_adi} dosyasını pandas ile yükleyen ve şunları yazdıran kodu yaz ve çalıştır: "
        "satır ve sütun sayısı; her sütunun adı, veri tipi ve eksik değer sayısı; "
        "sayısal sütunların özet istatistikleri (describe); "
        "kategorik sütunların benzersiz değer sayısı ve en sık 5 değeri. "
        "Sonra bu çıktıları yorumla: hangi sütunlar sayısal, hangileri kategorik, veri kalitesi sorunları neler."
    ),
    expected_output="Sütun listesi (ad, tip, eksik değer), önemli istatistikler ve veri kalitesi sorunlarını anlatan Türkçe bir özet.",
    agent=kasif,
)

grafik_gorevi = Task(
    description=(
        f"Veri Kâşifi'nin özetine göre /veri/{csv_adi} için en anlamlı 4 ila 6 grafiği seç ve çiz. "
        "Örneğin önemli sayısal sütunların dağılımları, kategorik sütunların sıklıkları, "
        "sayısal sütunlar arasındaki korelasyon ısı haritası. "
        "Grafikleri /cikti/grafik_1.png, /cikti/grafik_2.png şeklinde kaydet, başlıklar Türkçe olsun. "
        "Eksen adları grafiğin gerçekte gösterdiği şeyi doğru anlatsın: histogramda dikey eksen 'Frekans' olur. "
        "Kodun en başında matplotlib.use('Agg') kullan ve her grafikten sonra plt.close() çağır."
    ),
    expected_output="Kaydedilen her grafik için dosya adı ve grafiğin ne gösterdiğini anlatan 1-2 cümlelik Türkçe yorum.",
    agent=gorsellestirici,
    context=[kesif_gorevi],
)

kontrol_gorevi = Task(
    description=(
        "Veri Kâşifi'nin ve Görselleştirme Uzmanı'nın yorumlarını kontrol et. "
        f"Bunun için /veri/{csv_adi} üzerinde gerçek değerleri hesaplayan TEK bir kod yaz ve çalıştır: "
        "bütün sayısal sütunların birbirleriyle korelasyonları, kategorik sütunlara göre sayısal sütunların ortalamaları "
        "ve yorumlarda geçen diğer sayılar. Sonra şunları düzelt: "
        "1) gerçek sayılarla uyuşmayan ifadeler; "
        "2) abartılı ifadeler (korelasyon için ölçek: |r| < 0,3 zayıf, 0,3-0,7 orta, > 0,7 güçlü); "
        "3) atlanan önemli bulgular; "
        "4) hiç incelenmemiş önemli sütunlar."
    ),
    expected_output=(
        "Dört bölümlü Türkçe metin: (a) düzeltilmiş veri özeti, "
        "(b) her grafik için dosya adıyla birlikte onaylanmış ya da düzeltilmiş yorum, "
        "(c) sayılarla desteklenmiş en önemli 3 bulgu, "
        "(d) yaptığın düzeltmelerin listesi (eski ifade -> yeni ifade)."
    ),
    agent=editor,
    context=[kesif_gorevi, grafik_gorevi],
)

pano_gorevi = Task(
    description=(
        "Kalite Kontrol Editörü'nün onayladığı ve düzelttiği metinleri kullanarak /cikti/pano.html adında "
        "tek dosyalık bir HTML pano oluşturan Python kodunu yaz ve çalıştır. Panoda sırasıyla şunlar olsun: "
        "başlık, veri setinin kısa özeti, 'En Önemli Bulgular' bölümü, veri kalitesi notları, "
        "her grafik ve altında yorumu, en sonda da editörün düzeltme listesini gösteren 'Kalite Kontrol Notları' bölümü. "
        "PNG dosyalarını base64 ile HTML'in içine göm. Sade ve okunaklı bir CSS kullan. "
        "Kodun sonunda dosyanın oluştuğunu kontrol edip yazdır."
    ),
    expected_output="pano.html dosyasının oluşturulduğunu doğrulayan kısa bir mesaj ve panodaki bölümlerin listesi.",
    agent=pano_tasarimcisi,
    context=[kesif_gorevi, grafik_gorevi, kontrol_gorevi],
)

# --- Ekip ---
ekip = Crew(
    agents=[kasif, gorsellestirici, editor, pano_tasarimcisi],
    tasks=[kesif_gorevi, grafik_gorevi, kontrol_gorevi, pano_gorevi],
    process=Process.sequential,
    verbose=True,
)


def kullanim_raporunu_yaz():
    """Her ajanın kullanımını kullanim_raporu.csv dosyasına ekler ve terminale yazdırır."""
    zaman = datetime.now().strftime("%Y-%m-%d %H:%M")
    satirlar = []
    for ajan, model_adi, llm, arac in EKIP_KAYDI:
        kullanim = llm.get_token_usage_summary()
        kod = KULLANIM[arac.etiket]
        satirlar.append({
            "tarih": zaman,
            "csv": csv_adi,
            "ajan": ajan.role,
            "model": model_adi.split("/")[-1],
            "istek": kullanim.successful_requests,
            "girdi_token": kullanim.prompt_tokens,
            "cikti_token": kullanim.completion_tokens,
            "dusunme_token": kullanim.reasoning_tokens,
            "toplam_token": kullanim.total_tokens,
            "kod_calistirma": kod["cagri"],
            "kod_hatasi": kod["hata"],
            "kod_suresi_sn": round(kod["sure"], 1),
        })

    # Dosya yoksa başlık satırıyla oluştur, varsa altına ekle.
    # Noktalı virgül ve utf-8-sig, Türkçe Excel/Numbers'ın dosyayı düzgün açması için.
    yeni_dosya = not RAPOR.exists()
    with open(RAPOR, "a", newline="", encoding="utf-8-sig") as dosya:
        yazici = csv.DictWriter(dosya, fieldnames=list(satirlar[0].keys()), delimiter=";")
        if yeni_dosya:
            yazici.writeheader()
        yazici.writerows(satirlar)

    print("\n=== AJAN KULLANIM TABLOSU ===")
    print(f"{'Ajan':<25}{'Model':<23}{'İstek':>6}{'Token':>9}{'Kod':>5}{'Hata':>6}")
    for s in satirlar:
        print(f"{s['ajan']:<25}{s['model']:<23}{s['istek']:>6}{s['toplam_token']:>9}"
              f"{s['kod_calistirma']:>5}{s['kod_hatasi']:>6}")
    print(f"\nTablo kaydedildi: {RAPOR.name}")


if __name__ == "__main__":
    try:
        sonuc = ekip.kickoff()
        print("\n=== SONUÇ ===")
        print(sonuc)
        print("\nPano dosyası: cikti/pano.html")
    finally:
        # Ekip yarıda kesilse bile (örneğin kota dolarsa) o ana kadarki kullanım kaydedilir.
        kullanim_raporunu_yaz()
