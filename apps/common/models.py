from django.db import models
from django.utils.translation import gettext_lazy as _


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class BaseDocument(TimeStampedModel):
    """
    Barcha turdagi hujjatlar uchun umumiy colip.
    Bu model bazada jadval yaratmaydi (abstract = True).
    """

    class DocumentType(models.TextChoices):
        LICENSE = "license", _("Litzenziya")
        CERTIFICATE = "certificate", _("Sertifikat")
        DIPLOMA = "diploma", _("Diplom")
        OTHER = "other", _("Boshqa")

    class ValidationStatus(models.TextChoices):
        PENDING = "pending", _("Kutilmoqda")
        APPROVED = "approved", _("Tasdiqlandi")
        REJECTED = "rejected", _("Rad etildi")

    file = models.FileField(_("Hujjat fayli"), upload_to="documents/")
    document_type = models.CharField(
        max_length=50, choices=DocumentType.choices, default=DocumentType.OTHER
    )
    title = models.CharField(_("Hujjat nomi"), max_length=255, blank=True, null=True)
    status = models.CharField(
        _("Holati"),
        max_length=20,
        choices=ValidationStatus.choices,
        default=ValidationStatus.PENDING,
    )
    rejection_reason = models.CharField(
        _("Rad etish sababi"), max_length=255, blank=True
    )

    class Meta:
        abstract = True


class DailyVisit(models.Model):
    """
    Har kunlik tashriflar sonining doimiy (durable) arxivi.

    Real hisoblash Redis'da boradi (tez, DB'ga yuklama tushirmaydi). Har kecha
    Celery task kechagi yakuniy sonni shu yerga ko'chiradi. Shu tufayli Redis
    tozalansa/qulasa ham tarixiy statistika yo'qolmaydi va "oxirgi 7 kunlik
    o'rtacha" har doim ishonchli hisoblanadi.
    """

    date = models.DateField(_("Sana"), unique=True, db_index=True)
    count = models.PositiveIntegerField(_("Tashriflar soni"), default=0)

    def __str__(self):
        return f"{self.date}: {self.count}"

    class Meta:
        ordering = ["-date"]
        verbose_name = _("Kunlik tashrif")
        verbose_name_plural = _("Kunlik tashriflar")


class Region(models.Model):
    """
    Viloyatlar
    """

    name = models.CharField(_("Viloyat nomi"), max_length=200)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = _("Viloyat")
        verbose_name_plural = _("Viloyatlar")


class District(models.Model):
    """
    Viloyatga tegishli Tuman va shahrlar
    """

    region = models.ForeignKey(Region, on_delete=models.CASCADE)
    name = models.CharField(_("Tuman/Shahar nomi"), max_length=100)

    def __str__(self):
        return f"{self.region.name} - {self.name}"

    class Meta:
        verbose_name = _("Tuman/Shahar")
        verbose_name_plural = _("Tumanlar/Shaharlar")


class ContactType(models.TextChoices):
    PHONE = "phone", _("Telefon raqam")
    TELEGRAM = "telegram", _("Telegram")
    INSTAGRAM = "instagram", _("Instagram")
    WHATSAPP = "whatsapp", _("Whatsapp")
    LINKEDIN = "linkedin", _("LinkedIn")
    WEBSITE = "wibsite", _("Web sayt")
    YOUTUBE = "youtube", _("YouTube")


class WithContactInfo(models.Model):
    """
    Aloqa ma'lumotlari kerak bulgan har qanday model uchun amdoza
    Baza (DB) da alohida jadval yaratmaydi, faqat meros olganlarga maydon qushiladi
    """

    contacts = models.JSONField(
        default=list, blank=True, verbose_name="Aloqa malumotlari"
    )

    class Meta:
        abstract = True
