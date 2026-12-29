"""
Practices and teams (ADR-0057). A professional creates a practice and
invites colleagues with an approved professional account; they join by
accepting. A person who shares with one member can share with the whole
team in one step: kindly creates one share per member with the same
settings, so the person sees every name and can end each share alone.
Colleagues who join later are offered to the person, never added on their
own.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _

from .models import Practice, PracticeMember, User


def colleagues(user) -> list:
    """Approved, active members of the practices ``user`` belongs to (accepted)."""
    practices = PracticeMember.objects.filter(user=user, accepted=True).values_list("practice_id", flat=True)
    return list(
        User.objects.filter(
            practices__practice_id__in=list(practices),
            practices__accepted=True,
            account_type="professional",
            review="approved",
            is_active=True,
        )
        .exclude(pk=user.pk)
        .distinct()
    )


def practice_of(user):
    member = PracticeMember.objects.filter(user=user, accepted=True).select_related("practice").first()
    return member.practice if member else None


@login_required
def manage(request):
    user = request.user
    if not user.is_professional:
        raise Http404
    if request.method == "POST":
        action = request.POST.get("action")
        member = PracticeMember.objects.filter(user=user).select_related("practice").first()
        if action == "create" and member is None:
            name = (request.POST.get("name") or "").strip()[:120]
            if name:
                practice = Practice.objects.create(
                    name=name,
                    address=(request.POST.get("address") or "")[:200],
                    phone=(request.POST.get("phone") or "")[:40],
                )
                PracticeMember.objects.create(practice=practice, user=user, admin=True, accepted=True)
                messages.success(request, _("Your practice is set up. Invite your colleagues."))
        elif action == "invite" and member and member.admin and member.accepted:
            email = (request.POST.get("email") or "").strip().lower()
            colleague = User.objects.filter(
                email__iexact=email, account_type="professional", review="approved", is_active=True
            ).first()
            if colleague is None or colleague == user:
                messages.error(request, _("There is no approved professional account with this address."))
            elif PracticeMember.objects.filter(user=colleague).exists():
                messages.error(request, _("This colleague already belongs to a practice or has an invitation."))
            else:
                PracticeMember.objects.create(practice=member.practice, user=colleague)
                messages.success(request, _("Invited. The colleague sees the invitation in their profile."))
        elif action == "accept" and member and not member.accepted:
            member.accepted = True
            member.save(update_fields=["accepted"])
            messages.success(request, _("You belong to %(name)s now.") % {"name": member.practice.name})
        elif action in ("decline", "leave") and member:
            practice = member.practice
            member.delete()
            if not practice.members.exists():
                practice.delete()
            messages.success(request, _("Done."))
        elif action == "remove" and member and member.admin:
            PracticeMember.objects.filter(practice=member.practice, pk=request.POST.get("id")).exclude(
                user=user
            ).delete()
        return redirect("practice")
    member = PracticeMember.objects.filter(user=user).select_related("practice").first()
    return render(
        request,
        "accounts/practice.html",
        {
            "member": member,
            "members": member.practice.members.select_related("user").order_by("user__first_name") if member else [],
        },
    )
