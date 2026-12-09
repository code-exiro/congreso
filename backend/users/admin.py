from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import CustomUserChangeForm, CustomUserCreationForm
from .models import (
    LegalDocument, Menu, MenuPrivilege, Privilege, Profile, Role,
    RolePrivilege, User, UserArea, UserLegalDocument, UserRole,
)
from .services import assign_default_ponente_role


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    form = CustomUserChangeForm
    add_form = CustomUserCreationForm
    list_display = ("email", "first_name", "last_name", "is_active", "is_staff")
    ordering = ("email",)
    search_fields = ("email", "first_name", "last_name", "maternal_last_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Información personal", {"fields": ("first_name", "last_name", "maternal_last_name")}),
        ("Permisos de Django", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Fechas", {"fields": ("last_login", "created_at")}),
        ("Aceptaciones anteriores al versionado (histórico)", {
            "classes": ("collapse",),
            "fields": ("accepted_terms", "accepted_privacy_notice", "terms_accepted_at", "privacy_notice_accepted_at"),
        }),
    )
    add_fieldsets = ((None, {"classes": ("wide",), "fields": (
        "email", "first_name", "last_name", "maternal_last_name", "password1", "password2",
    )}),)
    readonly_fields = (
        "last_login", "created_at", "accepted_terms",
        "accepted_privacy_notice", "terms_accepted_at", "privacy_notice_accepted_at",
    )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        Profile.objects.get_or_create(user=obj)
        if not change and not obj.user_roles.exists():
            assign_default_ponente_role(obj)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "academic_level", "institution", "state", "is_complete")
    search_fields = ("user__email", "institution__name")
    list_filter = ("is_complete", "academic_level", "institution", "state")
    readonly_fields = ("is_complete", "created_at", "updated_at")


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "is_active")
    search_fields = ("name",)


@admin.register(Privilege)
class PrivilegeAdmin(admin.ModelAdmin):
    list_display = ("id", "code", "name")
    search_fields = ("code", "name")


@admin.register(Menu)
class MenuAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "route", "order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "route")
    ordering = ("order", "id")


@admin.register(LegalDocument)
class LegalDocumentAdmin(admin.ModelAdmin):
    list_display = ("id", "type", "version", "name", "published_at", "is_active")
    list_filter = ("type", "is_active")
    search_fields = ("name", "version")

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.user_acceptances.exists():
            return ("type", "version", "name", "file", "published_at")
        return ()


# UserArea, UserRole, RolePrivilege, MenuPrivilege y UserLegalDocument no se registran:
# tienen llave primaria compuesta y el admin de Django no las soporta.
