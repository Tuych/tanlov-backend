# TANLOV — Baza backup tizimi

PostgreSQL bazasini har kuni avtomatik nusxalab, Cloudflare R2 ga saqlaydi.

## Nima qanday ishlaydi

```
Har kuni 03:00 (cron)
   → backup_db.sh
        1. tanlov_db dan pg_dump → siqadi (.sql.gz)
        2. serverda /root/tanlov_backups/ ga saqlaydi (3 kun)
        3. R2 "tanlov-backups" bucket → backups/ papkasiga yuklaydi
   R2 dagi 7 kundan eski nusxalar avtomatik o'chadi (R2 lifecycle rule)
```

- **Backup faqat PostgreSQL uchun.** Redis (cache) va Meilisearch (qidiruv indeksi)
  baza'dan qayta tiklanadi, ularni backup qilish shart emas.
- Yangi kutubxona o'rnatilmaydi: `pg_dump` — `tanlov_db` konteynerida, `boto3` —
  `tanlov_api` konteynerida allaqachon bor.

## Kerakli `.env` o'zgaruvchilari (serverda)

```bash
# Baza (allaqachon bor)
DB_NAME=...
DB_USER=...
DB_PASSWORD=...

# R2 endpoint (allaqachon bor)
R2_ENDPOINT_URL=https://<account>.r2.cloudflarestorage.com

# Backup uchun (yangi qo'shilgan — faqat tanlov-backups bucketiga kiradi)
BACKUP_BUCKET_NAME=tanlov-backups
BACKUP_R2_ACCESS_KEY_ID=...
BACKUP_R2_SECRET_ACCESS_KEY=...
```

---

## Bir martalik o'rnatish (serverda)

Loyiha papkasiga o'ting (git pull qilingandan keyin):

```bash
cd <loyiha_papkasi>          # masalan: cd /root/tanlov-backend
chmod +x scripts/*.sh
```

### 1. Qo'lda sinab ko'rish

```bash
bash scripts/backup_db.sh
```

Natijada `Backup tugadi ✅` chiqishi va R2 dashboard'da
`tanlov-backups → backups/` ichida yangi `.sql.gz` fayl paydo bo'lishi kerak.

### 2. Cron sozlash (har kuni avtomatik)

Skriptning to'liq yo'lini oling:

```bash
realpath scripts/backup_db.sh
```

Keyin cron'ni oching:

```bash
crontab -e
```

Oxiriga shu qatorni qo'shing (yo'lni yuqoridagi `realpath` natijasiga almashtiring):

```cron
0 3 * * * /bin/bash /root/tanlov-backend/scripts/backup_db.sh >> /var/log/tanlov_backup.log 2>&1
```

- `0 3 * * *` = har kuni soat 03:00.
- Loglar `/var/log/tanlov_backup.log` ga yoziladi.

Loglarni ko'rish:

```bash
tail -f /var/log/tanlov_backup.log
```

---

## Bazani tiklash (RESTORE)

> ⚠️ Bu hozirgi bazani o'chirib, backup'dagi holatga qaytaradi. Ehtiyot bo'ling.

Mavjud backuplar ro'yxatini ko'rish:

```bash
bash scripts/restore_db.sh
```

Tanlangan backup'dan tiklash:

```bash
bash scripts/restore_db.sh tanlov_2026-08-15_0300.sql.gz
```

Skript faylni lokalda topmasa, avtomatik R2 dan yuklab oladi, ilovani vaqtincha
to'xtatib bazani tiklaydi va qaytadan ishga tushiradi. Tasdiqlash uchun `YES`
so'raydi.

## Falokat (server butunlay yo'qolsa) holatida tiklash

1. Yangi serverda loyihani ishga tushiring (`docker compose up -d`).
2. `.env` ga backup kalitlarini qo' shing (yuqoridagi `BACKUP_*`).
3. `bash scripts/restore_db.sh <eng_yangi_fayl_nomi>` — R2 dan tortib tiklaydi.
