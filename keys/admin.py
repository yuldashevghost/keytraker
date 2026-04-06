from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from django.contrib.admin import ModelAdmin
from django.utils.html import format_html

from .models import ActiveKey, CustomUser, Key, KeyHistory, KeyLog


@admin.register(CustomUser)
class CustomUserAdmin(BaseUserAdmin):
    model = CustomUser
    list_display = (
        "username",
        "surname",
        "first_name",
        "last_name",
        "position",
        "phone_number",
        "is_staff",
        "is_active",
    )
    search_fields = ("username", "surname", "position", "phone_number")
    ordering = ("username",)

    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "Qo'shimcha ma'lumotlar",
            {"fields": ("surname", "position", "phone_number")},
        ),
    )


@admin.register(ActiveKey)
class ActiveKeyAdmin(admin.ModelAdmin):
    list_display = ("key_number", "user", "taken_at")
    list_filter = ("key_number", "taken_at")
    search_fields = ("user__username", "user__surname", "user__phone_number")
    autocomplete_fields = ("user",)


@admin.register(KeyHistory)
class KeyHistoryAdmin(admin.ModelAdmin):
    list_display = ("key_number", "user", "taken_at", "returned_at")
    list_filter = ("key_number", "returned_at")
    search_fields = ("user__username", "user__surname", "user__phone_number")
    autocomplete_fields = ("user",)


@admin.register(Key)
class KeyAdmin(ModelAdmin):
    list_display = (
        "name",
        "key_number",
        "uuid",
        "status",
        "holder",
        "taken_at",
        "qr_link",
    )
    list_filter = ("status", "taken_at")
    search_fields = ("name", "uuid", "holder__username")
    autocomplete_fields = ("holder",)
    readonly_fields = ("qr_link",)

    actions = ["regenerate_qr_codes"]

    def qr_link(self, obj):
        if not obj.qr_code:
            return "—"
        return format_html('<a href="{}" target="_blank">QR</a>', obj.qr_code.url)

    qr_link.short_description = "QR"

    def regenerate_qr_codes(self, request, queryset):
        updated = 0
        for key in queryset:
            key.regenerate_qr_code()
            key.save(update_fields=["qr_code"])
            updated += 1
        self.message_user(request, f"QR kodlar qayta generatsiya qilindi: {updated}")


@admin.register(KeyLog)
class KeyLogAdmin(admin.ModelAdmin):
    list_display = ("key", "user", "action", "timestamp")
    list_filter = ("action", "timestamp")
    search_fields = ("key__name", "user__username", "user__phone_number")
    autocomplete_fields = ("key", "user")
