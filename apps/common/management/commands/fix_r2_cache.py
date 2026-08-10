"""
R2 dagi MAVJUD (eski) fayllarning Cache-Control metadata'sini yangilaydi.

Muammo: eski rasm/videolar `max-age=86400` (1 kun) bilan yuklangan edi.
Bu Cloudflare edge keshini har kuni MISS qildirib, sekin mobil ulanishda
cold-fetch timeout'iga sabab bo'lardi. Bu buyruq ularni yangi standartga
(`public, max-age=31536000, immutable`) o'tkazadi.

Ishga tushirish (bir marta, serverda):
    docker compose exec api python manage.py fix_r2_cache
    # avval nima o'zgarishini ko'rish uchun:
    docker compose exec api python manage.py fix_r2_cache --dry-run
"""

import os

from botocore.exceptions import ClientError
from django.core.management.base import BaseCommand

from apps.common.utils import get_r2_client

NEW_CACHE_CONTROL = "public, max-age=31536000, immutable"


class Command(BaseCommand):
    help = "R2 dagi mavjud fayllarning Cache-Control sarlavhasini immutable qilib yangilaydi."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Hech narsani o'zgartirmasdan, faqat nima yangilanishini ko'rsatadi.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        client = get_r2_client()
        bucket = os.getenv("R2_BUCKET_NAME")

        if not bucket:
            self.stderr.write(self.style.ERROR("R2_BUCKET_NAME .env da topilmadi."))
            return

        self.stdout.write(
            self.style.WARNING(
                f"Bucket: {bucket} | Yangi Cache-Control: {NEW_CACHE_CONTROL}"
                + (" | DRY-RUN" if dry_run else "")
            )
        )

        paginator = client.get_paginator("list_objects_v2")
        checked = updated = skipped = failed = 0

        for page in paginator.paginate(Bucket=bucket):
            for obj in page.get("Contents", []):
                key = obj["Key"]
                checked += 1
                try:
                    head = client.head_object(Bucket=bucket, Key=key)
                    current = head.get("CacheControl", "")
                    content_type = head.get("ContentType", "application/octet-stream")

                    if current == NEW_CACHE_CONTROL:
                        skipped += 1
                        continue

                    if dry_run:
                        self.stdout.write(f"  [update] {key}  (eski: {current or 'none'})")
                        updated += 1
                        continue

                    # S3/R2 da metadata'ni yangilashning yagona yo'li — obyektni
                    # o'z ustiga copy qilib, MetadataDirective=REPLACE berish.
                    client.copy_object(
                        Bucket=bucket,
                        Key=key,
                        CopySource={"Bucket": bucket, "Key": key},
                        MetadataDirective="REPLACE",
                        CacheControl=NEW_CACHE_CONTROL,
                        ContentType=content_type,
                    )
                    updated += 1
                    if updated % 50 == 0:
                        self.stdout.write(f"  ... {updated} ta fayl yangilandi")

                except ClientError as e:
                    failed += 1
                    self.stderr.write(self.style.ERROR(f"  XATO {key}: {e}"))

        self.stdout.write(
            self.style.SUCCESS(
                f"\nTayyor. Tekshirildi: {checked} | "
                f"Yangilandi: {updated} | O'zgarmadi: {skipped} | Xato: {failed}"
            )
        )
