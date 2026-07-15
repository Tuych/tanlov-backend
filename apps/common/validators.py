import os
import re
from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible
from django.utils.translation import gettext_lazy as _
from django.core.validators import URLValidator


@deconstructible
class FileSizeValidator:
    """
    Fayl hajmini tekshirish uchun universal validator.
    """

    def __init__(self, max_size_mb):
        self.max_size_mb = max_size_mb
        self.limit = max_size_mb * 1024 * 1024

    def __call__(self, value):
        if value.size > self.limit:
            raise ValidationError(
                _(
                    "Backend tekshiruvi:Fayl hajmi %(limit)s MB dan oshmasligi kerak. Sizning faylingiz: %(size).2f MB"
                ),
                params={"limit": self.max_size_mb, "size": value.size / (1024 * 1024)},
            )


@deconstructible
class FileExtensionValidator:
    """
    Fayl kengaytmasini (formatini) tekshirish.
    """

    def __init__(self, allowed_extensions):
        if not isinstance(allowed_extensions, list):
            allowed_extensions = [allowed_extensions]
        self.allowed_extensions = [ext.lower() for ext in allowed_extensions]

    def __call__(self, value):
        ext = os.path.splitext(value.name)[1].lower()

        if ext.startswith("."):
            ext = ext[1:]

        if ext not in self.allowed_extensions:
            raise ValidationError(
                _(
                    "Bakend tekshiruvi: Faqat quyidagi formatlar qabul qilinadi: %(extensions)s"
                ),
                params={"extensions": ", ".join(self.allowed_extensions)},
            )


def validate_image_content(value):
    """
    Faqat kengaytma emas, faylning ichki tuzilishi haqiqatan ham rasm ekanligini tekshiradi (Pillow orqali).
    Bu 'webshell' hujumlardan himoya qiladi.
    """
    from PIL import Image

    try:
        img = Image.open(value)
        img.verify()
    except Exception:
        raise ValidationError(
            _("Backend tekshiruvi:Yuklangan fayl haqiqiy rasm emas yoki buzilgan.")
        )


class ContactValidator:
    """
    Endi bu validatorlar Normalizerdan o'tgan "Toza URL" larni tekshiradi.
    """

    @staticmethod
    def telegram(value):
        """
        Telegramning uchala rasmiy havola formatini qabul qiladi:
        1. Public kanal/profil:      https://t.me/username  (5-32 belgi: harf/raqam/_)
        2. Yopiq kanal (yangi):      https://t.me/+HASH
        3. Yopiq kanal (eski):       https://t.me/joinchat/HASH
        Yopiq kanallarda username bo'lmaydi - faqat taklif havolasi (invite link).
        """
        pattern = (
            r"^https://t\.me/"
            r"(\+[A-Za-z0-9_-]{5,64}"  # Yangi invite link: t.me/+HASH
            r"|joinchat/[A-Za-z0-9_-]{5,64}"  # Eski invite link: t.me/joinchat/HASH
            r"|[A-Za-z0-9_]{5,32})$"  # Public username
        )
        if not re.match(pattern, value):
            raise ValidationError(
                _(
                    "Backend tekshiruvi:Noto'g'ri Telegram havola. "
                    "Namuna: @username yoki https://t.me/+kanalKodi"
                )
            )

    @staticmethod
    def instagram(value):
        """Kutilayotgan format: https://instagram.com/username"""
        # Regex: https://instagram.com/ dan keyin username kelishi kerak
        # Username qoidalari: harf, raqam, nuqta, pastki chiziq.
        if not re.match(r"^https://instagram\.com/[\w\d._]{1,30}$", value):
            raise ValidationError(_("Backend tekshiruvi:Noto'g'ri Instagram havola."))

    @staticmethod
    def phone(value):
        """O'zbekiston telefon raqami (+998...)"""
        # Normalizer bo'sh joylarni olib tashlagan bo'ladi
        if not re.match(r"^\+998\d{9}$", value):
            raise ValidationError(
                _("Backend tekshiruvi:Telefon raqam noto'g'ri. Namuna: +998901234567")
            )

    @staticmethod
    def whatsapp(value):
        """
        WhatsApp uchun XALQARO format.
        Talab: '+' bilan boshlanishi va 7 dan 15 gacha raqam bo'lishi kerak.
        """
        # Regex: + (majburiy), keyin 7-15 ta raqam.
        if not re.match(r"^\+\d{7,15}$", value):
            raise ValidationError(
                _("Backend tekshiruvi:WhatsApp raqami noto'g'ri formatda.")
            )

    @staticmethod
    def facebook(value):
        """
        Facebook profili validatsiyasi.
        Kutilayotgan format: https://facebook.com/username
        yoki https://www.facebook.com/username
        """
        # Regex: facebook.com dan keyin kamida 5 ta belgi (harf, raqam, nuqta)
        # ID bilan (profile.php?id=...) kelganini hozircha o'tkazmaymiz,
        # chunki frontendda xunuk ko'rinadi.
        pattern = r"^https://(www\.)?facebook\.com/[\w\d.]{5,}/?$"

        if not re.match(pattern, value):
            raise ValidationError(_("Backend tekshiruvi:Facebook havola noto'g'ri."))

    @staticmethod
    def linkedin(value):
        """Kutilayotgan: https://linkedin.com/in/username"""
        if not re.match(r"^https://(www\.)?linkedin\.com/in/[\w\d_-]+/?$", value):
            raise ValidationError(
                _("Backend tekshiruvi:LinkedIn profil havolasi noto'g'ri")
            )

    @staticmethod
    def website(value):
        """Umumiy veb-sayt tekshiruvi"""
        validator = URLValidator(schemes=["http", "https"])
        try:
            validator(value)
        except ValidationError:
            raise ValidationError(_("Backend tekshiruvi: Noto'g'ri veb-sayt manzili."))

        if "javascript:" in value.lower() or "data:" in value.lower():
            raise ValidationError(_("Backend tekshiruvi:Xavfsiz bo'lmagan havola."))

    @staticmethod
    def youtube(value):
        """
        YouTube profil havolasini tekshiradi.
        Qabul qilinadigan formatlar: @handle, channel/ID, c/CustomName, user/Username
        """
        pattern = r"^https://(www\.)?youtube\.com/(channel/[\w-]+|user/[\w-]+|c/[\w-]+|@[\w.-]+)/?$"

        if not re.match(pattern, value):
            raise ValidationError(
                _(
                    "Backend tekshiruvi: Noto'g'ri YouTube havola. Namuna: https://youtube.com/@kanal_nomi"
                )
            )


def validate_no_html(value):
    """
    Matn ichida <script>, <div> kabi HTML teglar bo'lmasligi kerak.
    """
    if bool(re.search(r"<[^>]*>", value)):
        raise ValidationError(
            _("Backend tekshiruvi:HTML teglar ishlatish mumkin emas.")
        )
