import uuid as uuid_lib

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.core.files.base import ContentFile
from django.db import models
from django.urls import reverse
from django.utils import timezone


phone_number_validator = RegexValidator(
    regex=r"^\+?\d{7,15}$",
    message="Telefon raqami 7-15 ta raqam bo'lishi kerak (ixtiyoriy `+` bilan).",
)


class CustomUser(AbstractUser):
    surname = models.CharField(max_length=150)
    position = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=20, validators=[phone_number_validator])

    def fio_short(self) -> str:
        """
        F.I.Sh ko'rinish: "Surname F. L."
        (F=first_name bosh harf, L=last_name bosh harf)
        """

        fi = (self.first_name or "").strip()[:1]
        li = (self.last_name or "").strip()[:1]
        if not fi and not li:
            return self.surname
        return f"{self.surname} {fi}. {li}."

    def __str__(self) -> str:
        return f"{self.username} ({self.fio_short()})"


class ActiveKey(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="active_key",
    )
    key_number = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(550)],
        unique=True,  # bitta kalit raqam faqat bitta aktiv holatda
    )
    taken_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"ActiveKey #{self.key_number} -> {self.user.fio_short()}"


class KeyHistory(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="key_history",
    )
    key_number = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(550)],
    )
    taken_at = models.DateTimeField()
    returned_at = models.DateTimeField()
    comment = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ["-returned_at"]
        indexes = [
            models.Index(fields=["user", "returned_at"]),
            models.Index(fields=["key_number", "taken_at"]),
        ]

    def __str__(self) -> str:
        return f"KeyHistory #{self.key_number} ({self.user.fio_short()})"


class Key(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "available", "available"
        TAKEN = "taken", "taken"

    uuid = models.UUIDField(default=uuid_lib.uuid4, unique=True, editable=False)
    # Numeric key number should be present in QR URL.
    # We keep `null=True` for migration safety; Key.save() will auto-assign.
    key_number = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(550)],
        unique=True,
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=200)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.AVAILABLE)

    holder = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="held_keys",
    )

    taken_at = models.DateTimeField(null=True, blank=True)

    # Generated QR code (SVG). We store the file on disk.
    qr_code = models.FileField(
        upload_to="key_qr/",
        blank=True,
        editable=False,
    )

    class Meta:
        indexes = [
            models.Index(fields=["status"]),
        ]
        ordering = ["name"]

    def qr_payload_url(self) -> str:
        """
        QR ichiga yoziladigan URL.
        Endi talab: faqat `/key/<key_number>/` (uuid yo'q).
        """
        base = getattr(settings, "SITE_URL", "").rstrip("/")

        if not self.key_number:
            # Agar hali auto-assign bo'lmagan bo'lsa, save() uni to'ldiradi.
            self.save()

        path_part = reverse(
            "key_by_number",
            kwargs={"key_number": int(self.key_number)},
        )

        return f"{base}{path_part}" if base else path_part

    def generate_qr_code(self, *, force: bool = False) -> None:
        """
        Generates QR SVG and stores it into `qr_code`.
        """
        if self.qr_code and not force:
            return

        import qrcode
        from qrcode.image.svg import SvgImage

        qr = qrcode.QRCode(border=4)
        qr.add_data(self.qr_payload_url())
        qr.make(fit=True)

        img = qr.make_image(image_factory=SvgImage)
        svg_bytes = img.to_string()  # bytes

        filename = f"key-{self.uuid}.svg"
        self.qr_code.save(filename, ContentFile(svg_bytes), save=False)

    def regenerate_qr_code(self) -> None:
        # key_number yo'q bo'lsa, uni auto-assign qilamiz.
        # Aksi holda QR uuid-only URL ga tushib qolishi mumkin.
        if self.key_number is None:
            # qr_code odatda bor bo'ladi, save() esa qr-ni qayta generatsiya qilmaydi.
            self.save()
        self.generate_qr_code(force=True)

    def save(self, *args, **kwargs):
        from django.db import transaction as db_transaction

        # Auto-assign key_number for existing keys created before this field existed.
        if self.key_number is None:
            with db_transaction.atomic():
                used = set(
                    Key.objects.filter(key_number__isnull=False)
                    .values_list("key_number", flat=True)
                )
                available = [n for n in range(1, 551) if n not in used]
                if not available:
                    raise ValueError("No free key numbers (1..550) left.")
                self.key_number = available[0]

        creating = self.pk is None
        super().save(*args, **kwargs)

        # Generate QR after we have a DB row (for consistent file saving).
        # Always regenerate if force=True OR QR missing.
        if creating or not self.qr_code:
            self.generate_qr_code(force=False)
            super().save(update_fields=["qr_code"])

    def __str__(self) -> str:
        return f"{self.name} ({self.uuid})"


class KeyLog(models.Model):
    class Action(models.TextChoices):
        TAKEN = "taken", "taken"
        RETURNED = "returned", "returned"

    key = models.ForeignKey(Key, on_delete=models.CASCADE, related_name="logs")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="key_logs",
    )
    action = models.CharField(max_length=16, choices=Action.choices)
    timestamp = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["key", "timestamp"]),
            models.Index(fields=["user", "timestamp"]),
        ]
        ordering = ["-timestamp"]

    def __str__(self) -> str:
        return f"{self.key.name}: {self.action} @ {self.timestamp:%Y-%m-%d %H:%M}"
