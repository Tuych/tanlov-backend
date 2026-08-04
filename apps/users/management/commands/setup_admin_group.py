from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

GROUP_NAME = "Tanlov Administrator"


class Command(BaseCommand):
    help = (
        "Tanlov Administrator guruhini yaratadi/yangilaydi: HAMMA narsani ko'ra oladi, "
        "lekin faqat user email'ini o'zgartira oladi."
    )

    def handle(self, *args, **options):
        group, created = Group.objects.get_or_create(name=GROUP_NAME)

        # 1) Hamma narsani KO'RISH huquqi (barcha modellarga view_*)
        view_perms = list(Permission.objects.filter(codename__startswith="view_"))

        # 2) User'ni O'ZGARTIRISH huquqi (email almashtirish uchun).
        #    Aslida faqat email o'zgaradi — bu admin.py dagi cheklovlar bilan ta'minlangan.
        change_user = Permission.objects.filter(
            codename="change_user", content_type__app_label="users"
        ).first()

        perms = view_perms
        if change_user:
            perms = view_perms + [change_user]
        else:
            self.stdout.write(
                self.style.WARNING("Ogohlantirish: 'users.change_user' topilmadi.")
            )

        group.permissions.set(perms)

        status = "yaratildi" if created else "yangilandi"
        self.stdout.write(
            self.style.SUCCESS(
                f"'{GROUP_NAME}' guruhi {status}. "
                f"Jami {len(perms)} ta ruxsat biriktirildi "
                f"({len(view_perms)} ta ko'rish + email o'zgartirish)."
            )
        )
