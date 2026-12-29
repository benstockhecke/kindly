"""
"Operation" in the administration (ADR-0146): the maintenance mode and the announcements.

request, 2026-12-10: a maintenance mode that stays independent when on, so that the core product can be updated
without the notice disappearing; and a window for announcements, e.g. a maintenance ahead.
"""

from __future__ import annotations

from datetime import timedelta

from allauth.account.decorators import reauthentication_required
from django.contrib import messages
from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_noop, ngettext
from django.views.decorators.http import require_POST

from core.administration import administration, confirm_step, confirmed

from . import maintenance
from .forms import AnnouncementForm, MaintenanceForm
from .models import Announcement

VIEW = "notices.view_announcement"
SWITCH = "notices.switch_maintenance"
HISTORY = {
    "maintenance on": gettext_noop("maintenance mode switched on"),
    "maintenance off": gettext_noop("maintenance mode switched off"),
    "maintenance text": gettext_noop("text of the maintenance page changed"),
    "created": gettext_noop("announcement created"),
    "changed": gettext_noop("announcement changed"),
    "ended": gettext_noop("announcement ended"),
    "deleted": gettext_noop("announcement deleted"),
}


def _log(user, message: str, obj=None, flag=CHANGE) -> None:
    from django.contrib.contenttypes.models import ContentType

    LogEntry.objects.create(
        user_id=user.pk,
        content_type=ContentType.objects.get_for_model(Announcement),
        object_id=str(obj.pk) if obj else "",
        object_repr=f"announcement:{obj.title}"[:200] if obj else "maintenance",
        action_flag=flag,
        change_message=message,
    )


def _set_pass(response, value: str, request):
    response.set_cookie(
        maintenance.COOKIE, value, max_age=3 * 24 * 3600, secure=request.is_secure(), httponly=True, samesite="Lax"
    )
    return response


@administration(VIEW)
def operations(request):
    now = timezone.now()
    found = list(Announcement.objects.prefetch_related("groups"))
    state = maintenance.status()
    initial = {"message": state["message"], "until": state["until"]} if state else {}
    history = [
        (e, _(HISTORY.get(e.change_message, e.change_message)))
        for e in LogEntry.objects.filter(content_type__app_label="notices")
        .select_related("user")
        .order_by("-action_time")[:20]
    ]
    return render(
        request,
        "administration/operations.html",
        {
            "maintenance": state,
            "form": MaintenanceForm(initial=initial),
            "may_switch": request.user.has_perm(SWITCH),
            "pass_url": request.build_absolute_uri(maintenance.pass_path()) if state else "",
            "has_pass": state is not None and request.COOKIES.get(maintenance.COOKIE) == state["token"],
            "running": [a for a in found if a.state(now) == "running"],
            "planned": sorted((a for a in found if a.state(now) == "planned"), key=lambda a: a.starts_at),
            "over": [a for a in found if a.state(now) == "over"][:10],
            "history": history,
        },
    )


@administration(VIEW)
@require_POST
@reauthentication_required
def maintenance_change(request):
    if not request.user.has_perm(SWITCH):
        raise PermissionDenied
    action = request.POST.get("action")
    back = redirect("administration:operations")
    if action in ("on", "text"):
        form = MaintenanceForm(request.POST)
        if not form.is_valid():
            messages.error(request, _("Please check the text and the time."))
            return back
        was_on = maintenance.is_on()
        word = _("MAINTENANCE")
        if not was_on and not confirmed(request, word):
            from django.contrib.auth import get_user_model

            n = get_user_model().objects.filter(is_active=True, is_staff=False, is_superuser=False).count()
            return confirm_step(
                request,
                title=_("Switch the maintenance mode on"),
                word=word,
                back=reverse("administration:operations"),
                button=_("Switch the maintenance mode on"),
                what=_(
                    "Everybody except the administration sees the maintenance page instead of the "
                    "site, until it is switched off here."
                ),
                whom=ngettext("All %(n)d account and every visitor.", "All %(n)d accounts and every visitor.", n)
                % {"n": n},
            )
        try:
            value = maintenance.switch_on(
                form.cleaned_data["message"], form.cleaned_data["until"], by=request.user.email
            )
        except OSError:
            messages.error(
                request, _("The maintenance folder cannot be written; see docs/betrieb.md, maintenance mode.")
            )
            return back
        _log(request.user, "maintenance text" if was_on else "maintenance on")
        messages.success(
            request,
            _("Saved.")
            if was_on
            else _("The maintenance mode is on: everybody sees the maintenance page. This browser keeps access."),
        )
        return _set_pass(back, value, request)
    if action == "pass" and maintenance.is_on():
        messages.success(request, _("This browser has access during the maintenance now."))
        return _set_pass(back, maintenance.token(), request)
    if action == "off" and maintenance.is_on():
        maintenance.switch_off()
        _log(request.user, "maintenance off")
        messages.success(request, _("The maintenance mode is off: everybody can use the site again."))
        back.delete_cookie(maintenance.COOKIE)
    return back


@administration(VIEW)
def announcement_edit(request, pk=None):
    found = get_object_or_404(Announcement, pk=pk) if pk else None
    if not request.user.has_perm("notices.change_announcement" if found else "notices.add_announcement"):
        raise PermissionDenied
    initial = {}
    if found is None and request.GET.get("template") == "maintenance":
        initial = {
            "kind": Announcement.MAINTENANCE,
            "title": _("Maintenance ahead"),
            "public": True,
            "text": _(
                "On [day] from [time] to [time], %(brand)s is not available because of maintenance. Your data is safe."
            )
            % {"brand": _brand()},
        }
    form = AnnouncementForm(request.POST or None, instance=found, initial=initial)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        if found is not None and form.cleaned_data.get("again"):
            saved.dismissals.all().delete()
        _log(request.user, "changed" if found else "created", saved, CHANGE if found else ADDITION)
        messages.success(request, _("Saved."))
        return redirect("administration:operations")
    return render(request, "administration/announcement.html", {"form": form, "announcement": found})


@administration(VIEW)
@require_POST
def announcement_action(request, pk):
    found = get_object_or_404(Announcement, pk=pk)
    action = request.POST.get("action")
    if action == "end" and request.user.has_perm("notices.change_announcement"):
        now = timezone.now()
        if found.starts_at >= now:
            found.starts_at = now - timedelta(minutes=1)
        found.ends_at = now
        found.save(update_fields=["starts_at", "ends_at", "changed_at"])
        _log(request.user, "ended", found)
        messages.success(request, _("Ended: nobody sees it any more."))
    elif action == "delete" and request.user.has_perm("notices.delete_announcement"):
        _log(request.user, "deleted", found, DELETION)
        found.delete()
        messages.success(request, _("Deleted."))
    else:
        raise PermissionDenied
    return redirect("administration:operations")


def _brand() -> str:
    from django.conf import settings

    return getattr(settings, "KINDLY_BRAND_NAME", "kindly")
