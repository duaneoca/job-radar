"""Steering company research: an ambiguous name ("Interface") once produced a
write-up of the wrong business, and regenerating repeated it."""

from uuid import UUID

import pytest

from app import generation_jobs, models
from app.routers import generate as g

from .conftest import TEST_USER_ID
from .test_assistant_rules import _job, _key, _rid, app_h  # noqa: F401 — fixture
from .test_oauth import _fresh_ratelimit, api, web  # noqa: F401 — fixtures
from .test_writing_skills import _scrape, _seed

HINT = "the company is interface.ai (conversational AI for banks), not Interface flooring"


class FakeTavily:
    """Records searches; `site` is what a domain-restricted search returns."""

    def __init__(self, site=("from the site",)):
        self.calls, self.site = [], site

    def search(self, **kw):
        self.calls.append(kw)
        if "include_domains" not in kw:
            return {"results": [{"content": "from the web"}]}
        if isinstance(self.site, Exception):
            raise self.site
        return {"results": [{"content": c} for c in self.site]}


# ── the search ────────────────────────────────────────────────

def test_without_guidance_the_search_is_unchanged():
    tv = FakeTavily()
    assert g._search_company(tv, "Interface", "") == ["from the web"]
    assert tv.calls == [{"query": "Interface company overview culture", "max_results": 3, "search_depth": "basic"}]


def test_a_domain_in_the_guidance_is_searched_first():
    tv = FakeTavily()
    assert g._search_company(tv, "Interface", HINT) == ["from the site"]
    assert len(tv.calls) == 1 and tv.calls[0]["include_domains"] == ["interface.ai"]
    assert tv.calls[0]["query"] == f"Interface {HINT} company overview"


@pytest.mark.parametrize("site", [(), RuntimeError("bad domain")])
def test_the_open_web_is_the_fallback(site):
    tv = FakeTavily(site)
    assert g._search_company(tv, "Interface", HINT) == ["from the web"]
    assert len(tv.calls) == 2 and "include_domains" not in tv.calls[1]


def test_the_query_stays_within_tavilys_limit():
    tv = FakeTavily()
    g._search_company(tv, "Interface", "banking\n" * 120)
    q = tv.calls[0]["query"]
    assert len(q) <= 400 and q.startswith("Interface banking banking") and q.endswith(" company overview")


@pytest.mark.parametrize("text, domain", [
    ("https://www.interface.ai/about?x=1", "interface.ai"),
    ("It's Interface.AI.", "interface.ai"),
    ("not interface.com, it's interface.ai", "interface.ai"),
    ("it isn't interface.com", None),
    ("see linkedin.com/company/interface-ai", None),
    ("www.linkedin.com/company/x or interface.ai", "interface.ai"),
    ("acme.co.uk", "acme.co.uk"),
    ("the bank AI one, e.g. voice agents", None),
    ("focus on the culture", None),
    ("", None),
])
def test_guidance_domain(text, domain):
    assert g._guidance_domain(text) == domain


# ── the prompt and what is saved ──────────────────────────────

@pytest.fixture
def prompts(monkeypatch):
    seen = []
    monkeypatch.setattr(g, "llm_complete", lambda system, messages, **kw: seen.append(
        (system, messages[0]["content"])) or "Summary.")
    return seen


def test_guidance_reaches_the_prompt_is_saved_and_reused(client, db, prompts):
    _seed(db)
    rid = _scrape(client)
    assert client.post(f"/jobs/{rid}/research", json={"guidance": f"  {HINT} "}).status_code == 202
    user = prompts[0][1]
    assert user.index("## Research guidance from the candidate") < user.index(HINT) < user.index("## Research Request")
    assert client.get(f"/jobs/{rid}").json()["research_guidance"] == HINT
    assert client.get("/jobs").json()["items"][0]["research_guidance"] is None   # slim list

    client.post(f"/jobs/{rid}/research")                          # no body: keeps it
    assert HINT in prompts[1][1]
    client.post(f"/jobs/{rid}/research", json={"guidance": " "})  # blank: clears it
    assert "Research guidance" not in prompts[2][1]
    assert client.get(f"/jobs/{rid}").json()["research_guidance"] is None


def test_the_model_is_told_to_flag_an_ambiguous_company(client, db, prompts):
    _seed(db)
    client.post(f"/jobs/{_scrape(client)}/research")
    assert "ambiguous" in prompts[0][0] and "Research guidance" not in prompts[0][1]


def test_guidance_over_the_cap_is_refused(client, db, prompts):
    _seed(db)
    rid = _scrape(client)
    assert client.post(f"/jobs/{rid}/research", json={"guidance": "x" * 1001}).status_code == 422
    assert not prompts


def test_new_guidance_during_a_run_is_refused_not_dropped(client, db, monkeypatch):
    _seed(db)
    rid = _scrape(client)
    monkeypatch.setattr(generation_jobs, "run", lambda job_id: None)   # stays queued
    assert client.post(f"/jobs/{rid}/research", json={"guidance": HINT}).status_code == 202
    assert client.post(f"/jobs/{rid}/research", json={"guidance": HINT}).status_code == 202   # same: attach
    assert client.post(f"/jobs/{rid}/research", json={"guidance": "other"}).status_code == 409
    assert db.get(models.UserJobReview, UUID(rid)).research_guidance == HINT


# ── connected apps ────────────────────────────────────────────

def test_an_assistants_guidance_is_named_in_the_timeline(db, api, app_h, monkeypatch):  # noqa: F811
    _key(db)
    monkeypatch.setattr(generation_jobs, "run", lambda job_id: None)
    _job(api)
    rid = _rid(api, app_h)
    assert api.post(f"/jobs/{rid}/research", headers=app_h, json={"guidance": HINT}).status_code == 202
    events = [e["description"] for e in api.get(f"/jobs/{rid}/timeline", headers=app_h).json()]
    assert f"Research guidance set by Claude (Anthropic): {HINT}" in events
    # Only with a run: PATCH would be a way around the daily limit and the timeline.
    assert api.patch(f"/jobs/{rid}", headers=app_h, json={"research_guidance": "x"}).json().get("research_guidance") == HINT
    assert db.query(models.UserJobReview).filter_by(user_id=TEST_USER_ID).one().research_guidance == HINT
