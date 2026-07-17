import logging
import resend
from django.conf import settings

logger = logging.getLogger(__name__)

# API kalitni to'g'ridan-to'g'ri settings dan olamiz
resend.api_key = settings.RESEND_API_KEY


class EmailService:
    """
    Resend API orqali email yuborish uchun markazlashgan xizmat.
    """

    @staticmethod
    def send_email(
        to_email: str, subject: str, text_content: str, html_content: str = None
    ) -> bool:
        # LOKAL REJIM: email tashqariga yuborilmaydi, matni terminalda ko'rsatiladi.
        # Production .env da LOCAL_DEV yo'q, shuning uchun bu blok u yerda ishlamaydi.
        if getattr(settings, "LOCAL_DEV", False):
            print(
                "\n" + "=" * 60 + "\n"
                "[LOCAL DEV] Email terminal rejimida (yuborilmadi)\n"
                f"Kimga: {to_email}\n"
                f"Mavzu: {subject}\n"
                f"{text_content}\n" + "=" * 60 + "\n"
            )
            logger.info(f"[LOCAL DEV] Email terminalga chiqarildi: {to_email}")
            return True

        # API kalit o'rnatilmagan bo'lsa, xatolik berib to'xtatish (Fail-fast yondashuvi)
        if not resend.api_key:
            logger.error("RESEND_API_KEY topilmadi. Email yuborish bekor qilindi.")
            raise ValueError("Serverda email sozlamalari kiritilmagan.")

        try:
            params = {
                # Yuboruvchini ham settings dan olamiz
                "from": settings.DEFAULT_FROM_EMAIL,
                "to": [to_email],
                "subject": subject,
                "text": text_content,
            }

            if html_content:
                params["html"] = html_content

            response = resend.Emails.send(params)

            logger.info(
                f"Email muvaffaqiyatli yuborildi: {to_email}. Resend ID: {response.get('id')}"
            )
            return True

        except Exception as e:
            logger.error(f"Email yuborishda xatolik yuz berdi ({to_email}): {str(e)}")
            raise e
