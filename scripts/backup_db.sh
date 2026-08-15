#!/usr/bin/env bash
#
# TANLOV — PostgreSQL bazasini backup qilish
# --------------------------------------------------------------------
# Har kuni cron orqali ishga tushadi va:
#   1. tanlov_db konteyneridan pg_dump oladi va siqadi (.sql.gz)
#   2. serverda vaqtincha nusxa saqlaydi (LOCAL_RETENTION_DAYS kun)
#   3. Cloudflare R2 (tanlov-backups bucket) ga yuklaydi
#
# R2 dagi eski nusxalarni 7 kunda R2 lifecycle rule avtomatik o'chiradi.
# --------------------------------------------------------------------
set -euo pipefail

# --- Skript o'z joyini o'zi topadi (yo'lni qattiq yozmaymiz) ---
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"      # scripts/ ning ota-papkasi = backend_api

# --- Sozlamalar ---
LOCAL_BACKUP_DIR="/root/tanlov_backups"     # serverda vaqtincha nusxa joyi
LOCAL_RETENTION_DAYS=3                       # serverda necha kun saqlansin
DB_CONTAINER="tanlov_db"
API_CONTAINER="tanlov_api"

# --- .env dan DB parollarini o'qish ---
set -a
# shellcheck disable=SC1091
source "$PROJECT_DIR/.env"
set +a

TS="$(date +%F_%H%M)"
FILENAME="tanlov_${TS}.sql.gz"
LOCAL_PATH="$LOCAL_BACKUP_DIR/$FILENAME"
R2_KEY="backups/$FILENAME"

mkdir -p "$LOCAL_BACKUP_DIR"

echo "[$(date '+%F %T')] Backup boshlandi: $FILENAME"

# 1) pg_dump -> gzip -> lokal fayl
#    --clean --if-exists: tiklashda eski jadvallarni avval o'chirib, keyin qayta yaratadi
docker exec -e PGPASSWORD="$DB_PASSWORD" "$DB_CONTAINER" \
    pg_dump -U "$DB_USER" -d "$DB_NAME" --clean --if-exists \
    | gzip > "$LOCAL_PATH"

# Fayl bo'sh emasligini tekshirish (dump muvaffaqiyatli chiqqanini bilish uchun)
if [ ! -s "$LOCAL_PATH" ]; then
    echo "XATO: dump fayli bo'sh chiqdi! Backup bekor qilindi." >&2
    rm -f "$LOCAL_PATH"
    exit 1
fi
echo "  dump tayyor: $(du -h "$LOCAL_PATH" | cut -f1)"

# 2) R2 ga yuklash (api konteyneridagi boto3 orqali — yangi kutubxona kerak emas)
docker cp "$LOCAL_PATH" "$API_CONTAINER:/tmp/$FILENAME"
docker exec -i "$API_CONTAINER" python - "/tmp/$FILENAME" "$R2_KEY" <<'PYEOF'
import sys, os, boto3
local_path, key = sys.argv[1], sys.argv[2]
s3 = boto3.client(
    "s3",
    endpoint_url=os.environ["R2_ENDPOINT_URL"],
    aws_access_key_id=os.environ["BACKUP_R2_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["BACKUP_R2_SECRET_ACCESS_KEY"],
)
s3.upload_file(local_path, os.environ["BACKUP_BUCKET_NAME"], key)
print(f"  R2 ga yuklandi: {os.environ['BACKUP_BUCKET_NAME']}/{key}")
PYEOF
docker exec -u root "$API_CONTAINER" rm -f "/tmp/$FILENAME" || true

# 3) Serverdagi eski (LOCAL_RETENTION_DAYS kundan oshgan) nusxalarni tozalash
find "$LOCAL_BACKUP_DIR" -name "tanlov_*.sql.gz" -mtime +"$LOCAL_RETENTION_DAYS" -delete

echo "[$(date '+%F %T')] Backup tugadi ✅"
