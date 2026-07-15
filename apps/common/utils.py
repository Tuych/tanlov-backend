import re
from io import BytesIO
from PIL import Image
from django.core.files.uploadedfile import InMemoryUploadedFile
import sys
import boto3
import os
from botocore.client import Config
from botocore.exceptions import ClientError
from django.core.exceptions import ValidationError

# Kirill -> Lotin transliteratsiya jadvali (rus + o'zbek kirill harflari).
# Django'ning standart slugify() funksiyasi ASCII bo'lmagan harflarni o'chirib
# yuboradi, shuning uchun kirillcha sarlavhalar avval lotinga o'giriladi.
CYRILLIC_TO_LATIN = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    # O'zbek kirill alifbosiga xos harflar
    "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h",
}


def transliterate_to_latin(text: str) -> str:
    """
    Kirill matnni lotin harflariga o'giradi (slug yasashdan oldin ishlatiladi).
    Kirill bo'lmagan belgilar o'zgarmasdan qoladi.
    """
    if not text:
        return ""
    return "".join(CYRILLIC_TO_LATIN.get(ch, ch) for ch in text.lower())


def compress_image(image_file, max_size_mb=1, quality=80):
    """
    Rasmni server xotirasida (RAM) siqadi va WebP formatga o'tkazadi.
    User 5MB yuklasa ham, biz R2 ga 100-200KB qilib joylaymiz.
    """
    if not image_file:
        return image_file

    # 1. Rasmni ochish
    img = Image.open(image_file)

    # 2. Rang formatini to'g'irlash (PNG transparent bo'lsa)
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    # 3. Hajmni o'zgartirish (Resize) - FullHD dan oshmasin
    max_dimension = 1920
    if img.width > max_dimension or img.height > max_dimension:
        img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

    # 4. Siqish (WebP formatda)
    output = BytesIO()
    img.save(output, format="WebP", quality=quality, optimize=True)
    output.seek(0)

    # 5. Yangi fayl nomini yaratish
    new_name = image_file.name.split(".")[0] + ".webp"

    # 6. Django File obyektiga aylantirish
    return InMemoryUploadedFile(
        output, "ImageField", new_name, "image/webp", sys.getsizeof(output), None
    )


os.environ["AWS_EC2_METADATA_DISABLED"] = "true"

_r2_client = None


def get_r2_client():
    global _r2_client
    if _r2_client is None:
        _r2_client = boto3.client(
            "s3",
            endpoint_url=os.getenv("R2_ENDPOINT_URL"),
            aws_access_key_id=os.getenv("R2_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("R2_SECRET_ACCESS_KEY"),
            config=Config(
                signature_version="s3v4",
                retries={"max_attempts": 1, "mode": "standard"},
            ),
            region_name="us-east-1",
        )
    return _r2_client


def validate_r2_video_deep_check(file_key):
    """
    1. Hajmni tekshiradi (5MB dan kam bo'lsa - xato).
    2. Faylning birinchi 64 baytini o'qib, 'ftyp' imzosi borligini tekshiradi.
    """
    client = get_r2_client()
    bucket_name = os.getenv("R2_BUCKET_NAME")

    try:
        # --- 1-BOSQICH: Metadata va Hajm ---
        head_response = client.head_object(Bucket=bucket_name, Key=file_key)
        file_size = head_response.get("ContentLength", 0)

        min_size = 10240
        if file_size < min_size:  # 10 KB
            client.delete_object(Bucket=bucket_name, Key=file_key)
            raise ValidationError("Video fayl juda kichik yoki bo'sh.")

        max_size = 150 * 1024 * 1024  # 150 MB
        if file_size > max_size:
            client.delete_object(Bucket=bucket_name, Key=file_key)
            raise ValidationError(
                f"Video hajmi 150 MB dan oshmasligi kerak. Sizning faylingiz: {file_size / (1024 * 1024):.2f} MB"
            )

        # Faylning faqat 0 dan 64 gacha bo'lgan baytlarini tortib olamiz
        partial_response = client.get_object(
            Bucket=bucket_name,
            Key=file_key,
            Range="bytes=0-64",  # Faqat boshini o'qiymiz (Traffic tejaladi)
        )

        # Baytlarni o'qiymiz
        file_header = partial_response["Body"].read()

        if b"ftyp" not in file_header:
            client.delete_object(Bucket=bucket_name, Key=file_key)
            raise ValidationError(
                "Yuklangan fayl haqiqiy video emas (Header imzosi noto'g'ri)."
            )

        return True

    except ClientError as e:
        if e.response["Error"]["Code"] == "404":
            raise ValidationError(
                "Video topilmadi. Yuklash to'liq yakunlanmagan bo'lishi mumkin."
            )
        else:
            raise ValidationError(f"R2 tekshiruvida xatolik: {str(e)}")


class ContactNormalizer:
    """
    Kiruvchi aloqa ma'lumotlarini standart formatga o'tkazuvchi yordamchi klass.
    Maqsad: Foydalanuvchi xato yozsa ham, to'g'rilab saqlash.
    """

    @staticmethod
    def normalize_international_phone(value):
        """
        WhatsApp va boshqa xalqaro raqamlar uchun.
        Faqat ortiqcha belgilarni olib tashlaydi va '+' qo'shadi.
        """
        if not value:
            return value

        clean_value = re.sub(r"[^\d+]", "", value)

        if clean_value and not clean_value.startswith("+"):
            if len(clean_value) == 9:
                return f"+998{clean_value}"
            return f"+{clean_value}"

        return clean_value

    @staticmethod
    def normalize_phone(value):
        """
        Kirish: '90 123-45-67' yoki '998901234567'
        Chiqish: '+998901234567'
        """
        if not value:
            return value

        # 1. Faqat raqamlarni qoldiramiz
        clean_value = re.sub(r"[^\d]", "", value)

        # 2. Agar 12 xonali bo'lsa (998901234567) -> + qo'shamiz
        if len(clean_value) == 12 and clean_value.startswith("998"):
            return f"+{clean_value}"

        # 3. Agar 9 xonali bo'lsa (901234567) -> +998 qo'shamiz
        if len(clean_value) == 9:
            return f"+998{clean_value}"

        # Boshqa holatlarda o'zini qaytaramiz (Validator keyinroq xato berishi uchun)
        return value

    @staticmethod
    def normalize_social_link(value, domain):
        """
        Username yoki chala linkni to'liq URL ga aylantiradi.
        Kirish: '@username', 't.me/username', 'username'
        Chiqish: 'https://t.me/username'
        """
        if not value:
            return value

        value = value.strip()

        # Agar allaqachon http bilan boshlansa, tegmaymiz
        if value.startswith(("http://", "https://")):
            return value

        # Domen qismini olib tashlaymiz (masalan foydalanuvchi "t.me/user" deb yozsa)
        # Bu yerda oddiy replace qilish xato bo'lishi mumkin, shuning uchun
        # faqat toza username ni ajratib olishga harakat qilamiz:

        # 1. "t.me/" yoki "instagram.com/" ni olib tashlaymiz
        clean_value = (
            value.replace(domain, "")
            .replace("https://", "")
            .replace("http://", "")
            .replace("www.", "")
        )

        # 2. @ belgisini va slashlarni olib tashlaymiz
        clean_value = clean_value.replace("@", "").strip("/")

        # 3. To'liq URL yasaymiz
        return f"https://{domain}{clean_value}"

    @staticmethod
    def normalize_telegram(value):
        """
        Telegram uchun maxsus normalizator.
        Public username bilan birga yopiq kanal/guruh taklif havolalarini
        (invite link) ham qabul qiladi.

        Kirish:  '@username', 't.me/username', 'https://t.me/username',
                 '+HASH', 't.me/+HASH', 'https://t.me/joinchat/HASH'
        Chiqish: 'https://t.me/username' | 'https://t.me/+HASH'
                 | 'https://t.me/joinchat/HASH'
        """
        if not value:
            return value

        clean_value = value.strip()

        # Sxema va domenni olib tashlaymiz (http/https, www, t.me, telegram.me)
        clean_value = re.sub(
            r"^(https?://)?(www\.)?(t\.me/|telegram\.me/)?",
            "",
            clean_value,
            flags=re.IGNORECASE,
        )

        # Chetki slashlarni va boshidagi @ ni tozalaymiz.
        # DIQQAT: '+' belgisiga tegmaymiz - u yopiq kanal havolasining qismi!
        clean_value = clean_value.strip("/").lstrip("@")

        # Kanonik URL yasaymiz (validator shu formatni tekshiradi)
        return f"https://t.me/{clean_value}"

    @staticmethod
    def normalize_website(value):
        """
        Vebsaytga https:// qo'shish
        """
        if not value:
            return value
        value = value.strip()
        if not value.startswith(("http://", "https://")):
            return f"https://{value}"
        return value

    @staticmethod
    def normalize_youtube(value):
        """
        Kirish: '@channelname', 'youtube.com/@channelname', 'channelname'
        Chiqish: 'https://youtube.com/@channelname'
        """
        if not value:
            return value

        value = value.strip()

        # Agar allaqachon to'g'ri http/https bilan boshlangan bo'lsa, tegmaymiz
        if value.startswith(("http://", "https://")):
            return value

        # Domen qismini tozalaymiz
        clean_value = (
            value.replace("youtube.com/", "")
            .replace("https://", "")
            .replace("http://", "")
            .replace("www.", "")
        )

        # YouTube URL'lari odatda 'channel/', 'c/', 'user/' yoki '@' (yangi format) bilan keladi.
        # Agar bulardan hech biri bo'lmasa, demak foydalanuvchi faqat nomini yozgan, oldiga '@' qo'shamiz.
        clean_value = clean_value.strip("/")
        if not clean_value.startswith(("@", "channel/", "c/", "user/")):
            clean_value = f"@{clean_value}"

        return f"https://youtube.com/{clean_value}"
