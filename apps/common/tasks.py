import os
from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from django.core.cache import cache
from apps.courses.models import Course
from apps.teachers.models import TeacherProfile, TeacherDocument
from apps.centers.models import CenterProfile, CenterDocument
from apps.students.models import StudentProfile

# R2 client importi
from apps.common.utils import get_r2_client


def get_all_active_db_keys() -> set:
    """
    Barcha jadvallardagi aktiv fayllarning S3 Key (yo'li) larini yig'adi.
    Set() ishlatilishi qidiruvni O(1) tezlikka olib chiqadi va RAM ni tejaydi.
    """
    active_keys = set()

    # 1. Kurslar (Rasm va Videolar)
    active_keys.update(Course.objects.exclude(image="").values_list("image", flat=True))
    active_keys.update(Course.objects.exclude(video="").values_list("video", flat=True))

    # 2. O'qituvchilar (Avatar va Hujjatlar)
    active_keys.update(
        TeacherProfile.objects.exclude(avatar="").values_list("avatar", flat=True)
    )
    active_keys.update(
        TeacherDocument.objects.exclude(file="").values_list("file", flat=True)
    )

    # 3. Markazlar (Logo va Hujjatlar)
    active_keys.update(
        CenterProfile.objects.exclude(logo="").values_list("logo", flat=True)
    )
    active_keys.update(
        CenterDocument.objects.exclude(file="").values_list("file", flat=True)
    )

    # 4. Talabalar (Avatar)
    active_keys.update(
        StudentProfile.objects.exclude(avatar="").values_list("avatar", flat=True)
    )

    return active_keys


@shared_task
def r2_garbage_collector_task():
    """
    Cloudflare R2 ni keraksiz ("yetim") fayllardan tozalaydi.
    Har kuni tunda ishlashi tavsiya etiladi.
    """
    client = get_r2_client()
    bucket_name = os.getenv("R2_BUCKET_NAME")

    # 1. Bazadagi barcha fayl nomlarini olish
    db_keys = get_all_active_db_keys()

    # 2. Xavfsizlik buferi (Faqat 24 soatdan oldin yuklangan fayllarni tekshiramiz)
    cutoff_time = timezone.now() - timedelta(hours=24)

    # AWS API da bir martada maksimal 1000 ta obyekt o'chirish mumkin
    delete_batch = []
    total_deleted = 0

    try:
        paginator = client.get_paginator("list_objects_v2")
        pages = paginator.paginate(Bucket=bucket_name)

        for page in pages:
            if "Contents" not in page:
                continue

            for obj in page["Contents"]:
                file_key = obj["Key"]
                last_modified = obj["LastModified"]

                # Agar fayl bazada bo'lmasa VA 24 soatdan eski bo'lsa -> O'chirish ro'yxatiga tushadi
                if file_key not in db_keys and last_modified < cutoff_time:
                    delete_batch.append({"Key": file_key})

                # Batch 1000 taga yetganda bitta so'rov bilan R2 dan tozalaymiz (Performance Optimized)
                if len(delete_batch) >= 1000:
                    client.delete_objects(
                        Bucket=bucket_name,
                        Delete={"Objects": delete_batch, "Quiet": True},
                    )
                    total_deleted += len(delete_batch)
                    delete_batch.clear()

        # Sikl tugagach, oxirgi qoldiq fayllarni ham o'chiramiz
        if delete_batch:
            client.delete_objects(
                Bucket=bucket_name, Delete={"Objects": delete_batch, "Quiet": True}
            )
            total_deleted += len(delete_batch)

        return f"Garbage Collector ishi muvaffaqiyatli yakunlandi. {total_deleted} ta fayl o'chirildi."

    except Exception as e:
        # Log monitoring tizimi (Sentry) uchun xatolikni qaytarish
        return f"Tozalashda xatolik yuz berdi: {str(e)}"
