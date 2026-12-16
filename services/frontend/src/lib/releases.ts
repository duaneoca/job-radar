/**
 * User-facing release notes.
 *
 * Deliberately hand-written and deliberately NOT the GitHub release notes. Those
 * are generated from PR titles and exist for whoever is bisecting a regression;
 * "fix(ai-reviewer): stop the OOM loop" tells a user nothing except that
 * something they rely on was broken in a way they hadn't noticed.
 *
 * The top entry is the source of truth for "latest" — the banner reads it, and
 * the Help tab renders the list. Tagging without adding an entry therefore shows
 * nobody anything, which is the right way for this to fail: a quiet hotfix
 * shouldn't have to pretend to be news, and a forgotten entry shouldn't produce
 * an empty or wrong announcement.
 *
 * Adding a release: newest FIRST. The top entry is the NEXT release for as long
 * as its version has no git tag: each user-facing PR adds its note there in the
 * same diff (see "Release notes" in CLAUDE.md), so releasing is just tagging.
 * `date` is when the entry was started — close enough to the ship day.
 * Write for someone who uses the app, not someone who works on it, and say when
 * something was broken — a release note that only lists new features while
 * quietly repairing a month of silent failures isn't honest.
 */

export interface ReleaseNote {
  /** Short, plain, in the user's terms. */
  title: string;
  /** One or two sentences. What changed for them, and what to do if anything. */
  detail: string;
}

export interface Release {
  /** Matches the git tag, e.g. "v1.13.0". Identifies the entry for dismissal. */
  version: string;
  /** ISO date (YYYY-MM-DD) it reached production. Compared against signup date
   *  so people aren't told about releases that predate their account. */
  date: string;
  /** One line for the banner. No version number — the banner adds it. */
  headline: string;
  notes: ReleaseNote[];
}

export const RELEASES: Release[] = [
  // Newest first. See the module comment before adding one.
  {
    version: "v1.25.0",
    date: "2026-12-16",
    headline: "Point company research at the right company",
    notes: [
      {
        title: "Steer company research",
        detail:
          "When a company shares its name with another business, research could write up the wrong one, and regenerating repeated the mistake. On a job's Research tab, open \"Steer the research\", say which company you mean (its website works best) or what to focus on, and generate again. Connected assistants can do this for you too.",
      },
      {
        title: "Research speaks up when it isn't sure",
        detail:
          "If the company name is ambiguous or the web results don't match the posting, the AI is now told to say so at the top of the summary and suggest what to enter, instead of writing up the wrong company.",
      },
    ],
  },
  {
    version: "v1.24.0",
    date: "2026-11-13",
    headline: "See who a recruiter email is from, and whether your email agent is getting through",
    notes: [
      {
        title: "See who a recruiter email is from",
        detail:
          "In the Inbox, a recruiter email now shows the recruiter's name, title and employer, with their email, phone or LinkedIn when the agent found them. Emails with nothing to import no longer say \"No postings or status updates extracted\", which read as if something had failed.",
      },
      {
        title: "Know when your email agent can't reach Job Radar",
        detail:
          "Settings → Email Agent now says whether your agent is getting through and when it was last heard from. Until now, an agent that lost its connection just went quiet, which looked exactly like having no new mail. The last 7 days show any period it was cut off.",
      },
    ],
  },
  {
    version: "v1.23.0",
    date: "2026-11-13",
    headline: "Choose which emails the email agent reads, and clear out old ones",
    notes: [
      {
        title: "Email policy for the email agent",
        detail:
          "Settings → Email Agent has a new Email policy section. Choose which senders the hosted agent reads from — the job boards it knows, your own list of domains, or anyone — whether it should only read email your mail provider confirmed is genuine, and what happens to an email with no jobs in it. Until now these were fixed.",
      },
      {
        title: "Clear out old job alerts automatically",
        detail:
          "Also under Settings → Email Agent: Mailbox retention. Pick a number of days for your Social and Postings folders, and the agent moves older mail there to Trash. Starred mail is always kept, and nothing else is ever touched.",
      },
    ],
  },
  {
    version: "v1.22.4",
    date: "2026-11-06",
    headline: "Tailored résumés keep sections with headings of your own",
    notes: [
      {
        title: "Sections with your own headings stay in place",
        detail:
          "A section whose heading contained a word like \"Projects\" (for example \"Production AI Projects\") could come apart when your résumé was read: the heading showed up empty, and its content moved to the end under a plain \"Projects\" heading. Tailoring now puts them back together in the right place. Your next tailor fixes a résumé that was already affected, without re-reading it.",
      },
    ],
  },
  {
    version: "v1.22.3",
    date: "2026-11-05",
    headline: "Job pages fit on a phone",
    notes: [
      {
        title: "Job pages fit on a phone",
        detail:
          "On a phone, the Apply and Find on company site buttons crowded the job title down to a word or two, and the company name wrapped one word per line. The buttons now sit below the title, and the AI score sits above its summary so the summary uses the full width.",
      },
    ],
  },
  {
    version: "v1.22.2",
    date: "2026-10-30",
    headline: "AI errors say what actually went wrong, research is easier to read, and Back returns to your jobs",
    notes: [
      {
        title: "AI errors say what actually went wrong",
        detail:
          "Since June, when application answers, research, interview prep or résumé tailoring failed, Job Radar showed a confusing message about \"tenacity\" instead of the reason. A rejected key, a rate limit and a retired model all looked the same, and the API key warning never appeared for them. You now see the real reason, such as an invalid key or a rate limit, and the key warning shows where it should. A brief hiccup at your AI provider is also retried once before it reaches you, as it was always meant to be.",
      },
      {
        title: "Company research is formatted",
        detail:
          "Research on a job showed its formatting as raw symbols: headings started with ### and bold words were wrapped in **. It now shows proper headings, bold text and bullet lists.",
      },
      {
        title: "Copy error messages",
        detail:
          "You can now select the text of a pop-up message, and error messages have a Copy button. Pasting the exact error is easier than sending a screenshot.",
      },
      {
        title: "Back goes to your jobs, not the sign-in page",
        detail:
          "If you had to sign in again on the way to a job, which happens most often on a phone, the Back arrow on the job page took you to the sign-in page instead of your jobs list. Back now returns to your jobs list. Your browser's back button skips the sign-in page too.",
      },
    ],
  },
  {
    version: "v1.22.1",
    date: "2026-10-28",
    headline: "Add job opens in its own tab, so you never lose your place in the inbox",
    notes: [
      {
        title: "Add job opens in a new tab",
        detail:
          "Clicking Add job on a recruiter email took you away from the inbox, and coming back reset your filters and closed the email you were reading. Add job now always opens in its own tab, from the inbox, from the jobs list and from the bookmarklet, so the page you came from stays exactly as it was. Read the job there, add it or just close the tab. Cancel and the back arrow are gone, since closing the tab does the same thing. Links to jobs from the inbox open in a new tab too, and the inbox and jobs list catch up as soon as you return to them.",
      },
    ],
  },
  {
    version: "v1.22.0",
    date: "2026-10-28",
    headline: "Application answers and interview prep use your company research, and the inbox is clearer",
    notes: [
      {
        title: "Answers draw on the company research",
        detail:
          "Until now, the company research on a job was only there for you to read. Application answers, the refinement chat and interview prep saw just the posting and your résumé. Now, once a job has research, they use it too, so answers like \"Why do you want to work here?\" can speak to what the company actually does. Run research first to get this. Jobs without research work as before.",
      },
      {
        title: "Repeat jobs in the inbox open directly",
        detail:
          "When an alert repeats jobs from an earlier email, the inbox lists them as already listed from an earlier email. Until now they were plain text, so opening one meant finding that earlier email. Now each one opens the posting, the same as any other job in the inbox.",
      },
      {
        title: "Clearer inbox buttons",
        detail:
          "Skip is now Not interested, or Already have it for a job that matches one you have. It still only greys the posting out in the inbox. An email also showed \"Marked handled\" when you hadn't marked it, because the agent marks most emails processed itself, and after you dismissed it. That label is gone, since the status badge already says Processed or Discarded. A dismissed email now says Dismissed, with a Restore button.",
      },
    ],
  },
  {
    version: "v1.21.1",
    date: "2026-10-28",
    headline: "Job Radar fits an iPhone screen, and the job panel can be closed again",
    notes: [
      {
        title: "No more zooming in on iPhone",
        detail:
          "On an iPhone, tapping a text box with small text makes the browser zoom in. Signing in did that, and the zoom stayed on every screen afterwards, so the edges of the page were cut off until you pinched out. Text boxes now use a size the phone doesn't zoom for. This applies in Safari and in other iPhone browsers such as Brave or Chrome.",
      },
      {
        title: "Closing the side panel on a phone",
        detail:
          "On a phone, the panel that opens when you tap a job fills the screen, and its close button scrolled away as soon as you read down. The only way out was the browser's back button. The close button now stays in the top corner and is easier to tap. The recruiter panel had the same problem and is fixed too.",
      },
    ],
  },
  {
    version: "v1.21.0",
    date: "2026-10-27",
    headline: "Add a job from any careers page, and rescue jobs whose Adzuna link has died",
    notes: [
      {
        title: "The bookmarklet works on company careers sites",
        detail:
          "Before, it only knew eight job sites and said \"not yet supported\" everywhere else, so a job found on a company's own site meant copying and pasting each field. Now it reads the job details most careers sites publish, including those on Workday, Lever, iCIMS and SmartRecruiters, and turns hourly or monthly pay into a yearly salary at 40 hours a week. On a page without them, your AI model reads the page and fills in the form for you to check. That's one call on your key, and the description is copied word for word. Drag the button from Settings → Bookmarklet to your bar again to get the new version.",
      },
      {
        title: "Paste the posting",
        detail:
          "Add job has a Paste the posting box: paste a whole job page and your AI model fills in the form. Handy where the bookmarklet can't go, such as on your phone.",
      },
      {
        title: "Find on company site",
        detail:
          "Adzuna re-posts its ads every few days, so its links often lead to \"no longer available\" while the job is still open on the company's site. Jobs from Adzuna and the other job aggregators now have a Find on company site button that searches for the posting. Import it from the company's page and Job Radar offers to update the job you started from instead of adding a second copy: it takes the company's link and full posting, is scored again against the full description, and comes back to your list if it had expired.",
      },
    ],
  },
  {
    version: "v1.20.0",
    date: "2026-10-27",
    headline: "Star a job from its own page, timeline notes that save, and notifications you can always dismiss",
    notes: [
      {
        title: "Star a job from its page",
        detail:
          "The star now sits next to the title on a job's full page, which is where you land after adding a job. Star it there and it's easy to find again in the list with the Starred filter.",
      },
      {
        title: "Notifications' OK button works with the side panel open",
        detail:
          "If a notification was showing when you clicked a job in the list, its OK button stopped responding until you closed the side panel. It works now.",
      },
      {
        title: "Notes on a job's Timeline tab now save",
        detail:
          "Adding a note on the Timeline tab always failed with \"Failed to save note\", and nothing was saved. It saves now and appears in the timeline straight away. Notes in the Notes box were never affected.",
      },
    ],
  },
  {
    version: "v1.19.0",
    date: "2026-10-22",
    headline: "Use Job Radar from your AI assistant — and research and tailoring no longer make you wait",
    notes: [
      {
        title: "Research and tailoring run in the background",
        detail:
          "Click Generate or Tailor résumé and move on: the result appears on the job when it's done, usually within a minute, even if you've left the page. Before, you had to stay on the page, and a slow run could fail with \"Generation failed\" even though the work had finished.",
      },
      {
        title: "One run at a time",
        detail:
          "Only one research run and one tailoring run go at once per account, so a stray click can't queue up a bill on your AI key. If one is still going for another job, you'll be asked to wait for it.",
      },
      {
        title: "Alerts no longer look like they lost half their jobs",
        detail:
          "When a job alert repeats jobs an earlier alert already brought in, the inbox keeps them under the first email and now says so under the later one, with a link to the job if you imported it. Before, the later email simply showed fewer jobs than it contained.",
      },
      {
        title: "\"Marked handled\"",
        detail:
          "Once an email is handled or dismissed, the row says Marked handled instead of still offering the button.",
      },
      {
        title: "Use Job Radar from Claude, ChatGPT, Gemini or Grok",
        detail:
          "Add Job Radar as a connector in your AI assistant (the address is on Settings → Connected apps) and ask it things like \"what are my top five reviewed jobs?\". It can star jobs, add notes, dismiss ones that aren't a fit, mark closed postings expired and start research or tailoring — never mark a job applied — and every action shows in the job's timeline. Ask it to review or research a job and it uses Job Radar's own AI review and research, which stay saved on the job. The Connected apps page lists what you've connected, today's usage against the daily limits, and a Disconnect button.",
      },
      {
        title: "Add a job straight from a recruiter email",
        detail:
          "Recruiter emails in the inbox now have an Add job button that opens Add Job already filled in: the role, the company (the recruiter's firm, marked agency, when the client isn't named), location, remote, pay and the email's text as the description. Hourly rates become a yearly salary at 40 hours a week. The job link is now optional, since recruiter emails rarely have one, and the inbox marks the posting imported once you save.",
      },
      {
        title: "Signing in again takes you back where you were",
        detail:
          "Signing in used to drop you on the jobs list, losing the page you were on, when your session had expired, when you opened a link while signed out, or after changing a temporary password. Each of these now takes you back to that page — including the Allow page when you connect an AI assistant.",
      },
      {
        title: "A smaller target for changing status",
        detail:
          "In the jobs list, the status is now plain text with a small arrow beside it; only the arrow opens the status menu. Before, the whole status box was clickable and sat just under the Status column's filter, so it was easy to mark a job Applied when you meant to filter.",
      },
    ],
  },
  {
    version: "v1.18.0",
    date: "2026-10-15",
    headline: "Star the jobs you want to come back to",
    notes: [
      {
        title: "Star a job",
        detail:
          "Click the star next to any job to mark one you're considering but aren't ready to apply for. The star at the top of that column filters your list to just your starred jobs. Starred jobs are never expired for age or deleted automatically. The AI's Recommended flag now uses sparkles, so the two don't get mixed up.",
      },
      {
        title: "Any salary can be entered when adding a job",
        detail:
          "The salary boxes on Add job only accepted round thousands, so a range like $187,500 was refused. Any amount now works, and you can type or paste it as written, commas and dollar sign included.",
      },
    ],
  },
  {
    version: "v1.17.0",
    date: "2026-10-15",
    headline: "Inbox moves next to Recruiters, and the tabs get icons",
    notes: [
      {
        title: "Inbox is now a tab on the Jobs page",
        detail:
          "Inbox has moved from the top bar to the row with Jobs, Connections and Recruiters, and its count of emails waiting for review comes with it. Old links and bookmarks to the Inbox still work.",
      },
      {
        title: "Icons on the Jobs page tabs",
        detail:
          "Each tab has an icon now: a briefcase, a plug, a handshake and an inbox tray. On a phone the tabs show just the icons, so all four fit on one line.",
      },
    ],
  },
  {
    version: "v1.16.1",
    date: "2026-10-14",
    headline: "Company research no longer fails partway through",
    notes: [
      {
        title: "Research and longer answers finish again",
        detail:
          "Company research often failed with \"Generation failed\" or a message saying the answer was cut off, and the work was lost. Longer application answers could hit the same limit. We'd set the space for these answers too small. That's fixed, and it costs you nothing extra: you're only billed for what the AI actually writes. If research failed for you recently, just run it again.",
      },
    ],
  },
  {
    version: "v1.16.0",
    date: "2026-10-13",
    headline: "Possible duplicates in your Inbox are now easy to deal with.",
    notes: [
      {
        title: "See what a possible duplicate matches",
        detail:
          "An Inbox posting marked as a possible duplicate now shows which of your jobs it looks " +
          "like, with a link to it, so you can check in one click. If it's the same job, choose " +
          "\"Same job — skip\". Any posting can be skipped, and Undo brings it back.",
      },
      {
        title: "The bookmarklet knows when you already have a job",
        detail:
          "Importing a job you already have (same company, title and city) now takes you to it " +
          "instead of adding a copy that gets scored again. If the link you imported is better, " +
          "your job now uses it. If it really is a separate opening, choose \"Add as a separate " +
          "job anyway\".",
      },
    ],
  },
  {
    version: "v1.15.1",
    date: "2026-10-13",
    headline: "Fewer duplicate jobs, fewer dead links, and a steadier service.",
    notes: [
      {
        title: "Duplicate jobs are cleared up",
        detail:
          "The same job could appear in your list again and again: one job search service gave " +
          "a posting a new ID almost every day, and Adzuna re-posts openings under new IDs. Each " +
          "copy was added as a new job and scored by AI on your key. A re-listed job now updates " +
          "the one you already have instead of adding another copy. Duplicates already in your " +
          "list will age out on their own.",
      },
      {
        title: "Fewer dead links",
        detail:
          "Job boards often re-post an opening under a new link and retire the old one, which is " +
          "why some jobs you opened said they were no longer available. When a job is listed " +
          "again, Job Radar now switches to the newest link. A job that had expired but is being " +
          "advertised again comes back to your list. Jobs you dismissed stay dismissed.",
      },
      {
        title: "More reliable",
        detail:
          "Job Radar's servers were slowly running out of memory, which caused brief outages and " +
          "could interrupt job scoring. We found the two causes and fixed them.",
      },
    ],
  },
  {
    version: "v1.15.0",
    date: "2026-10-07",
    headline: "Tailored résumés keep every section, in your order, and search is clearer.",
    notes: [
      {
        title: "Tailored résumés keep every section",
        detail:
          "Sections like Certifications, Volunteering or Publications, or any section you'd named " +
          "yourself, were being left out of tailored résumés and their PDFs, and your headings " +
          "were swapped for standard ones. Every section now comes through under the heading you " +
          "gave it. The first time you tailor after this update, Job Radar re-reads your résumé to " +
          "pick up anything it missed, so jobs you tailored before will say your base résumé " +
          "changed. Re-tailor them to bring the missing sections in.",
      },
      {
        title: "The PDF matches the screen",
        detail:
          "The tailor page and the PDF could show your sections in different orders, and " +
          "neither always matched your résumé. Both now follow the order you wrote them in.",
      },
      {
        title: "Reorder sections for one job",
        detail:
          "Use the arrows on the section headings in the Tailored column, or ask in the refine " +
          "box (\"put Experience before Projects\"). It shows up as one change you can accept or " +
          "reject, and the PDF follows.",
      },
      {
        title: "Search runs when you ask it to",
        detail:
          "On the Jobs tab, type and press Enter or click the magnifying glass. You'll see a " +
          "spinner while it runs and a line saying what you searched for and how many jobs " +
          "matched. A failed search used to leave old results on screen with no warning; it now " +
          "tells you and offers to try again.",
      },
    ],
  },
  {
    version: "v1.14.0",
    date: "2026-10-02",
    headline: "Choose a stronger AI model for what employers read, and use xAI's Grok.",
    notes: [
      {
        title: "A separate model for writing",
        detail:
          "Each AI key now has an analysis model, used for scoring, research and summaries only " +
          "you see, and an optional writing model for application answers, tailored résumés and " +
          "interview prep. Keep a cheap model for the high-volume work and spend on quality where " +
          "an employer will read it. Set it in Settings → API Keys.",
      },
      {
        title: "xAI's Grok is supported",
        detail:
          "Add an xAI key in Settings → API Keys to use the Grok models. Groq, which was already " +
          "listed, is a different company that runs open models like Llama.",
      },
      {
        title: "No more false \"couldn't be read as a score\" warnings",
        detail:
          "Job Radar could tell you your model was returning unreadable answers and pause scoring " +
          "when it was working fine: a few bad answers spread over weeks counted the same as three " +
          "in a row. If you saw that warning recently, it probably wasn't your model. It now only " +
          "appears after three bad answers in a row. If scoring was paused by that warning, it has " +
          "resumed.",
      },
      {
        title: "The Inbox page loads again",
        detail:
          "If you use the email agent, the Inbox page could fail to load when an email didn't " +
          "match any of your jobs. That's fixed.",
      },
      {
        title: "LinkedIn recruiters show up as suggestions",
        detail:
          "Recruiters who contact you through LinkedIn InMail now appear as separate suggestions " +
          "on the Recruiters page. They come without an email address, because LinkedIn hides it.",
      },
    ],
  },
  {
    version: "v1.13.2",
    date: "2026-08-07",
    headline: "Scoring works again if you use Claude, and long AI answers no longer time out.",
    notes: [
      {
        title: "Job scoring is fixed for Anthropic keys",
        detail:
          "Last week's release broke scoring for anyone using an Anthropic (Claude) key — Job " +
          "Radar was asking Claude for its answer in a way that made it reply with the right " +
          "kind of data but the wrong fields, so nothing could be scored. If your jobs stopped " +
          "getting scores on August 5th, that's why. It's fixed, and unscored jobs should start " +
          "filling in. Other providers were unaffected.",
      },
      {
        title: "Long AI answers aren't cut off any more",
        detail:
          "Interview prep and other generation could fail with \"Generation failed\" after about " +
          "a minute, even when the answer had finished and been saved correctly — refreshing the " +
          "page would show work that had been reported as an error. Requests now have the time " +
          "they need.",
      },
    ],
  },
  {
    version: "v1.13.0",
    date: "2026-08-05",
    headline: "Job scoring is fixed, and your LinkedIn connections are now a searchable table.",
    notes: [
      {
        title: "Job scoring is working again",
        detail:
          "Scoring had stopped for some accounts. The service that scores jobs was running out " +
          "of memory and restarting, and some AI models were replying with commentary instead of " +
          "the exact format Job Radar needs. Both are fixed. Jobs that have been sitting unscored " +
          "should start filling in.",
      },
      {
        title: "You'll be told when your AI model can't be used",
        detail:
          "If your provider rejects your model, rate-limits you, or returns answers that can't be " +
          "read as a score, you now get a notice instead of jobs quietly going unscored. Scoring " +
          "pauses rather than repeatedly spending your quota on answers it can't use.",
      },
      {
        title: "Interview prep works with your writing skills",
        detail:
          "Attaching a detailed writing skill to interview prep made it fail — the answer ran " +
          "past an internal limit and was thrown away, reported as \"AI returned malformed " +
          "JSON\". There's now room for a full set of questions with your skills applied, and " +
          "if a response is ever cut short you'll be told that plainly instead of it being " +
          "blamed on your model.",
      },
      {
        title: "Writing skills are used in full",
        detail:
          "Long writing skills were being trimmed to their first few thousand characters before " +
          "reaching the AI on some features, so a detailed style guide was only partly in force. " +
          "The whole skill is now sent.",
      },
      {
        title: "Your connections are a real table now",
        detail:
          "Under Jobs → Connections. Sort by name, company, position or when you connected, and " +
          "search across every column. Profile links from LinkedIn's export are included — " +
          "re-upload your Connections.csv to fill them in, as they weren't captured before.",
      },
      {
        title: "See who you know where you're applying",
        detail:
          "A Job checkbox marks any connection whose employer has a role on your list, and " +
          "clicking the company name jumps to those jobs.",
      },
      {
        title: "Recruiters moved",
        detail:
          "Now a tab alongside Jobs and Connections instead of a link in the top bar.",
      },
    ],
  },
];

/** The release the banner announces, or null when there are none yet. */
export const LATEST: Release | null = RELEASES[0] ?? null;
