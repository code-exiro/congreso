import re

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from catalogs.models import Area, DialingCode
from .models import LegalDocument, Menu, Privilege, Profile, Role, RolePrivilege, UserArea, UserLegalDocument, UserPrivilege, UserRole
from .services import (
    effective_profile_status,
    ensure_default_ponente_role,
    get_user_menus,
    get_user_privilege_codes,
    user_can_evaluate,
)


User = get_user_model()
BIOGRAPHY_MAX_WORDS = 500


def count_biography_words(text):
    """
    Cuenta palabras reales en la semblanza.
    - Un espacio simple o doble espacio NO cuenta como palabra.
    - Un triple espacio (o más espacios/saltos consecutivos) SÍ penaliza
      contando 1 palabra extra por cada bloque de 3 espacios para evitar texto fantasma.
    """
    if not text:
        return 0
    stripped = text.strip()
    real_words = len(stripped.split()) if stripped else 0
    space_penalties = sum(
        len(match.group(0)) // 3
        for match in re.finditer(r"[ \t]{3,}|\n{3,}", text)
    )
    return real_words + space_penalties



class LadaField(serializers.Field):
    """La API sigue usando los dígitos de la lada ("+52"); en la BD se guarda la llave foránea id_lada."""

    def to_representation(self, value):
        return value.code if value else ""

    def to_internal_value(self, data):
        codigo = (data or "").strip() if isinstance(data, str) else data
        if not codigo:
            return None
        lada = DialingCode.objects.filter(code=codigo).order_by("pk").first()
        if lada is None:
            raise serializers.ValidationError("La lada no está en el catálogo.")
        return lada


class ProfileSerializer(serializers.ModelSerializer):
    dialing_code = LadaField(source="lada", required=False, allow_null=True)
    country = serializers.IntegerField(source="state.country_id", read_only=True, default=None)
    is_complete = serializers.SerializerMethodField()
    basic_profile_complete = serializers.SerializerMethodField()
    legal_complete = serializers.SerializerMethodField()
    pending_legal_document_ids = serializers.SerializerMethodField()
    unavailable_legal_types = serializers.SerializerMethodField()
    can_manage_evaluator_areas = serializers.SerializerMethodField()
    areas = serializers.SerializerMethodField()
    area_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Area.objects.all(),
        required=False,
        write_only=True,
    )

    def _status(self, obj):
        return effective_profile_status(obj.user, obj)

    def get_is_complete(self, obj):
        return self._status(obj)["is_complete"]

    def get_basic_profile_complete(self, obj):
        return self._status(obj)["basic_profile_complete"]

    def get_legal_complete(self, obj):
        return self._status(obj)["legal_complete"]

    def get_pending_legal_document_ids(self, obj):
        return self._status(obj)["pending_legal_document_ids"]

    def get_unavailable_legal_types(self, obj):
        return self._status(obj)["unavailable_legal_types"]

    def get_can_manage_evaluator_areas(self, obj):
        return user_can_evaluate(obj.user)

    def get_areas(self, obj):
        if not user_can_evaluate(obj.user):
            return []
        user_areas = (
            UserArea.objects.filter(user=obj.user)
            .select_related("area")
            .order_by("area__name")
        )
        return [
            {"id": ua.area_id, "code": ua.area.code, "name": ua.area.name}
            for ua in user_areas
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["area_ids"] = [item["id"] for item in data["areas"]]
        return data

    def validate_biography(self, value):
        if value and count_biography_words(value) > BIOGRAPHY_MAX_WORDS:
            raise serializers.ValidationError(
                f"La semblanza no puede superar las {BIOGRAPHY_MAX_WORDS} palabras "
                "(los espacios triples o mayores cuentan como palabras adicionales)."
            )
        return value

    def validate(self, attrs):
        institution = attrs.get(
            "institution",
            self.instance.institution if self.instance else None,
        )
        campus = attrs.get(
            "campus",
            self.instance.campus if self.instance else None,
        )
        if campus is not None and institution is not None and campus.institution_id != institution.pk:
            raise serializers.ValidationError(
                {"campus": "El campus seleccionado no pertenece a la institución elegida."}
            )
        return attrs

    def update(self, instance, validated_data):
        areas_input = validated_data.pop("area_ids", None)
        profile = super().update(instance, validated_data)
        if areas_input is not None and user_can_evaluate(instance.user):
            desired_ids = {area.pk for area in areas_input}
            UserArea.objects.filter(user=instance.user).exclude(
                area_id__in=desired_ids
            ).delete()
            existing_ids = set(
                UserArea.objects.filter(user=instance.user).values_list("area_id", flat=True)
            )
            for area_id in desired_ids - existing_ids:
                UserArea.objects.create(user=instance.user, area_id=area_id)
        return profile

    class Meta:
        model = Profile
        fields = (
            "id", "state", "country", "institution", "campus", "academic_level", "academic_status",
            "dialing_code", "profile_picture", "mobile_phone", "phone", "biography",
            "can_manage_evaluator_areas", "areas", "area_ids",
            "is_complete", "basic_profile_complete", "legal_complete",
            "pending_legal_document_ids", "unavailable_legal_types",
            "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "country", "can_manage_evaluator_areas", "areas",
            "is_complete", "basic_profile_complete", "legal_complete",
            "pending_legal_document_ids", "unavailable_legal_types",
            "created_at", "updated_at",
        )
        extra_kwargs = {
            "biography": {"trim_whitespace": False},
        }


class MenuSerializer(serializers.ModelSerializer):
    class Meta:
        model = Menu
        fields = ("id", "name", "route", "icon", "order")


class LegalDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = LegalDocument
        fields = ("id", "type", "version", "name", "file", "published_at")
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    accepted_terms = serializers.BooleanField(write_only=True, required=True)
    accepted_privacy_notice = serializers.BooleanField(write_only=True, required=True)
    confirmed_adult = serializers.BooleanField(write_only=True, required=True)
    terms_document_id = serializers.IntegerField(write_only=True, min_value=1)
    privacy_document_id = serializers.IntegerField(write_only=True, min_value=1)

    class Meta:
        model = User
        fields = (
            "email", "first_name", "last_name", "maternal_last_name", "password",
            "password_confirm", "accepted_terms", "accepted_privacy_notice", "confirmed_adult",
            "terms_document_id", "privacy_document_id",
        )
        extra_kwargs = {
            "first_name": {"required": True, "allow_blank": False},
            "last_name": {"required": True, "allow_blank": False},
            "maternal_last_name": {"required": True, "allow_blank": False},
        }

    def validate_first_name(self, value):
        return value.strip().upper()

    def validate_last_name(self, value):
        return value.strip().upper()

    def validate_maternal_last_name(self, value):
        return value.strip().upper()

    def validate_email(self, value):
        value = User.objects.normalize_email(value)
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Ya existe una cuenta con este correo electrónico.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Las contraseñas no coinciden."})
        if not attrs["accepted_terms"]:
            raise serializers.ValidationError({"accepted_terms": "Debes aceptar los términos y condiciones."})
        if not attrs["accepted_privacy_notice"]:
            raise serializers.ValidationError({"accepted_privacy_notice": "Debes aceptar el aviso de privacidad."})
        if not attrs["confirmed_adult"]:
            raise serializers.ValidationError({"confirmed_adult": "Debes confirmar que eres mayor de edad (18 años o más)."})
        candidate = User(**{
            key: attrs.get(key, "")
            for key in ("email", "first_name", "last_name", "maternal_last_name")
        })
        try:
            validate_password(attrs["password"], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data):
        data = dict(validated_data)
        data.pop("password_confirm")
        data.pop("accepted_terms")
        data.pop("accepted_privacy_notice")
        data.pop("confirmed_adult")
        terms_id = data.pop("terms_document_id")
        privacy_id = data.pop("privacy_document_id")
        password = data.pop("password")
        try:
            with transaction.atomic():
                now = timezone.now()
                documents = {
                    document.type: document
                    for document in LegalDocument.objects.select_for_update().filter(
                        is_active=True, published_at__lte=now,
                    ).order_by("id")
                }
                expected = (
                    (LegalDocument.Type.TERMS, terms_id, "terms_document_id"),
                    (LegalDocument.Type.PRIVACY_NOTICE, privacy_id, "privacy_document_id"),
                )
                for document_type, document_id, field in expected:
                    document = documents.get(document_type)
                    if document is None:
                        raise serializers.ValidationError({field: "No hay un documento vigente publicado para el registro."})
                    if document.pk != document_id:
                        raise serializers.ValidationError({field: "El documento cambió. Consulta y acepta la versión vigente."})

                existing_ponente = Role.objects.select_for_update().filter(name__iexact="ponente").first()
                if existing_ponente is not None and not existing_ponente.is_active:
                    raise serializers.ValidationError({"role": "El registro está temporalmente deshabilitado: el rol ponente está inactivo."})
                role = ensure_default_ponente_role()

                user = User.objects.create_user(password=password, confirmed_adult=True, adult_confirmed_at=now, **data)
                Profile.objects.create(user=user)
                UserRole.objects.create(user=user, role=role)
                for document_type, _, _ in expected:
                    UserLegalDocument.objects.create(user=user, document=documents[document_type], accepted_at=now)
                return user
        except IntegrityError as exc:
            if User.objects.filter(email__iexact=data["email"]).exists():
                raise serializers.ValidationError({"email": "Ya existe una cuenta con este correo electrónico."}) from exc
            raise


class UserSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()
    privileges = serializers.SerializerMethodField()
    menus = serializers.SerializerMethodField()
    profile = ProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "maternal_last_name", "roles", "privileges", "menus", "profile")
        read_only_fields = fields

    def get_roles(self, obj):
        if not obj.is_active:
            return []
        return list(obj.user_roles.filter(role__is_active=True).order_by("role__name").values_list("role__name", flat=True))

    def get_privileges(self, obj):
        return get_user_privilege_codes(obj)

    def get_menus(self, obj):
        return MenuSerializer(get_user_menus(obj), many=True).data


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            email=User.objects.normalize_email(attrs["email"]),
            password=attrs["password"],
        )
        if user is None or not user.is_active:
            raise serializers.ValidationError("Correo o contraseña incorrectos.")
        refresh = RefreshToken.for_user(user)
        return {"user": user, "access": str(refresh.access_token), "refresh": str(refresh)}


class AdminLegalDocumentSerializer(serializers.ModelSerializer):
    has_acceptances = serializers.SerializerMethodField()

    class Meta:
        model = LegalDocument
        fields = ("id", "type", "version", "name", "file", "published_at", "is_active", "has_acceptances")
        read_only_fields = ("id", "is_active", "has_acceptances")
        validators = []
        extra_kwargs = {
            "type": {"validators": []},
        }

    def get_has_acceptances(self, obj):
        return obj.user_acceptances.exists()

    def validate(self, attrs):
        if self.instance and self.instance.user_acceptances.exists():
            raise serializers.ValidationError("Un documento con aceptaciones no puede editarse.")
        doc_type = attrs.get("type", self.instance.type if self.instance else None)
        version = attrs.get("version", self.instance.version if self.instance else None)
        if doc_type and version:
            existing = LegalDocument.objects.filter(type=doc_type, version=version)
            if self.instance:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise serializers.ValidationError({"version": "Ya existe esta versión para este tipo de documento."})
        return attrs


class OwnLegalAcceptanceSerializer(serializers.Serializer):
    document_id = serializers.IntegerField(min_value=1)


class PrivilegeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Privilege
        fields = ("id", "code", "name", "description")
        read_only_fields = fields


class AdminRoleSerializer(serializers.ModelSerializer):
    privilege_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Privilege.objects.all(),
        write_only=True,
        required=False,
    )
    privileges = serializers.SerializerMethodField(read_only=True)
    users_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Role
        fields = ("id", "name", "description", "is_active", "privilege_ids", "privileges", "users_count")
        read_only_fields = ("id", "privileges", "users_count")

    def get_privileges(self, obj):
        privs = Privilege.objects.filter(role_privileges__role=obj).order_by("code")
        return PrivilegeSerializer(privs, many=True).data

    def get_users_count(self, obj):
        return obj.user_roles.count()

    def validate_name(self, value):
        cleaned = value.strip().lower()
        if not cleaned:
            raise serializers.ValidationError("El nombre del rol es obligatorio.")
        qs = Role.objects.filter(name__iexact=cleaned)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Ya existe un rol con este nombre.")
        return cleaned

    def validate_description(self, value):
        return (value or "").strip().lower()

    @transaction.atomic
    def create(self, validated_data):
        privileges = validated_data.pop("privilege_ids", [])
        role = Role.objects.create(**validated_data)
        for priv in set(privileges):
            RolePrivilege.objects.get_or_create(role=role, privilege=priv)
        return role

    @transaction.atomic
    def update(self, instance, validated_data):
        privileges = validated_data.pop("privilege_ids", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if privileges is not None:
            desired_ids = {p.pk for p in privileges}
            RolePrivilege.objects.filter(role=instance).exclude(privilege_id__in=desired_ids).delete()
            existing_ids = set(
                RolePrivilege.objects.filter(role=instance).values_list("privilege_id", flat=True)
            )
            for priv_id in desired_ids - existing_ids:
                RolePrivilege.objects.create(role=instance, privilege_id=priv_id)
        return instance


class AdminUserRolesSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField(read_only=True)
    date_joined = serializers.DateTimeField(source="created_at", read_only=True)
    role_ids = serializers.SerializerMethodField(read_only=True)
    privileges = serializers.SerializerMethodField(read_only=True)
    revoked_privilege_ids = serializers.SerializerMethodField(read_only=True)
    granted_privilege_ids = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "maternal_last_name",
            "is_active",
            "date_joined",  # la columna es fecha_registro (created_at)
            "roles",
            "role_ids",
            "privileges",
            "revoked_privilege_ids",
            "granted_privilege_ids",
        )
        read_only_fields = fields

    def get_roles(self, obj):
        return [
            {
                "id": ur.role.id,
                "name": ur.role.name,
                "is_active": ur.role.is_active,
            }
            for ur in obj.user_roles.select_related("role").order_by("role__name")
        ]

    def get_role_ids(self, obj):
        return list(
            obj.user_roles.order_by("role__name").values_list("role_id", flat=True)
        )

    def get_privileges(self, obj):
        return get_user_privilege_codes(obj)

    def get_revoked_privilege_ids(self, obj):
        return list(
            obj.user_privileges.filter(is_enabled=False)
            .order_by("privilege_id")
            .values_list("privilege_id", flat=True)
        )

    def get_granted_privilege_ids(self, obj):
        return list(
            obj.user_privileges.filter(is_enabled=True)
            .order_by("privilege_id")
            .values_list("privilege_id", flat=True)
        )


class UserRoleAssignmentUpdateSerializer(serializers.Serializer):
    role_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=True,
    )
    revoked_privilege_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=True,
        required=False,
    )
    granted_privilege_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=True,
        required=False,
    )

    def validate_role_ids(self, value):
        unique_ids = list(dict.fromkeys(value))
        roles = list(Role.objects.filter(pk__in=unique_ids))
        if len(roles) != len(unique_ids):
            raise serializers.ValidationError("Uno o más roles seleccionados no existen.")
        return unique_ids

    def validate_revoked_privilege_ids(self, value):
        unique_ids = list(dict.fromkeys(value))
        privs = list(Privilege.objects.filter(pk__in=unique_ids))
        if len(privs) != len(unique_ids):
            raise serializers.ValidationError("Uno o más privilegios deshabilitados no existen.")
        return unique_ids

    def validate_granted_privilege_ids(self, value):
        unique_ids = list(dict.fromkeys(value))
        privs = list(Privilege.objects.filter(pk__in=unique_ids))
        if len(privs) != len(unique_ids):
            raise serializers.ValidationError("Uno o más privilegios habilitados no existen.")
        return unique_ids

    def validate(self, attrs):
        revoked = set(attrs.get("revoked_privilege_ids") or [])
        granted = set(attrs.get("granted_privilege_ids") or [])
        if revoked & granted:
            raise serializers.ValidationError(
                "Un mismo privilegio no puede estar habilitado y deshabilitado simultáneamente."
            )
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, min_length=8, trim_whitespace=False)
    new_password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("La contraseña actual es incorrecta.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": "La confirmación de contraseña no coincide."}
            )
        if attrs["current_password"] == attrs["new_password"]:
            raise serializers.ValidationError(
                {"new_password": "La nueva contraseña debe ser diferente a la actual."}
            )
        try:
            validate_password(attrs["new_password"], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": exc.messages}) from exc
        return attrs


class ChangeEmailSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_email = serializers.EmailField()

    def validate_current_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("La contraseña actual es incorrecta.")
        return value

    def validate_new_email(self, value):
        user = self.context["request"].user
        normalized = User.objects.normalize_email(value)
        if normalized.lower() == user.email.lower():
            raise serializers.ValidationError(
                "El nuevo correo electrónico debe ser diferente al actual."
            )
        if User.objects.filter(email__iexact=normalized).exclude(pk=user.pk).exists():
            raise serializers.ValidationError(
                "Ya existe otra cuenta registrada con este correo electrónico."
            )
        return normalized
