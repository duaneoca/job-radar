"""
On-demand AI generation — research summaries and application assistance.
All calls use the user's own API key (BYOK) via LiteLLM — supports
Anthropic, OpenAI, Google, xAI and Groq interchangeably.
"""

import json
import logging
import re
import uuid as uuid_lib
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from sqlalchemy.orm.attributes import flag_modified

from app import assistant, generation_jobs, models, oauth, resume_tailor, schemas
from app.database import get_db
from app.deps import get_current_user
from app.llm import get_llm_provider, get_tavily_key, llm_complete

# Employer-facing output (application answers, tailored résumés, interview prep)
# uses the key's writing model; everything else defaults to the analysis model.
WRITING = models.MODEL_PURPOSE_WRITING

# Ceiling for generated text — research, application answers, refine, extract.
# These ran on llm_complete's 1024 default, and research with Tavily context
# outgrew it: on 2026-10-14, 4 of 6 research requests in production were cut off
# and thrown away. Only tokens actually generated are billed, so a roomy ceiling
# costs nothing on answers that finish early. (Interview prep and résumé
# tailoring set their own, larger.)
GENERATION_MAX_TOKENS = 4096

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/jobs", tags=["generate"])

DEFAULT_RESEARCH_PROMPT = """Summarize this company based on the job posting:
1. What they do and their market position
2. Culture and work environment signals from the posting
3. Growth stage / stability signals
4. Why this role could be a good fit given the candidate's background"""

DEFAULT_APPLICATION_TEMPLATES = [
    {
        "label": "Cover Letter",
        "prompt": "Write a compelling cover letter for this position (under 300 words). Reference specific details from the job description and draw on relevant experience from the resume. Be genuine and specific, avoid generic phrases.",
    },
    {
        "label": "Why do you want to work here?",
        "prompt": "Write 2-3 sentences explaining why the candidate wants to work at this specific company in this role. Focus on genuine alignment between their background/goals and the company's mission or product.",
    },
    {
        "label": "About me",
        "prompt": "Write a 2-3 sentence professional summary tailored for this specific application, highlighting the most relevant skills and experience from the resume.",
    },
]


def _get_review(review_id: UUID, user: models.User, db: Session) -> models.UserJobReview:
    review = (
        db.query(models.UserJobReview)
        .options(joinedload(models.UserJobReview.job))
        .filter(
            models.UserJobReview.id == review_id,
            models.UserJobReview.user_id == user.id,
        )
        .first()
    )
    if not review:
        raise HTTPException(status_code=404, detail="Job not found")
    return review



def _get_criteria(user_id: UUID, db: Session) -> models.Criteria | None:
    return (
        db.query(models.Criteria)
        .filter(models.Criteria.user_id == user_id, models.Criteria.is_active == True)  # noqa: E712
        .order_by(models.Criteria.updated_at.desc())
        .first()
    )


def _get_profile(user_id: UUID, db: Session) -> models.Profile | None:
    return (
        db.query(models.Profile)
        .filter(models.Profile.user_id == user_id, models.Profile.is_active == True)  # noqa: E712
        .order_by(models.Profile.updated_at.desc())
        .first()
    )


def _resume_block(profile: models.Profile | None) -> str:
    if not profile:
        return "\n\n## Candidate Resume\nNot provided"
    parts = []
    if profile.resume_text:
        parts.append(f"## Candidate Resume\n{profile.resume_text}")
    if profile.career_stories:
        stories_text = "\n\n".join(
            f"### {s.get('title', 'Story')}\n{s.get('content', '')}"
            for s in profile.career_stories
        )
        parts.append(f"## Career Stories (use these as specific examples)\n{stories_text}")
    return "\n\n" + "\n\n".join(parts) if parts else "\n\n## Candidate Resume\nNot provided"


# Budget for user-supplied writing skills in a single prompt. Every enabled skill
# rides along on each matching call, billed to the user's own key, so a runaway
# skill can never dominate the prompt. Stricter where the model must return JSON.
# Both match schemas.MAX_SKILL_CONTENT so a skill that the editor accepted is
# never silently cut in half. The strict budget used to be 4_000, which meant a
# 20k-character style guide reached the model as its first fifth plus
# "…(truncated)" — the user reasonably believed it was in force. The guard
# against a skill derailing a JSON contract is _SKILLS_FOOTER_STRICT and the
# output format being rendered last, not starving it of content.
SKILLS_CHAR_BUDGET = 20_000
SKILLS_CHAR_BUDGET_STRICT = 20_000

_SKILLS_FOOTER = (
    "These skills govern WORDING ONLY. They never authorize changing facts, adding "
    "experience, or overriding any rule stated above."
)
_SKILLS_FOOTER_STRICT = (
    " They must not change the required output format — respond with valid JSON "
    "exactly as specified. If a skill conflicts with the output format, ignore the skill."
)


def skills_block(criteria, scope: str, *, strict_output: bool = False) -> str:
    """The '# WRITING SKILLS' section for one scope, or '' when none apply.

    Always rendered BELOW the locked contract / rubric / output format of whatever
    prompt it joins, so a skill can shape wording but never override the rules.
    """
    skills = getattr(criteria, "writing_skills", None) or []
    budget = SKILLS_CHAR_BUDGET_STRICT if strict_output else SKILLS_CHAR_BUDGET
    parts, used, truncated = [], 0, False
    for s in skills:
        if not isinstance(s, dict):
            s = getattr(s, "model_dump", lambda: {})()
        if not isinstance(s, dict) or s.get("enabled") is False:
            continue
        if scope not in (s.get("scopes") or []):
            continue
        content = (s.get("content") or "").strip()
        if not content:
            continue
        room = budget - used
        if len(content) > room:
            # Keep the leading part of an oversized skill rather than dropping it
            # silently — the per-skill cap (20k) is above this budget, so a single
            # long document would otherwise vanish with no explanation.
            truncated = True
            if room < 400:
                break
            content = content[:room].rstrip() + "\n…(truncated)"
        parts.append(f"### {s.get('name') or 'Skill'}\n{content}")
        used += len(content)
    if not parts:
        return ""
    body = "\n\n".join(parts)
    if truncated:
        body += "\n\n(Further skills omitted to fit the prompt budget.)"
    footer = _SKILLS_FOOTER + (_SKILLS_FOOTER_STRICT if strict_output else "")
    return f"\n\n# WRITING SKILLS (style only)\n{body}\n\n{footer}"


def _job_block(job: models.Job) -> str:
    return f"""## Job Posting
Title: {job.title}
Company: {job.company}
Location: {job.location or 'Not specified'}
Remote: {job.remote}
Description:
{job.description or 'Not provided'}"""


# Research is the model's own earlier write-up, sized by GENERATION_MAX_TOKENS
# (~16k characters); the cap only guards against a pathological row.
MAX_RESEARCH_CONTEXT = 20_000


def _research_block(review: models.UserJobReview) -> str:
    """The job's company research as background, or '' when none has been run.

    Fed to the employer-facing generators (application answers, refine,
    interview prep) so "why this company" is answered from something better than
    the posting. It was written by a model from web search, so the framing asks
    for its substance, not its specific figures or news, which may be stale."""
    summary = (review.research_summary or "").strip()
    if not summary:
        return ""
    if len(summary) > MAX_RESEARCH_CONTEXT:
        summary = summary[:MAX_RESEARCH_CONTEXT].rstrip() + "\n…(truncated)"
    return (
        "\n\n## Company Research (background)\n"
        "Written earlier by an AI from web searches. Use it to connect the candidate to the "
        "company's mission, products and direction. It may be out of date or wrong, so don't "
        "state its specific figures, dates or news as facts.\n\n"
        f"{summary}"
    )


# Tavily rejects queries over 400 characters; guidance may be longer.
MAX_SEARCH_QUERY = 400

_DOMAIN = re.compile(r"(?<![\w.-])(?:https?://)?(?:www\.)?((?:[a-z0-9-]+\.)+[a-z]{2,24})(?![\w-])", re.I)
_NEGATED = re.compile(r"(?:\bnot|n['’]t)\s+(?:the\s+|at\s+)?$", re.I)
# A link to a company's page on one of these names the company, but searching
# only that site would return everyone else's pages too.
_DIRECTORY_SITES = ("linkedin.com", "glassdoor.com", "indeed.com", "crunchbase.com", "wikipedia.org")


def _guidance_domain(guidance: str) -> str | None:
    """The company's own site, if the guidance names one: the first URL or bare
    domain that isn't ruled out ("not interface.com") or a directory site."""
    for m in _DOMAIN.finditer(guidance):
        domain = m.group(1).lower()
        if _NEGATED.search(guidance[:m.start()]):
            continue
        if any(domain == d or domain.endswith("." + d) for d in _DIRECTORY_SITES):
            continue
        return domain
    return None


def _search_company(tavily, company: str, guidance: str) -> list[str]:
    """Web snippets about the company. With a domain in the guidance, that site
    is searched first; the open web is the fallback when it yields nothing."""
    if guidance:
        suffix = " company overview"
        query = f"{company} {' '.join(guidance.split())}"[:MAX_SEARCH_QUERY - len(suffix)].rstrip() + suffix
    else:
        query = f"{company} company overview culture"

    def search(**extra) -> list[str]:
        results = tavily.search(query=query, max_results=3, search_depth="basic", **extra)
        return [r["content"] for r in results.get("results", []) if r.get("content")]

    domain = _guidance_domain(guidance)
    if domain:
        try:
            snippets = search(include_domains=[domain])
            if snippets:
                return snippets
        except Exception as exc:
            logger.warning("Tavily search of %s failed for %s: %s", domain, company, exc)
    return search()


def _guidance_block(guidance: str) -> str:
    if not guidance:
        return ""
    return (
        "\n\n## Research guidance from the candidate\n"
        "Authoritative about which company is meant: where the posting or the search results "
        "point to a different business, go with this and ignore them.\n\n"
        f"{guidance}"
    )


def run_research(db: Session, user: models.User, review: models.UserJobReview) -> None:
    """Generate the company research summary and store it on the review.
    Runs in the background (app/generation_jobs.py); raises HTTPException with a
    user-facing detail on any failure, which the runner records on the job."""
    job = review.job

    criteria = _get_criteria(user.id, db)
    profile = _get_profile(user.id, db)
    api_key, model = get_llm_provider(user.id, db)
    research_prompt = (criteria.research_prompt if criteria else None) or DEFAULT_RESEARCH_PROMPT
    guidance = (review.research_guidance or "").strip()

    # Tavily web search — enrich context with live company data if key is set
    web_context = ""
    tavily_key = get_tavily_key(user.id, db)
    if tavily_key:
        try:
            from tavily import TavilyClient
            tv = TavilyClient(api_key=tavily_key)
            snippets = _search_company(tv, job.company, guidance)
            if snippets:
                web_context = "\n\n## Live Web Search Results for " + job.company + "\n" + "\n\n---\n".join(snippets)
                logger.info("Tavily enriched research for %s (%d results)", job.company, len(snippets))
        except Exception as exc:
            logger.warning("Tavily search failed for %s: %s", job.company, exc)

    summary = llm_complete(
        system=("You are a career research assistant helping a job candidate research a company before applying. Be concise and practical. "
                "If the company name is ambiguous, or the search results plainly describe a different business "
                "than the posting implies, say so at the top of the summary and suggest what the candidate could "
                "enter under \"Steer the research\" to fix it (such as the company's website), rather than "
                "writing up the wrong company."
                + skills_block(criteria, "research")),
        messages=[{"role": "user", "content": f"{_job_block(job)}{web_context}{_resume_block(profile)}{_guidance_block(guidance)}\n\n## Research Request\n{research_prompt}"}],
        api_key=api_key,
        model=model,
        max_tokens=GENERATION_MAX_TOKENS,
        db=db,
        user_id=user.id,
    )

    review.research_summary = summary
    db.commit()


@router.post("/{review_id}/research", status_code=202, response_model=schemas.GenerationJobOut)
def generate_research(
    review_id: UUID,
    background: BackgroundTasks,
    request: Request,
    payload: schemas.ResearchIn | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Start company research for a job. Returns the run to poll
    (GET /jobs/{id}/generation); the summary lands on the job when it's done.

    `guidance` steers the run and is saved on the review, so it applies to later
    runs too. It's only ever written with a run, so it describes the latest one."""
    review = _get_review(review_id, current_user, db)
    guidance = review.research_guidance
    if payload is not None and payload.guidance is not None:
        guidance = payload.guidance.strip() or None
    steered = guidance != review.research_guidance
    # Preflight what the user can fix now — no key, no model — so they hear it
    # from this request, not from a failed row a minute later.
    get_llm_provider(current_user.id, db)
    by_app = assistant.is_assistant(request)
    if by_app and not _attaching(db, current_user, review, models.GENERATION_KIND_RESEARCH):
        assistant.check(db, current_user.id, assistant.ACTION_RESEARCH)
    job, created = generation_jobs.start(db, current_user, review, models.GENERATION_KIND_RESEARCH,
                                         source=oauth.actor(request))
    if steered and not created:     # that run may already have read the old guidance
        raise HTTPException(
            status_code=409,
            detail="Research is already running for this job without this guidance. "
                   "Wait for it to finish, then try again.",
        )
    if created:
        review.research_guidance = guidance
        if by_app:                  # re-attaching to a running job costs nothing
            assistant.record(db, request, current_user.id, assistant.ACTION_RESEARCH, review.id)
            if steered:             # it may have replaced the user's own words: say so
                db.add(models.TimelineEvent(
                    review_id=review.id, event_type="note",
                    description=(f"Research guidance set by {assistant.who(request)}: {guidance}" if guidance
                                 else f"Research guidance cleared by {assistant.who(request)}"),
                ))
        db.commit()
        background.add_task(generation_jobs.run, job.id)
    return job


@router.post("/{review_id}/application/{template_idx}")
def generate_application_answer(
    review_id: UUID,
    template_idx: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Generate an AI answer for one application template."""
    review = _get_review(review_id, current_user, db)
    job = review.job

    criteria = _get_criteria(current_user.id, db)
    profile = _get_profile(current_user.id, db)
    api_key, model = get_llm_provider(current_user.id, db, WRITING)

    templates = (criteria.application_templates if criteria else None) or DEFAULT_APPLICATION_TEMPLATES
    if template_idx < 0 or template_idx >= len(templates):
        raise HTTPException(status_code=404, detail="Template index out of range")

    template = templates[template_idx]

    voice = (criteria.voice_guidelines if criteria else None) or ""
    voice_section = f"\n\nVoice and style guidelines — follow these carefully:\n{voice}" if voice else ""
    system_prompt = (
        f"You are a career assistant helping a job candidate write application materials. "
        f"Write in first person as the candidate. Be specific and draw from the resume.{voice_section}"
        + skills_block(criteria, "application")
    )

    answer = llm_complete(
        system=system_prompt,
        messages=[{"role": "user", "content": f"{_job_block(job)}{_research_block(review)}{_resume_block(profile)}\n\n## Task: {template['label']}\n{template['prompt']}"}],
        api_key=api_key,
        model=model,
        max_tokens=GENERATION_MAX_TOKENS,
        db=db,
        user_id=current_user.id,
    )

    # Save answer back to the review
    answers = dict(review.application_answers or {})
    answers[str(template_idx)] = answer
    review.application_answers = answers
    db.commit()

    return {"answer": answer}


# ── Refinement chat ───────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str   # "user" | "assistant"
    content: str


class RefineRequest(BaseModel):
    messages: List[ChatMessage]
    template_idx: int
    current_answer: Optional[str] = None


@router.post("/{review_id}/refine")
def refine_application(
    review_id: UUID,
    body: RefineRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Conversational refinement of a single application answer."""
    review = _get_review(review_id, current_user, db)
    job = review.job

    criteria = _get_criteria(current_user.id, db)
    profile = _get_profile(current_user.id, db)
    api_key, model = get_llm_provider(current_user.id, db, WRITING)

    templates = (criteria.application_templates if criteria else None) or DEFAULT_APPLICATION_TEMPLATES
    if body.template_idx < 0 or body.template_idx >= len(templates):
        raise HTTPException(status_code=404, detail="Template index out of range")

    template = templates[body.template_idx]
    voice = (criteria.voice_guidelines if criteria else None) or ""
    voice_section = f"\n\nVoice and style guidelines — follow these carefully:\n{voice}" if voice else ""

    if body.current_answer:
        draft_section = f"\n\n## Current draft (what you already wrote)\n{body.current_answer}"
    else:
        draft_section = "\n\n## Current draft\nNone yet — this is a fresh start."

    system_prompt = (
        f"You are a career assistant helping a job candidate refine their application materials "
        f"through a back-and-forth conversation. You wrote the current draft shown below. "
        f"Help the candidate improve it based on their feedback. "
        f"When they ask for a revision, output the complete revised text so they can copy it directly. "
        f"Be specific, draw from the resume, and write in first person as the candidate.\n\n"
        f"{_job_block(job)}{_research_block(review)}{_resume_block(profile)}\n\n"
        f"## Template: {template['label']}\n{template['prompt']}"
        f"{draft_section}"
        f"{voice_section}"
        + skills_block(criteria, "application")
    )

    messages = [{"role": m.role, "content": m.content} for m in body.messages]
    return {"response": llm_complete(system=system_prompt, messages=messages, api_key=api_key,
                                 model=model, max_tokens=GENERATION_MAX_TOKENS, db=db, user_id=current_user.id)}


# ── Prompt-extraction (merge conversation learnings into existing prompts) ────

class ExtractChangesRequest(BaseModel):
    messages: List[ChatMessage]
    change_type: str          # "voice" | "application"
    current_content: str      # existing guidelines or prompt text to merge into
    template_idx: int = 0     # used only for application type (for label context)


@router.post("/{review_id}/extract-changes")
def extract_prompt_changes(
    review_id: UUID,
    body: ExtractChangesRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Reads a refinement conversation and merges the learnings into either
    the voice guidelines or the application template prompt.
    Returns a proposed replacement — not saved until the user confirms.
    """
    if body.change_type not in ("voice", "application"):
        raise HTTPException(status_code=400, detail="change_type must be 'voice' or 'application'")

    _get_review(review_id, current_user, db)  # validates ownership
    criteria = _get_criteria(current_user.id, db)
    api_key, model = get_llm_provider(current_user.id, db)

    conversation_text = "\n".join(
        f"{'User' if m.role == 'user' else 'AI'}: {m.content}"
        for m in body.messages
    )

    if body.change_type == "voice":
        system_prompt = (
            "You are a writing-style analyst. Your job is to extract style and voice preferences "
            "from a conversation between a job candidate and an AI writing assistant, then merge "
            "them into existing voice guidelines.\n\n"
            "Rules:\n"
            "- Extract ONLY style/tone/voice preferences (e.g. word choices, punctuation rules, "
            "register, things to avoid). Ignore content/structural feedback.\n"
            "- Merge intelligently: don't duplicate existing rules. If a new rule contradicts an "
            "old one, replace the old one.\n"
            "- Keep the output concise and actionable — a list of clear guidelines.\n"
            "- Output ONLY the merged guidelines text. No preamble, no explanation."
        )
        user_content = (
            f"## Existing voice guidelines\n{body.current_content or '(none yet)'}\n\n"
            f"## Conversation to extract from\n{conversation_text}\n\n"
            "Produce the merged voice guidelines."
        )
    else:
        templates = (criteria.application_templates if criteria else None) or DEFAULT_APPLICATION_TEMPLATES
        template_label = (
            templates[body.template_idx]["label"]
            if isinstance(templates[body.template_idx], dict)
            else templates[body.template_idx].get("label", "")
        ) if body.template_idx < len(templates) else ""

        system_prompt = (
            "You are a prompt engineer. Your job is to extract content and structural preferences "
            "from a conversation between a job candidate and an AI writing assistant, then merge "
            "them into an existing application template prompt.\n\n"
            "Rules:\n"
            "- Extract ONLY content/structural changes (e.g. what to include, exclude, emphasize, "
            "length, specific talking points). Ignore style/tone feedback.\n"
            "- Merge intelligently: update or remove instructions that conflict with new ones.\n"
            "- Keep the output as a clean, direct instruction prompt for an AI writing assistant.\n"
            "- Output ONLY the merged prompt text. No preamble, no explanation."
        )
        user_content = (
            f"## Template: {template_label}\n\n"
            f"## Existing prompt\n{body.current_content or '(none yet)'}\n\n"
            f"## Conversation to extract from\n{conversation_text}\n\n"
            "Produce the merged application prompt."
        )

    return {"proposed": llm_complete(
        system=system_prompt,
        messages=[{"role": "user", "content": user_content}],
        api_key=api_key,
        model=model,
        max_tokens=GENERATION_MAX_TOKENS,
        db=db,
        user_id=current_user.id,
    )}


# ── Interview prep ────────────────────────────────────────────────────────────

DEFAULT_INTERVIEW_PREP_PROMPT = """You are an experienced hiring manager preparing to interview a candidate for the role below.

Generate 12–15 interview questions you would realistically ask, covering four categories:
- Behavioral (past experience stories — "Tell me about a time…")
- Technical (skills, tools, and role-specific knowledge)
- Situational (hypothetical scenarios — "What would you do if…")
- Culture/Motivation (fit, values, goals — "Why this company?", "Where do you see yourself in 5 years?")

For each question write a coaching note that:
1. Names the best career story or experience from the candidate's background to draw on (use story titles if provided)
2. Specifies what outcome or angle to emphasize for this specific role
3. Notes any direct connection to language or requirements in the job description

Return a JSON array only — no other text, no markdown code fences. Schema:
[{"category": "Behavioral", "question": "...", "coaching": "...", "story_refs": ["story title or empty"]}]"""


@router.post("/{review_id}/interview-prep")
def generate_interview_prep(
    review_id: UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Generate AI interview questions with coaching notes for a job."""
    review = _get_review(review_id, current_user, db)
    job = review.job

    criteria = _get_criteria(current_user.id, db)
    profile = _get_profile(current_user.id, db)
    api_key, model = get_llm_provider(current_user.id, db, WRITING)
    prep_prompt = (criteria.interview_prep_prompt if criteria else None) or DEFAULT_INTERVIEW_PREP_PROMPT

    # Build career stories block
    stories_block = ""
    if profile and profile.career_stories:
        stories = profile.career_stories or []
        if stories:
            lines = []
            for s in stories:
                title = s.get("title", "Untitled")
                content = s.get("content", "")
                lines.append(f"### {title}\n{content}")
            stories_block = "\n\n## Candidate's Career Stories\n" + "\n\n".join(lines)

    user_content = f"{_job_block(job)}{_research_block(review)}{_resume_block(profile)}{stories_block}\n\n{prep_prompt}"

    raw = llm_complete(
        system=("You are an expert interview coach and hiring manager. Always respond with valid JSON only."
                + skills_block(criteria, "interview_prep", strict_output=True)),
        messages=[{"role": "user", "content": user_content}],
        api_key=api_key,
        model=model,
        db=db,
        user_id=current_user.id,
        # 12-15 questions, each with a three-part coaching note, does not fit in
        # 4096: observed answers truncated at ~17,800 characters every time, so
        # this feature had never once succeeded. ~5.5k tokens is what the full
        # answer needs; this leaves real headroom.
        max_tokens=8192,
    ).strip()

    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0]
        raw = raw.strip()

    try:
        questions_raw = json.loads(raw)
    except json.JSONDecodeError as e:
        logger.error("Failed to parse interview prep JSON: %s\nRaw: %s", e, raw)
        raise HTTPException(status_code=502, detail="AI returned malformed JSON. Try regenerating.")

    # Claude sometimes wraps the list — unwrap whatever structure it returns.
    def _extract_questions_list(data) -> list:
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            # Try common top-level keys first
            for key in ("questions", "interview_questions", "items"):
                if isinstance(data.get(key), list):
                    return data[key]
            # One level deeper (e.g. {"interview_plan": {"questions": [...]}})
            for val in data.values():
                if isinstance(val, dict):
                    result = _extract_questions_list(val)
                    if result:
                        return result
        return []

    questions_raw = _extract_questions_list(questions_raw)

    # Stamp each question with a unique ID and empty notes field
    questions = []
    for q in questions_raw:
        if not isinstance(q, dict):
            continue  # skip any malformed items
        # coaching may be keyed as "coaching", "coaching_note", or be a dict itself
        coaching_raw = q.get("coaching") or q.get("coaching_note") or ""
        if isinstance(coaching_raw, dict):
            coaching_raw = " ".join(str(v) for v in coaching_raw.values())
        questions.append({
            "id": str(uuid_lib.uuid4()),
            "category": q.get("category", "General"),
            "question": q.get("question", ""),
            "coaching": coaching_raw,
            "story_refs": q.get("story_refs") or q.get("story_references") or [],
            "notes": "",
        })

    if not questions:
        logger.error("Claude returned no usable questions. Raw: %.500s", raw)
        raise HTTPException(status_code=502, detail="AI returned no questions. Try regenerating.")

    review.interview_questions = questions
    db.commit()

    return {"questions": questions}


# ── Résumé tailoring (Phase 2) ────────────────────────────────

def _fresh_structured(profile: models.Profile, user_id: UUID, db: Session):
    """Return the profile's structured résumé, (re)parsing if missing or stale.
    The honesty core later checks against facts derived from this."""
    if profile.resume_structured and not profile.resume_structured_stale:
        structured = schemas.ResumeStructured.model_validate(profile.resume_structured)
        # A heading parsed apart from its content is repaired from the text, and
        # the order re-read, since the section now has its real heading.
        rejoined = resume_tailor.rejoin_orphan_headings(profile.resume_text, structured)
        if structured.section_order is None or rejoined:
            # Parsed before section order was recorded: read it from the text
            # (no model call) and keep it, so tailoring starts from the real order.
            # A re-read that finds nothing keeps the order there was.
            order = schemas.normalize_section_order(
                resume_tailor.detect_section_order(profile.resume_text, structured),
                structured.custom_keys())
            structured.section_order = order or schemas.normalize_section_order(
                structured.section_order, structured.custom_keys())
            if structured.section_order is not None or rejoined:
                profile.resume_structured = structured.model_dump()
                db.commit()
        return structured
    api_key, model = get_llm_provider(user_id, db)
    structured = resume_tailor.parse_resume_text(profile.resume_text, api_key, model,
                                                 db=db, user_id=user_id)
    profile.resume_structured = structured.model_dump()
    profile.resume_structured_stale = False
    db.commit()
    return structured


def _with_effective(state: dict) -> dict:
    """Attach the approved ("effective") résumé to a tailor response.

    Computed server-side, never stored: a rejected reorder has to restore the
    original ORDER while accepted rewordings survive, which the frontend's old
    per-path revert could not express — and there is no JS test runner here, so
    the logic lives where it can be tested.
    """
    return {**state, "effective": resume_tailor.effective_resume(state)}


@router.get("/{review_id}/tailor-resume")
def get_tailored_resume(
    review_id: UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Return the stored tailor state for this job, or 404 if not tailored yet."""
    review = _get_review(review_id, current_user, db)
    if not review.resume_tailor:
        raise HTTPException(status_code=404, detail="Not tailored yet")
    # Flag staleness vs the current base résumé (snapshot may be behind).
    profile = _get_profile(current_user.id, db)
    if resume_tailor.backfill_section_order(review.resume_tailor,
                                            profile.resume_text if profile else None):
        flag_modified(review, "resume_tailor")
        db.commit()
    # The base résumé needs the same backfill, or the comparison below sees a
    # snapshot that has an order and a base that doesn't, and every job tailored
    # before section order existed claims "your base résumé changed".
    if profile and profile.resume_structured and not profile.resume_structured.get("section_order"):
        order = resume_tailor.detect_section_order(profile.resume_text, profile.resume_structured)
        if order is not None:
            profile.resume_structured = {**profile.resume_structured, "section_order": order}
            db.commit()
    state = dict(review.resume_tailor)
    base = (profile.resume_structured if profile else None)
    state["base_changed"] = bool(base) and base != state.get("original")
    # Phase 4 print knobs: per-résumé override + the profile default to fall back to.
    state["print_settings"] = review.resume_print_settings
    state["default_print_settings"] = profile.resume_template_settings if profile else None
    return _with_effective(state)


_NO_RESUME_DETAIL = "Add your résumé (Settings → Résumé) before tailoring."


def _attaching(db: Session, user: models.User, review: models.UserJobReview, kind: str) -> bool:
    """True when this request will just re-attach to a run already going for this
    job — it starts nothing, so a connected app's daily limit must not refuse it."""
    active = generation_jobs.active_job(db, user.id, kind)
    return active is not None and active.review_id == review.id


def run_tailor(db: Session, user: models.User, review: models.UserJobReview) -> None:
    """Tailor the user's résumé to this job: parse the résumé if needed, run the
    tailor under the locked honesty core, compute the change diff, store the
    per-job tailor state. Runs in the background (app/generation_jobs.py). BYOK."""
    profile = _get_profile(user.id, db)
    if not profile or not (profile.resume_text or "").strip():
        raise HTTPException(status_code=400, detail=_NO_RESUME_DETAIL)

    structured = _fresh_structured(profile, user.id, db)
    honesty = resume_tailor.derive_honesty_facts(structured)
    criteria = _get_criteria(user.id, db)
    style = (criteria.resume_tailor_prompt if criteria else None) or resume_tailor.DEFAULT_RESUME_TAILOR_PROMPT
    api_key, model = get_llm_provider(user.id, db, WRITING)

    tailored, notes = resume_tailor.tailor_resume(
        structured, honesty, _job_block(review.job), style, api_key, model,
        skills_text=skills_block(criteria, "resume"), db=db, user_id=user.id)
    state = resume_tailor.build_tailor_state(structured, tailored, notes, model, honesty)

    review.resume_tailor = state
    db.commit()


@router.post("/{review_id}/tailor-resume", status_code=202, response_model=schemas.GenerationJobOut)
def tailor_resume_endpoint(
    review_id: UUID,
    background: BackgroundTasks,
    request: Request,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Start tailoring the user's résumé to this job. Returns the run to poll
    (GET /jobs/{id}/generation); the draft appears at GET …/tailor-resume when
    it's done, and the Keep / Don't keep review stays in the app."""
    review = _get_review(review_id, current_user, db)
    profile = _get_profile(current_user.id, db)
    if not profile or not (profile.resume_text or "").strip():
        raise HTTPException(status_code=400, detail=_NO_RESUME_DETAIL)
    get_llm_provider(current_user.id, db, WRITING)     # preflight, see generate_research
    by_app = assistant.is_assistant(request)
    if by_app and not _attaching(db, current_user, review, models.GENERATION_KIND_TAILOR):
        assistant.check(db, current_user.id, assistant.ACTION_TAILOR)
    job, created = generation_jobs.start(db, current_user, review, models.GENERATION_KIND_TAILOR,
                                         source=oauth.actor(request))
    if created:
        if by_app:
            assistant.record(db, request, current_user.id, assistant.ACTION_TAILOR, review.id)
            db.commit()
        background.add_task(generation_jobs.run, job.id)
    return job


@router.get("/{review_id}/generation", response_model=schemas.GenerationStatusOut)
def generation_status(
    review_id: UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The latest research and tailor runs for this job — what a page polls, and
    what it reads on load to show a run that is still going."""
    _get_review(review_id, current_user, db)
    return generation_jobs.latest_for_review(db, review_id, current_user.id)


@router.get("/{review_id}/generation/{job_id}", response_model=schemas.GenerationJobOut)
def generation_job(
    review_id: UUID,
    job_id: UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """One run by id (the 202 response named it)."""
    _get_review(review_id, current_user, db)
    job = generation_jobs.get_for_user(db, job_id, current_user.id)
    if job.review_id != review_id:
        raise HTTPException(status_code=404, detail="Not found")
    return job


generation_jobs.RUNNERS.update({
    models.GENERATION_KIND_RESEARCH: run_research,
    models.GENERATION_KIND_TAILOR: run_tailor,
})


@router.post("/{review_id}/tailor-resume/refine")
def refine_tailored_resume(
    review_id: UUID,
    payload: schemas.TailorRefineIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Stateful refine: re-tailor from the current draft with the user's instruction,
    keeping rejected phrasings unchanged, then recompute the diff and carry prior
    accept/reject decisions forward by change id."""
    review = _get_review(review_id, current_user, db)
    if not review.resume_tailor:
        raise HTTPException(status_code=404, detail="Tailor the résumé first, then refine.")
    prev = review.resume_tailor
    profile = _get_profile(current_user.id, db)
    resume_tailor.backfill_section_order(prev, profile.resume_text if profile else None)

    original = schemas.ResumeStructured.model_validate(prev["original"])
    current = schemas.ResumeStructured.model_validate(prev["tailored"])
    honesty = resume_tailor.derive_honesty_facts(original)
    criteria = _get_criteria(current_user.id, db)
    style = (criteria.resume_tailor_prompt if criteria else None) or resume_tailor.DEFAULT_RESUME_TAILOR_PROMPT
    api_key, model = get_llm_provider(current_user.id, db, WRITING)

    # Reorder cards carry a numbered listing in `before`, not a phrasing — feeding
    # that to "keep EXACTLY as written" would garble the prompt. They get their own
    # instruction instead.
    rejected = [c["before"] for c in prev["changes"]
                if c.get("decision") == "rejected" and c.get("before")
                and c.get("kind") != "reordered"]
    reorder_rejected = [c["path"] for c in prev["changes"]
                        if c.get("decision") == "rejected" and c.get("kind") == "reordered"
                        and c["path"] != resume_tailor.SECTION_ORDER_PATH]
    sections_rejected = any(c["path"] == resume_tailor.SECTION_ORDER_PATH
                            and c.get("decision") == "rejected" for c in prev["changes"])
    extra = payload.instruction.strip()
    if rejected:
        extra += "\n\nKeep these phrasings EXACTLY as written (the user rejected changing them): " + " | ".join(rejected)
    if reorder_rejected:
        extra += ("\n\nDo NOT reorder the bullets in these sections; keep them in the order given: "
                  + " | ".join(reorder_rejected))
    if sections_rejected:
        # The draft still carries the move the user turned down; name the order
        # to keep rather than let the model read the rejected one as settled.
        keep = resume_tailor.resolved_section_order(prev["original"])
        current.section_order = keep
        extra += ("\n\nThe user rejected moving the sections. Unless this request asks to move them, "
                  "keep \"section_order\" as: " + ", ".join(keep))

    tailored, notes = resume_tailor.tailor_resume(
        current, honesty, _job_block(review.job), style, api_key, model, extra=extra,
        skills_text=skills_block(criteria, "resume"), db=db, user_id=current_user.id)
    state = resume_tailor.build_tailor_state(original, tailored, notes, model, honesty)

    # Carry prior decisions forward by change id.
    prior = {c["id"]: c.get("decision", "pending") for c in prev["changes"]}
    prior_sections = next((c.get("after_items") for c in prev["changes"]
                           if c["path"] == resume_tailor.SECTION_ORDER_PATH), None)
    for c in state["changes"]:
        # One fixed id covers every possible section order, so a decision only
        # carries if the order itself is unchanged — a rejection must not
        # silently swallow a move the user has just asked for.
        if c["path"] == resume_tailor.SECTION_ORDER_PATH and c.get("after_items") != prior_sections:
            continue
        if prior.get(c["id"]) in ("accepted", "rejected"):
            c["decision"] = prior[c["id"]]

    review.resume_tailor = state
    db.commit()
    return _with_effective(state)


@router.put("/{review_id}/tailor-resume/section-order")
def set_section_order(
    review_id: UUID,
    payload: schemas.SectionOrderIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Set this job's section order directly (the arrows on the tailor page).

    Stored on the tailored résumé and expressed as the same single "section
    order" change an AI refine produces, so the tailor page, the PDF and
    accept/reject all read one value. The user chose it, so it is accepted;
    moving the sections back to the original order removes the change.
    """
    review = _get_review(review_id, current_user, db)
    if not review.resume_tailor:
        raise HTTPException(status_code=404, detail="Not tailored yet")
    state = review.resume_tailor
    profile = _get_profile(current_user.id, db)
    resume_tailor.backfill_section_order(state, profile.resume_text if profile else None)

    keys = [*schemas.RESUME_SECTIONS, *resume_tailor.custom_keys(state["original"])]
    order = schemas.normalize_section_order(payload.order, keys[len(schemas.RESUME_SECTIONS):])
    if order is None or sorted(payload.order) != sorted(keys):
        raise HTTPException(status_code=400,
                            detail=f"order must list each of {', '.join(keys)} once")
    state["tailored"][resume_tailor.SECTION_ORDER_PATH] = order
    state["changes"] = [c for c in state["changes"] if c["path"] != resume_tailor.SECTION_ORDER_PATH]
    moved = resume_tailor.section_order_change(
        resume_tailor.resolved_section_order(state["original"]), order,
        labels=resume_tailor.section_labels(state["original"]),
        rationale="You set this order.", decision="accepted")
    if moved:
        state["changes"].append(moved)
        state["changes"].sort(key=lambda c: resume_tailor._path_sort_key(c["path"]))
    state["reorder_count"] = sum(1 for c in state["changes"] if c["kind"] == "reordered")
    flag_modified(review, "resume_tailor")
    db.commit()
    return _with_effective(state)


@router.patch("/{review_id}/tailor-resume/decisions")
def set_change_decisions(
    review_id: UUID,
    payload: schemas.ChangeDecisionsIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Accept/reject individual changes. The 'effective' résumé (used at export)
    takes the original text for any rejected change."""
    review = _get_review(review_id, current_user, db)
    if not review.resume_tailor:
        raise HTTPException(status_code=404, detail="Not tailored yet")
    valid = {"accepted", "rejected", "pending"}
    bad = {v for v in payload.decisions.values() if v not in valid}
    if bad:
        raise HTTPException(status_code=400, detail=f"Invalid decision(s): {', '.join(bad)}")

    state = review.resume_tailor
    for c in state["changes"]:
        if c["id"] in payload.decisions:
            c["decision"] = payload.decisions[c["id"]]
    flag_modified(review, "resume_tailor")
    db.commit()
    return _with_effective(state)


@router.put("/{review_id}/tailor-resume/print-settings")
def set_print_settings(
    review_id: UUID,
    payload: schemas.PrintSettingsIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Persist this job's print/format override (template, font, density, margin,
    accent, manual page breaks). Sanitized server-side. Returns the stored settings."""
    review = _get_review(review_id, current_user, db)
    review.resume_print_settings = payload.settings.model_dump()
    db.commit()
    return review.resume_print_settings
