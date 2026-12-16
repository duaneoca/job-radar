"""
SQLAlchemy ORM models for JobRadar — multi-user edition.

Architecture
────────────
Jobs are a shared pool (scraped once, visible to all users).
Everything user-specific lives in separate tables keyed by user_id:
  • UserJobReview  — per-user AI scores, status, notes, timeline
  • Criteria       — per-user search criteria
  • Profile        — per-user résumé / candidate info
  • UserAPIKey     — per-user encrypted provider keys (Anthropic, OpenAI, …)
  • LinkedInConnection — per-user imported contacts
"""

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, Column, Date, DateTime, Enum, Float, Integer,
    String, Text, ForeignKey, JSON, Uuid, UniqueConstraint,
    Index, text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


# ── Enums ────────────────────────────────────────────────────

class JobStatus(str, enum.Enum):
    NEW          = "new"
    REVIEWED     = "reviewed"
    # Asked a contact for a referral — active work, so it is neither expirable
    # (_EXPIRABLE_STATUSES) nor terminal (_TERMINAL_STATUSES) in admin.py.
    REFERRAL_REQUESTED = "referral_requested"
    APPLIED      = "applied"
    DISMISSED    = "dismissed"
    INTERVIEWING = "interviewing"
    OFFER        = "offer"
    REJECTED     = "rejected"
    EXPIRED      = "expired"


class JobSource(str, enum.Enum):
    ADZUNA    = "adzuna"
    THE_MUSE  = "the_muse"
    REMOTIVE  = "remotive"
    LINKEDIN  = "linkedin"
    INDEED    = "indeed"
    GLASSDOOR = "glassdoor"
    DICE      = "dice"
    BUILTIN   = "builtin"
    MONSTER      = "monster"
    ZIPRECRUITER = "ziprecruiter"
    ASHBY        = "ashby"
    GREENHOUSE   = "greenhouse"
    LEVER        = "lever"
    JSEARCH      = "jsearch"
    MANUAL       = "manual"


# Sources backed by a company's OWN board, which returns EVERY open role. That is
# what makes absence meaningful: a posting that stops appearing has been taken
# down. An aggregator search returns a ranked, truncated slice, where a missing
# job usually just fell off the end — never treat that as evidence.
BOARD_SOURCES = [
    JobSource.ASHBY.value,
    JobSource.GREENHOUSE.value,
    JobSource.LEVER.value,
]

# Consecutive board scrapes a posting must be missing from before it expires.
# Two strikes means one bad scrape can never clear a company.
BOARD_MISS_THRESHOLD = 2


class LLMProvider(str, enum.Enum):
    ANTHROPIC = "anthropic"
    OPENAI    = "openai"
    GOOGLE    = "google"
    GROQ      = "groq"     # Groq: hosted open models (Llama etc.) — NOT xAI's Grok
    XAI       = "xai"      # xAI: the Grok models
    TAVILY    = "tavily"   # web search, not LLM — stored here for convenience
    ADZUNA    = "adzuna"   # job-board API (BYOK) — stored as {app_id, app_key} JSON
    JSEARCH   = "jsearch"  # job-board API (BYOK, RapidAPI) — plain key


# Providers that are actual chat/generation LLMs. TAVILY (web search) and
# ADZUNA/JSEARCH (job sources) live in the same user_api_keys table but must
# never be selected as the user's LLM key.
LLM_PROVIDERS = [
    LLMProvider.ANTHROPIC,
    LLMProvider.OPENAI,
    LLMProvider.GOOGLE,
    LLMProvider.XAI,
    LLMProvider.GROQ,
]

# Permanent, user-fixable verdicts recorded on user_api_keys.last_error_kind.
# Only failures the *provider* rejected outright land here — a rate limit or a
# 5xx is transient and must never be written, or a throttled user gets told
# their model is retired. "No model selected" is NOT one of these: that state is
# `preferred_model IS NULL`, derived rather than stored.
KEY_ERROR_INVALID_MODEL = "invalid_model"
KEY_ERROR_INVALID_KEY   = "invalid_key"
# Not a rejection — the provider is throttling. Recorded anyway because a quota
# ceiling the user keeps hitting is theirs to act on (raise the tier, pick a
# cheaper model, or wait), and silence looks identical to "nothing to score".
# Unlike the two above it does NOT stop future attempts; any success clears it.
KEY_ERROR_RATE_LIMITED  = "rate_limited"
# The provider isn't answering at all — timeout, connection failure, 5xx. Kept
# apart from rate_limited because the advice differs: a quota ceiling is worth
# acting on, an outage is only worth waiting out. Telling someone they're being
# throttled when the provider is down is a confident wrong diagnosis.
KEY_ERROR_PROVIDER_UNAVAILABLE = "provider_unavailable"

# The provider answered, repeatedly, with something that isn't the JSON the
# scorer needs — reasoning models narrating instead of replying in the required
# shape. Recorded only after several in a row (see report_llm_key_status): one
# rambling answer is noise, a streak is a model that won't comply.
KEY_ERROR_UNUSABLE_OUTPUT = "unusable_output"

# How many consecutive unparseable responses before we say so and stop trying.
# Same reasoning as retry-exhaustion for rate limits: a single bad answer proves
# nothing, and a permanent accusation from one sample is how banners lose trust.
UNUSABLE_OUTPUT_STREAK = 3

# Recorded but not the user's fault to fix, and never a reason to refuse a key.
KEY_ERRORS_TRANSIENT = (KEY_ERROR_RATE_LIMITED, KEY_ERROR_PROVIDER_UNAVAILABLE)

# States where another call would fail exactly as the last one did. The worker
# skips scoring entirely rather than spending the user's quota to relearn it.
# Every one of these is cleared by a user action (change the model, re-save the
# key) or by any success, so this can't deadlock.
KEY_ERRORS_BLOCKING = (
    KEY_ERROR_INVALID_MODEL,
    KEY_ERROR_INVALID_KEY,
    KEY_ERROR_UNUSABLE_OUTPUT,
)

# Verdicts about one MODEL rather than the whole key. A key carries two models —
# analysis and writing — so these are recorded with last_error_model and only
# apply to calls using that model. Without the split, a retired writing model
# would block scoring, and a scoring success would erase a real writing failure.
# invalid_key and provider_unavailable are about the account or the provider and
# apply to every model on the key. rate_limited is model-scoped because some
# providers (Gemini) meter quota per model.
KEY_ERRORS_MODEL_SCOPED = (
    KEY_ERROR_INVALID_MODEL,
    KEY_ERROR_UNUSABLE_OUTPUT,
    KEY_ERROR_RATE_LIMITED,
)

# Which of a key's two models a call uses. Analysis output is read only by the
# user (scoring, research, résumé parsing, the email agent); writing output may
# reach an employer (application answers, tailored résumés, interview prep).
MODEL_PURPOSE_ANALYSIS = "analysis"
MODEL_PURPOSE_WRITING = "writing"


# ── Users ────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id                  = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    email               = Column(String(255), unique=True, nullable=False, index=True)
    password_hash       = Column(String(255), nullable=False)
    full_name           = Column(String(255), nullable=True)
    is_approved         = Column(Boolean, default=False)
    is_admin            = Column(Boolean, default=False)
    must_change_password = Column(Boolean, default=False)
    # Explicitly-chosen active LLM key. NULL = fall back to priority order
    # (Anthropic → OpenAI → Google → xAI → Groq). Set via the API Keys radio button.
    selected_llm_provider = Column(Enum(LLMProvider), nullable=True)
    created_at          = Column(DateTime(timezone=True), default=utcnow)
    updated_at          = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Relationships
    reviews     = relationship("UserJobReview", back_populates="user", cascade="all, delete-orphan")
    criteria    = relationship("Criteria", back_populates="user", cascade="all, delete-orphan")
    profiles    = relationship("Profile", back_populates="user", cascade="all, delete-orphan")
    api_keys    = relationship("UserAPIKey", back_populates="user", cascade="all, delete-orphan")
    connections = relationship("LinkedInConnection", back_populates="user", cascade="all, delete-orphan")
    recruiters  = relationship("Recruiter", back_populates="user", cascade="all, delete-orphan")
    # Email agent
    inbox_emails      = relationship("InboxEmail", back_populates="user", cascade="all, delete-orphan")
    inbox_postings    = relationship("InboxPosting", back_populates="user", cascade="all, delete-orphan")
    inbox_interactions = relationship("InboxInteraction", back_populates="user", cascade="all, delete-orphan")
    agent_api_keys    = relationship("AgentAPIKey", back_populates="user", cascade="all, delete-orphan")
    email_credential  = relationship("EmailCredential", back_populates="user", cascade="all, delete-orphan", uselist=False)
    agent_settings    = relationship("AgentSettings", back_populates="user", cascade="all, delete-orphan", uselist=False)
    slack_connection  = relationship("SlackConnection", back_populates="user", cascade="all, delete-orphan", uselist=False)
    hitl_decisions    = relationship("HitlDecision", back_populates="user", cascade="all, delete-orphan")
    generation_jobs   = relationship("GenerationJob", back_populates="user", cascade="all, delete-orphan")
    oauth_grants      = relationship("OAuthGrant", back_populates="user", cascade="all, delete-orphan")
    agent_runs        = relationship("AgentRun", back_populates="user", cascade="all, delete-orphan")


# ── Shared job pool ──────────────────────────────────────────

class Job(Base):
    """A raw job posting from any source. Shared across all users."""
    __tablename__ = "jobs"

    id              = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    external_id     = Column(String(255), nullable=True)
    source          = Column(String(50), nullable=False, default=JobSource.MANUAL.value)

    title           = Column(String(255), nullable=False)
    company         = Column(String(255), nullable=False)
    location        = Column(String(255), nullable=True)
    remote          = Column(Boolean, default=False)
    salary_min      = Column(Integer, nullable=True)
    salary_max      = Column(Integer, nullable=True)
    salary_currency = Column(String(10), default="USD")
    description     = Column(Text, nullable=True)
    url             = Column(String(2048), nullable=False)
    # company|title|city, normalised (app/dedup.py) — how a re-listed job is
    # recognised as one the user already has.
    match_key       = Column(String(255), nullable=True, index=True)

    date_posted     = Column(DateTime(timezone=True), nullable=True)
    date_scraped    = Column(DateTime(timezone=True), default=utcnow)
    # Consecutive company-board scrapes in which this posting was NOT returned.
    # Only ever touched for board sources (ashby/greenhouse/lever), and only when
    # the board was actually read — see /jobs/board-sync. Two strikes expires it,
    # so a single bad scrape can't clear a company.
    board_missing_count = Column(Integer, nullable=False, server_default="0", default=0)

    # Relationships
    user_reviews = relationship("UserJobReview", back_populates="job", cascade="all, delete-orphan")


# ── Per-user job data ────────────────────────────────────────

class UserJobReview(Base):
    """
    Per-user view of a job: AI scores, application status, notes, timeline.
    One row per (user, job) pair.
    """
    __tablename__ = "user_job_reviews"
    __table_args__ = (UniqueConstraint("user_id", "job_id", name="uq_user_job"),)

    id      = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id  = Column(Uuid(), ForeignKey("jobs.id",  ondelete="CASCADE"), nullable=False, index=True)

    # AI review (populated by ai-reviewer service)
    ai_score        = Column(Float, nullable=True)
    ai_summary      = Column(Text, nullable=True)
    ai_pros         = Column(JSON, nullable=True)
    ai_cons         = Column(JSON, nullable=True)
    skills_rank     = Column(Integer, nullable=True)
    experience_rank = Column(Integer, nullable=True)
    location_rank   = Column(Integer, nullable=True)
    education_rank  = Column(Integer, nullable=True)
    salary_rank     = Column(Integer, nullable=True)
    recommended     = Column(Boolean, nullable=True)
    ai_reviewed_at  = Column(DateTime(timezone=True), nullable=True)

    # Application tracking
    status       = Column(Enum(JobStatus), nullable=False, default=JobStatus.NEW)
    notes        = Column(Text, nullable=True)
    date_applied = Column(DateTime(timezone=True), nullable=True)

    # Network — does the user know someone at this company?
    has_contact      = Column(Boolean, default=False)
    # The user's own "come back to this" marker — not the AI's `recommended`.
    # Starred reviews skip the guess-based expiry rules and are never deleted by
    # cleanup; see _do_expire / _do_cleanup.
    starred          = Column(Boolean, nullable=False, server_default="false", default=False)
    contact_notes    = Column(Text, nullable=True)   # "Sarah at Acme, 2nd-degree via John"

    # Recruiter who sourced this role (optional). SET NULL so deleting a recruiter
    # never deletes the job — it just unlinks.
    recruiter_id = Column(
        Uuid(), ForeignKey("recruiters.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # AI-generated per-job content
    research_summary     = Column(Text, nullable=True)
    # What the user said to steer the latest research run ("the company is interface.ai").
    research_guidance    = Column(Text, nullable=True)
    application_answers  = Column(JSON, nullable=True)  # {str(template_idx): answer}
    interview_questions  = Column(JSON, nullable=True)  # [{id, category, question, coaching, story_refs, notes}]
    # Per-job tailored résumé (Phase 2): {original, tailored, changes[], status,
    # model, generated_at, total_years}. Snapshot — not mutated when the base résumé changes.
    resume_tailor        = Column(JSON, nullable=True)
    # Per-job print/format override (Phase 4): {template, fontPt, density, marginIn,
    # accent, forceBreakBefore[]}. Falls back to the profile default when null.
    resume_print_settings = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Relationships
    user     = relationship("User", back_populates="reviews")
    job      = relationship("Job", back_populates="user_reviews")
    recruiter = relationship("Recruiter", back_populates="jobs")
    generation_jobs = relationship(
        "GenerationJob", back_populates="review", cascade="all, delete-orphan",
    )
    timeline = relationship(
        "TimelineEvent", back_populates="review",
        cascade="all, delete-orphan",
        order_by="TimelineEvent.occurred_at",
    )


# ── Background generation (research, résumé tailoring) ──────
#
# One row per request. The work runs in the API process after the response is
# sent (app/generation_jobs.py); the row is how the page — or an MCP client —
# finds out whether it finished. Plain strings, not native enums: see the enum
# migration gotchas in CLAUDE.md.

GENERATION_KIND_RESEARCH = "research"
GENERATION_KIND_TAILOR = "tailor"
GENERATION_KINDS = (GENERATION_KIND_RESEARCH, GENERATION_KIND_TAILOR)

GENERATION_QUEUED = "queued"
GENERATION_RUNNING = "running"
GENERATION_DONE = "done"
GENERATION_FAILED = "failed"
GENERATION_ACTIVE = (GENERATION_QUEUED, GENERATION_RUNNING)

GENERATION_SOURCE_WEB = "web"


class GenerationJob(Base):
    """A research or tailor run the user asked for, and how it went."""
    __tablename__ = "generation_jobs"
    __table_args__ = (
        # "One active run per user per kind" is enforced HERE, not only by the
        # check in generation_jobs.start(): two requests can both pass that check
        # and both insert, and the second run would bill the user's key twice —
        # easy to provoke once an MCP client retries. The partial unique index
        # makes the database the arbiter; start() turns the loser's
        # IntegrityError into "attach" or 409.
        Index("uq_generation_jobs_active", "user_id", "kind", unique=True,
              postgresql_where=text("status IN ('queued', 'running')"),
              sqlite_where=text("status IN ('queued', 'running')")),
    )

    id        = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id   = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    review_id = Column(Uuid(), ForeignKey("user_job_reviews.id", ondelete="CASCADE"), nullable=False, index=True)
    kind      = Column(String(20), nullable=False)      # GENERATION_KINDS
    status    = Column(String(20), nullable=False, default=GENERATION_QUEUED)
    # Who asked: "web" today; the MCP server will name itself, so the timeline
    # can say so and caps can be reasoned about per source.
    source    = Column(String(20), nullable=False, default=GENERATION_SOURCE_WEB)
    # User-facing reason when status is failed — the same text the foreground
    # request used to return as an HTTP error detail.
    error     = Column(Text, nullable=True)

    created_at  = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    started_at  = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)

    user   = relationship("User", back_populates="generation_jobs")
    review = relationship("UserJobReview", back_populates="generation_jobs")


# ── OAuth: AI assistants connecting as the user ──────────────
#
# Job Radar is the authorization server for its own MCP connector
# (app/oauth.py). Clients are the vendors' hosted assistants only — registered
# by DCR or identified by a Client ID Metadata Document, and in both cases
# admitted solely by their redirect URI matching the vendor allowlist.

OAUTH_SCOPE_JOBS_READ = "jobs:read"
OAUTH_SCOPE_JOBS_WRITE = "jobs:write"
OAUTH_SCOPE_GENERATE = "generate"
OAUTH_SCOPES = {
    OAUTH_SCOPE_JOBS_READ:  "See your jobs, scores, notes and research",
    OAUTH_SCOPE_JOBS_WRITE: "Star jobs, change their status, add notes",
    OAUTH_SCOPE_GENERATE:   "Run company research and résumé tailoring (bills your AI key)",
}

OAUTH_CLIENT_DCR = "dcr"
OAUTH_CLIENT_CIMD = "cimd"

OAUTH_TOKEN_ACCESS = "access"
OAUTH_TOKEN_REFRESH = "refresh"


class OAuthClient(Base):
    """A registered assistant. `id` is the client_id: a random string for DCR,
    the metadata document's URL for CIMD. `vendor` is derived from the
    allowlisted redirect URIs, never from what the client called itself."""
    __tablename__ = "oauth_clients"

    id            = Column(String(512), primary_key=True)
    kind          = Column(String(10), nullable=False)          # dcr | cimd
    vendor        = Column(String(20), nullable=False)          # anthropic | openai | google | xai
    client_name   = Column(String(100), nullable=True)          # self-asserted; shown second
    redirect_uris = Column(JSON, nullable=False)                # list[str], all allowlisted
    created_at    = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    # CIMD only: when the document was last fetched; refetched after a day.
    metadata_fetched_at = Column(DateTime(timezone=True), nullable=True)


class OAuthAuthorizationCode(Base):
    """One consent, redeemable once within minutes. Only the hash is stored."""
    __tablename__ = "oauth_authorization_codes"

    code_hash      = Column(String(64), primary_key=True)
    client_id      = Column(String(512), ForeignKey("oauth_clients.id", ondelete="CASCADE"), nullable=False)
    user_id        = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    redirect_uri   = Column(String(2048), nullable=False)
    scope          = Column(String(200), nullable=False)
    code_challenge = Column(String(128), nullable=False)        # PKCE S256 only
    resource       = Column(String(512), nullable=True)         # RFC 8707, echoed if sent
    expires_at     = Column(DateTime(timezone=True), nullable=False)
    used_at        = Column(DateTime(timezone=True), nullable=True)


class OAuthGrant(Base):
    """What the user agreed to for one client — the row behind a 'Connected app'.
    Revoking it kills every token issued under it."""
    __tablename__ = "oauth_grants"

    id           = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id      = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    client_id    = Column(String(512), ForeignKey("oauth_clients.id", ondelete="CASCADE"), nullable=False, index=True)
    scope        = Column(String(200), nullable=False)
    created_at   = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at   = Column(DateTime(timezone=True), nullable=True)

    user   = relationship("User", back_populates="oauth_grants")
    client = relationship("OAuthClient")
    tokens = relationship("OAuthToken", back_populates="grant", cascade="all, delete-orphan")


class OAuthToken(Base):
    """An access or refresh token, stored hashed. A refresh token is single-use:
    rotating it sets `replaced_by`, and presenting it again after that is taken
    as theft — the whole grant is revoked."""
    __tablename__ = "oauth_tokens"

    id          = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    grant_id    = Column(Uuid(), ForeignKey("oauth_grants.id", ondelete="CASCADE"), nullable=False, index=True)
    kind        = Column(String(10), nullable=False)             # access | refresh
    token_hash  = Column(String(64), nullable=False, unique=True, index=True)
    expires_at  = Column(DateTime(timezone=True), nullable=False)
    created_at  = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    revoked_at  = Column(DateTime(timezone=True), nullable=True)
    replaced_by = Column(Uuid(), nullable=True)

    grant = relationship("OAuthGrant", back_populates="tokens")


class AssistantAction(Base):
    """One thing a connected AI assistant did to the user's account — the
    counter behind the daily limits (app/assistant.py) and an audit trail.
    The user's own clicks are never logged here or limited."""
    __tablename__ = "assistant_actions"

    id         = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id    = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    grant_id   = Column(Uuid(), ForeignKey("oauth_grants.id", ondelete="SET NULL"), nullable=True)
    vendor     = Column(String(20), nullable=False)
    action     = Column(String(20), nullable=False)      # research | tailor | remove
    review_id  = Column(Uuid(), ForeignKey("user_job_reviews.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (Index("ix_assistant_actions_user_action_time", "user_id", "action", "created_at"),)


class TimelineEvent(Base):
    """An event in a user's job application journey."""
    __tablename__ = "timeline_events"

    id        = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    review_id = Column(Uuid(), ForeignKey("user_job_reviews.id", ondelete="CASCADE"), nullable=False)
    event_type  = Column(String(50), nullable=False)
    description = Column(Text, nullable=True)
    occurred_at = Column(DateTime(timezone=True), default=utcnow)

    review = relationship("UserJobReview", back_populates="timeline")


# ── Per-user criteria & profile ──────────────────────────────

class Criteria(Base):
    __tablename__ = "criteria"

    id      = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name    = Column(String(100), nullable=False, default="default")
    is_active = Column(Boolean, default=True)

    job_titles           = Column(JSON, nullable=True)
    search_locations     = Column(JSON, nullable=True)
    work_style           = Column(String(20), default="any")
    home_city            = Column(String(255), nullable=True)
    max_commute_miles    = Column(Integer, nullable=True)
    min_salary           = Column(Integer, nullable=True)
    excluded_companies   = Column(JSON, nullable=True)
    target_companies     = Column(JSON, nullable=True)
    extra_instructions   = Column(Text, nullable=True)   # deprecated — use scoring_prompt
    scoring_prompt       = Column(Text, nullable=True)
    research_prompt      = Column(Text, nullable=True)
    application_templates = Column(JSON, nullable=True)  # [{label, prompt}]
    voice_guidelines     = Column(Text, nullable=True)
    # User-loadable writing skills: [{id, name, content, enabled, scopes}]. Each is a
    # block of style rules appended to the prompts named in its `scopes`, always
    # BELOW the locked contracts so it can never override them.
    writing_skills       = Column(JSON, nullable=True)
    interview_prep_prompt = Column(Text, nullable=True)
    resume_tailor_prompt  = Column(Text, nullable=True)  # editable style prompt (honesty core is server-side, not here)
    # Legacy columns preserved for data migration
    required_skills      = Column(JSON, nullable=True)
    preferred_skills     = Column(JSON, nullable=True)
    nice_to_have_skills  = Column(JSON, nullable=True)
    locations            = Column(JSON, nullable=True)
    remote_only          = Column(Boolean, default=False)
    years_experience     = Column(Integer, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="criteria")


class Profile(Base):
    __tablename__ = "profiles"

    id      = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name    = Column(String(100), nullable=False, default="default")
    is_active = Column(Boolean, default=True)

    full_name          = Column(String(255), nullable=True)
    location           = Column(String(255), nullable=True)
    resume_text        = Column(Text, nullable=True)
    summary            = Column(Text, nullable=True)
    skills             = Column(JSON, nullable=True)
    education          = Column(Text, nullable=True)
    desired_salary     = Column(Integer, nullable=True)
    commute_preference = Column(String(255), nullable=True)
    extra_context      = Column(Text, nullable=True)
    career_stories     = Column(JSON, nullable=True)  # [{title, content}]

    # Résumé tailoring (Phase 1): structured parse of resume_text + freshness flag.
    # resume_structured is the parsed sections JSON; stale=True means resume_text
    # changed since the last parse (re-ingest lazily on next tailor).
    resume_structured       = Column(JSON, nullable=True)
    resume_structured_stale = Column(Boolean, nullable=False, default=True)
    # Default print/format "knobs" (Phase 4): {template, fontPt, density, marginIn,
    # accent}. Per-job copies (UserJobReview.resume_print_settings) override this.
    resume_template_settings = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="profiles")


# ── Per-user API keys ────────────────────────────────────────

class UserAPIKey(Base):
    """Encrypted API keys per user per provider."""
    __tablename__ = "user_api_keys"
    __table_args__ = (UniqueConstraint("user_id", "provider", name="uq_user_provider"),)

    id            = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id       = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    provider      = Column(Enum(LLMProvider), nullable=False)
    encrypted_key   = Column(Text, nullable=False)   # Fernet-encrypted, never plaintext
    preferred_model = Column(String(100), nullable=True)  # LiteLLM model string, e.g. "gpt-4o"
    # The ANALYSIS model is preferred_model (named before there were two). The
    # WRITING model is for text an employer may read; NULL means "same as
    # analysis", so a key behaves exactly as before until the user chooses.
    writing_model   = Column(String(100), nullable=True)
    # Last PERMANENT provider rejection for this key (see KEY_ERROR_* above).
    # Set by whoever made the call, cleared on the next success or on re-save.
    # NULL means "no known problem" — it is not evidence that the key works.
    last_error_kind = Column(String(32), nullable=True)
    last_error      = Column(Text, nullable=True)
    last_error_at   = Column(DateTime(timezone=True), nullable=True)
    # The model a KEY_ERRORS_MODEL_SCOPED verdict is about. NULL for key-wide
    # verdicts, and for rows recorded before two models existed — both of which
    # apply to every model on the key.
    last_error_model = Column(String(100), nullable=True)
    # Consecutive unparseable responses. Reset by any success or by any other
    # kind of failure — "consecutive" has to mean consecutive or the threshold
    # is meaningless.
    unusable_streak = Column(Integer, nullable=False, server_default="0", default=0)
    created_at      = Column(DateTime(timezone=True), default=utcnow)
    updated_at      = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="api_keys")


# ── LinkedIn connections ─────────────────────────────────────

class LinkedInConnection(Base):
    """Imported from LinkedIn data export (Connections.csv)."""
    __tablename__ = "linkedin_connections"

    id           = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id      = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    first_name   = Column(String(100), nullable=True)
    last_name    = Column(String(100), nullable=True)
    email        = Column(String(255), nullable=True)
    company      = Column(String(255), nullable=True, index=True)
    position     = Column(String(255), nullable=True)
    connected_on = Column(String(50), nullable=True)   # raw CSV text, shown as-is
    # Parsed from connected_on at import so the column can be SORTED. The raw
    # string sorts wrong ("07 Apr 2026" < "08 Feb 2019"), and LinkedIn's format
    # varies by region, so the parse is best-effort and this stays nullable.
    connected_at = Column(Date(), nullable=True)
    # The CSV's own "URL" column — the public LinkedIn profile. UNTRUSTED: it
    # arrives in a user-uploaded file and is rendered as an href, so the importer
    # accepts http(s) only (a javascript: URL here would be stored XSS).
    profile_url  = Column(String(500), nullable=True)
    created_at   = Column(DateTime(timezone=True), default=utcnow)

    user = relationship("User", back_populates="connections")


# Recruiter CRM — status/type kept as plain strings (validated in schemas) to
# avoid native-enum migration overhead; values mirror the Literals in schemas.
RECRUITER_STATUSES = ("active", "ghosted", "archived", "do_not_contact")
RECRUITER_TYPES = ("agency", "in_house")


class Recruiter(Base):
    """A recruiter the user has connected with (manual entry or confirmed from an
    inbox recruiter_outreach email). Linked to the jobs they sourced via
    UserJobReview.recruiter_id."""
    __tablename__ = "recruiters"

    id           = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id      = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name         = Column(String(200), nullable=False)
    email        = Column(String(255), nullable=True, index=True)
    phone        = Column(String(50), nullable=True)
    title        = Column(String(200), nullable=True)            # e.g. "Senior Technical Recruiter"
    employer     = Column(String(200), nullable=True)            # their own firm
    companies_represented = Column(JSON, nullable=True)          # list[str] — agency clients
    linkedin_url = Column(String(500), nullable=True)
    type         = Column(String(20), nullable=True)             # 'agency' | 'in_house'
    status       = Column(String(20), nullable=False, default="active")
    last_contacted = Column(Date, nullable=True)
    notes        = Column(Text, nullable=True)
    created_at   = Column(DateTime(timezone=True), default=utcnow)
    updated_at   = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="recruiters")
    # SET NULL at the DB; passive_deletes lets the DB handle unlink on delete.
    jobs = relationship("UserJobReview", back_populates="recruiter", passive_deletes=True)


# ── Email agent — enums ──────────────────────────────────────

class EmailCategory(str, enum.Enum):
    RECRUITER_OUTREACH       = "recruiter_outreach"
    APPLICATION_CONFIRMATION = "application_confirmation"
    JOB_ALERT                = "job_alert"
    NETWORK_NOTIFICATION     = "network_notification"


class EmailStatus(str, enum.Enum):
    PENDING      = "pending"
    PROCESSED    = "processed"
    NEEDS_REVIEW = "needs_review"
    DISCARDED    = "discarded"


class ImportStatus(str, enum.Enum):
    PENDING   = "pending"
    IMPORTED  = "imported"
    DISMISSED = "dismissed"


class EmailProvider(str, enum.Enum):
    GMAIL = "gmail"
    IMAP  = "imap"


class HitlStatus(str, enum.Enum):
    PENDING   = "pending"
    RESOLVED  = "resolved"
    ABANDONED = "abandoned"


class AgentRunStatus(str, enum.Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED  = "failed"


class AgentEnvironment(str, enum.Enum):
    LOCAL = "local"
    CLOUD = "cloud"


def value_enum(py_enum):
    """SQLAlchemy Enum that persists each member's ``.value`` (lowercase) rather
    than its ``.name`` (uppercase, SQLAlchemy's default).

    The native PG enum types created in migration 0011 use the lowercase values
    (e.g. ``'cloud'``), so the default name-based persistence sends ``'CLOUD'``
    and Postgres rejects it (InvalidTextRepresentation). ``values_callable``
    aligns both the write and read paths with the native type's values.

    Only used for the email-agent tables, whose native enum types this matches.
    JobStatus / LLMProvider columns are VARCHAR-backed and intentionally keep the
    default name-based behaviour to preserve existing data.
    """
    return Enum(py_enum, values_callable=lambda obj: [m.value for m in obj])


# ── Email agent — tables ─────────────────────────────────────

class InboxEmail(Base):
    """One row per processed source email. Idempotent on (user_id, message_id)."""
    __tablename__ = "inbox_emails"
    __table_args__ = (UniqueConstraint("user_id", "message_id", name="uq_inbox_user_message"),)

    id                 = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id            = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    message_id         = Column(Text, nullable=False)   # RFC 822 Message-ID
    subject            = Column(Text, nullable=False)
    sender             = Column(Text, nullable=False)
    received_at        = Column(DateTime(timezone=True), nullable=False)
    category           = Column(value_enum(EmailCategory), nullable=False)
    confidence         = Column(Float, nullable=False)
    raw_extracted_json = Column(JSON, nullable=True)
    validation_attempts = Column(Integer, nullable=False, default=0)
    escalation_reason  = Column(Text, nullable=True)
    status             = Column(value_enum(EmailStatus), nullable=False, default=EmailStatus.PENDING)
    langfuse_trace_id  = Column(Text, nullable=True)
    created_at         = Column(DateTime(timezone=True), default=utcnow)

    user     = relationship("User", back_populates="inbox_emails")
    postings = relationship("InboxPosting", back_populates="inbox_email", cascade="all, delete-orphan")
    interactions = relationship("InboxInteraction", back_populates="inbox_email", cascade="all, delete-orphan")


class InboxPosting(Base):
    """One row per extracted job posting from an email. Capped at 30 per email (enforced in API)."""
    __tablename__ = "inbox_postings"
    __table_args__ = (
        # Phase B (spec §3.6): the cloud agent's only cross-email duplicate
        # memory. Partial, so rows without a key are never constrained.
        Index("uq_inbox_postings_user_dedup_key", "user_id", "dedup_key", unique=True,
              postgresql_where=text("dedup_key IS NOT NULL"),
              sqlite_where=text("dedup_key IS NOT NULL")),
    )

    id             = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    inbox_email_id = Column(Uuid(), ForeignKey("inbox_emails.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id        = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    company        = Column(Text, nullable=False)
    role           = Column(Text, nullable=False)
    link           = Column(Text, nullable=True)   # http/https only, validated at write (C2)
    # Job details — recruiter postings only, for pre-filling Add Job (spec §3.5).
    # salary_* are annual; the agent annualizes hourly rates at 2,080 h. The
    # description is email body text: the one deliberate exception to content
    # minimization (2026-10-23). Never returned in inbox lists — only by
    # GET /agent/inbox/postings/{id}.
    location       = Column(Text, nullable=True)
    remote         = Column(Boolean, nullable=True)
    salary_min     = Column(Integer, nullable=True)
    salary_max     = Column(Integer, nullable=True)
    description    = Column(Text, nullable=True)
    # The agent's stable identity for this posting across emails (spec §3.6):
    # linkedin:<id> · glassdoor:<id> · indeed:<jk> · url:<host+path> · ct:<company>|<title>.
    # Unique per user (Phase B): a repeat is skipped on insert, not stored twice.
    dedup_key      = Column(String(300), nullable=True)
    action_required    = Column(Boolean, nullable=False, default=False)
    possible_duplicate = Column(Boolean, nullable=False, default=False)
    matched_review_id  = Column(Uuid(), ForeignKey("user_job_reviews.id", ondelete="SET NULL"), nullable=True)
    import_status      = Column(value_enum(ImportStatus), nullable=False, default=ImportStatus.PENDING)
    imported_review_id = Column(Uuid(), ForeignKey("user_job_reviews.id", ondelete="SET NULL"), nullable=True)
    created_at         = Column(DateTime(timezone=True), default=utcnow)

    user        = relationship("User", back_populates="inbox_postings")
    inbox_email = relationship("InboxEmail", back_populates="postings")


class InboxInteraction(Base):
    """One row per application-status-update email."""
    __tablename__ = "inbox_interactions"

    id             = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    inbox_email_id = Column(Uuid(), ForeignKey("inbox_emails.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id        = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    matched_review_id = Column(Uuid(), ForeignKey("user_job_reviews.id", ondelete="SET NULL"), nullable=True)
    match_confidence  = Column(Float, nullable=True)   # null = no match
    previous_status   = Column(Enum(JobStatus), nullable=True)
    new_status        = Column(Enum(JobStatus), nullable=True)  # writable subset enforced in API (C1)
    applied_at        = Column(DateTime(timezone=True), nullable=True)
    created_at        = Column(DateTime(timezone=True), default=utcnow)

    user        = relationship("User", back_populates="inbox_interactions")
    inbox_email = relationship("InboxEmail", back_populates="interactions")


class AgentAPIKey(Base):
    """Per-user agent auth key. User derived from key; user_id never trusted from request (H1)."""
    __tablename__ = "agent_api_keys"

    id           = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id      = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    key_hash     = Column(Text, nullable=False, unique=True, index=True)
    key_hint     = Column(Text, nullable=False)   # last 4 chars for display
    created_at   = Column(DateTime(timezone=True), default=utcnow)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    revoked      = Column(Boolean, nullable=False, default=False)

    user = relationship("User", back_populates="agent_api_keys")


class EmailCredential(Base):
    """Per-user mailbox credentials, encrypted with ENCRYPTION_KEY (C3/H5)."""
    __tablename__ = "email_credentials"

    id             = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id        = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    provider       = Column(value_enum(EmailProvider), nullable=False)
    encrypted_blob = Column(Text, nullable=False)   # Fernet via ENCRYPTION_KEY, never SECRET_KEY
    folder_root          = Column(Text, nullable=True)
    folder_interaction   = Column(Text, nullable=True)
    folder_postings      = Column(Text, nullable=True)
    folder_social        = Column(Text, nullable=True)
    folder_unprocessed   = Column(Text, nullable=True)
    enabled        = Column(Boolean, nullable=False, server_default="true")  # per-user pause (JR-5)
    # Cloud agent email policy (spec §3.6), sent as `email_policy` in the cloud
    # config. NULL = not set: the field is omitted and the agent uses its own
    # default. An empty domain list is NOT the same as NULL — it means "allow
    # any sender" — so the column is JSON, never coerced.
    allowed_sender_domains = Column(JSON, nullable=True)
    require_sender_auth    = Column(Boolean, nullable=True)
    zero_postings_action   = Column(String(20), nullable=True)
    # Mail servers whose Authentication-Results header the agent trusts for the
    # DMARC check. NULL = the agent's defaults (Proton, Gmail) — which would
    # reject every email for a user on any other IMAP host while
    # require_sender_auth is on, so they must be able to name their own.
    trusted_authserv_ids   = Column(JSON, nullable=True)
    # Mailbox retention (spec §3.8): mail in Social / Postings older than N days
    # goes to the provider's Trash (starred kept). NULL = off; else 1–365.
    retention_social_days   = Column(Integer, nullable=True)
    retention_postings_days = Column(Integer, nullable=True)
    created_at     = Column(DateTime(timezone=True), default=utcnow)
    updated_at     = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="email_credential", uselist=False)


class AgentSettings(Base):
    """Per-user email agent settings, served by GET /agent/settings (spec §2.4) to
    local and cloud agents alike — a local agent may have no EmailCredential row.

    NEVER a secret here [H6a]: the endpoint is reachable from outside the cluster.
    Never an operator guard either (spend ceiling, emails per run, …) — a user must
    not be able to raise their own spend [H4].

    Every column is nullable, and NULL means "not set": the field is omitted from
    the response and the agent falls back to its own .env, then its default. That
    is what lets a local agent move off .env one setting at a time. An empty list
    is NOT the same as NULL (an empty allowed-sender list means "allow any").

    The email-policy and retention columns still on EmailCredential were copied
    here by migration 0040 and are no longer read; drop them in a later migration.
    """
    __tablename__ = "agent_settings"

    id      = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)

    # sorter (spec §3.7)
    sorter_enabled         = Column(Boolean, nullable=True)
    sorter_min_confidence  = Column(Float, nullable=True)
    sorter_min_margin      = Column(Float, nullable=True)
    bulk_recruiter_domains = Column(JSON, nullable=True)

    # email_policy (spec §3.6)
    allowed_sender_domains = Column(JSON, nullable=True)
    require_sender_auth    = Column(Boolean, nullable=True)
    zero_postings_action   = Column(String(20), nullable=True)
    trusted_authserv_ids   = Column(JSON, nullable=True)
    dedup_window_days      = Column(Integer, nullable=True)
    max_email_age_days     = Column(Integer, nullable=True)   # the agent caps it at the operator's limit

    # retention (spec §3.8): NULL = off
    retention_social_days   = Column(Integer, nullable=True)
    retention_postings_days = Column(Integer, nullable=True)

    # staffing (spec §3.9). Its `criteria` block is read live from the active
    # Criteria row and its `writing_skills` from the skills scoped email_draft —
    # neither is stored here, so they can't drift.
    staffing_enabled          = Column(Boolean, nullable=True)
    staffing_auto_draft       = Column(Boolean, nullable=True)
    staffing_excluded_sender_domains = Column(JSON, nullable=True)
    staffing_allowed_employment_types = Column(JSON, nullable=True)
    staffing_draft_score_threshold = Column(Float, nullable=True)
    staffing_dedup_window_days = Column(Integer, nullable=True)
    staffing_mark_read        = Column(JSON, nullable=True)   # {sorter category: bool}
    staffing_draft_prompt     = Column(Text, nullable=True)
    staffing_slack_notify     = Column(Boolean, nullable=True)

    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="agent_settings", uselist=False)


class SlackConnection(Base):
    """Per-user Slack workspace install (OAuth v2). The bot token is workspace-scoped
    and encrypted with ENCRYPTION_KEY; the channel is where the agent posts (JR-6)."""
    __tablename__ = "slack_connections"

    id                   = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id              = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    encrypted_bot_token  = Column(Text, nullable=False)   # xoxb-… Fernet via ENCRYPTION_KEY
    team_id              = Column(String(64), nullable=True)
    team_name            = Column(String(255), nullable=True)
    bot_user_id          = Column(String(64), nullable=True)
    scopes               = Column(Text, nullable=True)
    channel_id           = Column(String(64), nullable=True)   # chosen post target
    channel_name         = Column(String(255), nullable=True)
    created_at           = Column(DateTime(timezone=True), default=utcnow)
    updated_at           = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="slack_connection", uselist=False)


class HitlDecision(Base):
    """Interactive HITL resolution record (C4)."""
    __tablename__ = "hitl_decisions"

    id               = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id          = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    hitl_id          = Column(Text, nullable=False, unique=True, index=True)  # agent checkpoint correlator
    status           = Column(value_enum(HitlStatus), nullable=False, default=HitlStatus.PENDING)
    choice_review_id = Column(Uuid(), ForeignKey("user_job_reviews.id", ondelete="SET NULL"), nullable=True)
    created_at       = Column(DateTime(timezone=True), default=utcnow)
    resolved_at      = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="hitl_decisions")


class AgentRun(Base):
    """Operational heartbeat — counts only, no email content (H2)."""
    __tablename__ = "agent_runs"

    id                    = Column(Uuid(), primary_key=True, default=uuid.uuid4)
    user_id               = Column(Uuid(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    environment           = Column(value_enum(AgentEnvironment), nullable=False)
    agent_version         = Column(Text, nullable=False)
    status                = Column(value_enum(AgentRunStatus), nullable=False)
    started_at            = Column(DateTime(timezone=True), nullable=False)
    finished_at           = Column(DateTime(timezone=True), nullable=True)
    emails_processed      = Column(Integer, nullable=False, default=0)
    postings_created      = Column(Integer, nullable=False, default=0)
    interactions_recorded = Column(Integer, nullable=False, default=0)
    escalations           = Column(Integer, nullable=False, default=0)
    retries               = Column(Integer, nullable=False, default=0)
    error_summary         = Column(Text, nullable=True)
    # Spooled while Job Radar was unreachable and delivered later. Accurate
    # about when it ran; marks the outage for the dashboard (app/agent_health.py).
    late                  = Column(Boolean, nullable=False, default=False, server_default="false")

    user = relationship("User", back_populates="agent_runs")


class AppSetting(Base):
    """Global runtime-mutable key/value settings (admin-controlled feature flags).

    Absent key ⇒ the flag's code-level default applies (see app/feature_flags.py),
    so no seed rows are needed and new flags require no migration.
    """
    __tablename__ = "app_settings"

    key   = Column(String(100), primary_key=True)
    value = Column(JSON, nullable=False)
