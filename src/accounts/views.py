from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from core.reauth import reauthentication_required

from . import audit, picture
from .data import delete_account
from .models import PROFESSIONS, ProfilePicture, SecurityEvent, User

PROFILE_FORM_FIELDS = ("womens_health", "birth_year", "body_formula")


class PersonalSettingsForm(forms.ModelForm):
    """Profile (ADR-0032, ADR-0040): how kindly addresses the person, an
    optional picture, the language; for personal accounts also the full
    name for shares and what the body calculations need (height, year of
    birth, equations for men or women)."""

    first_name = forms.CharField(
        label=_("What should %(brand)s call you?"),
        required=False,
        max_length=60,
        help_text=_("Your first name or a nickname. Used to greet you."),
    )
    picture = forms.FileField(
        label=_("Profile picture"),
        required=False,
        help_text=_("JPEG, PNG or WebP, at most 2 MB."),
    )
    remove_picture = forms.BooleanField(label=_("Remove the profile picture"), required=False)
    language = forms.ChoiceField(label=_("Language"), choices=settings.LANGUAGES)
    time_zone = forms.ChoiceField(
        label=_("Time zone"),
        required=False,
        help_text=_("Where you are: reminders and what counts as today follow it."),
    )

    official_name = forms.CharField(
        label=_("Your full name"),
        required=False,
        max_length=120,
        help_text=_(
            "First and last name as on your health insurance card. Whoever you share "
            "data with sees it, so that they know whose data it is. Needed at the "
            "latest when you share."
        ),
    )
    height = forms.DecimalField(
        label=_("Height (cm)"),
        required=False,
        min_value=50,
        max_value=250,
        decimal_places=1,
        localize=True,
        help_text=_(
            "For the waist-to-height ratio and the Navy formula. Stored with your health data, like a measurement."
        ),
    )
    birth_year = forms.IntegerField(
        label=_("Year of birth"),
        required=False,
        min_value=1900,
        help_text=_("For the caliper equation, which takes the age into account."),
    )
    # Kept under the pseudonym in the data database (ADR-0116), so fields of the form, not of the account.
    womens_health = forms.BooleanField(
        label=_("Show the area “women's health”"),
        required=False,
        help_text=_("Cycle, pregnancy and menopause."),
    )
    body_formula = forms.ChoiceField(
        label=_("Equations for body fat"),
        required=False,
        choices=[("", _("none chosen")), ("male", _("for men")), ("female", _("for women"))],
        help_text=_(
            "The Navy formula and the caliper equation exist in a version for men and one for women. %(brand)s "
            "stores only this choice, no sex."
        ),
    )

    class Meta:
        model = User
        fields = [
            "first_name",
            "official_name",
            "language",
            "address",
            "view_mode",
            "womens_health",
            "birth_year",
            "body_formula",
        ]
        widgets = {"view_mode": forms.RadioSelect, "address": forms.RadioSelect}
        labels = {"view_mode": _("View"), "address": _("Form of address")}
        help_texts = {
            "address": _("How %(brand)s addresses you in every text and email (in German: du or Sie)."),
            "view_mode": _(
                "Simple: what most people need, in a calm order. Detailed: every tool, such as analyses "
                "and arranging the start page. You can switch at any time in the profile menu."
            ),
        }

    BODY = ("height", "birth_year", "body_formula")

    def clean_view_mode(self):
        return self.cleaned_data.get("view_mode") or self.instance.view_mode

    def clean_address(self):
        return self.cleaned_data.get("address") or self.instance.address

    def __init__(self, *args, height=None, zone=None, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        from core.profile import zones

        self.fields["time_zone"].choices = [(z, z.replace("_", " ")) for z in zones()]
        self.fields["time_zone"].initial = zone
        for name in PROFILE_FORM_FIELDS:
            self.fields[name].initial = getattr(self.instance, name)
        self.fields["birth_year"].max_value = timezone.localdate().year
        self.fields["birth_year"].widget.attrs["max"] = timezone.localdate().year
        self.fields["height"].initial = height
        if self.instance.accompanies or self.instance.is_staff or self.instance.is_superuser:
            for name in ("official_name", "view_mode", "womens_health", *self.BODY):  # no own health data
                self.fields.pop(name, None)
        if self.instance.is_staff or self.instance.is_superuser:
            # an administration account has no reminders and nobody it shares with (ADR-0152, AP7.2)
            for name in ("picture", "remove_picture", "time_zone"):
                self.fields.pop(name, None)
            self.fields["first_name"].help_text = _("Shown in the head of the administration.")
        if "view_mode" in self.fields:  # a form without the choice keeps the view
            self.fields["view_mode"].required = False
        if "address" in self.fields:  # likewise the form of address
            self.fields["address"].required = False
        if not ProfilePicture.objects.filter(user=self.instance).exists():
            self.fields.pop("remove_picture", None)  # nothing to remove
        if self.instance.is_professional:  # ADR-0033: shown to the people who share with them
            self.fields["first_name"].label = _("Your name as people should see it")
            self.fields["first_name"].help_text = _(
                "For example “Dr. Anna Weber”. The people who share with you see it."
            )
            self.fields["profession"] = forms.ChoiceField(
                label=_("Your profession"), choices=PROFESSIONS, initial=self.instance.profession
            )
            self.fields["organisation"] = forms.CharField(
                label=_("Practice or institution"), max_length=120, required=False, initial=self.instance.organisation
            )
            # ADR-0043: business details, found by people for their address book
            self.fields["practice_phone"] = forms.CharField(
                label=_("Phone (practice)"), max_length=40, required=False, initial=self.instance.practice_phone
            )
            self.fields["practice_email"] = forms.EmailField(
                label=_("Email address for patients"), required=False, initial=self.instance.practice_email
            )
            self.fields["practice_address"] = forms.CharField(
                label=_("Address of the practice"),
                max_length=200,
                required=False,
                initial=self.instance.practice_address,
            )
            self.fields["listed"] = forms.BooleanField(
                label=_("People can find me in %(brand)s"),
                required=False,
                initial=self.instance.listed,
                help_text=_(
                    "Your name, profession, practice and these details appear when people search for you "
                    "to add you to their address book. If they add you, they are told when you change these "
                    "details. Without it, people can still enter you by hand."
                ),
            )

    def body_fields(self):
        return [self[name] for name in self.BODY if name in self.fields]

    def main_fields(self):
        return [self[name] for name in self.fields if name not in self.BODY]

    def save(self, commit=True):
        user = super().save(commit=False)
        for name in PROFILE_FORM_FIELDS:
            if name in self.fields:
                value = self.cleaned_data.get(name)
                setattr(user, name, value if name != "body_formula" else (value or ""))
        if "address" in self.changed_data:
            user.address_asked = True  # chosen (ADR-0111)
        if user.is_professional:
            user.profession = self.cleaned_data.get("profession", user.profession)
            user.organisation = self.cleaned_data.get("organisation", user.organisation)
            for name in ("practice_phone", "practice_email", "practice_address", "listed"):
                if name in self.cleaned_data:
                    setattr(user, name, self.cleaned_data[name])
        if commit:
            user.save()
        return user

    def clean_picture(self):
        upload = self.cleaned_data.get("picture")
        if not upload:
            return None
        if upload.size > picture.MAX_BYTES:
            raise forms.ValidationError(_("The picture is larger than 2 MB."))
        try:
            return picture.clean(upload.read())
        except picture.PictureError:
            raise forms.ValidationError(_("Please choose a JPEG, PNG or WebP picture.")) from None


def _height(user):
    """The person's latest height (any source), from the data database."""
    if user.accompanies or user.is_staff or user.is_superuser:
        return None
    from core.rls import ensure_subject
    from health.own import latest_height

    ensure_subject(user.subject_id)
    return latest_height(user.subject_id)


@login_required
def personal_settings(request):
    from core import profile

    height = _height(request.user)
    zone = profile.zone_name(request.user.subject_id)
    form = PersonalSettingsForm(
        request.POST or None, request.FILES or None, instance=request.user, height=height, zone=zone
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        if form.cleaned_data.get("time_zone") and form.cleaned_data["time_zone"] != zone:
            from core.rls import ensure_subject, subject_context

            ensure_subject(request.user.subject_id)
            with subject_context(request.user.subject_id):
                profile.set_zone(request.user.subject_id, form.cleaned_data["time_zone"])
        new_height = form.cleaned_data.get("height")
        if new_height is not None and (height is None or abs(float(new_height) - height) >= 0.05):
            from datetime import datetime

            from health import own
            from health.manual import HEIGHT

            # a measurement like any other, so that its history stays
            own.save(
                request,
                "body",
                {HEIGHT: float(new_height)},
                datetime.combine(timezone.localdate(), timezone.localtime().time().replace(second=0, microsecond=0)),
                warn=False,
            )
        if form.cleaned_data.get("remove_picture"):
            ProfilePicture.objects.filter(user=request.user).delete()
        elif form.cleaned_data.get("picture"):
            data, content_type = form.cleaned_data["picture"]
            ProfilePicture.objects.update_or_create(
                user=request.user, defaults={"data": data, "content_type": content_type}
            )
        messages.success(request, _("Your settings have been saved."))
        return redirect("personal_settings")
    from allauth.mfa.utils import is_mfa_enabled

    from . import profiles
    from .middleware import SECOND_FACTOR_TYPES

    login = profiles.login_of(request.user)
    # E9 (ADR-0158): a caring relative is advised to, not made to
    advise_mfa = request.user.is_relative and not is_mfa_enabled(login, types=SECOND_FACTOR_TYPES)
    return render(request, "accounts/personal_settings.html", {"form": form, "advise_mfa": advise_mfa})


@login_required
@require_POST
def view_mode(request):
    """Switch between the simple and the detailed view (ADR-0047)."""
    if request.POST.get("mode") in ("simple", "full"):
        request.user.view_mode = request.POST["mode"]
        request.user.save(update_fields=["view_mode"])
    target = request.POST.get("next") or "/"
    return redirect(target if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}) else "/")


@login_required
def profile_picture(request):
    """The person's own picture; nobody else's (there is no id in the URL)."""
    found = ProfilePicture.objects.filter(user=request.user).first()
    if found is None:
        raise Http404
    response = HttpResponse(bytes(found.data), content_type=found.content_type)
    response["Cache-Control"] = "private, max-age=86400"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response


@login_required
def this_device(request):
    """ADR-0184: the device in use as a trusted one, which stays signed in for days (2026-12-14, the app on a
    phone), or the reason why not."""
    from allauth.account.internal.flows.reauthentication import raise_if_reauthentication_required

    from . import policy, sessions

    account = getattr(request, "login_user", None) or request.user
    back = request.POST.get("next") or request.GET.get("next") or ""
    back = back if url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}) else ""
    if request.method == "POST":
        if request.POST.get("action") in ("later", "never"):  # the question after signing in, answered no
            response = redirect(back or "home")
            if request.POST.get("action") == "never":
                response.set_cookie(
                    sessions.NOT_ASKED, "1", max_age=400 * 86400, secure=True, httponly=True, samesite="Lax"
                )
            return response
        if not sessions.signed_in_just_now(request.session):  # right after signing in nothing more; later once more
            raise_if_reauthentication_required(request, app="account")
        if request.POST.get("action") == "untrust" and sessions.trusted_until(request) is not None:
            sessions.untrust(request)
            messages.info(request, _("This device is no longer trusted. Please sign in again."))
            return redirect("account_login")
        if request.POST.get("action") == "trust":
            if sessions.trust(request):
                messages.success(request, _("This device is trusted now."))
                if back:
                    return redirect(back)
            else:
                messages.error(
                    request, _("This device cannot be trusted. Please sign in again with your second factor.")
                )
        return redirect("this_device")
    until = sessions.trusted_until(request)
    days = policy.current().trusted_device_days
    if until is not None:
        state = "trusted"
    elif days <= 0:
        state = "off"
    elif account.is_staff or account.is_superuser or getattr(account, "is_professional", False) or account.accompanies:
        state = "role"
    elif not sessions.may_trust(account):
        state = "factor"
    elif not sessions.signed_in_with_second_factor(request.session):
        state = "sign_in"
    else:
        state = "offer"
    return render(
        request,
        "accounts/this_device.html",
        {
            "state": state,
            "days": days,
            "until": timezone.datetime.fromtimestamp(until, tz=timezone.get_current_timezone()) if until else None,
            "asked": bool(request.GET.get("asked")) and state == "offer",
            "next": back,
        },
    )


@login_required
def security_log(request):
    """The account's own security log (ADR-0013): sign-ins, changes, ..."""
    events = SecurityEvent.objects.filter(user=request.user).select_related("actor")[:100]
    return render(request, "accounts/security_log.html", {"events": events})


# --- Own data: export and account deletion ---------------------------------
# Both require a fresh login (allauth reauthentication).


@login_required
@reauthentication_required
def export_data(request):
    """Asking for the export, then downloading it (ADR-0113): the worker
    builds it, the page shows its state."""
    from core.rls import subject_context

    from .data import account_part
    from .exporting import latest, request_export

    with subject_context(request.user.subject_id):
        if request.method == "POST":
            audit.record(request, "export")
            request_export(request.user, account_part(request.user))
            return redirect("export_data")
        current = latest(request.user.subject_id)
    return render(request, "accounts/export_data.html", {"export": current})


@login_required
@reauthentication_required
def export_download(request, uid):
    from django.http import Http404, StreamingHttpResponse

    from core.models import ExportFile
    from core.rls import subject_context

    from .exporting import plain_chunks

    with subject_context(request.user.subject_id):
        found = ExportFile.objects.filter(
            subject_id=request.user.subject_id, uid=uid, status=ExportFile.DONE, expires_at__gt=timezone.now()
        ).first()
    if found is None:
        raise Http404
    response = StreamingHttpResponse(plain_chunks(found), content_type="application/zip")
    name = f"kindly-export-{timezone.localdate(found.finished_at).isoformat()}.zip"
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    response["Content-Length"] = str(found.size)
    response["Cache-Control"] = "no-store"
    return response


class DeleteAccountForm(forms.Form):
    email = forms.EmailField(label=_("Your email address, to confirm"))
    confirm = forms.BooleanField(label=_("I understand that my account and all my data will be deleted permanently."))

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_email(self):
        email = self.cleaned_data["email"]
        if email.strip().lower() != self.user.mail_to.lower():  # a profile: the address of its sign-in (ADR-0154)
            raise forms.ValidationError(_("This is not the email address of your account."))
        return email


@login_required
@reauthentication_required
def delete_own_account(request):
    user = request.user
    if user.is_superuser:
        # Prevents locking everyone out by deleting the last administrator.
        messages.error(request, _("Administrator accounts can only be deleted by another administrator."))
        return redirect("personal_settings")
    form = DeleteAccountForm(request.POST or None, user=user)
    if request.method == "POST" and form.is_valid() and user.is_profile:
        # only this role and its data; the sign-in and the other role stay (ADR-0154)
        from . import profiles

        audit.record(request, "deletion_requested", user.login, detail=user.account_type)
        request.session.pop(profiles.SESSION, None)
        request.session.pop("acting_for", None)
        delete_account(user)
        messages.success(request, _("This role and all its data have been deleted. Your sign-in stays."))
        return redirect("home")
    if request.method == "POST" and form.is_valid():
        audit.record(request, "deletion_requested", user)
        logout(request)
        delete_account(user)
        messages.success(request, _("Your account and all your data have been deleted."))
        return redirect("account_login")
    return render(
        request,
        "accounts/delete_account.html",
        {"form": form, "only_role": user.is_profile, "other_roles": not user.is_profile and user.profiles.exists()},
    )


class AddressForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from .address import field

        self.fields["address"] = field()


@login_required
def address_choice(request):
    """Asked once of professionals who signed up before the choice existed (decision 5.2, ADR-0111)."""
    form = AddressForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        request.user.address, request.user.address_asked = form.cleaned_data["address"], True
        request.user.save(update_fields=["address", "address_asked"])
        return redirect("home")
    return render(request, "accounts/address.html", {"form": form, "focus_mode": True})


# --- Notification settings (ADR-0149) ---------------------------------------------------------------------------


class NotificationForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["message_mail", "reminder_mail"]
        widgets = {"message_mail": forms.RadioSelect}
        help_texts = {
            "reminder_mail": _(
                "Off: no reminder comes by email, whatever each reminder says. They stay on the page “Today”."
            )
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.is_professional:
            del self.fields["reminder_mail"]


@login_required
def notification_settings(request):
    if request.user.is_staff or request.user.is_superuser:
        return redirect("personal_settings")
    form = NotificationForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Saved."))
        return redirect("notification_settings")
    return render(request, "accounts/notifications.html", {"form": form})


# --- Two roles behind one sign-in (ADR-0154) ---------------------------------------------------------------------


@login_required
def switch_role(request):
    """Choose the role this session works in: one's own area or the area of a caring relative."""
    from . import profiles

    login = profiles.login_of(request.user)
    roles = profiles.roles(login)
    if request.method == "POST":
        target = next((r for r in roles if str(r.pk) == request.POST.get("role", "")), None)
        if target is not None and profiles.switch(request, target):
            return redirect("home")
    if len(roles) < 2:
        return redirect("home")
    return render(
        request,
        "accounts/switch_role.html",
        {"roles": [{"user": r, "current": r.pk == request.user.pk} for r in roles]},
    )
