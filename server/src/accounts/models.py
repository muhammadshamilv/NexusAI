import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class Role(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=60, unique=True)
    description = models.CharField(max_length=200, blank=True)
    is_system = models.BooleanField(default=False)

    class Meta:
        db_table = "roles"

    def __str__(self) -> str:
        return self.name


class UserStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    DISABLED = "disabled", "Disabled"
    PENDING = "pending", "Waiting for approval"  # asked for access, not yet approved: cannot sign in
    REJECTED = "rejected", "Request rejected"  # may ask again


class UserManager(BaseUserManager):
    def get_by_natural_key(self, email: str):
        return self.get(email=email.strip().lower())

    def create_user(self, email: str, password: str | None = None, **extra):
        if not email:
            raise ValueError("An email address is required.")
        user = self.model(email=email.strip().lower(), **extra)
        user.set_password(password)  # hashes it; the plain password is never saved
        user.save(using=self._db)
        return user


class User(AbstractBaseUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(max_length=254, unique=True)
    name = models.CharField(max_length=120)
    organisation = models.CharField(max_length=150, blank=True)  # what the person wrote when registering
    requested_role = models.CharField(max_length=60, blank=True)  # the role they asked for: a hint, the admin decides
    role = models.ForeignKey(
        Role, on_delete=models.PROTECT, null=True, blank=True, related_name="users"
    )
    status = models.CharField(
        max_length=10, choices=UserStatus.choices, default=UserStatus.ACTIVE
    )
    # Lets this person open the Django admin page on the developer's own computer. It gives no extra
    # power on the website itself, where roles and permissions decide everything.
    is_staff = models.BooleanField(default=False)
    failed_login_count = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    objects = UserManager()

    class Meta:
        db_table = "users"
        constraints = [
            # The database itself refuses an email that is not all lower case,
            # so "A@x.com" and "a@x.com" can never be two accounts.
            models.CheckConstraint(
                condition=Q(email=Lower("email")), name="users_email_is_lowercase"
            ),
        ]

    @property
    def is_active(self) -> bool:
        return self.status == UserStatus.ACTIVE

    # The admin page asks these two questions. Staff may open it; what each page allows is decided by
    # that page's own admin class (many are look-only, and none can delete).
    def has_perm(self, perm: str, obj=None) -> bool:
        return self.is_active and self.is_staff

    def has_module_perms(self, app_label: str) -> bool:
        return self.is_active and self.is_staff

    def __str__(self) -> str:
        return self.email


class LoginOutcome(models.TextChoices):
    SUCCESS = "success", "Success"
    WRONG_PASSWORD = "wrong_password", "Wrong password"
    UNKNOWN_EMAIL = "unknown_email", "Unknown email"
    LOCKED = "locked", "Account locked"
    DISABLED = "disabled", "Account disabled"
    PENDING = "pending", "Waiting for approval"
    REJECTED = "rejected", "Request rejected"


class LoginAttempt(models.Model):
    """One row for every sign-in attempt, right or wrong. Never holds a password."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.CharField(max_length=254)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    outcome = models.CharField(max_length=20, choices=LoginOutcome.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "login_attempts"
        indexes = [models.Index(fields=["email", "created_at"], name="login_attempts_email_idx")]


class RolePermission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="permissions")
    permission = models.CharField(max_length=60)  # a name from shared/permissions.json

    class Meta:
        db_table = "role_permissions"
        constraints = [
            models.UniqueConstraint(fields=["role", "permission"], name="role_permissions_unique"),
        ]


class OverrideEffect(models.TextChoices):
    GRANT = "grant", "Grant"
    DENY = "deny", "Deny"


class PermissionOverride(models.Model):
    """One person's own exception to their role. A deny always beats a grant."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="overrides")
    permission = models.CharField(max_length=60)
    effect = models.CharField(max_length=5, choices=OverrideEffect.choices)

    class Meta:
        db_table = "permission_overrides"
        constraints = [
            models.UniqueConstraint(fields=["user", "permission"], name="permission_overrides_unique"),
        ]


class PasswordReset(models.Model):
    """A one-time code an admin allows so that a person can choose a new password. Only a scrambled copy of the
    code is kept, so nobody can read it back. The admin sets no password and never learns the new one."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="resets")
    code_hash = models.CharField(max_length=64)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "password_resets"
