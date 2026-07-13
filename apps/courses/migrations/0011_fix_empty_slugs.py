import uuid

from django.db import migrations
from django.db.models import Q
from django.utils.text import slugify

from apps.common.utils import transliterate_to_latin


def fix_broken_slugs(apps, schema_editor):
    """
    Kirillcha sarlavha tufayli bo'sh ('') yoki '-' bilan boshlanuvchi
    slug olib qolgan kurslarning slugini qayta yasaydi.
    """
    Course = apps.get_model("courses", "Course")

    broken_courses = Course.objects.filter(Q(slug="") | Q(slug__startswith="-"))

    for course in broken_courses:
        base_slug = slugify(transliterate_to_latin(course.title))
        if not base_slug:
            base_slug = f"kurs-{str(uuid.uuid4())[:8]}"

        slug = base_slug
        while Course.objects.filter(slug=slug).exclude(pk=course.pk).exists():
            slug = f"{base_slug}-{str(uuid.uuid4())[:8]}"

        course.slug = slug
        course.save(update_fields=["slug"])


class Migration(migrations.Migration):

    dependencies = [
        ("courses", "0010_alter_course_video"),
    ]

    operations = [
        migrations.RunPython(fix_broken_slugs, migrations.RunPython.noop),
    ]
