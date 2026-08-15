#!/usr/bin/env bash
#
# TANLOV — bazani backup'dan tiklash (RESTORE)
# --------------------------------------------------------------------
# Foydalanish:
#   bash scripts/restore_db.sh tanlov_2026-08-15_0300.sql.gz
#
# Fayl avval serverdagi /root/tanlov_backups/ dan qidiriladi,
# topilmasa R2 (tanlov-backups) dan yuklab olinadi.
#
# DIQQAT: bu amal hozirgi bazani o'chirib, backup'dagi holatga qaytaradi!
# --------------------------------------------------------------------
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
COMPOSE_FILE="$PROJECT_DIR/docker-compose.yml"
LOCAL_BACKUP_DIR="/root/tanlov_backups"
DB_CONTAINER="tanlov_db"
API_CONTAINER="tanlov_api"

set -a
# shellcheck disable=SC1091
source "$PROJECT_DIR/.env"
set +a

if [ $# -lt 1 ]; then
    echo "Foydalanish: $0 <backup_fayl_nomi>"
    echo "Masalan:     $0 tanlov_2026-08-15_0300.sql.gz"
    echo
    echo "Serverdagi mavjud backuplar:"
    ls -1 "$LOCAL_BACKUP_DIR" 2>/dev/null || echo "  (lokal nusxa yo'q — R2 dan yuklab olinadi)"
    exit 1
fi

FILE="$1"
LOCAL_PATH="$LOCAL_BACKUP_DIR/$FILE"

echo "=============================================================="
echo " DIQQAT: Bu amal HOZIRGI bazani o'chirib, uning o'rniga"
echo " '$FILE' backup'ini tiklaydi."
echo " Hozirgi barcha ma'lumot backup'dagi holatga qaytadi!"
echo "=============================================================="
read -r -p "Davom etish uchun katta harflar bilan 'YES' yozing: " CONFIRM
[ "$CONFIRM" = "YES" ] || { echo "Bekor qilindi."; exit 1; }

# 1) Faylni topish: lokalda bormi? yo'q bo'lsa R2 dan yuklab olamiz
if [ ! -f "$LOCAL_PATH" ]; then
    echo "Lokalda topilmadi, R2 dan yuklab olinmoqda: backups/$FILE"
    mkdir -p "$LOCAL_BACKUP_DIR"
    docker exec -i "$API_CONTAINER" python - "backups/$FILE" "/tmp/$FILE" <<'PYEOF'
import sys, os, boto3
key, local_path = sys.argv[1], sys.argv[2]
s3 = boto3.client(
    "s3",
    endpoint_url=os.environ["R2_ENDPOINT_URL"],
    aws_access_key_id=os.environ["BACKUP_R2_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["BACKUP_R2_SECRET_ACCESS_KEY"],
)
s3.download_file(os.environ["BACKUP_BUCKET_NAME"], key, local_path)
print("  R2 dan yuklab olindi.")
PYEOF
    docker cp "$API_CONTAINER:/tmp/$FILE" "$LOCAL_PATH"
    docker exec -u root "$API_CONTAINER" rm -f "/tmp/$FILE" || true
fi

# 2) Ilovani vaqtincha to'xtatish (tiklash paytida yozishlar bo'lmasligi uchun)
echo "Ilova to'xtatilmoqda..."
docker compose -f "$COMPOSE_FILE" stop api celery_worker celery_beat

# 3) Bazani tiklash
echo "Baza tiklanmoqda..."
gunzip -c "$LOCAL_PATH" | docker exec -i -e PGPASSWORD="$DB_PASSWORD" "$DB_CONTAINER" \
    psql -U "$DB_USER" -d "$DB_NAME"

# 4) Ilovani qayta ishga tushirish
echo "Ilova qayta ishga tushirilmoqda..."
docker compose -f "$COMPOSE_FILE" start api celery_worker celery_beat

echo "Tiklash tugadi ✅"
