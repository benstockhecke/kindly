"""The professions of professional accounts and what each looks at first (ADR-0035; request, 2026-12-10. Synthetic."""

from types import SimpleNamespace

from accounts.models import PROFESSIONS
from contacts.views import ROLE_OF_PROFESSION
from sharing.profiles import PROFILES, profile_key


def test_every_profession_has_its_own_view_and_a_role_in_the_address_book():
    for key, _label in PROFESSIONS:
        assert key in PROFILES, key  # addiction counselling had none before
        assert key in ROLE_OF_PROFESSION, key


def test_the_new_professions():
    assert {"midwife", "diabetes", "peer"} <= {key for key, _label in PROFESSIONS}
    viewer = SimpleNamespace(is_professional=True, profession="diabetes")
    assert profile_key(SimpleNamespace(role="friend"), viewer) == "diabetes"
    assert PROFILES["diabetes"][1][0] == "kindly:glucose.mean" and PROFILES["diabetes"][2]  # glucose first, lab values
    assert "kindly:mind.urge_selfharm" not in PROFILES["peer"][1]  # peer support: no urges of self-harm on top
