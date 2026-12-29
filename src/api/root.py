"""
kindly's API (ADR-0162): the contract between the server and the app. Each app brings its own router
(``<app>/api.py``); this module only hangs them together (the top of the layers, ADR-0098).

* Sign-in: the session cookie of the same origin, nothing else; changing calls carry the CSRF value
  (``X-CSRFToken``). The middleware of the pages runs for every call (second factor, consent, role, person context).
* The contract: ``shared/openapi.json``, written by ``manage.py api_schema`` and compared by a test.
* No pages of its own: the interactive documentation stays off.
"""

from ninja import NinjaAPI
from ninja.security import django_auth

from analysis.api import router as analysis
from assistant.api import router as assistant
from careplan.api import router as careplan
from consumption.api import router as consumption
from contacts.api import router as contacts
from documents.api import router as documents
from energy.api import router as energy
from focus.api import router as focus
from glucose.api import router as glucose
from goals.api import router as goals
from headache.api import router as headache
from health.api import router as health
from home.api import router as home
from illness.api import router as illness
from meds.api import router as meds
from mind.api import router as mind
from modules.api import router as modules
from offline.api import router as offline
from planner.api import router as calendar
from questionnaires.api import router as questionnaires
from recovery.api import router as recovery
from reminders.api import router as reminders
from selfcare.api import router as selfcare
from sharing.api import router as sharing
from shifts.api import router as shifts
from sources.api import router as sources
from visit.api import router as visit
from women.api import router as women

api = NinjaAPI(title="kindly", version="1", auth=django_auth, docs_url=None, openapi_url=None, urls_namespace="api")
api.add_router("/analysis", analysis)
api.add_router("/assistant", assistant)
api.add_router("/careplan", careplan)
api.add_router("/consumption", consumption)
api.add_router("/contacts", contacts)
api.add_router("/documents", documents)
api.add_router("/energy", energy)
api.add_router("/focus", focus)
api.add_router("/glucose", glucose)
api.add_router("/goals", goals)
api.add_router("/headache", headache)
api.add_router("/illness", illness)
api.add_router("/health", health)
api.add_router("/home", home)
api.add_router("/calendar", calendar)
api.add_router("/meds", meds)
api.add_router("/mind", mind)
api.add_router("/questionnaires", questionnaires)
api.add_router("/recovery", recovery)
api.add_router("/reminders", reminders)
api.add_router("/selfcare", selfcare)
api.add_router("/modules", modules)
api.add_router("/offline", offline)
api.add_router("/sharing", sharing)
api.add_router("/sources", sources)
api.add_router("/shifts", shifts)
api.add_router("/visit", visit)
api.add_router("/women", women)
