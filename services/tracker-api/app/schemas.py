"""
Pydantic schemas for request / response validation.
"""

from datetime import date, datetime
from typing import List, Optional
from uuid import UUID

import re

from pydantic import BaseModel, EmailStr, Field, ValidationError, field_validator, model_validator

from app.models import (
    AgentEnvironment, AgentRunStatus,
    EmailCategory, EmailStatus,
    HitlStatus, ImportStatus,
    JobSource, JobStatus, LLMProvider,
)


# ── Auth ─────────────────────────────────────────────────────

class SignupRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = None


class AdminResetPasswordRequest(BaseModel):
    new_password: str


class UserOut(BaseModel):
    id: UUID
    email: str
    full_name: Optional[str]
    is_approved: bool
    is_admin: bool
    must_change_password: bool
    created_at: datetime
    # Global feature flag (app_settings), not a per-user column. Populated on the
    # session endpoints (login, GET/PATCH /auth/me) so the frontend learns it at
    # startup; defaults False elsewhere (admin user lists), where it isn't read.
    email_agent_enabled: bool = False

    class Config:
        from_attributes = True


class TokenOut(BaseModel):
    """Returned on successful login (token is also set as httpOnly cookie)."""
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ── Global settings (admin feature flags) ─────────────────────

class AppSettingsOut(BaseModel):
    email_agent_enabled: bool


class AppSettingsUpdate(BaseModel):
    """Partial update — only provided fields change."""
    email_agent_enabled: Optional[bool] = None


# ── Jobs (shared pool) ────────────────────────────────────────

class JobBase(BaseModel):
    title: str
    company: str
    # "" = no link. Recruiter postings rarely carry one, and inventing a URL would
    # be worse than none; every page hides the link when it's empty.
    url: str = ""
    source: JobSource = JobSource.MANUAL
    location: Optional[str] = None
    remote: bool = False
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: str = "USD"
    description: Optional[str] = None
    date_posted: Optional[datetime] = None


class JobCreate(JobBase):
    external_id: Optional[str] = None


class JobOut(JobBase):
    id: UUID
    external_id: Optional[str]
    date_scraped: datetime

    class Config:
        from_attributes = True


class JobListOut(BaseModel):
    total: int
    items: List["UserJobReviewOut"]   # always return the per-user view


# ── Per-user job review ───────────────────────────────────────

class TimelineEventOut(BaseModel):
    id: UUID
    event_type: str
    description: Optional[str]
    occurred_at: datetime

    class Config:
        from_attributes = True


class UserJobReviewUpdate(BaseModel):
    """Fields the user can manually update on their job view."""
    status: Optional[JobStatus] = None
    notes: Optional[str] = None
    date_applied: Optional[datetime] = None
    has_contact: Optional[bool] = None
    contact_notes: Optional[str] = None
    starred: Optional[bool] = None
    application_answers: Optional[dict] = None  # {str(template_idx): answer}
    interview_questions: Optional[list] = None  # [{id, category, question, coaching, story_refs, notes}]
    # Why the status changed — goes into the timeline entry, never onto the review.
    # Connected apps must give one when they expire or dismiss a job.
    status_reason: Optional[str] = Field(None, max_length=300)


class PostingExtractIn(BaseModel):
    """A page's text (from the bookmarklet) or a pasted posting, to fill Add Job."""
    text: str = Field(..., min_length=1, max_length=200_000)
    page_title: Optional[str] = Field(None, max_length=1000)


class PostingExtractOut(BaseModel):
    title: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    remote: bool = False
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    description: str
    # False: the description's start couldn't be found, so this is the whole text.
    description_found: bool


class TimelineNoteIn(BaseModel):
    """A note the user adds to a job's timeline ("Phone screen scheduled")."""
    note: str = Field(..., min_length=1, max_length=2000)


class NoteAppendIn(BaseModel):
    """Add to a job's notes without replacing them."""
    text: str = Field(..., min_length=1, max_length=2000)


class ResearchIn(BaseModel):
    """Optional body of POST /jobs/{id}/research."""
    # Which company is meant, or what to focus on. Omitted: keep what's saved.
    # Blank: clear it.
    guidance: Optional[str] = Field(None, max_length=1000)


class AssistantUsageOut(BaseModel):
    """Today's connected-app actions against the daily limits (rolling 24 h)."""
    research: dict
    tailor: dict
    remove: dict


class JobAIUpdate(BaseModel):
    """Posted by the ai-reviewer service."""
    ai_score: float
    ai_summary: str
    ai_pros: Optional[List[str]] = None
    ai_cons: Optional[List[str]] = None
    skills_rank: Optional[int] = None
    experience_rank: Optional[int] = None
    location_rank: Optional[int] = None
    education_rank: Optional[int] = None
    salary_rank: Optional[int] = None
    recommended: Optional[bool] = None


class UserJobReviewOut(BaseModel):
    """Full per-user view of a job — job fields flattened in."""
    # Review identity
    id: UUID
    user_id: UUID
    job_id: UUID

    # Flattened job fields
    title: str
    company: str
    url: str
    source: str
    location: Optional[str]
    remote: bool
    salary_min: Optional[int]
    salary_max: Optional[int]
    salary_currency: str
    description: Optional[str]
    date_posted: Optional[datetime]
    date_scraped: datetime
    external_id: Optional[str]

    # AI review
    ai_score: Optional[float]
    ai_summary: Optional[str]
    ai_pros: Optional[List[str]]
    ai_cons: Optional[List[str]]
    skills_rank: Optional[int]
    experience_rank: Optional[int]
    location_rank: Optional[int]
    education_rank: Optional[int]
    salary_rank: Optional[int]
    recommended: Optional[bool]
    ai_reviewed_at: Optional[datetime]

    # User tracking
    status: JobStatus
    notes: Optional[str]
    date_applied: Optional[datetime]
    has_contact: bool
    starred: bool = False
    contact_notes: Optional[str]
    research_summary: Optional[str]
    research_guidance: Optional[str] = None     # detail view only
    application_answers: Optional[dict]
    interview_questions: Optional[list]

    # Sourcing recruiter (optional)
    recruiter_id: Optional[UUID] = None
    recruiter_name: Optional[str] = None

    created_at: datetime
    updated_at: datetime
    timeline: List[TimelineEventOut] = []
    # Set by POST /jobs/manual when the import matched a job the user already
    # had: "same_link" (identical listing) or "same_role" (same company, title
    # and city from another listing — the page offers to add it separately).
    already_had: Optional[str] = None

    class Config:
        from_attributes = True

    @classmethod
    def from_review(cls, review, *, summary: bool = False) -> "UserJobReviewOut":
        """`summary=True` is the list-view shape: no job description and no
        timeline. Neither list page reads them (the detail page fetches the full
        review), and a 100-row page with them was ~660KB plus several MB of
        temporaries per request — under concurrency that high-water is what
        ratcheted tracker-api's memory toward its limit."""
        """Build from a UserJobReview ORM object (with .job loaded)."""
        job = review.job
        return cls(
            id=review.id,
            user_id=review.user_id,
            job_id=review.job_id,
            title=job.title,
            company=job.company,
            url=job.url,
            source=job.source,
            location=job.location,
            remote=job.remote,
            salary_min=job.salary_min,
            salary_max=job.salary_max,
            salary_currency=job.salary_currency,
            description=None if summary else job.description,
            date_posted=job.date_posted,
            date_scraped=job.date_scraped,
            external_id=job.external_id,
            ai_score=review.ai_score,
            ai_summary=review.ai_summary,
            ai_pros=review.ai_pros,
            ai_cons=review.ai_cons,
            skills_rank=review.skills_rank,
            experience_rank=review.experience_rank,
            location_rank=review.location_rank,
            education_rank=review.education_rank,
            salary_rank=review.salary_rank,
            recommended=review.recommended,
            ai_reviewed_at=review.ai_reviewed_at,
            status=review.status,
            notes=review.notes,
            date_applied=review.date_applied,
            has_contact=review.has_contact,
            starred=bool(review.starred),
            contact_notes=review.contact_notes,
            research_summary=review.research_summary,
            research_guidance=None if summary else review.research_guidance,
            application_answers=review.application_answers,
            interview_questions=review.interview_questions,
            recruiter_id=review.recruiter_id,
            recruiter_name=(review.recruiter.name if review.recruiter else None),
            created_at=review.created_at,
            updated_at=review.updated_at,
            timeline=[] if summary else review.timeline,
        )


# ── Criteria ──────────────────────────────────────────────────

# Which prompts a writing skill may be attached to. `scoring` runs in the
# ai-reviewer service and has a hard JSON contract, so it is opt-in per skill.
# `email_draft` is used by the email agent's reply drafts (spec §3.9): GET
# /agent/settings hands the agent the content of the enabled skills that name
# it. Opt-in too, so no existing skill starts shaping mail to recruiters.
SKILL_SCOPES = ("application", "research", "interview_prep", "resume", "scoring", "email_draft")
DEFAULT_SKILL_SCOPES = ["application", "research", "interview_prep", "resume"]

MAX_SKILL_CONTENT = 20_000
MAX_SKILLS = 20
MAX_SKILLS_TOTAL = 60_000


class WritingSkill(BaseModel):
    """A block of user-supplied style rules, injected into the scopes it names.

    Caps exist because every enabled skill rides along on each matching LLM call,
    billed to the user's own key — see the counter in Profile → AI Prompts.
    """
    id: str
    name: str = Field(max_length=80)
    content: str = Field(max_length=MAX_SKILL_CONTENT)
    enabled: bool = True
    scopes: List[str] = Field(default_factory=lambda: list(DEFAULT_SKILL_SCOPES))

    @field_validator("scopes")
    @classmethod
    def _known_scopes(cls, v):
        bad = [s for s in v if s not in SKILL_SCOPES]
        if bad:
            raise ValueError(f"Unknown scope(s): {', '.join(bad)}")
        return v


class CriteriaBase(BaseModel):
    name: str = "default"
    job_titles: Optional[List[str]] = None
    search_locations: Optional[List[str]] = None   # keywords fed to scrapers
    work_style: str = "any"                        # remote | hybrid | onsite | any
    home_city: Optional[str] = None                # for commute distance scoring
    max_commute_miles: Optional[int] = None
    min_salary: Optional[int] = None
    excluded_companies: Optional[List[str]] = None
    target_companies: Optional[List[str]] = None   # score boost
    extra_instructions: Optional[str] = None   # deprecated — use scoring_prompt
    scoring_prompt: Optional[str] = None
    research_prompt: Optional[str] = None
    application_templates: Optional[List[dict]] = None  # [{label, prompt}]
    voice_guidelines: Optional[str] = None
    writing_skills: Optional[List[WritingSkill]] = None
    interview_prep_prompt: Optional[str] = None
    resume_tailor_prompt: Optional[str] = None   # editable style prompt (honesty core is server-side)
    # Legacy fields — preserved in DB, no longer shown in UI
    required_skills: Optional[List[str]] = None
    nice_to_have_skills: Optional[List[str]] = None
    preferred_skills: Optional[List[str]] = None
    locations: Optional[List[str]] = None
    remote_only: bool = False
    years_experience: Optional[int] = None

    @field_validator("writing_skills")
    @classmethod
    def _skills_within_budget(cls, v):
        if v is None:
            return v
        if len(v) > MAX_SKILLS:
            raise ValueError(f"At most {MAX_SKILLS} writing skills.")
        total = sum(len(s.content) for s in v)
        if total > MAX_SKILLS_TOTAL:
            raise ValueError(
                f"Writing skills total {total:,} characters; the limit is {MAX_SKILLS_TOTAL:,}."
            )
        return v


class CriteriaCreate(CriteriaBase):
    pass


class CriteriaUpdate(CriteriaBase):
    pass


class CriteriaOut(CriteriaBase):
    id: UUID
    user_id: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ── Profile ───────────────────────────────────────────────────

class ProfileBase(BaseModel):
    name: str = "default"
    full_name: Optional[str] = None
    location: Optional[str] = None
    resume_text: Optional[str] = None
    summary: Optional[str] = None
    skills: Optional[List[str]] = None
    education: Optional[str] = None
    desired_salary: Optional[int] = None
    commute_preference: Optional[str] = None
    extra_context: Optional[str] = None
    career_stories: Optional[List[dict]] = None  # [{title, content}]


class ProfileCreate(ProfileBase):
    pass


class ProfileUpdate(ProfileBase):
    pass


class ProfileOut(ProfileBase):
    id: UUID
    user_id: UUID
    is_active: bool
    # Résumé tailoring (Phase 1) — read-only; resume_structured is derived from
    # resume_text via /profile/resume/ingest.
    resume_structured: Optional[dict] = None
    resume_structured_stale: bool = True
    resume_template_settings: Optional[dict] = None  # Phase 4 default print knobs
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ── Résumé structured parse (tailoring) ───────────────────────

class ResumeContact(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    links: List[str] = []


class ResumeSkillGroup(BaseModel):
    label: str
    items: List[str] = []


class ResumePhase(BaseModel):
    label: Optional[str] = None
    start: Optional[str] = None
    end: Optional[str] = None
    bullets: List[str] = []


class ResumeExperience(BaseModel):
    company: str
    titles: List[str] = []
    start: Optional[str] = None
    end: Optional[str] = None
    bullets: List[str] = []
    phases: List[ResumePhase] = []
    notable: List[str] = []


class ResumeEducation(BaseModel):
    degree: Optional[str] = None
    school: Optional[str] = None


class ResumeProject(BaseModel):
    title: Optional[str] = None
    bullets: List[str] = []


class ResumeCustomSection(BaseModel):
    """Any section that isn't one of the five typed ones — Certifications,
    Volunteering, Publications, "Current stuff" — under its own heading.

    Entries reuse the project shape (a title line plus bullets): it fits nearly
    everything, and it is what the diff, the review page and both templates
    already know how to draw. Untyped on purpose: nothing here feeds the honesty
    facts, which need to know which section is the employment history."""
    id: Optional[str] = None          # "custom:<slug>", assigned server-side
    title: str
    entries: List[ResumeProject] = []


# The five TYPED top-level sections, by key. Behaviour hangs off the type, not
# the heading: honesty facts read experience/education, factual flags key on
# their fields, and each has its own layout. The header (contact) is always first
# and is not one of them. Custom sections join the order as "custom:<slug>".
RESUME_SECTIONS = ("summary", "skills", "experience", "education", "projects")
CUSTOM_PREFIX = "custom:"
_TITLE_MAX = 80
# Used when a résumé's own order is unknown. It is the order the Classic PDF
# always used before section order was recorded, so nobody's PDF moves.
DEFAULT_SECTION_ORDER = ("summary", "skills", "projects", "experience", "education")


def normalize_section_order(order, custom_keys=()) -> Optional[List[str]]:
    """A complete, valid section order, or None when there is nothing usable.

    Valid keys are the five typed sections plus this résumé's `custom_keys`.
    Unknown keys and repeats are dropped; typed sections missing from the list
    are appended in DEFAULT_SECTION_ORDER, then missing custom ones. Lenient on
    purpose — it arrives from model output and from old rows, and a bad order
    must cost the order, not the résumé.
    """
    if not isinstance(order, list):
        return None
    valid = set(RESUME_SECTIONS) | set(custom_keys)
    out: List[str] = []
    for k in order:
        if isinstance(k, str) and k in valid and k not in out:
            out.append(k)
    if not out:
        return None
    return (out + [k for k in DEFAULT_SECTION_ORDER if k not in out]
            + [k for k in custom_keys if k not in out])


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (title or "").lower()).strip("-")[:40] or "section"


class ResumeStructured(BaseModel):
    """The canonical structured résumé — output of the ingest parse and the unit
    of tailoring/diffing. Lenient: a parse that omits a section still validates."""
    contact: ResumeContact = ResumeContact()
    summary: Optional[str] = None
    skills: List[ResumeSkillGroup] = []
    experience: List[ResumeExperience] = []
    education: List[ResumeEducation] = []
    projects: List[ResumeProject] = []
    # Sections that aren't one of the five typed ones, under their own headings.
    custom_sections: List[ResumeCustomSection] = []
    # The heading each typed section actually has in the résumé ("Current Stuff"
    # for projects). Absent → the standard label. Display only.
    section_titles: dict = {}
    # The order the sections are drawn in: RESUME_SECTIONS keys plus custom ids.
    # None = unknown (rows parsed before this existed); readers fall back to
    # DEFAULT_SECTION_ORDER. Every renderer — the tailor page, both PDF
    # templates — follows it.
    section_order: Optional[List[str]] = None

    @field_validator("section_titles", mode="before")
    @classmethod
    def _clean_titles(cls, v):
        if not isinstance(v, dict):
            return {}
        return {k: t.strip()[:_TITLE_MAX] for k, t in v.items()
                if k in RESUME_SECTIONS and isinstance(t, str) and t.strip()}

    @field_validator("section_order", mode="before")
    @classmethod
    def _order_is_a_list(cls, v):
        # Shape only; full normalization needs the custom ids (below). A bad
        # order must cost the order, never the résumé.
        return [k for k in v if isinstance(k, str)] if isinstance(v, list) else None

    @model_validator(mode="after")
    def _ids_and_order(self):
        # Ids are ours, never the model's: stable slugs of the heading, unique.
        # One a section already carries is kept, so identity survives a tailor.
        seen: set = set()
        for s in self.custom_sections:
            s.title = s.title.strip()[:_TITLE_MAX] or "Section"
            cid = s.id if (s.id or "").startswith(CUSTOM_PREFIX) and s.id not in seen else None
            if cid is None:
                base, n = CUSTOM_PREFIX + _slug(s.title), 2
                cid = base
                while cid in seen:
                    cid, n = f"{base}-{n}", n + 1
            s.id = cid
            seen.add(cid)
        self.section_order = normalize_section_order(self.section_order, self.custom_keys())
        return self

    def custom_keys(self) -> List[str]:
        return [s.id for s in self.custom_sections]


class SectionOrderIn(BaseModel):
    """PUT /jobs/{id}/tailor-resume/section-order — a full permutation of the
    résumé's sections: RESUME_SECTIONS plus its custom section ids."""
    order: List[str]


class ResumeIngestOut(BaseModel):
    """Result of /profile/resume/ingest."""
    structured: ResumeStructured
    honesty_facts: dict
    stale: bool = False


# ── Print / format settings (Phase 4 knobs) ───────────────────

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class PrintSettings(BaseModel):
    """User print "knobs" — stored as a profile default and/or per-résumé override.
    Values are sanitized: bounded numerics, enum'd choices, and accent constrained to a
    6-digit hex (it is injected into a CSS variable on the client)."""
    template: Optional[str] = None
    fontPt: Optional[float] = None
    density: Optional[str] = None
    marginIn: Optional[float] = None
    accent: Optional[str] = None
    forceBreakBefore: List[str] = []

    @field_validator("template")
    @classmethod
    def _template(cls, v):
        return v if v in (None, "classic", "modern") else "classic"

    @field_validator("density")
    @classmethod
    def _density(cls, v):
        return v if v in (None, "compact", "normal", "roomy") else "normal"

    @field_validator("fontPt")
    @classmethod
    def _font(cls, v):
        return None if v is None else max(8.0, min(12.0, float(v)))

    @field_validator("marginIn")
    @classmethod
    def _margin(cls, v):
        return None if v is None else max(0.35, min(0.85, float(v)))

    @field_validator("accent")
    @classmethod
    def _accent(cls, v):
        # null = "template default"; anything not a clean hex is dropped (CSS safety).
        return v if (v is None or _HEX_RE.match(v)) else None

    @field_validator("forceBreakBefore")
    @classmethod
    def _breaks(cls, v):
        # Stable block ids only (defensive cap; opaque to the server).
        return [str(x)[:80] for x in (v or [])][:50]


class PrintSettingsIn(BaseModel):
    settings: PrintSettings


# ── OAuth (connected AI assistants) ───────────────────────────

class OAuthScopeOut(BaseModel):
    id: str
    label: str


class OAuthAuthorizeContext(BaseModel):
    """What the consent page shows. `vendor_label` is derived from the
    allowlisted redirect host and is the trustworthy name; `client_name` is
    whatever the client called itself."""
    vendor: str
    vendor_label: str
    client_name: Optional[str] = None
    client_kind: str
    redirect_host: str
    scopes: List[OAuthScopeOut]


class OAuthDecision(BaseModel):
    """The authorization request's query parameters, passed back verbatim by
    the consent page, plus the user's answer."""
    params: dict
    decision: str   # "allow" | "deny"

    @field_validator("decision")
    @classmethod
    def _decision(cls, v: str) -> str:
        if v not in ("allow", "deny"):
            raise ValueError("decision must be allow or deny")
        return v


class OAuthRedirect(BaseModel):
    redirect_to: str


class ConnectedAppOut(BaseModel):
    id: UUID
    vendor: str
    vendor_label: str
    client_name: Optional[str] = None
    scopes: List[str]
    created_at: datetime
    last_used_at: Optional[datetime] = None


# ── Background generation ─────────────────────────────────────

class GenerationJobOut(BaseModel):
    """One research / tailor run. `status` is queued → running → done | failed;
    `error` is set only when failed, and is safe to show the user."""
    id: UUID
    review_id: UUID
    kind: str
    status: str
    source: str
    error: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class GenerationStatusOut(BaseModel):
    """The latest run of each kind for one job, or null if never requested."""
    research: Optional[GenerationJobOut] = None
    tailor: Optional[GenerationJobOut] = None


class TailorRefineIn(BaseModel):
    instruction: str   # "emphasize cloud architecture; leave the summary alone"


class ChangeDecisionsIn(BaseModel):
    decisions: dict[str, str]   # {change_id: "accepted" | "rejected" | "pending"}


# ── API Keys ──────────────────────────────────────────────────

class APIKeyUpsert(BaseModel):
    provider: LLMProvider
    api_key: Optional[str] = None        # plaintext — encrypted before storage (LLM/Tavily)
    preferred_model: Optional[str] = None  # LiteLLM model string — the ANALYSIS model
    writing_model: Optional[str] = None    # for employer-facing text; None = same as analysis
    # Adzuna uses a two-part credential instead of a single api_key.
    app_id: Optional[str] = None
    app_key: Optional[str] = None


class APIKeyModelUpdate(BaseModel):
    # Only fields actually sent are applied (model_fields_set), so changing one
    # model can never wipe the other.
    preferred_model: Optional[str] = None  # analysis model
    writing_model: Optional[str] = None    # null/"" = same as analysis


class APIKeyOut(BaseModel):
    provider: LLMProvider
    key_hint: str                        # last 4 chars only, e.g. "…xYZ9"
    preferred_model: Optional[str] = None  # analysis model
    writing_model: Optional[str] = None    # None = same as analysis
    updated_at: datetime
    active: bool = False                 # the LLM key currently used (selected, else priority)
    # Last permanent provider rejection, if any — drives the broken-key banner.
    last_error_kind: Optional[str] = None
    last_error: Optional[str] = None
    last_error_at: Optional[datetime] = None
    last_error_model: Optional[str] = None  # which model a model-scoped verdict is about

    class Config:
        from_attributes = True


class LLMKeyStatus(BaseModel):
    """Verdict posted by ai-reviewer after a background LLM call.

    `kind` is one of models.KEY_ERROR_*, or null to report success (which clears
    any previously recorded failure).
    """
    kind: Optional[str] = None
    detail: Optional[str] = None


class ActiveKeyUpdate(BaseModel):
    provider: Optional[LLMProvider] = None  # null clears the selection (back to priority order)


class BoardSyncIn(BaseModel):
    """Which postings are still live on each company board we actually read.

    Only boards that returned a valid payload are included — a failed fetch must
    never arrive here looking like an empty board.
    """
    source: str
    companies: dict[str, List[str]]   # company -> external_ids currently on its board


# ── Scraper per-user config (internal, in-cluster only) ───────

class ScraperAdzunaCreds(BaseModel):
    app_id: str
    app_key: str


class ScraperUserConfig(BaseModel):
    """One active user's scrape inputs: criteria + decrypted Adzuna creds."""
    user_id: UUID
    job_titles: List[str] = []
    search_locations: List[str] = []
    work_style: str = "any"
    target_companies: List[str] = []  # drives the ATS board watcher
    adzuna: Optional[ScraperAdzunaCreds] = None
    jsearch_api_key: Optional[str] = None  # decrypted RapidAPI key or null


# ── LinkedIn connections ──────────────────────────────────────

class LinkedInConnectionOut(BaseModel):
    id: UUID
    first_name: Optional[str]
    last_name: Optional[str]
    email: Optional[str]
    company: Optional[str]
    position: Optional[str]
    connected_on: Optional[str]      # raw CSV text, shown as-is
    connected_at: Optional[date]     # parsed, so the column can be sorted
    profile_url: Optional[str]       # http(s) only — see _clean_url
    created_at: datetime
    # True when this connection's company matches a job on the user's list.
    # Computed per request in list_connections, not stored — the jobs list
    # changes constantly. Mirrors UserJobReviewOut.has_contact.
    has_job: bool = False

    class Config:
        from_attributes = True


# ── Recruiters ────────────────────────────────────────────────

from datetime import date as _date  # noqa: E402
from typing import Literal  # noqa: E402

RecruiterStatus = Literal["active", "ghosted", "archived", "do_not_contact"]
RecruiterType = Literal["agency", "in_house"]


class RecruiterJobBrief(BaseModel):
    """A job linked to a recruiter — minimal fields for the recruiter's job list."""
    id: UUID            # UserJobReview.id (use as the route param elsewhere)
    title: str
    company: str
    status: JobStatus

    class Config:
        from_attributes = True


class RecruiterBase(BaseModel):
    name: str
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    title: Optional[str] = None
    employer: Optional[str] = None
    companies_represented: Optional[List[str]] = None
    linkedin_url: Optional[str] = None
    type: Optional[RecruiterType] = None
    status: RecruiterStatus = "active"
    last_contacted: Optional[_date] = None
    notes: Optional[str] = None

    class Config:
        from_attributes = True


class RecruiterCreate(RecruiterBase):
    pass


class RecruiterUpdate(BaseModel):
    """All fields optional — partial update."""
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    title: Optional[str] = None
    employer: Optional[str] = None
    companies_represented: Optional[List[str]] = None
    linkedin_url: Optional[str] = None
    type: Optional[RecruiterType] = None
    status: Optional[RecruiterStatus] = None
    last_contacted: Optional[_date] = None
    notes: Optional[str] = None


class RecruiterOut(RecruiterBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    jobs: List[RecruiterJobBrief] = []

    class Config:
        from_attributes = True


class RecruiterJobLink(BaseModel):
    review_id: UUID     # UserJobReview.id to link to this recruiter


class RecruiterSuggestion(BaseModel):
    """A proposed recruiter parsed from an inbox recruiter_outreach email. The user
    confirms before it becomes a Recruiter row.

    Beyond the parsed sender (name/email), fields below are populated from the
    agent's `recruiter_contact` card (signature/body extraction) when present —
    all agent-derived and therefore untrusted (sanitized server-side; the client
    still escapes on render and routes linkedin_url through safeHref)."""
    name: str
    email: Optional[str] = None
    email_count: int    # how many recruiter emails from this address
    # Enriched from the agent's recruiter_contact card (all best-effort/optional)
    phone: Optional[str] = None
    title: Optional[str] = None
    employer: Optional[str] = None
    linkedin_url: Optional[str] = None
    type: Optional[RecruiterType] = None              # derived from is_agency
    companies_represented: Optional[List[str]] = None  # from `represents`
    recruiter_confidence: Optional[float] = None       # agent's extraction confidence


# ── Admin ─────────────────────────────────────────────────────

class AdminUserOut(UserOut):
    """Extended user view for admin panel."""
    pass


class PaginatedUsers(BaseModel):
    total: int
    items: List[AdminUserOut]


# ── Email agent — request/response schemas ────────────────────

# POST /agent/inbox
POSTING_DESCRIPTION_CAP = 20_000
_SALARY_BAND = (1_000, 5_000_000)


class AgentPostingIn(BaseModel):
    company: str
    role: str
    link: Optional[str] = None
    action_required: bool = False
    possible_duplicate: bool = False
    matched_review_id: Optional[UUID] = None
    # Job details (recruiter postings; spec §3.5). Agent-supplied, so untrusted
    # (C2): lengths capped here, salaries outside a sane band dropped, never
    # rendered as anything but text.
    location: Optional[str] = None
    remote: Optional[bool] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    description: Optional[str] = None
    # The agent's stable identity for this posting across emails (spec §3.6).
    # Opaque to us; capped and stored, matched only for equality (Phase B).
    dedup_key: Optional[str] = None

    @field_validator("dedup_key")
    @classmethod
    def _cap_dedup_key(cls, v):
        v = (v or "").strip()
        return v[:300] if v else None

    @field_validator("location")
    @classmethod
    def _cap_location(cls, v):
        v = (v or "").strip()[:200]
        return v or None

    @field_validator("description")
    @classmethod
    def _cap_description(cls, v):
        v = (v or "").strip()[:POSTING_DESCRIPTION_CAP]
        return v or None

    @field_validator("salary_min", "salary_max")
    @classmethod
    def _sane_salary(cls, v):
        return v if v is not None and _SALARY_BAND[0] <= v <= _SALARY_BAND[1] else None


class AgentRecruiterIn(BaseModel):
    """The agent's recruiter card (INTEGRATION_SPEC §3.5), typed.

    Shapes are checked here; lengths, URL schemes and the rest are left to
    recruiters._clean_card, which sanitizes every card on read whichever way it
    arrived. Unknown keys are ignored."""
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    employer: Optional[str] = None
    title: Optional[str] = None
    linkedin_url: Optional[str] = None
    is_agency: Optional[bool] = None
    represents: Optional[List[str]] = None
    recruiter_confidence: Optional[float] = None


class AgentInboxIn(BaseModel):
    message_id: str
    subject: str
    sender: str
    received_at: datetime
    category: EmailCategory
    confidence: float
    langfuse_trace_id: Optional[str] = None
    raw_extracted_json: Optional[dict] = None
    postings: List[AgentPostingIn] = []
    # Typed recruiter card (§3.5 Phase 2). The agent also nests the same card at
    # raw_extracted_json.recruiter_contact (Phase 1); when both arrive, this one
    # wins. Stored at the nested key, which is where suggestions read it.
    recruiter: Optional[AgentRecruiterIn] = None

    @field_validator("recruiter", mode="wrap")
    @classmethod
    def _drop_malformed_card(cls, value, handler):
        # The card is email-derived and optional. A malformed one must cost the
        # card, never the email: rejecting the whole write would lose the inbox
        # entry and its postings over a garbled signature.
        try:
            return handler(value)
        except ValidationError:
            return None


class AgentInboxOut(BaseModel):
    inbox_email_id: UUID
    posting_ids: List[UUID]


# POST /agent/interactions
class AgentInteractionIn(BaseModel):
    message_id: str
    subject: str
    sender: str
    received_at: datetime
    category: EmailCategory
    confidence: float
    langfuse_trace_id: Optional[str] = None
    matched_review_id: Optional[UUID] = None
    match_confidence: Optional[float] = None   # null = no match (paired with matched_review_id: null)
    new_status: Optional[JobStatus] = None
    timeline_note: Optional[str] = None


class AgentInteractionOut(BaseModel):
    interaction_id: UUID
    applied_status: Optional[str] = None  # the status written to the review, if any


# GET /agent/reviews
class AgentReviewOut(BaseModel):
    review_id: UUID
    company: str
    title: str
    status: JobStatus
    url: str

    class Config:
        from_attributes = True


# HITL
class AgentHitlRegisterIn(BaseModel):
    hitl_id: str
    candidates: List[UUID]  # review_ids the agent is asking about


class HitlDecisionOut(BaseModel):
    hitl_id: str
    status: HitlStatus
    choice_review_id: Optional[UUID]

    class Config:
        from_attributes = True


class AgentHitlConsumeIn(BaseModel):
    hitl_id: str


# POST /agent/runs
class AgentRunIn(BaseModel):
    environment: AgentEnvironment
    agent_version: str
    status: AgentRunStatus
    started_at: datetime
    finished_at: Optional[datetime] = None
    emails_processed: int = 0
    postings_created: int = 0
    interactions_recorded: int = 0
    escalations: int = 0
    retries: int = 0
    error_summary: Optional[str] = None
    # True when the agent spooled this record during an outage and is
    # delivering it after the fact. Absent = live report.
    late: bool = False


class AgentRunOut(BaseModel):
    run_id: UUID


# Frontend inbox views
class MatchedJobBrief(BaseModel):
    """The job a 'possible duplicate' posting matched — so the flag can be acted
    on. Only ever filled from the caller's own reviews (matched_review_id is
    agent-supplied and untrusted, H1)."""
    review_id: UUID
    title: str
    company: str
    status: str


class InboxPostingOut(BaseModel):
    id: UUID
    company: str
    role: str
    link: Optional[str]
    location: Optional[str] = None
    remote: Optional[bool] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    action_required: bool
    possible_duplicate: bool
    matched_review_id: Optional[UUID]
    matched_job: Optional[MatchedJobBrief] = None
    import_status: ImportStatus
    imported_review_id: Optional[UUID]
    created_at: datetime

    class Config:
        from_attributes = True


class InboxInteractionOut(BaseModel):
    id: UUID
    matched_review_id: Optional[UUID]
    # Optional to match the column and AgentInteractionIn (null = no match).
    # As a bare float, one no-match interaction 500'd the whole inbox listing.
    match_confidence: Optional[float] = None
    previous_status: Optional[JobStatus]
    new_status: Optional[JobStatus]
    applied_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class InboxPostingUpdate(BaseModel):
    """PATCH /agent/inbox/postings/{id} — skip a posting, or undo that."""
    import_status: Literal["pending", "dismissed"]


class InboxPostingDetailOut(BaseModel):
    """One posting with everything Add Job pre-fills — including the description,
    which inbox lists never carry."""
    id: UUID
    company: str
    role: str
    link: Optional[str]
    location: Optional[str] = None
    remote: Optional[bool] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    description: Optional[str] = None
    import_status: ImportStatus
    imported_review_id: Optional[UUID] = None
    email_subject: str
    email_category: EmailCategory

    model_config = {"from_attributes": True}


class InboxPostingImportedIn(BaseModel):
    """The job the user saved from this posting (or the one they already had)."""
    review_id: UUID


class SeenElsewhereOut(BaseModel):
    """A posting the agent verified in this email but did not store here, because
    it had already captured the same job from an earlier email (its dedup
    window is 30 days). Without this the later email shows a shorter list and
    looks as if half its jobs were lost. `inbox_email_id` is the email that has
    the stored copy; null when that copy is gone (deleted, or older than what
    we keep). `link` is that copy's link, so the job can be opened from here
    without finding the earlier email; agent-supplied, so the page renders it
    only when it is http(s)."""
    company: str
    role: str
    link: Optional[str] = None
    inbox_email_id: Optional[UUID] = None
    email_subject: Optional[str] = None
    received_at: Optional[datetime] = None
    import_status: Optional[ImportStatus] = None
    imported_review_id: Optional[UUID] = None


class InboxRecruiterOut(BaseModel):
    """The agent's recruiter card for one email, AFTER the same sanitising the
    Recruiters page uses (routers/recruiters._clean_card: capped, http(s)-only
    linkedin_url). Agent-derived, so untrusted (C2): render as text only."""
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    title: Optional[str] = None
    employer: Optional[str] = None
    linkedin_url: Optional[str] = None
    type: Optional[str] = None   # agency | in_house


class InboxEmailOut(BaseModel):
    id: UUID
    message_id: str
    subject: str
    sender: str
    received_at: datetime
    category: EmailCategory
    confidence: float
    status: EmailStatus
    escalation_reason: Optional[str]
    langfuse_trace_id: Optional[str]
    created_at: datetime
    postings: List[InboxPostingOut] = []
    interactions: List[InboxInteractionOut] = []
    seen_elsewhere: List[SeenElsewhereOut] = []
    recruiter: Optional[InboxRecruiterOut] = None   # sorter-filed recruiter mail (§3.7)

    class Config:
        from_attributes = True


class InboxEmailUpdate(BaseModel):
    status: Optional[EmailStatus] = None


class PaginatedInbox(BaseModel):
    total: int
    items: List[InboxEmailOut]


# GET /agent/stats
class AgentLastRunOut(BaseModel):
    run_id: UUID
    status: AgentRunStatus
    finished_at: Optional[datetime]
    emails_processed: int
    environment: AgentEnvironment

    class Config:
        from_attributes = True


class AgentPeriodOut(BaseModel):
    kind: str            # "late": ran but reached Job Radar late · "silent": no runs at all
    start: datetime
    end: datetime


class AgentHealthOut(BaseModel):
    """Is the agent reaching Job Radar? Inferred from agent_runs (app/agent_health.py)."""
    state: str           # healthy | unreachable | never_connected
    last_seen_at: Optional[datetime] = None
    unreachable_since: Optional[datetime] = None
    expected_interval_minutes: Optional[float] = None
    environment: Optional[str] = None
    periods: List[AgentPeriodOut] = []


class AgentUserHealthOut(AgentHealthOut):
    user_id: UUID
    email: str


class AgentStatsOut(BaseModel):
    emails_today: int
    emails_this_week: int
    category_breakdown: dict
    escalation_rate: float
    jobs_imported: int
    last_run: Optional[AgentLastRunOut]
    health: Optional[AgentHealthOut] = None   # per-user only; admin uses /agent/health/users


# GET /agent/config
class AgentLLMConfig(BaseModel):
    provider: str
    preferred_model: Optional[str]
    api_key: str  # decrypted — in-cluster only (H6/H6a)


class AgentFolderConfig(BaseModel):
    root: Optional[str]
    interaction: Optional[str]
    postings: Optional[str]
    social: Optional[str]
    unprocessed: Optional[str]


ZERO_POSTINGS_ACTIONS = ("mark_read", "unprocessed")   # = the agent's agent/nodes.py
_DOMAIN_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
MAX_SENDER_DOMAINS = 100


class AgentEmailPolicy(BaseModel):
    """`email_policy` in the cloud config (spec §3.6). Every field optional; a
    None field means "not set" and the agent applies its own default (the
    built-in job-board list, require auth, mark_read). An EMPTY domain list is
    a real setting: allow any sender."""
    allowed_sender_domains: Optional[List[str]] = None
    require_sender_auth: Optional[bool] = None
    zero_postings_action: Optional[str] = None
    # Authentication-Results authserv-ids to trust for the DMARC check. None =
    # the agent's defaults (mail.protonmail.ch, mx.google.com). Unlike the
    # domain list, the agent reads [] as "defaults" too, so [] is stored as None.
    trusted_authserv_ids: Optional[List[str]] = None


def _clean_hostnames(v, what: str):
    out: list[str] = []
    for raw in v:
        d = (raw or "").strip().lower().lstrip("@.")
        if not d:
            continue
        if not _DOMAIN_RE.match(d):
            raise ValueError(f"Not a {what}: {raw!r}")
        if d not in out:
            out.append(d)
    if len(out) > MAX_SENDER_DOMAINS:
        raise ValueError(f"At most {MAX_SENDER_DOMAINS} entries.")
    return out


def _zero_postings_action(v):
    if v is None:
        return None
    v = v.strip().lower()
    if v not in ZERO_POSTINGS_ACTIONS:
        raise ValueError(f"zero_postings_action must be one of {', '.join(ZERO_POSTINGS_ACTIONS)}")
    return v


class EmailPolicyIn(AgentEmailPolicy):
    """What Settings → Email Agent → Email policy saves. Validated here so a bad
    value fails on save, not as a loud failure in the agent's next run."""

    @field_validator("allowed_sender_domains")
    @classmethod
    def _domains(cls, v):
        return None if v is None else _clean_hostnames(v, "domain name")

    @field_validator("trusted_authserv_ids")
    @classmethod
    def _authserv(cls, v):
        if v is None:
            return None
        return _clean_hostnames(v, "mail server name") or None

    @field_validator("zero_postings_action")
    @classmethod
    def _action(cls, v):
        return _zero_postings_action(v)


RETENTION_MAX_DAYS = 365


class AgentRetention(BaseModel):
    """`retention` in the cloud config (spec §3.8). None = off for that folder."""
    social_days: Optional[int] = None
    postings_days: Optional[int] = None


class RetentionIn(AgentRetention):
    """Settings → Email Agent → Mailbox retention. 0 or None turns a folder off;
    anything else must be 1–365. The agent clamps negatives but has no upper
    bound, so this is the only cap."""

    @field_validator("social_days", "postings_days")
    @classmethod
    def _days(cls, v):
        if v is None or v == 0:
            return None
        if not 1 <= v <= RETENTION_MAX_DAYS:
            raise ValueError(f"Days must be 1–{RETENTION_MAX_DAYS}, or 0/blank for off")
        return v


# ── Agent settings (spec §2.4) ────────────────────────────────

AGENT_DAYS_MAX = 365
EMPLOYMENT_TYPES = ("full_time", "contract", "contract_c2c", "contract_w2", "contract_to_hire")  # = agent/staffing.py
# The sorter's categories for Interaction mail (= the agent's sort_stage.JOBRADAR_CATEGORY keys).
SORTER_CATEGORIES = ("recruiter_outreach", "application_update", "connection_request", "direct_message")
MAX_DRAFT_PROMPT = 10_000

def _days_or_none(v):
    if v is None:
        return None
    if not 1 <= v <= AGENT_DAYS_MAX:
        raise ValueError(f"Days must be 1–{AGENT_DAYS_MAX}")
    return v


class AgentSettingsIn(BaseModel):
    """PATCH /agent/user-settings. Only the fields sent are written; sending null
    clears a field, so the agent goes back to its own .env value or default.

    Validated here, server-side, so a bad value fails on save rather than in the
    agent's next run. Every enum is closed and every number bounded."""
    model_config = {"extra": "forbid"}

    sorter_enabled: Optional[bool] = None
    sorter_min_confidence: Optional[float] = Field(default=None, ge=0, le=1)
    sorter_min_margin: Optional[float] = Field(default=None, ge=0, le=1)
    bulk_recruiter_domains: Optional[List[str]] = None

    allowed_sender_domains: Optional[List[str]] = None
    require_sender_auth: Optional[bool] = None
    zero_postings_action: Optional[str] = None
    trusted_authserv_ids: Optional[List[str]] = None
    dedup_window_days: Optional[int] = None
    max_email_age_days: Optional[int] = None

    retention_social_days: Optional[int] = None
    retention_postings_days: Optional[int] = None

    staffing_enabled: Optional[bool] = None
    staffing_auto_draft: Optional[bool] = None
    staffing_excluded_sender_domains: Optional[List[str]] = None
    staffing_allowed_employment_types: Optional[List[str]] = None
    staffing_draft_score_threshold: Optional[float] = Field(default=None, ge=0, le=10)
    staffing_dedup_window_days: Optional[int] = None
    staffing_mark_read: Optional[dict] = None
    staffing_draft_prompt: Optional[str] = Field(default=None, max_length=MAX_DRAFT_PROMPT)
    staffing_slack_notify: Optional[bool] = None

    @field_validator("allowed_sender_domains", "bulk_recruiter_domains", "staffing_excluded_sender_domains")
    @classmethod
    def _domains(cls, v):
        return None if v is None else _clean_hostnames(v, "domain name")

    @field_validator("trusted_authserv_ids")
    @classmethod
    def _authserv(cls, v):
        # The agent reads [] as "its defaults" too, so [] is stored as None.
        return None if v is None else (_clean_hostnames(v, "mail server name") or None)

    @field_validator("zero_postings_action")
    @classmethod
    def _action(cls, v):
        return _zero_postings_action(v)

    @field_validator("dedup_window_days", "max_email_age_days", "staffing_dedup_window_days")
    @classmethod
    def _days(cls, v):
        return _days_or_none(v)

    @field_validator("retention_social_days", "retention_postings_days")
    @classmethod
    def _retention_days(cls, v):
        return None if v == 0 else _days_or_none(v)   # 0 or null = off

    @field_validator("staffing_allowed_employment_types")
    @classmethod
    def _employment_types(cls, v):
        if v is None:
            return None
        bad = [t for t in v if t not in EMPLOYMENT_TYPES]
        if bad:
            raise ValueError(f"Unknown employment type(s): {', '.join(map(str, bad))}")
        return list(dict.fromkeys(v))

    @field_validator("staffing_mark_read")
    @classmethod
    def _mark_read(cls, v):
        if v is None:
            return None
        bad = [k for k in v if k not in SORTER_CATEGORIES]
        if bad:
            raise ValueError(f"Unknown mail category: {', '.join(map(str, bad))}")
        if not all(isinstance(b, bool) for b in v.values()):
            raise ValueError("mark_read values must be true or false")
        return v

    @field_validator("staffing_draft_prompt")
    @classmethod
    def _prompt(cls, v):
        return (v.strip() or None) if v is not None else None


class AgentSettingsUserOut(BaseModel):
    """GET /agent/user-settings — what the settings page edits: the stored values,
    null where unset (the page shows the agent's default there)."""
    sorter_enabled: Optional[bool] = None
    sorter_min_confidence: Optional[float] = None
    sorter_min_margin: Optional[float] = None
    bulk_recruiter_domains: Optional[List[str]] = None
    allowed_sender_domains: Optional[List[str]] = None
    require_sender_auth: Optional[bool] = None
    zero_postings_action: Optional[str] = None
    trusted_authserv_ids: Optional[List[str]] = None
    dedup_window_days: Optional[int] = None
    max_email_age_days: Optional[int] = None
    retention_social_days: Optional[int] = None
    retention_postings_days: Optional[int] = None
    staffing_enabled: Optional[bool] = None
    staffing_auto_draft: Optional[bool] = None
    staffing_excluded_sender_domains: Optional[List[str]] = None
    staffing_allowed_employment_types: Optional[List[str]] = None
    staffing_draft_score_threshold: Optional[float] = None
    staffing_dedup_window_days: Optional[int] = None
    staffing_mark_read: Optional[dict] = None
    staffing_draft_prompt: Optional[str] = None
    staffing_slack_notify: Optional[bool] = None


class AgentSlackConfig(BaseModel):
    bot_token: str          # decrypted, workspace-scoped xoxb- — in-cluster only
    channel_id: str


class AgentConfigOut(BaseModel):
    provider: Optional[str]  # email provider: gmail | imap
    folders: AgentFolderConfig
    llm: Optional[AgentLLMConfig]
    email_credentials: Optional[dict]  # decrypted blob — in-cluster only
    enabled: bool = False    # per-user pause; agent skips this user when False
    slack: Optional[AgentSlackConfig] = None  # per-user notifier; None until connected + channel set
    email_policy: Optional[AgentEmailPolicy] = None  # spec §3.6; None = agent defaults
    retention: Optional[AgentRetention] = None        # spec §3.8; None = off


# Slack notifications (per-user OAuth install — JR-6). Status is masked; never the token.
class SlackStatusOut(BaseModel):
    connected: bool
    team_name: Optional[str] = None
    channel_id: Optional[str] = None
    channel_name: Optional[str] = None


class SlackChannelOut(BaseModel):
    id: str
    name: str


class SlackChannelUpdate(BaseModel):
    channel_id: str
    channel_name: Optional[str] = None


# Cloud enumeration (internal-token, in-cluster only — JR-5 §2.1b).
# No secrets: the runner uses this to discover users, then fetches one config at a time.
class CloudUserOut(BaseModel):
    user_id: UUID
    provider: Optional[str]
    enabled: bool


# Email-credential management (cloud Gmail users — JR-5).
# The refresh_token is never returned to the frontend; only connection status.
class EmailCredentialStatusOut(BaseModel):
    provider: Optional[str]            # gmail | imap | None
    connected: bool                    # usable creds stored (refresh_token or imap host)
    enabled: bool
    folders: AgentFolderConfig
    updated_at: Optional[datetime]
    imap_host: Optional[str] = None      # non-secret, for prefilling the IMAP form
    imap_username: Optional[str] = None  # the password is never returned
    email_policy: AgentEmailPolicy = AgentEmailPolicy()
    retention: AgentRetention = AgentRetention()


class EmailCredentialUpdateIn(BaseModel):
    folders: AgentFolderConfig
    enabled: bool


# Live folder/label list for the connected mailbox — powers the picker so users
# choose exact names (incl. hierarchy prefix) instead of typing them.
class MailboxFoldersOut(BaseModel):
    provider: Optional[str]            # gmail | imap
    delimiter: Optional[str] = None    # hierarchy separator the server uses (e.g. "/" or ".")
    folders: List[str] = []            # full hierarchical names, as the server reports them


# IMAP "Other" provider — host/port/user/password/SSL (cloud non-Gmail mailbox).
# Verified live (connection + folder existence) before storing.
class ImapCredentialsIn(BaseModel):
    host: str
    port: int = 993
    username: str
    password: str
    use_ssl: bool = True
    folders: Optional[AgentFolderConfig] = None


# Agent API key management
class AgentAPIKeyOut(BaseModel):
    id: UUID
    key_hint: str
    created_at: datetime
    last_used_at: Optional[datetime]
    revoked: bool

    class Config:
        from_attributes = True


class AgentAPIKeyCreatedOut(AgentAPIKeyOut):
    raw_key: str  # shown once at creation, never stored
