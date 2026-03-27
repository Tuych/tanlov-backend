from celery import shared_task
from apps.common.email_service import EmailService
import logging
from django.utils import timezone
from apps.centers.models import CenterInviteCode

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_teacher_invite_email_task(
    self, teacher_email, teacher_name, center_name, subject_name, code
):
    subject = f"Taklif: {center_name} sizni o'qituvchi sifatida qo'shmoqchi"

    message = (
        f"Assalomu alaykum, {teacher_name}!\n\n"
        f"«{center_name}» o'quv markazi sizni platformamiz orqali '{subject_name}' "
        f"yo'nalishi bo'yicha o'qituvchi sifatida o'z markaziga biriktirmoqchi.\n\n"
        f"Tasdiqlash kodingiz: {code}\n\n"
        f"Ushbu kodni faqat o'quv markazi ma'muriyatiga taqdim eting. "
        f"Kod 5 daqiqa davomida amal qiladi.\n\n"
        f"Agar bu sizga tegishli bo'lmasa, xabarni e'tiborsiz qoldiring."
    )

    html_message = f"""
    <div style="font-family: sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; border: 1px solid #eaeaea; border-radius: 8px;">
        <h2 style="color: #333;">Ishga taklif!</h2>
        <p style="color: #555; font-size: 16px;">Assalomu alaykum, <b>{teacher_name}</b>!</p>
        <p style="color: #555; font-size: 16px;">«<strong>{center_name}</strong>» o'quv markazi sizni <i>{subject_name}</i> yo'nalishi bo'yicha o'z jamoasiga taklif qilmoqda.</p>
        <div style="background-color: #f0fdf4; border: 1px solid #bbf7d0; padding: 15px; border-radius: 6px; text-align: center; margin: 20px 0;">
            <p style="margin: 0; color: #166534; font-size: 14px; margin-bottom: 8px;">Tasdiqlash kodingiz:</p>
            <strong style="font-size: 24px; letter-spacing: 4px; color: #15803d;">{code}</strong>
        </div>
        <p style="color: #888; font-size: 14px;">Ushbu kodni markaz ma'muriyatiga taqdim eting. Kod 5 daqiqa amal qiladi.</p>
    </div>
    """

    try:
        EmailService.send_email(
            to_email=teacher_email,
            subject=subject,
            text_content=message,
            html_content=html_message,
        )
        return f"Taklif muvaffaqiyatli yuborildi: {teacher_email}"
    except Exception as exc:
        logger.warning(
            f"Taklif xati yuborishda uzilish, qayta urinilmoqda: {teacher_email}"
        )
        raise self.retry(exc=exc)


@shared_task
def delete_expired_invite_codes_task():
    """
    Muddati o'tgan taklif kodlarini bazadan tozalaydi.
    Har kuni tunda ishlashi tavsiya etiladi.
    """
    # expires_at vaqti hozirgi vaqtdan kichik bo'lgan barcha kodlarni topib o'chirish
    deleted_count, _ = CenterInviteCode.objects.filter(
        expires_at__lt=timezone.now()
    ).delete()

    return f"Garbage Collector: {deleted_count} ta eskirgan taklif kodlari bazadan tozalandi."
