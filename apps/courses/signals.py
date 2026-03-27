# apps/courses/signals.py
import django.dispatch

# Kurs statistikasi o'zgarganda chalinadigan signal
course_stats_updated = django.dispatch.Signal()
