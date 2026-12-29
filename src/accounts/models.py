import uuid

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager):
    """Manager for a user model that uses the email address instead of a username."""

    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra_fields):
        if not email:
            raise ValueError("An email address is required")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra_fields):
        # The kind is chosen here, once (ADR-0142): is_staff or is_superuser make an administration account;
        # is_staff always follows the kind (Django's admin reads it).
        admin = extra_fields.get("is_staff") or extra_fields.get("is_superuser")
        kind = extra_fields.get("account_type") or (ADMIN if admin else PERSON)
        if admin and kind != ADMIN:
            raise ValueError("an administration account cannot be a personal or professional account")
        extra_fields.update(account_type=kind, is_staff=kind == ADMIN)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        # Django's createsuperuser ends here: switched off (ADR-0143). Administration accounts are set up in the
        # administration, the very first one with ``invite_user --superuser`` (link, second factor at first sign-in).
        from django.core.management.base import CommandError

        raise CommandError(
            "Administration accounts are set up in the administration (ADR-0143); the first one with "
            "'manage.py invite_user <email> --superuser'."
        )


# The two forms of address in German (decision 5.2, ADR-0111); English has only one.
ADDRESS_CHOICES = [
    ("du", _("informal, for example: “Would you like …?” (du)")),
    ("sie", _("formal, for example: “Would you like …?” (Sie)")),
]

# The three kinds of account (ADR-0142) are fixed when the account is made and never change: a person's account
# never becomes a professional or an administration account, nor the other way round. The database refuses the
# change (trigger accounts_user_kind_fixed). Within a kind there are roles: administration roles (ADR-0014) for
# administration accounts, practice admin and member (ADR-0057) for professionals; a person has none.
PERSON, PROFESSIONAL, ADMIN, RELATIVE = "person", "professional", "admin", "relative"
# ADR-0153: a caring relative has an account of its own, apart from their personal account if they have one.
ACCOUNT_TYPES = [
    (PERSON, _("personal account")),
    (PROFESSIONAL, _("professional account")),
    (ADMIN, _("administration account")),
    (RELATIVE, _("relative account")),
]
PROFESSIONS = [
    ("doctor", _("Doctor")),
    ("psychotherapist", _("Psychotherapist")),
    ("physiotherapist", _("Physiotherapist")),
    ("occupational", _("Occupational therapist")),
    ("nutrition", _("Nutrition counsellor")),
    ("trainer", _("Trainer or coach")),
    ("care", _("Nursing or care")),
    ("addiction", _("Addiction counselling")),  # Zielgruppen Z10: the counterpart of the recovery topic
    ("midwife", _("Midwife")),  # request, 2026-12-10: cycle, pregnancy and the time after the birth
    ("diabetes", _("Diabetes counselling")),  # the glucose topic (Dexcom)
    (
        "peer",
        _("Peer support (recovery companion, self-help)"),
    ),  # not a health profession: checked by training or provider
    ("other", _("Other health profession")),
]


APPROVED, PENDING, REJECTED = "approved", "pending", "rejected"
REVIEW_STATES = [(APPROVED, _("approved")), (PENDING, _("waiting for review")), (REJECTED, _("rejected"))]


class User(AbstractUser):
    """
    kindly's user account.

    A custom user model from the start is Django's own recommendation: swapping
    it later, once tables reference it, is very hard. Login is by email; there
    is no username.
    """

    username = None
    email = models.EmailField(_("email address"), unique=True)
    # Preferred UI language (personal settings). Empty: use the default.
    language = models.CharField(_("language"), max_length=10, blank=True, default="")
    # How kindly addresses the account (design review 2026-12-08, decision 5.2, ADR-0111): "du" or "sie", for
    # every text, message and email to it. Professionals choose it when they sign up (no preselection); for
    # existing professionals ``address_asked`` is False until they answered once.
    address = models.CharField(
        _("form of address"), max_length=3, choices=ADDRESS_CHOICES, default="du", db_default="du"
    )
    address_asked = models.BooleanField(default=False, db_default=False)
    # Kind of account (ADR-0033): a person with own data, or a professional
    # (doctor, therapist, ...) who only sees what people share with them.
    account_type = models.CharField(
        _("kind of account"), max_length=20, choices=ACCOUNT_TYPES, default=PERSON, db_default=PERSON, editable=False
    )
    # Professionals only: their profession (self-declared, not verified) and
    # practice or institution, shown to the people who share with them.
    profession = models.CharField(
        _("profession"), max_length=30, choices=PROFESSIONS, blank=True, default="", db_default=""
    )
    organisation = models.CharField(_("practice or institution"), max_length=120, blank=True, default="", db_default="")
    # Professionals (ADR-0043): business contact details for the directory in
    # which people find them for their address book, only if they chose to
    # be found ("listed", opt-in). Only approved professionals are found.
    practice_phone = models.CharField(_("phone (practice)"), max_length=40, blank=True, default="", db_default="")
    practice_email = models.EmailField(_("email address for patients"), blank=True, default="", db_default="")
    practice_address = models.CharField(
        _("address of the practice"), max_length=200, blank=True, default="", db_default=""
    )
    listed = models.BooleanField(_("can be found in %(brand)s"), default=False, db_default=False)  # opt-in (ADR-0046)
    # The full name the other side of a share sees (ADR-0040); asked for at
    # the latest when the person shares. The nickname (first_name) stays private.
    official_name = models.CharField(_("full name"), max_length=120, blank=True, default="", db_default="")
    # ADR-0047: how much of kindly a person sees. "simple" shows what most
    # people need in a calm order; "full" every tool (analyses, arranging the
    # start page, manual entries as a page of their own).
    view_mode = models.CharField(
        _("view"),
        max_length=10,
        default="simple",
        choices=[("simple", _("simple")), ("full", _("detailed"))],
        db_default="simple",
    )
    # ADR-0178: which places stand in the menu's row and which under "More", in the person's own order
    # ({"bar": [keys], "more": [keys]}; empty: the order of ADR-0167). Read through modules.nav.layout.
    nav_layout = models.JSONField(default=dict, blank=True, db_default=models.Value({}, models.JSONField()))
    modules_chosen = models.BooleanField(default=False, db_default=False)
    # The guided start after signing up was shown (ADR-0079).
    welcomed = models.BooleanField(default=False, db_default=False)
    # The interactive introduction of the start page (modules/tour.py, ADR-0193) was seen or ended.
    toured = models.BooleanField(default=False, db_default=False)
    # ADR-0149: notifications by email. Messages: at once (one mail until the person has read them), once a day
    # in the evening, or never; reminders: a switch over all reminders' own "by email". A mail never says who
    # wrote or what; ``message_mail_pending``: new messages since the last mail, ``message_mail_last``: that mail.
    message_mail = models.CharField(
        _("new messages by email"),
        max_length=8,
        default="now",
        db_default="now",
        choices=[("now", _("at once")), ("daily", _("once a day, in the evening")), ("off", _("never"))],
    )
    reminder_mail = models.BooleanField(_("reminders by email"), default=True, db_default=True)
    message_mail_pending = models.DateTimeField(null=True, blank=True)
    message_mail_last = models.DateTimeField(null=True, blank=True)
    # ADR-0103: explicit consent to processing health data (Art. 9 (2) a GDPR) together with the minimum
    # age: which version of the privacy notice, and when. Empty: not given yet, nothing is stored.
    health_consent_version = models.CharField(max_length=20, blank=True, default="", db_default="")
    health_consent_at = models.DateTimeField(null=True, blank=True)
    # Professional accounts are checked by the administration when they signed
    # up themselves or something suggests that a person made one for themselves
    # (ADR-0035). Until approved they see nobody's data.
    review = models.CharField(_("review"), max_length=10, choices=REVIEW_STATES, default=APPROVED, db_default=APPROVED)
    review_note = models.CharField(_("reason for the review"), max_length=200, blank=True, default="", db_default="")
    # Keyed hash of the inviting person's network and browser, compared once
    # at the first sign-in of an invited professional, then removed.
    invite_fingerprint = models.CharField(max_length=64, blank=True, default="", db_default="")
    # Pseudonym in the data database (ADR-0008): random, not derived from the
    # account. This column is the only link between a person and their data.
    subject_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    # ADR-0154: a second role of the same person behind one sign-in, e.g. a caring relative who also keeps their
    # own data. The profile is an account of its own (own pseudonym, own data, its own kind); it has no email
    # address and no password of its own: one signs in with ``login`` and switches over.
    # Deleting the sign-in deletes its profiles first, each with its data (signals.delete_subject); DO_NOTHING
    # because other tables point at accounts with database-level variants.
    login = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.DO_NOTHING, related_name="profiles", editable=False
    )
    # Set when the user asks for deletion; the account is then locked until
    # the deletion is complete (accounts.data.delete_account).
    deletion_requested_at = models.DateTimeField(null=True, blank=True, editable=False)
    # Django calls these "staff status" and "superuser status". In kindly an
    # account with is_staff is an administration account (ADR-0012).
    is_staff = models.BooleanField(
        _("administration account"),
        default=False,
        help_text=_("Signs in to the administration only, not to the user area (ADR-0012)."),
    )
    is_superuser = models.BooleanField(
        _("all permissions"),
        default=False,
        help_text=_("Has every permission in the administration without assigning them one by one."),
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    # --- Settings kept under the pseudonym (DA-16, ADR-0116) -----------------
    # Packages, modules, women's health, the equations for body fat and the
    # year of birth live in the data database (core.ProfileSettings), not next
    # to the email address. The code reads and writes them as before
    # (user.modules = …; user.save(update_fields=["modules"])); saving the
    # account stores them there.

    def _profile(self):
        from core import profile

        cached = self.__dict__.get("_profile_cache")
        if cached is None or cached[0] != self.subject_id:
            cached = (self.subject_id, profile.load(self.subject_id), set())
            self.__dict__["_profile_cache"] = cached
        return cached

    def _profile_get(name):
        def get(self):
            return getattr(self._profile()[1], name)

        def put(self, value):
            _subject, found, changed = self._profile()
            setattr(found, name, value)
            changed.add(name)

        return property(get, put)

    def refresh_from_db(self, *args, **kwargs):
        self.__dict__.pop("_profile_cache", None)  # the settings are read again, too
        super().refresh_from_db(*args, **kwargs)

    modules = _profile_get("modules")
    packages = _profile_get("packages")
    womens_health = _profile_get("womens_health")
    body_formula = _profile_get("body_formula")
    birth_year = _profile_get("birth_year")
    del _profile_get

    def save(self, *args, **kwargs):
        # ADR-0057: while acting for someone else, the in-memory pseudonym is
        # theirs; this account must never be written with it.
        if getattr(self, "acting_for", None) is not None:
            raise PermissionError("an account cannot be changed while acting for someone else")
        from core.profile import FIELDS

        fields = kwargs.get("update_fields")
        cached = self.__dict__.get("_profile_cache")
        changed = set(cached[2]) if cached else set()
        if fields is not None:
            changed &= set(fields)
            rest = [f for f in fields if f not in FIELDS]
            if rest or not set(fields) & set(FIELDS):
                kwargs["update_fields"] = rest
                super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)
        if changed and self.subject_id:
            from django.db.models.signals import post_save

            from core.profile import store

            store(self.subject_id, {name: getattr(cached[1], name) for name in FIELDS})
            cached[2].clear()
            if not self._state.adding:  # the receivers learn which settings changed (modules.follow_womens_health)
                post_save.send(
                    sender=type(self),
                    instance=self,
                    created=False,
                    update_fields=frozenset(changed),
                    raw=False,
                    using=self._state.db,
                )

    @property
    def is_profile(self) -> bool:
        """A second role behind another account's sign-in (ADR-0154)."""
        return self.login_id is not None

    @property
    def mail_to(self) -> str:
        """Where mails for this account go: a profile's go to the mailbox of its sign-in (ADR-0154)."""
        return self.login.email if self.login_id else self.email

    @property
    def is_professional(self) -> bool:
        return self.account_type == PROFESSIONAL

    @property
    def professional_approved(self) -> bool:
        return self.is_professional and self.review == APPROVED

    @property
    def is_relative(self) -> bool:
        """A caring relative (ADR-0153): no own health data, sees the people who share with it, may act for them."""
        return self.account_type == RELATIVE

    @property
    def accompanies(self) -> bool:
        """An account without own health data that accompanies others: a professional or a caring relative."""
        return self.account_type in (PROFESSIONAL, RELATIVE)

    @property
    def accompanying_approved(self) -> bool:
        """May see whom it accompanies: a professional after approval (ADR-0035), a relative at once (it only exists
        by the person's invitation, ADR-0153)."""
        return self.professional_approved or self.is_relative

    def directory_entry(self) -> dict:
        """What a person sees of a professional in the directory and in their
        address book (ADR-0043): business details only."""
        return {
            "name": (self.first_name or "").strip() or self.email,
            "profession": str(self.get_profession_display() if self.profession else ""),
            "organisation": self.organisation,
            "phone": self.practice_phone,
            "email": self.practice_email,
            "address": self.practice_address,
        }

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")
        constraints = [
            # ADR-0142: is_staff is the kind "administration account", nothing else; all permissions only there
            models.CheckConstraint(
                condition=models.Q(account_type=ADMIN, is_staff=True)
                | (~models.Q(account_type=ADMIN) & models.Q(is_staff=False)),
                name="user_staff_is_admin_kind",
            ),
            models.CheckConstraint(
                condition=models.Q(is_superuser=False) | models.Q(account_type=ADMIN),
                name="user_superuser_is_admin_kind",
            ),
            # ADR-0154: a profile is a personal or a relative account, one of each kind per sign-in
            models.CheckConstraint(
                condition=models.Q(login__isnull=True) | models.Q(account_type__in=[PERSON, RELATIVE]),
                name="user_profile_kind",
            ),
            models.UniqueConstraint(
                fields=["login", "account_type"],
                condition=models.Q(login__isnull=False),
                name="user_profile_once_per_kind",
            ),
        ]
        # Fine-grained rights for kindly's administration (ADR-0014), combined
        # into roles. Django's own view/add/change/delete stay as they are.
        permissions = [
            ("invite_user", _("Invite people and resend invitations")),
            ("lock_user", _("Lock and unlock accounts")),
            ("end_user_sessions", _("Sign out the sessions of accounts")),
            ("remove_second_factor", _("Remove a lost second factor")),
            ("send_password_reset", _("Send a link to set a new password")),
            ("review_professional", _("Check and approve professional accounts")),
            ("preview_mail", _("See the mail templates and send a test mail to oneself")),
        ]

    def __str__(self) -> str:
        return self.email


class SecurityPolicy(models.Model):
    """
    Security settings that admins change in the administration (one row).

    Changes are recorded in the admin's change history. Bounds keep values
    within what docs/asvs-l2.md justifies; admins always need MFA regardless.
    """

    require_mfa_for_all = models.BooleanField(
        _("MFA required for all users"),
        default=False,
        help_text=_("Admins always need a second factor. Switch this on before real use (ASVS 6.3.3)."),
    )
    check_breached_passwords = models.BooleanField(
        _("Check passwords against data breaches"),
        default=True,
        help_text=_(
            "New passwords are compared with Pwned Passwords (haveibeenpwned.com). Only the first 5 "
            "characters of the password's SHA-1 hash leave %(brand)s, sent by the import worker."
        ),
        db_default=True,
    )
    session_idle_minutes = models.PositiveSmallIntegerField(
        _("Sign out after inactivity (minutes)"),
        default=30,
        validators=[MinValueValidator(5), MaxValueValidator(60)],
        help_text=_("5 to 60 minutes (NIST SP 800-63B allows at most 60)."),
    )
    session_max_hours = models.PositiveSmallIntegerField(
        _("Maximum session length (hours)"),
        default=12,
        validators=[MinValueValidator(1), MaxValueValidator(24)],
        help_text=_("1 to 24 hours after signing in, however active the session is."),
    )
    # ADR-0184: a device the person trusts stays signed in this long, without the two limits above; 0: not offered
    trusted_device_days = models.PositiveSmallIntegerField(
        _("Trusted devices (days)"),
        default=30,
        db_default=30,
        validators=[MaxValueValidator(90)],
        help_text=_(
            "0 to 90 days. A person with a second factor may mark one of their devices as trusted right after "
            "signing in; it then stays signed in this long. 0 switches it off. Not for administration and "
            "professional accounts."
        ),
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("security settings")
        verbose_name_plural = _("security settings")

    def __str__(self) -> str:
        return str(_("Security settings"))

    def save(self, *args, **kwargs):
        self.pk = 1  # there is only one
        super().save(*args, **kwargs)
        from .policy import forget

        forget()


# --- Administration (ADR-0012) -----------------------------------------------------
# allauth's models under German names and in one group "Users and security"
# in the administration. Proxy models: no tables of their own.

from allauth.account.models import EmailAddress  # noqa: E402
from allauth.mfa.models import Authenticator  # noqa: E402
from allauth.usersessions.models import UserSession  # noqa: E402


class AccountEmail(EmailAddress):
    class Meta:
        proxy = True
        verbose_name = _("email address")
        verbose_name_plural = _("email addresses")


class SecondFactor(Authenticator):
    class Meta:
        proxy = True
        verbose_name = _("second factor")
        verbose_name_plural = _("second factors")


class AccountSession(UserSession):
    class Meta:
        proxy = True
        verbose_name = _("session")
        verbose_name_plural = _("sessions")


# --- Security log (ADR-0013) ---------------------------------------------------------


class SecurityEvent(models.Model):
    """
    One security-relevant event of an account (ASVS V16, ADR-0013).

    Append-only for the web process (no UPDATE or DELETE privilege); old
    entries are removed by the housekeeping job after
    ``KINDLY_SECURITY_LOG_DAYS``. Never contains passwords, codes, tokens or
    anything about health data, not even which data sources someone uses.
    """

    class Kind(models.TextChoices):
        LOGIN = "login", _("signed in")
        LOGIN_FAILED = "login_failed", _("sign-in failed")
        MFA_FAILED = "mfa_failed", _("wrong second-factor code")
        LOGOUT = "logout", _("signed out")
        SESSION_EXPIRED = "session_expired", _("signed out automatically (inactivity or maximum length)")
        DEVICE_TRUSTED = "device_trusted", _("device marked as trusted")
        DEVICE_UNTRUSTED = "device_untrusted", _("device no longer trusted")
        REAUTHENTICATED = "reauthenticated", _("confirmed with password or second factor")
        PASSWORD_SET = "password_set", _("password set")
        PASSWORD_CHANGED = "password_changed", _("password changed")
        PASSWORD_RESET = "password_reset", _("password reset by email link")
        EMAIL_ADDED = "email_added", _("email address added")
        EMAIL_REMOVED = "email_removed", _("email address removed")
        EMAIL_CHANGED = "email_changed", _("primary email address changed")
        EMAIL_CONFIRMED = "email_confirmed", _("email address confirmed")
        MFA_ADDED = "mfa_added", _("second factor set up")
        MFA_REMOVED = "mfa_removed", _("second factor removed")
        MFA_RESET = "mfa_reset", _("recovery codes renewed")
        SESSIONS_ENDED = "sessions_ended", _("sessions signed out")
        EXPORT = "export", _("data exported")
        DELETION_REQUESTED = "deletion_requested", _("account deletion requested")
        INVITED = "invited", _("invited")
        LOCKED = "locked", _("account locked")
        UNLOCKED = "unlocked", _("account unlocked")
        DELETED = "deleted", _("account deleted")
        TYPE_CHANGED = "type_changed", _("account type changed")
        ROLES_CHANGED = "roles_changed", _("roles changed")
        SETTINGS_CHANGED = "settings_changed", _("security settings changed")
        PROFESSIONAL_HELD = "professional_held", _("professional account held for review")
        PROFESSIONAL_APPROVED = "professional_approved", _("professional account approved")
        PROFESSIONAL_REJECTED = "professional_rejected", _("professional account rejected")
        PROXY_STARTED = "proxy_started", _("acting for someone else started (proxy)")
        PROXY_ENDED = "proxy_ended", _("acting for someone else ended (proxy)")
        PROFILE_SWITCHED = "profile_switched", _("switched to another role (profile)")
        PROFILE_CREATED = "profile_created", _("second role created (profile)")
        PASSWORD_RESET_SENT = "password_reset_sent", _("link for a new password sent by the administration")

    at = models.DateTimeField(auto_now_add=True, db_index=True)
    kind = models.CharField(_("event"), max_length=30, choices=Kind.choices)
    # The account concerned; empty once it is deleted (the entry stays until
    # its time is up, without saying whose it was).
    user = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.DB_SET_NULL,
        related_name="security_events",
    )
    # Who did it, if not the account itself (an administrator).
    actor = models.ForeignKey(
        "accounts.User",
        null=True,
        blank=True,
        on_delete=models.DB_SET_NULL,
        related_name="+",
    )
    ip = models.CharField(_("network"), max_length=45, blank=True, default="")  # shortened, see accounts.audit
    user_agent = models.CharField(_("browser"), max_length=200, blank=True, default="")
    detail = models.CharField(_("detail"), max_length=200, blank=True, default="")

    class Meta:
        db_table = "security_event"
        ordering = ["-at"]
        verbose_name = _("security event")
        verbose_name_plural = _("security log")
        indexes = [models.Index(fields=["user", "-at"], name="security_event_user")]


# --- Administration roles (ADR-0014) ------------------------------------------------------


class AdminRole(models.Model):
    """
    A role in kindly's administration: a Django group (which holds the
    permissions and the members) with a description. Predefined roles (with a
    key) belong to the release: every migrate brings them in line with
    accounts.roles, and they can neither be changed nor deleted, only copied
    (ADR-0150). Roles only ever grant administration rights, never access to
    health data.
    """

    group = models.OneToOneField("auth.Group", on_delete=models.CASCADE, primary_key=True, related_name="kindly_role")
    description = models.CharField(_("description"), max_length=300, blank=True, default="")
    predefined = models.BooleanField(default=False, editable=False)
    key = models.CharField(max_length=40, null=True, blank=True, unique=True, editable=False)

    class Meta:
        verbose_name = _("role")
        verbose_name_plural = _("roles")

    def __str__(self) -> str:
        return self.group.name


class ProfilePicture(models.Model):
    """An optional picture of the person (ADR-0032), without metadata
    (accounts/picture.py). Shown only to the person; in the export."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="picture")
    data = models.BinaryField()
    content_type = models.CharField(max_length=20)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_profile_picture"


class Practice(models.Model):
    """A practice or team of professional accounts (ADR-0057). Business data,
    in the accounts database. A person can share with every member at once;
    each member gets a share of their own, so the person always sees who."""

    name = models.CharField(_("name"), max_length=120)
    address = models.CharField(_("address"), max_length=200, blank=True, default="")
    phone = models.CharField(_("phone"), max_length=40, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_practice"


class PracticeMember(models.Model):
    practice = models.ForeignKey(Practice, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="practices")
    admin = models.BooleanField(default=False)
    accepted = models.BooleanField(default=False)  # an invited colleague joins by accepting
    invited_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_practice_member"
        constraints = [models.UniqueConstraint(fields=["practice", "user"], name="practice_member_once")]


def _invite_token() -> str:
    import secrets

    return secrets.token_urlsafe(24)


class InviteLink(models.Model):
    """An invitation by link (ADR-0073): whoever opens it may create an
    account, as often as ``max_uses`` allows and until it expires. For
    sending in a messenger, on paper or by mail; the personal invitation by
    email (accounts.invitations) stays for a known address."""

    PERSON, PROFESSIONAL = "person", "professional"
    KINDS = [(PERSON, _("Personal account")), (PROFESSIONAL, _("Professional account"))]

    token = models.CharField(max_length=40, unique=True, default=_invite_token, editable=False)
    label = models.CharField(_("name"), max_length=80, help_text=_("Only for the administration, e.g. “Beta round 1”."))
    account_type = models.CharField(_("kind of account"), max_length=20, choices=KINDS, default=PERSON)
    max_uses = models.PositiveSmallIntegerField(
        _("how many people"), default=1, validators=[MinValueValidator(1), MaxValueValidator(500)]
    )
    uses = models.PositiveSmallIntegerField(_("used"), default=0, editable=False)
    expires_at = models.DateTimeField(_("valid until"))
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, editable=False, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        verbose_name = _("invitation link")
        verbose_name_plural = _("invitation links")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.label

    def state(self, now=None) -> str:
        from django.utils import timezone

        now = now or timezone.now()
        if self.revoked_at:
            return "revoked"
        if self.uses >= self.max_uses:
            return "used_up"
        if self.expires_at <= now:
            return "expired"
        return "active"

    def usable(self, now=None) -> bool:
        return self.state(now) == "active"


class InviteLinkUse(models.Model):
    """Which account was created with which invitation link (ADR-0073)."""

    link = models.ForeignKey(InviteLink, on_delete=models.CASCADE, related_name="accounts")
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="invite_link_use")
    at = models.DateTimeField(auto_now_add=True)


class PersonGroup(models.Model):
    """A group of people (ADR-0145): personal and professional accounts the administration puts together, e.g. to
    give them a medical part of kindly (core.medical). Not a role: administration accounts have roles (ADR-0014)
    and are never members. The members' groups are copied under their pseudonym (core.GroupMembership), so the
    worker knows them too; ``accounts.groups`` keeps both in step."""

    name = models.CharField(_("name"), max_length=80, unique=True)
    description = models.CharField(_("description"), max_length=300, blank=True, default="")
    members = models.ManyToManyField("accounts.User", related_name="person_groups", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_person_group"
        ordering = ["name"]
        verbose_name = _("group of people")
        verbose_name_plural = _("groups of people")


class AuditEvent(models.Model):
    """The audit log (ADR-0148): what administration accounts did and looked at, and what was done from the
    command line. Append-only for the web process; each entry carries the hash of the one before (a chain), so a
    change or a gap shows. The actor is kept by id and address at the time, so the entry outlives the account.
    Removed after ``KINDLY_AUDIT_LOG_DAYS`` by the housekeeping job (owner role)."""

    at = models.DateTimeField(default=timezone.now, db_index=True)  # set before the digest is made
    actor_id = models.PositiveIntegerField(null=True, blank=True)
    actor = models.CharField(max_length=254, blank=True, default="")  # the address then, or "manage.py"
    action = models.CharField(max_length=60)  # "changed", "viewed", ...
    target = models.CharField(max_length=120, blank=True, default="")  # "user:12", "theme:ears", "maintenance"
    detail = models.CharField(max_length=300, blank=True, default="")  # what changed, in kindly's words
    ip = models.GenericIPAddressField(null=True, blank=True)  # shortened as in the security log
    previous = models.CharField(max_length=64, blank=True, default="")
    digest = models.CharField(max_length=64)

    class Meta:
        db_table = "audit_event"
        verbose_name = _("audit log entry")
        verbose_name_plural = _("audit log")
        indexes = [models.Index(fields=["target", "-at"], name="audit_event_target")]


# --- Additions to the administration (ADR-0151) --------------------------------------------------------------------


class Release(models.Model):
    """Which release runs since when: one row per version, written after every migrate (accounts.system)."""

    version = models.CharField(max_length=40, primary_key=True)
    first_seen = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "accounts_release"
        ordering = ["-first_seen"]


class BackupRun(models.Model):
    """A run of deploy/backup.sh, noted by it through ``manage.py record_backup``: when, whether it finished, how
    large. No content and no path: the backup itself never passes through the application."""

    at = models.DateTimeField(default=timezone.now, db_index=True)
    ok = models.BooleanField()
    size_bytes = models.BigIntegerField(null=True, blank=True)
    version = models.CharField(max_length=40, blank=True, default="")
    # "backup" (made on the host) or "offsite" (copied off it, by the timer that copies)
    kind = models.CharField(max_length=10, default="backup")

    class Meta:
        db_table = "accounts_backup_run"
        ordering = ["-at"]


class Deadline(models.Model):
    """Something that runs out and has to be renewed in time (ADR-0151): a client secret at a provider, the domain,
    a contract. Entered by the administration; the overview warns ``warn_days`` before. No personal data."""

    name = models.CharField(_("what"), max_length=120)
    due = models.DateField(_("runs out on"))
    note = models.CharField(_("what to do"), max_length=300, blank=True, default="")
    warn_days = models.PositiveSmallIntegerField(
        _("warn days before"), default=30, validators=[MinValueValidator(1), MaxValueValidator(365)]
    )

    class Meta:
        db_table = "accounts_deadline"
        ordering = ["due"]
        verbose_name = _("deadline")
        verbose_name_plural = _("deadlines")

    def __str__(self) -> str:
        return self.name


class DataRequest(models.Model):
    """A request of a person under the GDPR that did not come through kindly's own pages (ADR-0151): by mail, letter
    or phone. Kept as proof that and when it was dealt with (Art. 5 (2), Art. 12 (3) GDPR: one month)."""

    class Kind(models.TextChoices):
        ACCESS = "access", _("access (Art. 15)")
        RECTIFICATION = "rectification", _("rectification (Art. 16)")
        ERASURE = "erasure", _("erasure (Art. 17)")
        RESTRICTION = "restriction", _("restriction (Art. 18)")
        PORTABILITY = "portability", _("data portability (Art. 20)")
        OBJECTION = "objection", _("objection (Art. 21)")
        CONSENT = "consent", _("withdrawal of consent (Art. 7)")
        OTHER = "other", _("other")

    class Status(models.TextChoices):
        OPEN = "open", _("open")
        EXTENDED = "extended", _("extended (Art. 12 (3))")
        DONE = "done", _("done")
        REFUSED = "refused", _("refused, with reasons")

    kind = models.CharField(_("kind"), max_length=20, choices=Kind.choices)
    received = models.DateField(_("received on"))
    channel = models.CharField(
        _("how it came"), max_length=80, blank=True, default="", help_text=_("e.g. email, letter, phone")
    )
    # The account if there is one; otherwise how to recognise the person, without health data.
    user = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name=_("account")
    )
    requester = models.CharField(
        _("who asks"),
        max_length=200,
        blank=True,
        default="",
        help_text=_("only if there is no account: a name or an address to answer to"),
    )
    identity_checked = models.BooleanField(_("identity checked"), default=False)
    status = models.CharField(_("state"), max_length=10, choices=Status.choices, default=Status.OPEN)
    done_on = models.DateField(_("answered on"), null=True, blank=True)
    note = models.TextField(
        _("what was done"),
        max_length=2000,
        blank=True,
        default="",
        help_text=_("No health data: what was asked, what was done, the reasons for a refusal."),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_data_request"
        ordering = ["-received", "-pk"]
        verbose_name = _("request under the GDPR")
        verbose_name_plural = _("requests under the GDPR")

    def __str__(self) -> str:
        return f"{self.get_kind_display()} {self.received}"

    @property
    def due(self):
        """One month after receipt; three months if extended (Art. 12 (3) GDPR)."""
        from .privacy import add_months

        return add_months(self.received, 3 if self.status == self.Status.EXTENDED else 1)


class Breach(models.Model):
    """The register of personal data breaches (Art. 33 (5) GDPR, ADR-0151): every breach, also one that did not have
    to be reported, with its facts, effects and what was done. The authority has to be told within 72 hours of
    becoming aware of it, unless it is unlikely to result in a risk."""

    class Risk(models.TextChoices):
        UNLIKELY = "unlikely", _("risk unlikely: no report needed, the reasons are noted")
        RISK = "risk", _("risk: report to the authority within 72 hours")
        HIGH = "high", _("high risk: also tell the persons concerned without delay (Art. 34)")

    noticed_at = models.DateTimeField(_("became aware on"))
    what = models.TextField(_("what happened"), max_length=2000)
    data = models.CharField(_("which data"), max_length=300, blank=True, default="")
    affected = models.CharField(_("whom it concerns (how many)"), max_length=200, blank=True, default="")
    risk = models.CharField(_("risk"), max_length=10, choices=Risk.choices, default=Risk.RISK)
    reasons = models.TextField(_("reasons for the assessment"), max_length=2000, blank=True, default="")
    measures = models.TextField(_("measures taken"), max_length=2000, blank=True, default="")
    reported_at = models.DateTimeField(_("reported to the authority on"), null=True, blank=True)
    informed_at = models.DateTimeField(_("persons told on"), null=True, blank=True)
    closed = models.BooleanField(_("closed"), default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_breach"
        ordering = ["-noticed_at"]
        verbose_name = _("data breach")
        verbose_name_plural = _("data breaches")

    def __str__(self) -> str:
        return f"{self.noticed_at:%Y-%m-%d}"

    @property
    def report_by(self):
        from datetime import timedelta

        return self.noticed_at + timedelta(hours=72)


class AccountNote(models.Model):
    """A note of the administration on an account (ADR-0151), e.g. "called back the known number, identity checked,
    second factor removed": why something was done, where the audit log only says what. Never health data. Part of
    the person's export (Art. 15 GDPR); goes with the account."""

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="administration_notes")
    author_id = models.PositiveIntegerField(null=True, blank=True)
    author = models.CharField(max_length=254, blank=True, default="")  # the address then; outlives the account
    at = models.DateTimeField(default=timezone.now)
    text = models.CharField(max_length=500)

    class Meta:
        db_table = "accounts_account_note"
        ordering = ["-at"]
        verbose_name = _("note on an account")
        verbose_name_plural = _("notes on accounts")


class RoleExpiry(models.Model):
    """A role given only until a day (ADR-0151): after that day the membership is taken away by housekeeping
    (accounts.system.expire_roles), with an entry in the security and the audit log."""

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="+")
    group = models.ForeignKey("auth.Group", on_delete=models.CASCADE, related_name="+")
    until = models.DateField()

    class Meta:
        db_table = "accounts_role_expiry"
        constraints = [models.UniqueConstraint(fields=["user", "group"], name="role_expiry_once")]
