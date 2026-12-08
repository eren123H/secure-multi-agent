# Ajanların yazdığı Python kodunu çalıştıracak kapalı kutu
FROM python:3.12-slim

# Analiz kütüphanelerini kur
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# Kutunun içinde yönetici (root) değil, sıradan bir kullanıcı olarak çalış
RUN useradd --create-home analist
USER analist

# Kod varsayılan olarak çıktı klasöründe çalışsın
WORKDIR /cikti
