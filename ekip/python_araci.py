"""Ajanların yazdığı Python kodunu Docker kutusunda güvenle çalıştıran araç."""
import subprocess
import time
import uuid
from collections import defaultdict
from pathlib import Path

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

PROJE = Path(__file__).resolve().parent.parent  # veri-analiz-ekibi klasörü
VERI = PROJE / "veri"
CIKTI = PROJE / "cikti"
KUTU = "veri-kutusu"     # docker build -t ile verdiğimiz isim
SURE_SINIRI = 60         # saniye: kod bundan uzun sürerse durdurulur
MAKS_KARAKTER = 4000     # ajana geri dönen çıktının üst sınırı

# Her ajanın kod çalıştırma istatistikleri: {etiket: {"cagri": .., "hata": .., "sure": ..}}
KULLANIM = defaultdict(lambda: {"cagri": 0, "hata": 0, "sure": 0.0})


class KodGirdisi(BaseModel):
    kod: str = Field(..., description="Çalıştırılacak eksiksiz Python kodu. Sonuçları print() ile yazdır.")


class PythonCalistirici(BaseTool):
    name: str = "python_calistir"
    description: str = (
        "Python kodunu internetsiz ve güvenli bir Docker kutusunda çalıştırır. "
        "CSV dosyaları /veri klasöründedir ve sadece okunabilir. "
        "Grafik ve dosyaları /cikti klasörüne kaydet. "
        "Kodun ekrana yazdırdıkları (print) ya da hata mesajı sana geri döner."
    )
    args_schema: type[BaseModel] = KodGirdisi
    etiket: str = "genel"  # aracı hangi ajanın kullandığını ayırt etmek için

    def _run(self, kod: str) -> str:
        baslangic = time.perf_counter()
        sonuc, hatali = self._kutuda_calistir(kod)
        kayit = KULLANIM[self.etiket]
        kayit["cagri"] += 1
        kayit["sure"] += time.perf_counter() - baslangic
        if hatali:
            kayit["hata"] += 1
        return sonuc

    def _kutuda_calistir(self, kod: str) -> tuple[str, bool]:
        """Kodu Docker kutusunda çalıştırır. (çıktı metni, hata oldu mu) döndürür."""
        kutu_adi = f"analiz-{uuid.uuid4().hex[:8]}"
        komut = [
            "docker", "run", "--rm", "-i",
            "--name", kutu_adi,
            "--network", "none",              # internet kapalı
            "--memory", "1g", "--cpus", "1",  # en fazla 1 GB RAM ve 1 işlemci
            "-v", f"{VERI}:/veri:ro",         # veri klasörü salt okunur
            "-v", f"{CIKTI}:/cikti",          # sadece buraya yazılabilir
            KUTU, "python", "-",              # kodu standart girişten okur
        ]
        try:
            sonuc = subprocess.run(
                komut, input=kod, capture_output=True, text=True, timeout=SURE_SINIRI
            )
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "kill", kutu_adi], capture_output=True)
            return f"HATA: Kod {SURE_SINIRI} saniye içinde bitmedi ve durduruldu. Daha basit bir kod dene.", True

        hatali = sonuc.returncode != 0
        cikti = sonuc.stdout
        if hatali:
            cikti += "\nHATA MESAJI:\n" + sonuc.stderr
        cikti = cikti.strip()

        if not cikti:
            return "Kod hatasız çalıştı ama hiçbir şey yazdırmadı. Sonuçları görmek için print() kullan.", hatali
        if len(cikti) > MAKS_KARAKTER:
            cikti = cikti[:MAKS_KARAKTER] + "\n...(çıktı çok uzundu, kısaltıldı)"
        return cikti, hatali


def docker_hazir_mi() -> tuple[bool, str]:
    """Docker çalışıyor mu ve veri-kutusu imajı kurulu mu kontrol eder.

    Ajanlar başlamadan önce çağrılır. Docker kapalıyken ajanlar sorunu
    kendi kodlarında sanıp boşuna tekrar deneyerek kota harcamasın diye.
    """
    try:
        motor = subprocess.run(["docker", "info"], capture_output=True, text=True, timeout=15)
    except FileNotFoundError:
        return False, "Docker kurulu değil ya da 'docker' komutu bulunamadı."
    except subprocess.TimeoutExpired:
        return False, "Docker yanıt vermiyor. Docker Desktop'ı yeniden başlatıp tekrar dene."
    if motor.returncode != 0:
        return False, "Docker Desktop kapalı görünüyor. Önce menü çubuğundan Docker'ı aç, sonra tekrar dene."

    imaj = subprocess.run(["docker", "image", "inspect", KUTU], capture_output=True, text=True)
    if imaj.returncode != 0:
        return False, f"'{KUTU}' imajı bulunamadı. Proje klasöründe şunu çalıştır: docker build -t {KUTU} ."
    return True, "Docker hazır."
