# A synthetic account with four months of values and many building blocks for the accessibility check (ADR-0071).
import random
from datetime import datetime, time, timedelta
from types import SimpleNamespace

from allauth.account.models import EmailAddress
from django.utils import timezone

from accounts.models import User
from core.rls import ensure_subject, subject_context
from health.own import save
from modules.service import apply

PW = "Synthetic-CI-2026!"
u = User.objects.filter(email="ci-a11y@example.com").first() or User.objects.create_user(
    email="ci-a11y@example.com", password=PW
)
u.set_password(PW)
u.first_name = "Sam"
u.view_mode = "full"
u.modules_chosen = True
u.welcomed = True
from accounts.legal import CONSENT_VERSION  # the consent step has its own tests (ADR-0103)

u.health_consent_version = CONSENT_VERSION
u.save()
EmailAddress.objects.update_or_create(user=u, email=u.email, defaults={"verified": True, "primary": True})
ensure_subject(u.subject_id)
# every building block, so the crawler reaches every page (B21)
from core.modules import MODULES

apply(u, set(MODULES))
random.seed(2)
today = timezone.localdate()
req = SimpleNamespace(user=u)
with subject_context(u.subject_id):
    from health.models import Observation

    seeded = Observation.objects.filter(subject_id=u.subject_id).exists()  # running it again must not double the values
    for i in range(1, 120) if not seeded else ():
        d = today - timedelta(days=i)
        m = datetime.combine(d, time(8))
        short = 0.6 if i < 8 else 0
        save(req, "sleep", {"loinc:93832-4": round(6.6 + random.random() - short, 2)}, m, warn=False)
        save(
            req,
            "vitals",
            {
                "loinc:40443-4": 55 + random.randint(-2, 2) + (3 if i < 8 else 0),
                "kindly:hrv.night_rmssd": 38 + random.randint(-4, 4),
            },
            m,
            warn=False,
        )
        save(req, "activity", {"loinc:41950-7": 7000 + random.randint(-2000, 3000)}, m, warn=False)
    if not seeded:
        save(req, "activity", {"loinc:41950-7": 83}, datetime.combine(today, time(11, 50)), warn=False)
    # for the design check (ci/design): an official name, a filled emergency card and questionnaire, a diary entry
    from core import notes
    from questionnaires.service import history, submit
    from visit.models import EmergencyCard

    u.official_name = "Sam Synthetic"
    u.save()
    if not EmergencyCard.objects.filter(subject_id=u.subject_id).exists():
        EmergencyCard.objects.create(
            subject_id=u.subject_id,
            box=notes.encrypt(
                {
                    "blood_group": "A+",
                    "allergies": "Synthetic pollen",
                    "conditions": "Synthetic condition",
                    "implants": "",
                    "donor": "yes",
                    "other": "",
                },
                subject_id=u.subject_id,
                ref=f"emergency-{u.subject_id}",
            ),
        )
    if not history(u.subject_id, "phq9", limit=1):
        submit(u.subject_id, "phq9", {str(i): 1 for i in range(1, 10)})
print("ok")

# For the design check of the administration (ci/design/check.py, ADR-0152): an owner and an account with the role
# "Rückmeldungen" (at most five entries: one row on the phone), both with a synthetic TOTP secret.
from allauth.mfa.models import Authenticator
from allauth.mfa.totp.internal.auth import TOTP
from django.contrib.auth.models import Group

from accounts.roles import PREDEFINED_ROLES

ADMIN_SECRET = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"  # synthetic, only for the throwaway CI stack
for email, owner, roles in (
    ("ci-admin@example.com", True, []),
    ("ci-reports@example.com", False, [PREDEFINED_ROLES["reports"][0]]),
):
    a = User.objects.filter(email=email).first() or User.objects.create_user(email=email, password=PW, is_staff=True)
    a.set_password(PW)
    a.is_staff = True
    a.is_superuser = owner
    a.save()
    a.groups.set(Group.objects.filter(name__in=roles))
    EmailAddress.objects.update_or_create(user=a, email=email, defaults={"verified": True, "primary": True})
    if not Authenticator.objects.filter(user=a, type=Authenticator.Type.TOTP).exists():
        TOTP.activate(a, ADMIN_SECRET)

# For the design check of the professional view (ci/design/check.py, ADR-0157): an approved doctor with a second
# factor and eight synthetic people who share vital signs, body and sleep with them.
from sharing.models import Share

doc = User.objects.filter(email="ci-doc@example.com").first() or User.objects.create_user(
    email="ci-doc@example.com", password=PW, account_type="professional"
)
doc.set_password(PW)
doc.profession = "doctor"
doc.review = "approved"
doc.first_name = "Dr. Synthetic"
doc.welcomed = True
doc.modules_chosen = True
doc.address_asked = True
doc.health_consent_version = CONSENT_VERSION
doc.save()
EmailAddress.objects.update_or_create(user=doc, email=doc.email, defaults={"verified": True, "primary": True})
if not Authenticator.objects.filter(user=doc, type=Authenticator.Type.TOTP).exists():
    TOTP.activate(doc, ADMIN_SECRET)
ensure_subject(doc.subject_id)
for n in range(8):
    email = f"ci-person{n}@example.com"
    p = User.objects.filter(email=email).first() or User.objects.create_user(email=email, password=PW)
    p.official_name = f"Synthetic Person {n + 1}"
    p.welcomed = True
    p.modules_chosen = True
    p.health_consent_version = CONSENT_VERSION
    p.save()
    ensure_subject(p.subject_id)
    with subject_context(p.subject_id):
        from health.models import Observation

        if not Observation.objects.filter(subject_id=p.subject_id).exists():
            r = SimpleNamespace(user=p)
            for i in range(0 if n != 3 else 10, 40):  # person 4 sent nothing for ten days
                d = today - timedelta(days=i)
                m = datetime.combine(d, time(8))
                save(
                    r,
                    "vitals",
                    {
                        "loinc:8480-6": 125 + random.randint(-8, 8),
                        "loinc:8462-4": 80 + random.randint(-5, 5),
                        "loinc:40443-4": 60 + random.randint(-4, 4),
                    },
                    m,
                    warn=False,
                )
                save(r, "sleep", {"loinc:93832-4": round(6.5 + random.random(), 2)}, m, warn=False)
                if i % 7 == 0:
                    save(r, "body", {"loinc:29463-7": round(78 + random.random() * 2, 1)}, m, warn=False)
        if not Share.objects.filter(subject_id=p.subject_id, grantee_id=doc.subject_id).exists():
            Share.objects.create(
                subject_id=p.subject_id,
                grantee_id=doc.subject_id,
                grantee_hmac="0" * 64,
                label="Synthetic",
                role="doctor",
                domains=["vitals", "body", "sleep"],
                items=["values", "history", "normal", "table"],
                consent_version="share-consent/1",
            )
print("professional ok")
