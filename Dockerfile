# Kichik va tezkor Python versiyasidan foydalanamiz
FROM python:3.11-slim

# Xavfsizlik va muhit sozlamalari
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # xotirani tejash uchun pip keshini o'chiramiz
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Tizim uchun kerakli kutubxonalarni o'rnatish (PostgreSQL va boshqalar uchun)
# O'zbekiston internetidagi IPv6 xatoliklarini aylanib o'tish uchun ForceIPv4 ishlatamiz
RUN apt-get update -o Acquire::ForceIPv4=true && \
    apt-get install -y --no-install-recommends -o Acquire::ForceIPv4=true \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Ishchi papkani yaratamiz
WORKDIR /app

# Talab qilinadigan kutubxonalar ro'yxatini nusxalash va o'rnatish
COPY requirements.txt .
RUN pip install -r requirements.txt

# Loyiha kodlarini nusxalash
COPY . .

# Xavfsizlik: Non-root user yaratish va fayllar huquqini berish
RUN addgroup --system django \
    && adduser --system --ingroup django django \
    && chown -R django:django /app

# Gunicorn /nonexistent xatoligi bermasligi uchun uy papkasini ko'rsatamiz
ENV HOME=/app

USER django

# Gunicorn orqali serverni ko'tarish (Production uchun standart)
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "2"]