# Synthetic glucose values for the persona "glucose" (Zielgruppen Z11), as a LibreView export would arrive: source
# data is written by the worker role only (RLS), so this runs in the worker after setup.py. Never real data.
# The worker has no access to the accounts database: the persona's subject id comes from the web side.
# Run in the development stack:
#   SID=$(docker compose exec -T web python manage.py shell -c "from accounts.models import User; print(User.objects.get(email='persona-glucose@example.com').subject_id)")
#   docker compose exec -T -e PERSONA_SUBJECT=$SID worker python manage.py shell < ci/personas/glucose_worker.py
import math
import os
import random
from datetime import timedelta

from django.utils import timezone

from core.rls import subject_context
from health.mapping import map_pending
from sources.models import RawRecord
from sources.sync import payload_hash

SUBJECT = os.environ.get("PERSONA_SUBJECT", "").strip()
if not SUBJECT:
    print("PERSONA_SUBJECT missing: see the comment at the top")
else:
    rng = random.Random("glucose")
    today = timezone.localdate()
    with subject_context(SUBJECT):
        for i in range(1, 31):
            day = (today - timedelta(days=i)).isoformat()
            values = [
                [f"{h:02d}:{m:02d}", round(110 + 35 * math.sin((h - 7) / 3) * (7 <= h < 22) + rng.randint(-15, 15))]
                for h in range(24)
                for m in (0, 15, 30, 45)
            ]
            payload = {"day": day, "unit": "mg/dL", "values": values}
            # as the sync does: a record is updated, never deleted (the worker may not delete, RLS)
            rec = RawRecord.objects.filter(
                subject_id=SUBJECT, source="libreview", data_type="glucose", source_key=day
            ).first()
            if rec is None:
                rec = RawRecord.objects.create(
                    subject_id=SUBJECT,
                    source="libreview",
                    external_account_id="SYN-0001",
                    data_type="glucose",
                    source_key=day,
                    payload=payload,
                    payload_sha256=payload_hash(payload),
                    first_seen_at=timezone.now(),
                    last_seen_at=timezone.now(),
                )
            elif rec.payload_sha256 != payload_hash(payload):
                rec.payload, rec.payload_sha256, rec.last_seen_at = payload, payload_hash(payload), timezone.now()
                rec.save(update_fields=["payload", "payload_sha256", "last_seen_at"])
            map_pending(RawRecord.objects.filter(pk=rec.pk))
    print("glucose days", 30)
