from django.contrib import admin

from rorapp.models import Motion


@admin.register(Motion)
class MotionAdmin(admin.ModelAdmin):
    list_display = ["id", "game", "owner", "status", "created_on"]
    list_filter = ["game", "status"]
