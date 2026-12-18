from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class AuditUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Display name", {"fields": ("display_name",)}),)
