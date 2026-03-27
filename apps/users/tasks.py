from celery import shared_task
from apps.common.email_service import EmailService
import logging

logger = logging.getLogger(__name__)


# bind=True va max_retries API ulanishda uzilish bo'lsa, taskni qayta ishlatishga imkon beradi
@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_otp_email_task(self, email, otp_code):
    subject = "tanlov.app Platformasi - Tasdiqlash kodi"

    # Oddiy matn
    message = (
        f"Sizning tasdiqlash kodingiz: {otp_code}\nKod 5 daqiqa davomida amal qiladi."
    )

    # Minimalist dizayndagi HTML matn (UX uchun)
    html_message = f"""
    <div style="font-family: sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #eaeaea; border-radius: 8px;">
        <h2 style="color: #333;">Tasdiqlash kodi</h2>
        <p style="color: #555; font-size: 16px;">Platformaga kirish uchun quyidagi koddan foydalaning:</p>
        <div style="background-color: #f4f4f5; padding: 15px; border-radius: 6px; text-align: center; margin: 20px 0;">
            <strong style="font-size: 24px; letter-spacing: 4px; color: #000;">{otp_code}</strong>
        </div>
        <p style="color: #888; font-size: 14px;">Kod 5 daqiqa davomida amal qiladi. Agar bu so'rovni siz yubormagan bo'lsangiz, xatni e'tiborsiz qoldiring.</p>
    </div>
    """

    try:
        EmailService.send_email(
            to_email=email,
            subject=subject,
            text_content=message,
            html_content=html_message,
        )
        return f"OTP muvaffaqiyatli yuborildi: {email}"
    except Exception as exc:
        logger.warning(f"OTP yuborishda uzilish, qayta urinilmoqda: {email}")
        raise self.retry(exc=exc)
