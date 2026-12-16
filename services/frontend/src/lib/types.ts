export type JobStatus =
  | "new" | "reviewed" | "referral_requested" | "applied" | "dismissed"
  | "interviewing" | "offer" | "rejected" | "expired";

export type JobSource =
  | "adzuna" | "the_muse" | "remotive" | "linkedin"
  | "indeed" | "glassdoor" | "dice" | "builtin"
  | "monster" | "ziprecruiter" | "ashby" | "greenhouse"
  | "lever" | "jsearch" | "manual";

export type LLMProvider = "anthropic" | "openai" | "google" | "xai" | "groq" | "tavily" | "adzuna" | "jsearch";

// ─── Email agent — keys & stats ───────────────────────────────
export type AgentRunStatus = "success" | "partial" | "failed";
export type AgentEnvironment = "local" | "cloud";

export interface AgentApiKey {
  id: string;
  key_hint: string;
  created_at: string;
  last_used_at: string | null;
  revoked: boolean;
}
export interface AgentApiKeyCreated extends AgentApiKey {
  raw_key: string;
}

export interface AgentLastRun {
  run_id: string;
  status: AgentRunStatus;
  finished_at: string | null;
  emails_processed: number;
  environment: AgentEnvironment;
}
export interface AgentStats {
  emails_today: number;
  emails_this_week: number;
  category_breakdown: Record<string, number>;
  escalation_rate: number;
  jobs_imported: number;
  last_run: AgentLastRun | null;
  health?: AgentHealth | null;
}
/** Is the agent reaching Job Radar? Inferred server-side from its runs. */
export interface AgentPeriod {
  kind: "late" | "silent";
  start: string;
  end: string;
}
export interface AgentHealth {
  state: "healthy" | "unreachable" | "never_connected";
  last_seen_at: string | null;
  unreachable_since: string | null;
  expected_interval_minutes: number | null;
  environment: AgentEnvironment | null;
  periods: AgentPeriod[];
}
export interface AgentUserHealth extends AgentHealth {
  user_id: string;
  email: string;
}

// ─── Cloud mailbox connection (Gmail OAuth — JR-5) ────────────
export interface AgentFolderConfig {
  root: string | null;
  interaction: string | null;
  postings: string | null;
  social: string | null;
  unprocessed: string | null;
}
export interface MailboxFolders {
  provider: "gmail" | "imap" | null;
  delimiter: string | null;
  folders: string[];
}
export interface EmailCredentialStatus {
  provider: "gmail" | "imap" | null;
  connected: boolean;
  enabled: boolean;
  folders: AgentFolderConfig;
  updated_at: string | null;
  imap_host?: string | null;
  imap_username?: string | null;
  email_policy: EmailPolicy;
  retention: MailboxRetention;
}
/** Mailbox retention (spec §3.8): days before Social / Postings mail goes to
 *  Trash. null = off. */
export interface MailboxRetention {
  social_days: number | null;
  postings_days: number | null;
}
/** Cloud agent email policy (spec §3.6). null = not set: the agent's default
 *  applies. allowed_sender_domains: [] is a real setting — allow any sender. */
export interface EmailPolicy {
  allowed_sender_domains: string[] | null;
  require_sender_auth: boolean | null;
  zero_postings_action: "mark_read" | "unprocessed" | null;
  /** Mail servers trusted for the DMARC check; null = the agent's defaults. */
  trusted_authserv_ids: string[] | null;
}

// ─── Slack notifications (per-user OAuth install — JR-6) ──────
export interface SlackStatus {
  connected: boolean;
  team_name?: string | null;
  channel_id?: string | null;
  channel_name?: string | null;
}
export interface SlackChannel {
  id: string;
  name: string;
}

// ─── Email agent inbox ────────────────────────────────────────
export type EmailCategory =
  | "recruiter_outreach" | "application_confirmation" | "job_alert" | "network_notification";
export type EmailStatus = "pending" | "processed" | "needs_review" | "discarded";
export type ImportStatus = "pending" | "imported" | "dismissed";

export interface InboxPosting {
  id: string;
  company: string;
  role: string;
  link: string | null;
  /** Job details — recruiter postings; salary is annual (hourly × 2,080). */
  location?: string | null;
  remote?: boolean | null;
  salary_min?: number | null;
  salary_max?: number | null;
  action_required: boolean;
  possible_duplicate: boolean;
  matched_review_id: string | null;
  // The job a possible duplicate matched — from the user's own reviews only.
  matched_job?: { review_id: string; title: string; company: string; status: string } | null;
  import_status: ImportStatus;
  imported_review_id: string | null;
  created_at: string;
}

/** One posting in full — what Add Job pre-fills from. Only this endpoint
 *  carries the description (email text); inbox lists never do. */
export interface InboxPostingDetail {
  id: string;
  company: string;
  role: string;
  link: string | null;
  location: string | null;
  remote: boolean | null;
  salary_min: number | null;
  salary_max: number | null;
  description: string | null;
  import_status: ImportStatus;
  imported_review_id: string | null;
  email_subject: string;
  email_category: EmailCategory;
}

export interface InboxInteraction {
  id: string;
  matched_review_id: string | null;
  match_confidence: number;
  previous_status: JobStatus | null;
  new_status: JobStatus | null;
  applied_at: string | null;
  created_at: string;
}

export interface InboxEmail {
  id: string;
  message_id: string;
  subject: string;
  sender: string;
  received_at: string;
  category: EmailCategory;
  confidence: number;
  status: EmailStatus;
  escalation_reason: string | null;
  langfuse_trace_id: string | null;
  created_at: string;
  postings: InboxPosting[];
  interactions: InboxInteraction[];
  /** Verified in this email but stored under an earlier one (the agent's dedup). */
  seen_elsewhere: SeenElsewhere[];
  /** Who wrote, for recruiter mail the agent filed without postings. Agent-
   *  derived and sanitised server-side, but still text only (C2). */
  recruiter?: InboxRecruiter | null;
}
export interface InboxRecruiter {
  name: string | null;
  email: string | null;
  phone: string | null;
  title: string | null;
  employer: string | null;
  linkedin_url: string | null;
  type: "agency" | "in_house" | null;
}

export interface SeenElsewhere {
  company: string;
  role: string;
  /** The earlier copy's link. Agent-supplied: render only through safeHref. */
  link: string | null;
  inbox_email_id: string | null;
  email_subject: string | null;
  received_at: string | null;
  import_status: ImportStatus | null;
  imported_review_id: string | null;
}

export interface PaginatedInbox {
  total: number;
  items: InboxEmail[];
}

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  is_approved: boolean;
  is_admin: boolean;
  must_change_password: boolean;
  created_at: string;
  /** Global feature flag (admin-controlled), delivered via /auth/me + login. */
  email_agent_enabled: boolean;
}

export interface TimelineEvent {
  id: string;
  event_type: string;
  description: string | null;
  occurred_at: string;
}

export interface JobReview {
  id: string;
  user_id: string;
  job_id: string;
  // Job fields (flattened)
  title: string;
  company: string;
  url: string;
  source: JobSource;
  location: string | null;
  remote: boolean;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string;
  description: string | null;
  date_posted: string | null;
  date_scraped: string;
  external_id: string | null;
  // AI review
  ai_score: number | null;
  ai_summary: string | null;
  ai_pros: string[] | null;
  ai_cons: string[] | null;
  skills_rank: number | null;
  experience_rank: number | null;
  location_rank: number | null;
  education_rank: number | null;
  salary_rank: number | null;
  recommended: boolean | null;
  ai_reviewed_at: string | null;
  // User tracking
  status: JobStatus;
  notes: string | null;
  date_applied: string | null;
  has_contact: boolean;
  /** The user's own marker — not the AI's `recommended`. */
  starred: boolean;
  contact_notes: string | null;
  research_summary: string | null;
  /** What steered the latest research run. Detail view only. */
  research_guidance: string | null;
  application_answers: Record<string, string> | null;
  interview_questions: InterviewQuestion[] | null;
  recruiter_id: string | null;
  recruiter_name: string | null;
  created_at: string;
  updated_at: string;
  timeline: TimelineEvent[];
}

export interface JobListResponse {
  total: number;
  items: JobReview[];
}

// ─── Recruiters ───────────────────────────────────────────────
export type RecruiterStatus = "active" | "ghosted" | "archived" | "do_not_contact";
export type RecruiterType = "agency" | "in_house";

export interface RecruiterJobBrief {
  id: string;          // UserJobReview.id
  title: string;
  company: string;
  status: JobStatus;
}

export interface Recruiter {
  id: string;
  name: string;
  email: string | null;
  phone: string | null;
  title: string | null;
  employer: string | null;
  companies_represented: string[] | null;
  linkedin_url: string | null;
  type: RecruiterType | null;
  status: RecruiterStatus;
  last_contacted: string | null;   // ISO date (YYYY-MM-DD)
  notes: string | null;
  created_at: string;
  updated_at: string;
  jobs: RecruiterJobBrief[];
}

export interface RecruiterSuggestion {
  name: string;
  email: string | null;
  email_count: number;
  // Enriched from the agent's recruiter_contact card (all optional)
  phone: string | null;
  title: string | null;
  employer: string | null;
  linkedin_url: string | null;
  type: RecruiterType | null;
  companies_represented: string[] | null;
  recruiter_confidence: number | null;
}

export type WorkStyle = "remote" | "hybrid" | "onsite" | "any";

export interface ApplicationTemplate {
  label: string;
  prompt: string;
}

export interface CareerStory {
  title: string;
  content: string;
}

export interface InterviewQuestion {
  id: string;
  category: "Behavioral" | "Technical" | "Situational" | "Culture/Motivation" | "General";
  question: string;
  coaching: string;
  story_refs: string[];
  notes: string;
}

// Which prompts a writing skill is attached to. "scoring" runs in the ai-reviewer
// service and has a hard JSON contract, so it is opt-in rather than a default.
export type SkillScope = "application" | "research" | "interview_prep" | "resume" | "scoring";

export interface WritingSkill {
  id: string;
  name: string;
  content: string;
  enabled: boolean;
  scopes: SkillScope[];
}

export interface Criteria {
  id: string;
  user_id: string;
  name: string;
  is_active: boolean;
  job_titles: string[] | null;
  search_locations: string[] | null;
  work_style: WorkStyle;
  home_city: string | null;
  max_commute_miles: number | null;
  min_salary: number | null;
  excluded_companies: string[] | null;
  target_companies: string[] | null;
  extra_instructions: string | null;  // deprecated — use scoring_prompt
  scoring_prompt: string | null;
  research_prompt: string | null;
  application_templates: ApplicationTemplate[] | null;
  voice_guidelines: string | null;
  writing_skills?: WritingSkill[] | null;
  interview_prep_prompt: string | null;
  resume_tailor_prompt: string | null;
  created_at: string;
  updated_at: string;
}

// ─── Résumé tailoring (Phase 2) ───────────────────────────────
export type TailorChangeType = "vocabulary" | "emphasis" | "reorder" | "factual" | "wording";
export type TailorDecision = "pending" | "accepted" | "rejected";

export interface TailorChange {
  id: string;
  path: string;
  section: string;       // summary | skills | experience | education | projects
  before: string | null;
  after: string | null;
  kind: string;          // modified | added | removed | reordered
  type: TailorChangeType;
  rationale: string;
  trigger?: string;      // job-posting phrase that motivated the change
  decision: TailorDecision;
  // Set on changes inside a bullet list. Absent on states stored before
  // list-aware diffing shipped, so every field here is optional.
  list_path?: string | null;
  orig_index?: number | null;
  new_index?: number | null;
  orig_path?: string | null;      // where it lives in the Original pane
  tailored_path?: string | null;  // where it lives in the Tailored pane
  // kind === "reordered" only:
  before_items?: string[];
  after_items?: string[];
  order?: (number | null)[];      // per tailored slot: original index, null if added
  removed_indices?: number[];
}

export interface TailorState {
  original: Record<string, any>;
  tailored: Record<string, any>;
  changes: TailorChange[];
  status: string;
  model: string;
  generated_at: string;
  total_years: number | null;
  flagged_count: number;
  reorder_count?: number;
  // The approved résumé, computed server-side from changes + decisions.
  effective?: Record<string, any>;
  base_changed?: boolean;
  // Phase 4 print knobs: per-résumé override + the profile default to fall back to.
  print_settings?: Partial<import("./resumeSettings").ResumeSettings> | null;
  default_print_settings?: Partial<import("./resumeSettings").ResumeSettings> | null;
}

/** A research or tailor run. POST …/research or …/tailor-resume returns one
 *  (202, status "queued"); GET …/generation returns the latest of each kind. */
export type GenerationKind = "research" | "tailor";
export type GenerationStatus = "queued" | "running" | "done" | "failed";
export interface GenerationJob {
  id: string;
  review_id: string;
  kind: GenerationKind;
  status: GenerationStatus;
  source: string;
  /** Set only when failed; safe to show. */
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}
export interface GenerationStatusOut {
  research: GenerationJob | null;
  tailor: GenerationJob | null;
}

/** OAuth consent: who is asking. `vendor_label` is derived server-side from the
 *  allowlisted redirect host and is the trustworthy name. */
export interface OAuthAuthorizeContext {
  vendor: string;
  vendor_label: string;
  client_name: string | null;
  client_kind: "dcr" | "cimd";
  redirect_host: string;
  scopes: { id: string; label: string }[];
}

/** What connected apps did in the last 24 h, against the daily limits. */
export interface AssistantUsage {
  research: { used: number; limit: number };
  tailor: { used: number; limit: number };
  remove: { used: number; limit: number };
}

/** An AI assistant the user has let into their account (Settings → Connected apps). */
export interface ConnectedApp {
  id: string;
  vendor: string;
  vendor_label: string;
  client_name: string | null;
  scopes: string[];
  created_at: string;
  last_used_at: string | null;
}

export interface Profile {
  id: string;
  user_id: string;
  name: string;
  is_active: boolean;
  full_name: string | null;
  location: string | null;
  resume_text: string | null;
  summary: string | null;
  skills: string[] | null;
  education: string | null;
  desired_salary: number | null;
  commute_preference: string | null;
  extra_context: string | null;
  career_stories: CareerStory[] | null;
  created_at: string;
  updated_at: string;
}

export interface APIKey {
  provider: LLMProvider;
  key_hint: string;
  preferred_model?: string;   // the ANALYSIS model — scoring, research, parsing
  writing_model?: string | null;  // employer-facing text; null = same as analysis
  updated_at: string;
  active?: boolean;   // the LLM key currently used (explicit selection, else priority)
  // Last permanent rejection by the provider — "invalid_model" | "invalid_key".
  // Null means no known problem, not "verified working".
  last_error_kind?: string | null;
  last_error?: string | null;
  last_error_at?: string | null;
  // Which model a model-scoped verdict (invalid_model, unusable_output,
  // rate_limited) is about. Null for key-wide verdicts.
  last_error_model?: string | null;
}

/** Whether the key's recorded problem is about its WRITING model only — the
 *  analysis model (and so scoring) is unaffected. */
export function isWritingModelError(k: APIKey | null | undefined): boolean {
  return !!k?.last_error_model && !!k.writing_model
    && k.last_error_model === k.writing_model
    && k.writing_model !== k.preferred_model;
}

export interface LinkedInConnection {
  id: string;
  first_name: string | null;
  last_name: string | null;
  email: string | null;
  company: string | null;
  position: string | null;
  connected_on: string | null;   // raw CSV text, displayed as-is
  connected_at: string | null;   // ISO date parsed at import — sort on this
  profile_url: string | null;    // http(s) only, sanitised server-side
  /** This company has a job on your list — the mirror of JobReview.has_contact. */
  has_job: boolean;
  created_at: string;
}

export type AdminUser = User;

export interface PaginatedUsers {
  total: number;
  items: AdminUser[];
}
