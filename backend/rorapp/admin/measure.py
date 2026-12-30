from django.contrib import admin

from rorapp.models import Measure


@admin.register(Measure)
class MeasureAdmin(admin.ModelAdmin):
    list_display = ["id", "motion", "type", "position"]
    list_filter = ["type"]
