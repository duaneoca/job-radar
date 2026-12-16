import { Tabs, TabsList, TabsTrigger, TabsContent } from "../components/ui/tabs";
import { Separator } from "../components/ui/separator";
import { useSearchParams } from "react-router-dom";
import { useAuthStore } from "../store/auth";
import { RELEASES } from "../lib/releases";

// ─── Section heading helpers ──────────────────────────────────────────────────

function H2({ children }: { children: React.ReactNode }) {
  return <h2 className="text-base font-semibold mt-6 mb-1 first:mt-0">{children}</h2>;
}

function H3({ children }: { children: React.ReactNode }) {
  return <h3 className="text-sm font-medium mt-4 mb-1">{children}</h3>;
}

function P({ children }: { children: React.ReactNode }) {
  return <p className="text-sm text-muted-foreground leading-relaxed">{children}</p>;
}

function Li({ children }: { children: React.ReactNode }) {
  return <li className="text-sm text-muted-foreground leading-relaxed">{children}</li>;
}

function Callout({ children }: { children: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-primary/20 bg-primary/5 px-4 py-3 text-sm text-foreground leading-relaxed">
      {children}
    </div>
  );
}

// ─── Tabs ─────────────────────────────────────────────────────────────────────

function GettingStartedTab() {
  return (
    <div className="max-w-2xl space-y-4">
      <H2>Step 1 — Set up your profile</H2>
      <P>Go to <strong>Profile → Resume</strong> and paste in your resume text. This is the
        foundation for all AI features — scoring, cover letters, research summaries, and
        interview prep all draw from it.</P>
      <P>While you're there, add a few <strong>Career Stories</strong> (Profile → Career Stories).
        These are specific examples from your work history that the AI references when
        generating coaching notes and application answers.</P>

      <Separator />

      <H2>Step 2 — Set your criteria</H2>
      <P>Go to <strong>Profile → Job Criteria</strong> and fill in:</P>
      <ul className="list-disc list-inside space-y-1 ml-2">
        <Li><strong>Job titles</strong> — what roles you're targeting (one per line). The scraper uses these as search keywords.</Li>
        <Li><strong>Work arrangement</strong> — remote, hybrid, onsite, or any.</Li>
        <Li><strong>Search regions</strong> — locations fed to job boards.</Li>
        <Li><strong>Minimum salary</strong> — jobs below this get a low salary score.</Li>
        <Li><strong>Target / excluded companies</strong> — boost or hide specific employers.</Li>
      </ul>

      <Separator />

      <H2>Step 3 — Add your API keys</H2>
      <P>Go to <strong>Settings → API Keys</strong> and add, at a minimum, an{" "}
        <strong>Adzuna</strong> key (the job source) and an <strong>AI</strong> key
        (for scoring &amp; generation). A <strong>Tavily</strong> key is recommended for
        company research. Everything runs on your own keys — Job Radar never stores them in
        plaintext. See the <strong>API keys</strong> tab for what each one does and where to
        get it.</P>

      <Separator />

      <H2>Step 4 — Get jobs</H2>
      <P>Once your Adzuna key is in, jobs are scraped automatically and appear in your Jobs
        list shortly after. You can also add jobs manually from any job site using the
        bookmarklet in <strong>Settings → Bookmarklet</strong>.</P>

      <Separator />

      <H2>Step 5 — Work your pipeline</H2>
      <P>Jobs arrive scored and sorted. Open any job to see the AI breakdown, generate
        application materials, and track your status as you move through the process.</P>
    </div>
  );
}

function JobPipelineTab() {
  return (
    <div className="max-w-2xl space-y-4">
      <H2>How jobs get in</H2>
      <P>Once you've added your Adzuna key and set your criteria, Job Radar scrapes for you
        automatically every 6 hours — and right away whenever you save your criteria. It
        searches against <em>your</em> job titles and locations, and the jobs it finds are
        yours alone (not shared with other users). Sources:</P>
      <ul className="list-disc list-inside space-y-1 ml-2">
        <Li><strong>Adzuna</strong> — the main job board; searched with your own Adzuna key. No key, no Adzuna results.</Li>
        <Li><strong>The Muse</strong> — matched to the categories your job titles fall into</Li>
        <Li><strong>Remotive</strong> — remote-only roles</Li>
        <Li><strong>JSearch</strong> — searches the Google for Jobs index (LinkedIn, Indeed and
          more) with your own RapidAPI key. Checked at most once a day to stay inside the free
          plan's monthly quota. No key, no JSearch results.</Li>
        <Li><strong>Company boards</strong> — every company in your <em>Target companies</em> list
          is watched directly on its Greenhouse, Ashby, or Lever job board (free, no key).
          Only roles matching your job titles are pulled in, so watching big companies
          doesn't flood your list or your AI scoring budget.</Li>
      </ul>
      <P>Each job is scored against your resume and criteria using your AI key, then sorted by
        match. You can also capture jobs directly from job sites using the bookmarklet
        (see below).</P>

      <Separator />

      <H2>Bookmarklet — adding jobs manually</H2>
      <P>The bookmarklet lets you add a job to Job Radar in one click from the job's page,
        on job boards and on companies' own careers sites. No copy-pasting required.</P>
      <P><strong>Add Job opens in its own tab</strong>, whether you come from the bookmarklet,
        the <strong>Add job</strong> button on your jobs list, or a recruiter email in the inbox.
        The page you came from stays as it was. When you're done, or if you decide not to add
        the job, just close the tab: nothing is saved until you click <strong>Add job</strong>.</P>

      <H3>Setup (one time)</H3>
      <ol className="list-decimal list-inside space-y-1 ml-2">
        <Li>Go to <strong>Settings → Bookmarklet</strong></Li>
        <Li>Drag the <strong>"Add to Job Radar"</strong> button to your browser's bookmarks bar</Li>
        <Li>If you don't see the bookmarks bar, enable it in your browser settings</Li>
      </ol>

      <H3>Using it</H3>
      <ol className="list-decimal list-inside space-y-1 ml-2">
        <Li><strong>Keep Job Radar open</strong> in another tab or window — the bookmarklet opens a new tab in Job Radar to complete the import</Li>
        <Li>Open the job posting itself (not a list of search results)</Li>
        <Li>Click <strong>"Add to Job Radar"</strong> in your bookmarks bar</Li>
        <Li>A new Job Radar tab opens with the job details pre-filled — review and save</Li>
        <Li>The job is added to your list and queued for AI scoring automatically</Li>
      </ol>

      <H3>Supported sites</H3>
      <ul className="list-disc list-inside space-y-1 ml-2">
        <Li><strong>LinkedIn</strong> — fully supported</Li>
        <Li><strong>Dice</strong> — fully supported</Li>
        <Li><strong>BuiltIn</strong> — fully supported</Li>
        <Li><strong>Monster</strong> — fully supported</Li>
        <Li><strong>ZipRecruiter</strong> — fully supported</Li>
        <Li><strong>Indeed</strong> — fully supported</Li>
        <Li><strong>Ashby</strong> (jobs.ashbyhq.com) — fully supported</Li>
        <Li><strong>Greenhouse</strong> (job&#8288;-&#8288;boards.greenhouse.io) — fully supported</Li>
        <Li><strong>Any other site</strong> — see below</Li>
      </ul>

      <H3>Company career sites and other job pages</H3>
      <P>On a site not listed above, the bookmarklet first looks for the job details the page
        publishes for search engines. Most company careers sites have them, including those run
        on Workday, Lever, iCIMS and SmartRecruiters. These are exact and cost nothing. When
        they leave out the pay, it's read from the description, and hourly or monthly pay is
        shown as a yearly salary at 40 hours a week.</P>
      <P>If the page has none, the bookmarklet sends the page's text to Job Radar, and your AI
        model picks out the title, company, location, pay and description. That's one call on
        your key. The description is copied from the page word for word, never rewritten.
        Check the form before saving. If the page has a lot besides the job, highlight the
        posting before clicking the bookmarklet and only that part is sent.</P>
      <P>Some sites show the job inside a frame from another site. The bookmarklet can't read
        those, so it offers to open the job on its own page; click the bookmarklet again there.</P>
      <P><strong>Updated the bookmarklet?</strong> Your browser keeps its own copy, so after a
        release that changes it, drag the button from Settings → Bookmarklet to your bar again.</P>

      <H3>Paste the posting</H3>
      <P>Where the bookmarklet can't help, such as on your phone, open <strong>Add job</strong>,
        choose <strong>Paste the posting</strong>, and paste the whole job page (select all,
        copy, paste). Your AI model fills in the form the same way.</P>

      <Separator />

      <H2>Dead links: Find on company site</H2>
      <P>Adzuna and the other job aggregators re-post their ads every few days, so a link can
        lead to "no longer available" while the job is still open on the company's own careers
        site. Jobs from those sites have a <strong>Find on company site</strong> button, on the
        job's page and at the bottom of its side panel, that searches for the posting.</P>
      <P>When you find it, import it with the bookmarklet (or paste it on Add job). Job Radar
        remembers which job you were looking for and offers to <strong>update that job</strong>
        instead of adding a new one. It takes the company's link and full posting, is scored
        again (aggregators often give only part of the description), and if it had expired it
        comes back to your list. Turn the switch off, or choose <em>Not that job</em>, to add it
        as a separate job.</P>

      <Separator />

      <H2>Deduplication</H2>
      <P>Job boards list the same opening many times — Adzuna re-posts openings under new
        IDs every few days, and the same role turns up on several sites. Job Radar treats a
        job with the <strong>same company, title and city</strong> as one you already have:
        it isn't added again or re-scored. Instead your existing entry is refreshed with the
        newest link, so you're less likely to click through to an ad that's been taken down.
        A job that had expired comes back to your list if it's advertised again recently;
        jobs you dismissed stay dismissed.</P>
      <P>Two cases are never merged: the same title in different cities (they may be
        separate openings), and listings from a company's own careers board. Jobs you add
        with the bookmarklet are checked too — if you already have the role you're taken to
        it, and can choose <em>Add as a separate job anyway</em> if it really is a different
        opening.</P>

      <Separator />

      <H2>AI review</H2>
      <P>Each new job is automatically queued for AI scoring. The reviewer runs per-user —
        the same job gets scored separately against each person's profile and criteria.
        Scores appear on the job card once the review completes (usually within seconds).</P>

      <Separator />

      <H2>Job statuses</H2>
      <ul className="list-disc list-inside space-y-1 ml-2">
        <Li><strong>New</strong> — just arrived, not yet actioned</Li>
        <Li><strong>Reviewed</strong> — you've looked at it</Li>
        <Li><strong>Referral req.</strong> — you've asked a contact for a referral and are
          waiting to hear back. Like the other active statuses, these jobs are never
          auto-expired, so a pending referral won't age out from under you.</Li>
        <Li><strong>Applied</strong> — application submitted</Li>
        <Li><strong>Interviewing</strong> — active interview process</Li>
        <Li><strong>Offer</strong> — offer received</Li>
        <Li><strong>Rejected</strong> — closed out</Li>
        <Li><strong>Dismissed</strong> — not interested, hidden from default view</Li>
        <Li><strong>Expired</strong> — set automatically, for either of two reasons: the job
          sat New or Reviewed without you actioning it for a month, or <em>the posting itself</em>
          is more than three weeks old. That second rule matters because listings from the big
          job boards come down within a week or two, so an old posting is almost always a dead
          link even if we only found it yesterday. Jobs you captured with the bookmarklet, and
          jobs watched directly on a company's own board, are never expired for age. For
          company boards we can do better than a guess: we re-read the board every scrape,
          so a role that disappears from it has genuinely been taken down, and we expire it
          once it has been missing twice in a row. Expired, Rejected, and Dismissed jobs are deleted after a
          grace period, and you can always set the status back yourself.</Li>
      </ul>

      <Separator />

      <H2>Starring jobs</H2>
      <P>Click the <strong>star</strong> next to a job, in the list, at the top of its side
        panel, or beside the title on its full page (where you land after adding a job), to
        mark one you want to come back to: a role you're considering but aren't
        ready to apply for. Starring doesn't change the job's status. To see only your starred
        jobs, use the star at the top of that column to filter for <em>Starred</em>.</P>
      <P>A starred job is never expired for sitting untouched or for its age, and it's never
        deleted automatically. If the company takes the posting off its own careers board,
        it's still marked <strong>Expired</strong> so you know, but it stays starred on your
        list until you remove it.</P>

      <Separator />

      <H2>Filtering and sorting</H2>
      <P>The Jobs list defaults to showing New jobs sorted by AI score descending — highest
        matches first. Use the filters to switch status, sort by date, or search by title
        or company.</P>
      <P>To search, type in the box and press <strong>Enter</strong> (or click the magnifying
        glass) — typing alone doesn't search. While results load the glass becomes a spinner and
        the list dims; once they're in, a line above the table says what you searched for and
        how many jobs matched. Your last search is remembered for next time — use × or
        "Clear search" to drop it.</P>
    </div>
  );
}

function ScoringTab() {
  return (
    <div className="max-w-2xl space-y-4">
      <P>Each job gets an overall score from 1–10, built from five equal-weight dimensions.
        The overall score is the simple average of the five ranks. You can customise the
        entire scoring rubric in <strong>Profile → AI Prompts → AI scoring prompt</strong>.</P>

      <Separator />

      <H2>The five dimensions</H2>

      <H3>1. Skills match</H3>
      <P>Counts how many skills in the job posting match or are transferable to yours.
        Takes the match percentage, adds 20% (employers rarely expect all listed skills),
        caps at 100%, then maps to 1–10.</P>

      <H3>2. Experience match</H3>
      <P>Same fuzzy matching logic applied to years and types of experience described
        in the posting versus your background.</P>

      <H3>3. Location</H3>
      <P>Compares the job's work arrangement (remote / hybrid / onsite) with your preference
        and commute tolerance. Remote-to-remote = 10. Incompatible arrangement = 1.
        Hybrid and onsite roles are scored 2–9 based on estimated commute distance.</P>

      <H3>4. Education</H3>
      <P>10 = exact degree match · 8 = related degree · 5 = level matched ·
        3 = one level below requested · 1 = no match.</P>

      <H3>5. Salary</H3>
      <P>10 = well above your desired salary · 8–9 = somewhat above · 5–7 = within range ·
        2–4 = tight fit · 1 = below your minimum · 5 = no salary listed (neutral).</P>

      <Separator />

      <H2>Recommended flag</H2>
      <P>Jobs with an overall score ≥ 6.0 are flagged as <strong>Recommended</strong>,
        shown with sparkles next to the score. That's the AI's view; the star is yours.
        You can adjust this threshold by editing the scoring prompt.</P>

      <Separator />

      <H2>Pros and cons</H2>
      <P>Along with the numeric score, the AI writes 2–4 specific strengths and 1–3 honest
        gaps grounded in the actual job description and your profile — not generic filler.</P>

      <Separator />

      <H2>Customising the scoring</H2>
      <P>The full rubric is editable in <strong>Profile → AI Prompts → AI scoring prompt</strong>.
        The default text is pre-loaded so you can see exactly how it works and tweak from
        there. Good reasons to edit: adjust the salary bands, change how skills fuzziness
        is applied, add a sixth dimension, or emphasise certain factors more heavily.
        The JSON output format is always appended automatically and can't be changed —
        everything else is yours to modify. Saving a blank value resets to the default.</P>
    </div>
  );
}

function ApplicationToolsTab() {
  return (
    <div className="max-w-2xl space-y-4">
      <P>Open any job and use the tabs to generate AI-assisted content. All generation
        uses your own AI API key (Anthropic, OpenAI, Google, xAI, or Groq) and draws from your
        resume, career stories, and voice guidelines.</P>

      <Separator />

      <H2>Research</H2>
      <P>The Research tab generates a company summary based on the job posting. It covers
        what the company does, culture signals, growth stage, and why this role could be
        a good fit for your background.</P>
      <P>Research runs in the background: click <strong>Generate</strong> and move on. The
        summary appears on the job when it's done, usually within a minute, even if you've
        left the page. One research run goes at a time per account, so if one is still going
        for another job you're asked to wait for it.</P>
      <P>If the research covers the wrong company, or misses what you care about, open
        <strong> Steer the research</strong>, say what's right (for example, "the company is
        interface.ai, not Interface flooring") and generate again. If you name the company's
        website and have a Tavily key, that site is searched first. Your guidance is saved on
        the job and used each time until you clear it. When a company's name is ambiguous, the
        summary should say so at the top and suggest what to enter.</P>
      <P>Once a job has research, your application answers, the refinement chat and
        interview prep use it too, so "Why do you want to work here?" draws on what the
        company actually does. They're told it may be out of date, so they use it for
        background rather than quoting its figures or news. Run research before writing
        answers to get this.</P>
      <P>You can customise the research prompt in <strong>Profile → AI Prompts →
        Company research prompt</strong>.</P>

      <Separator />

      <H2>Application</H2>
      <P>The Application tab shows one section per template you've defined in
        <strong> Profile → AI Prompts → Application templates</strong>. Defaults include
        a cover letter, "Why do you want to work here?", and an "About me" summary.</P>
      <P>Each section generates independently. You can refine any answer with the
        chat box below it — ask the AI to make it shorter, more formal, or to emphasise
        a different aspect of your background.</P>
      <P>Your <strong>voice guidelines</strong> are automatically injected into every
        application prompt so generated text sounds like you.</P>

      <Separator />

      <H2>Interview prep</H2>
      <P>The Interview Prep tab generates 12–15 questions a hiring manager would
        realistically ask, across four categories: Behavioral, Technical, Situational,
        and Culture/Motivation.</P>
      <P>Each question includes a coaching note that names the best career story from
        your profile to draw on and the angle to emphasise for this specific role. Add
        your own notes to each card as you prepare.</P>
      <P>You can edit, delete, or add questions manually, and save your changes.</P>

      <Separator />

      <H2>Tailor résumé</H2>
      <P>The Tailor résumé tab rewrites your résumé to line up with a specific posting.
        The AI proposes targeted edits — reworded bullets, re-ordered skills, emphasis
        shifts — and shows them as a <strong>line-by-line diff you accept or reject</strong>,
        so you stay in control of every change.</P>
      <P>It's deliberately <strong>honest</strong>: a locked guideline stops it from
        inventing experience, tools, or titles you don't have. If there's a genuine gap
        between you and the role, it leaves the gap rather than papering over it.</P>
      <P>The AI may also <strong>re-order things</strong> to lead with what's most relevant to
        the posting — bullets inside a role, or whole entries within a section (promoting a
        project, say). Either way it arrives as a single <em>changed order</em> change showing
        the section before and after, not one edit per line, and you accept or reject the whole
        re-ordering at once.</P>
      <P>Entries are matched by their heading and bullets by their text, so a re-ordering is
        recognised as a move rather than a pile of rewrites. If something was moved <em>and</em>
        reworded, the wording shows up as its own separate change — so you can take the new
        order while keeping your original phrasing, or the reverse. A bullet moved between
        phases of the same job is the one case that still shows as a removal plus an
        addition.</P>
      <P><strong>Your sections, your headings.</strong> Every section of your résumé is kept —
        Certifications, Volunteering, Publications, or anything you've named yourself ("Current
        stuff") — under the heading you gave it, and the AI tailors them like any other section.
        It can't rename, drop, or invent a section.</P>
      <P><strong>Section order</strong> follows your own résumé — the tailor page and the PDF
        draw your sections in the order you wrote them. The AI never moves whole sections on
        its own, but you can for a particular job: use the arrows on the section headings in
        the Tailored column, or ask in the refine box ("put Experience before Projects").
        Either way it becomes one <em>changed order</em> change for the sections, and the PDF
        always matches what's on screen. Reject it to put your sections back.</P>
      <P>Tailoring runs in the background. Click <strong>Tailor résumé</strong> and you can
        close the tab; it takes a minute or so, and the draft is saved with the job for you
        to review when you come back. One tailoring run goes at a time per account.</P>
      <P>When you're happy, export a clean, templated <strong>PDF</strong> — pick a template,
        adjust font/density/margins, and print or download. Your tailored version is saved
        with the job, so you can come back to it later.</P>

      <Separator />

      <H2>Connected apps</H2>
      <P>You can let an AI assistant — Claude, ChatGPT, Gemini or Grok — use your Job Radar
        account, so you can ask it things like "which of my reviewed jobs are worth an
        application?" and have it star them or start research for you. When you connect one,
        Job Radar shows you exactly what it will be able to do and asks you to allow it.</P>
      <P><strong>To connect Claude:</strong> Settings → Connectors → <em>Add custom connector</em>,
        then paste the address shown on <strong>Settings → Connected apps</strong> (it ends in
        <code>/mcp</code>). ChatGPT, Gemini and Grok have a similar setting. You'll be sent to Job
        Radar to sign in and approve.</P>
      <P>A connected assistant can list and read your jobs, star them, add notes (added under
        yours, never replacing them), dismiss jobs that aren't a fit or mark jobs whose posting
        has closed as expired — always with a reason — and start company research or résumé
        tailoring. It can't mark a job applied or change any other status, see your API keys, or
        change your settings. Tailored résumés still wait for you to accept each change.
        Anything it starts bills your own AI key, just as when you click the button, and every
        action shows in the job's timeline with the assistant's name.</P>
      <P>Ask it to <em>review</em> a job and it leads with Job Radar's own AI review — the score,
        summary, pros and cons you see here — before adding its own view; ask it to
        <em>research</em> a company and it runs Job Radar's research, so the result is saved on
        the job. If a company has several jobs, it asks which one you mean.</P>
      <P><strong>Daily limits</strong> (per account, assistants only — your own clicks are never
        limited): 20 research runs, 10 tailoring runs, and 25 jobs dismissed or expired. Dismissed
        and expired jobs are deleted after 14 days unless starred, which is why that one is
        capped. The Connected apps page shows how much has been used.</P>
      <P><strong>Settings → Connected apps</strong> lists everything you've connected, what each
        can do and when it was last used, with a <em>Disconnect</em> button that cuts it off at
        once.</P>

      <Separator />

      <H2>Timeline</H2>
      <P>The Timeline tab keeps a running log of everything that happens with a job.
        Status changes (New → Applied → Interviewing etc.) and AI review scores are
        logged automatically. You can also add your own freeform notes — phone screen
        scheduled, recruiter name, follow-up sent — anything worth remembering.
        Events are shown newest-first.</P>
    </div>
  );
}

function PromptsTab() {
  return (
    <div className="max-w-2xl space-y-4">
      <P>All AI behaviour in Job Radar is driven by prompts you control. Go to
        <strong> Profile → AI Prompts</strong> to edit them — and to load a
        <strong> writing skill</strong> if the generated text doesn't sound the way you want.</P>

      <Separator />

      <H2>AI scoring prompt</H2>
      <P>This is the full rubric the AI uses when scoring a job. It defines the five
        dimensions and how each is evaluated. The default is pre-loaded so you can see
        exactly how it works. The output format (the JSON structure the code parses) is
        always appended automatically — everything else is yours to change.</P>
      <P>Good reasons to edit it: change how skills fuzziness is calculated, adjust the
        salary scoring bands, add a sixth dimension, or weight certain factors higher
        by adding explicit instructions. Saving a blank value resets to the default.</P>

      <Separator />

      <H2>Voice guidelines</H2>
      <P>Describe your writing style, tone, and preferences. This block goes into the
        <strong> Application</strong> tab — both the first draft and the refinement chat.
        It is <em>not</em> used for company research, interview prep, or résumé tailoring;
        for those, add a <strong>writing skill</strong> below. Example:</P>
      <div className="rounded-md bg-muted px-4 py-3 text-xs font-mono text-muted-foreground whitespace-pre-wrap">
        {`I write in a direct, confident tone. I avoid buzzwords like "passionate" and "synergy". I prefer short sentences and focus on outcomes over activities. I don't use em dashes.`}
      </div>

      <Separator />

      <H2>Writing skills</H2>
      <P>A <strong>writing skill</strong> is a set of writing rules you load into Job Radar —
        your own house style, or a document someone gave you. Paste it in or upload a
        <code> .md</code> file under <strong>Profile → AI Prompts</strong>. Each skill has its
        own on/off switch, so you can keep several and use whichever fits.</P>
      <P>Switch on the places each skill should apply:</P>
      <ul className="list-disc list-inside space-y-1 ml-2">
        <Li><strong>Application answers</strong> — cover letters, screening answers, refinement chat</Li>
        <Li><strong>Company research</strong> — the research summary on each job</Li>
        <Li><strong>Interview prep</strong> — the coaching notes on generated questions</Li>
        <Li><strong>Résumé tailoring</strong> — the wording of tailored bullets</Li>
        <Li><strong>Job scoring</strong> — the match summary, pros, and cons (off by default)</Li>
      </ul>
      <P>Skills shape <em>wording only</em>. They sit below the locked rules in every prompt, so a
        skill can never loosen the résumé honesty contract, change a score, or break the
        structure the app expects back. Two prompts never receive them at all: the one that
        rewrites your own prompts, and the one that reads your résumé into structured form —
        a style rule in either would corrupt the result.</P>
      <Callout>
        Every enabled skill is sent with each matching AI call, so a long document costs input
        tokens on <strong>your</strong> API key each time. The character and token estimate under
        the skills list tells you how much you're adding; it turns amber when it gets heavy.
      </Callout>

      <Separator />

      <H2>Company research prompt</H2>
      <P>Instructions for the AI when you click Generate in the Research tab. The job
        posting and your resume are always included as context — this prompt tells the AI
        what to focus on and how to structure the output.</P>

      <Separator />

      <H2>Application templates</H2>
      <P>Each template becomes a section in the Application tab for every job. The label
        is the section heading. The prompt tells the AI what to write — it's automatically
        combined with your voice guidelines and the job + resume context.</P>
      <P>You can add, remove, and reorder templates. Changes apply to all future
        generation; previously generated answers are preserved.</P>

      <Separator />

      <H2>Interview prep prompt</H2>
      <P>Controls what the AI generates when you click Generate prep. The default asks
        for 12–15 questions across four categories with career-story-linked coaching
        notes. Edit it to change the number of questions, add a fifth category, or
        shift the focus toward technical depth.</P>
    </div>
  );
}

function InboxRecruitersTab({ agentEnabled }: { agentEnabled: boolean }) {
  return (
    <div className="max-w-2xl space-y-4">
      {agentEnabled ? (
        <P>Beyond scraping and scoring, Job Radar can watch your inbox, keep a recruiter
          contact list, and ping you on Slack — so nothing falls through the cracks.</P>
      ) : (
        <P>Beyond scraping and scoring, Job Radar keeps a recruiter contact list so
          nothing falls through the cracks. (There's also an optional email agent that
          watches your inbox — it's currently disabled by the administrator, so those
          features are hidden.)</P>
      )}

      {agentEnabled && (
        <>
          <Separator />

          <H2>Inbox &amp; the email agent</H2>
          <P>Connect a mailbox and the email agent reads your job-related email, sorts each
            message into a category (application confirmation, recruiter outreach, interview
            request, rejection, and so on), and matches it back to the job in your pipeline —
            logging the update on that job's timeline automatically.</P>
          <P>A posting marked as a <strong>possible duplicate</strong> shows which of your
            jobs it looks like, with a link to it. If it's the same job, choose
            <em>Already have it</em>; if not, open the link and import it as usual (if it turns
            out you have it after all, the import takes you to it rather than adding a copy).
            Any other posting can be set aside with <em>Not interested</em>. Either one only
            greys the posting out in the inbox so you know you've seen it; your jobs list isn't
            changed, and <em>Undo</em> brings it back.</P>
          <P>Recruiter emails show who wrote — name, title, employer, and email, phone or
            LinkedIn when the agent found them — even when there's no job in the email to add.
            Recruiter, application and network emails often have nothing to import; the inbox
            says so rather than suggesting something went wrong. To keep a recruiter, add them
            from <strong>Jobs → Recruiters</strong>, where they're suggested for you.</P>
          <P>Each email has a status badge. The agent marks most emails <strong>Processed</strong>
            itself. For an email that's <strong>Pending</strong> or <strong>Needs review</strong>,
            <em>Mark handled</em> says you've dealt with it and moves it to Processed.
            <em>Dismiss</em> marks any email as not relevant: it stays in the list as
            <strong>Discarded</strong>, and <em>Restore</em> undoes that.</P>
          <P>The email agent is an optional feature the administrator can turn on or off
            globally. When it's off, the Inbox tab and the Email Agent settings are hidden —
            the Recruiters contact list below stays available either way.</P>
          <P><strong>Recruiter emails.</strong> When a recruiter pitches a role, the agent picks out the
            job title, the company — the real employer if the email names one, otherwise the
            recruiter's firm marked <em>(agency)</em> — the location, remote or not, and the pay.
            Click <strong>Add job</strong> on it to open Add Job already filled in, with the email's
            text as the description. An hourly rate is turned into a yearly salary at 40 hours a
            week (so $70/hr shows as $145,600), and the description's first line shows the rate as
            the recruiter quoted it. Recruiter emails rarely link to a posting, so the link is
            optional. Add Job opens in a new tab, so your inbox filters and the open email stay put;
            close that tab to come back. Once you save, the inbox marks the posting <em>imported</em> and
            links to the job.</P>
          <P>Job boards re-send the same jobs across alerts for days. The agent keeps each job under
            the <em>first</em> email that surfaced it, so a later alert carrying the same jobs
            shows fewer rows — and lists the rest as <em>already listed from an earlier email</em>.
            Each one opens the posting directly, and links to the job if you imported it, so you
            never have to find the earlier email. Nothing is dropped. (Before, those just
            went missing from the later email, which looked like half the jobs had been lost.)</P>
          <P>Anything it isn't sure about is escalated to <strong>needs review</strong>: the
            amber badge on the <strong>Inbox</strong> tab of the Jobs page shows how many items are waiting for
            your call. It never quietly changes a status it isn't confident about.</P>
          <H3>Connecting a mailbox</H3>
          <P>Go to <strong>Settings → Email Agent</strong>. There are two ways to run it:</P>
          <ul className="list-disc list-inside space-y-1 ml-2">
            <Li><strong>Cloud (Gmail)</strong> — connect Gmail with one click via Google sign-in;
              Job Radar processes it for you on a schedule.</Li>
            <Li><strong>Local self-host</strong> — run the agent on your own machine against any
              IMAP mailbox; your mail credentials never leave your computer. See{" "}
              <strong>Settings → Email Agent → local setup</strong> for the walkthrough.</Li>
          </ul>
          <H3>Is the agent getting through?</H3>
          <P>At the top of <strong>Settings → Email Agent</strong>, Job Radar shows whether your
            agent is reaching it and when it last ran. If the agent hasn't reported for several of
            its usual runs (and at least an hour), it shows as <strong>Not reaching Job Radar</strong>
            — usually a computer asleep or offline, for an agent you run yourself. The last 7 days
            list any period it was cut off.</P>
          <H3>Email policy (cloud)</H3>
          <P>Under the folder settings, <strong>Email policy</strong> controls which emails in
            Postings the hosted agent reads. By default it reads only job boards it knows
            (LinkedIn, Glassdoor, Indeed, Dice and others), and only when your mail provider
            confirmed the email really came from that site. You can list your own domains
            instead, or allow any sender. You also choose what happens to an email with no
            jobs in it: mark it read, or move it to Unprocessed for you to look at. Anything
            the agent won't read goes to Unprocessed, unread. Running the agent locally? The
            same settings live in its <code>.env</code> file.</P>
          <H3>Mailbox retention (cloud)</H3>
          <P>Optionally, the agent can move old mail out of your <strong>Social</strong> and{" "}
            <strong>Postings</strong> folders: set a number of days for each, and mail older than
            that — read or unread — goes to Trash. Starred mail is always kept. Interaction and
            Unprocessed are never cleaned, and nothing is deleted outright: your mail provider empties
            Trash on its own schedule (Gmail after 30 days; Proton only if "auto-delete unwanted
            messages" is on). Leave the boxes blank to keep everything.</P>
          <Callout>
            Your decrypted mail credentials never leave the cluster (cloud) or your machine
            (local). The agent only writes back status updates and suggestions — you stay in
            control.
          </Callout>
        </>
      )}

      <Separator />

      <H2>Recruiters</H2>
      <P>Under <strong>Jobs → Recruiters</strong> is a lightweight CRM for the people reaching out
        to you. Track each recruiter's name, employer, whether they're agency or in-house,
        the companies they represent, and your status with them — and link a recruiter to
        the jobs they sent you.</P>
      {agentEnabled && (
        <P>When the email agent spots recruiter outreach, it offers <strong>suggestions</strong>
          pre-filled from the message. Nothing is added automatically — you review and confirm
          each contact before it's saved.</P>
      )}

      <Separator />

      <H2>Your LinkedIn connections</H2>
      <P>Export your first-degree connections from LinkedIn (<strong>Settings → Data Privacy →
        Get a copy of your data → Connections</strong>) and upload the{" "}
        <code className="text-xs bg-muted px-1 rounded">Connections.csv</code> under{" "}
        <strong>Profile → Connections</strong>. Uploading again replaces the whole list.</P>
      <P>Browse them under <strong>Jobs → Connections</strong> — connections and recruiters
        both live beside your roles because that's how they get used: you find a job, then
        check who you already know there. Sort by name, company, position or when you connected, and search across
        every column including email.</P>
      <P>The <strong>Job</strong> checkbox marks connections whose employer has a role on your
        list — the same signal as the contact tick on the jobs table, seen from the other
        side. Sort by it to bring your warm introductions to the top. Company names have to
        match exactly (ignoring case and spacing), so a connection at "Apple Inc." won't tick
        for a job posted by "Apple". Where the box is ticked the company name is a link —
        it drops you on the Jobs tab with that company already in the search box.</P>
      <P>Two things worth knowing about LinkedIn's export. <strong>Email addresses are mostly
        blank</strong> — LinkedIn only includes one where that person allowed it, so expect a
        handful out of hundreds. And if you imported before profile links were supported,
        that column will be empty until you upload the file again; the link was never stored,
        so it can't be filled in retroactively.</P>

      {agentEnabled && (
        <>
          <Separator />

          <H2>Slack notifications</H2>
          <P>Connect Slack (<strong>Settings → Slack</strong>, "Add to Slack") to get a nudge in
            your workspace when the agent needs a decision or flags something worth your
            attention — handy when you're not sitting in Job Radar all day. The connection is
            per-user and scoped to your own workspace.</P>
        </>
      )}
    </div>
  );
}

// ─── Page ─────────────────────────────────────────────────────────────────────

function WhatsNewTab() {
  if (RELEASES.length === 0) {
    return (
      <div className="max-w-2xl">
        <P>No release notes yet — they'll appear here as new versions ship.</P>
      </div>
    );
  }
  return (
    <div className="max-w-2xl space-y-6">
      <P>What changed in each release, in plain terms. Newest first.</P>
      {RELEASES.map((r) => (
        <div key={r.version} className="space-y-2">
          <div className="flex items-baseline gap-2 flex-wrap">
            <h2 className="text-base font-semibold">{r.version}</h2>
            <span className="text-xs text-muted-foreground">
              {new Date(`${r.date}T00:00:00`).toLocaleDateString(undefined, {
                year: "numeric", month: "long", day: "numeric",
              })}
            </span>
          </div>
          <P>{r.headline}</P>
          <ul className="list-disc list-inside space-y-1.5 ml-2">
            {r.notes.map((n, i) => (
              <Li key={i}>
                <strong className="text-foreground">{n.title}</strong> — {n.detail}
              </Li>
            ))}
          </ul>
          <Separator className="mt-4" />
        </div>
      ))}
    </div>
  );
}

function ApiKeysTab() {
  return (
    <div className="max-w-2xl space-y-4">
      <Callout>
        Job Radar is <strong>bring-your-own-key</strong>. You provide API keys for the
        services it uses — they run on <em>your</em> accounts and quotas, and Job Radar
        encrypts them at rest (only the last 4 characters are ever shown). Add them under{" "}
        <strong>Settings → API Keys</strong>.
      </Callout>

      <H2>Required to find &amp; score jobs</H2>

      <H3>Adzuna — job source</H3>
      <P>Adzuna is the main job board Job Radar searches against your criteria. It uses a
        two-part credential: an <strong>App ID</strong> and an <strong>App Key</strong>.
        Without it you'll only get jobs from the public sources (The Muse, Remotive).</P>
      <P>Register a free app at{" "}
        <a href="https://developer.adzuna.com/" target="_blank" rel="noreferrer" className="underline">developer.adzuna.com</a>{" "}
        — sign up, create an application, and copy the App ID + App Key into Settings.</P>

      <H3>JSearch — job source (optional)</H3>
      <P>JSearch searches the Google for Jobs index, which surfaces LinkedIn and Indeed
        postings that can't be scraped directly. Subscribe to the free plan at{" "}
        <a href="https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch" target="_blank" rel="noreferrer" className="underline">RapidAPI</a>{" "}
        and paste your RapidAPI key into Settings. The free plan is a hard 200 requests per
        month, so Job Radar checks JSearch at most once per day and combines your job titles
        into a single search per location (up to 3 locations).</P>

      <H3>An AI key — scoring &amp; generation</H3>
      <P>All AI features (job scoring, cover letters, research, interview prep) run on your
        own LLM key. Any <strong>one</strong> of these works:</P>
      <ul className="list-disc list-inside space-y-1 ml-2">
        <Li><strong>Anthropic</strong> (Claude) —{" "}
          <a href="https://console.anthropic.com/" target="_blank" rel="noreferrer" className="underline">console.anthropic.com</a></Li>
        <Li><strong>OpenAI</strong> (GPT) —{" "}
          <a href="https://platform.openai.com/api-keys" target="_blank" rel="noreferrer" className="underline">platform.openai.com/api-keys</a></Li>
        <Li><strong>Google</strong> (Gemini) —{" "}
          <a href="https://aistudio.google.com/app/apikey" target="_blank" rel="noreferrer" className="underline">aistudio.google.com</a></Li>
        <Li><strong>xAI</strong> (Grok) —{" "}
          <a href="https://console.x.ai/" target="_blank" rel="noreferrer" className="underline">console.x.ai</a></Li>
        <Li><strong>Groq</strong> (open models like Llama — a different company from xAI's Grok) —{" "}
          <a href="https://console.groq.com/keys" target="_blank" rel="noreferrer" className="underline">console.groq.com/keys</a></Li>
      </ul>

      <H3>Choosing a model</H3>
      <P>After saving an AI key you must <strong>pick a model</strong> for it. Job Radar
        deliberately doesn't choose one for you: which model you run is a spending decision
        on your own account, and the gap between the cheapest and the most capable model is
        large. Nothing AI-powered runs until you've picked one.</P>
      <P>The dropdown is fetched live from the provider using your key, so it always shows
        what your account can actually reach. Cheaper, faster models are perfectly good for
        scoring; you can always switch later, and switching takes effect immediately.</P>
      <P>Each key has two model choices:</P>
      <ul className="list-disc list-inside space-y-1 ml-2">
        <Li><strong>Analysis model</strong> — work only you read: job scoring and fit
          summaries, company research, résumé parsing, and the email agent. Runs often, so a
          cheap, fast model is usually the right call.</Li>
        <Li><strong>Writing model</strong> — text an employer may read: application answers,
          tailored résumés, and interview prep. Runs only when you ask, so it's where a
          stronger model is worth paying for. Optional: leave it as <em>Same as analysis
          model</em> and everything uses one model.</Li>
      </ul>
      <P>If your writing model is retired, only the writing features stop — scoring carries
        on, and the notice says which model to replace.</P>
      <P>Job Radar asks for scores in a strict machine-readable format. Some models —
        especially ones that "think out loud" — answer with commentary instead, which
        can't be read as a score. If that happens three times in a row you'll get a
        notice and scoring pauses rather than repeatedly spending your quota on answers
        that can't be used. Pick a different model to resume; a more expensive one isn't
        necessarily better here, since the chattier models are often the problem.</P>
      <P>Models get retired. If your provider stops accepting the one you picked, Job Radar
        notices the first time a score fails, stops retrying, and shows you a banner —
        rather than quietly scoring nothing. Choose a new model in Settings and the banner
        clears on the next successful call.</P>
      <P>You may also see a <strong>rate-limited</strong> notice. That one isn't a
        misconfiguration: your provider is throttling requests, usually because a free
        tier's per-minute or per-day quota ran out while Job Radar was scoring a batch.
        Nothing needs fixing if you're happy to wait — scoring retries on its own and the
        notice clears itself. If it keeps coming back, raise your plan's quota or switch to
        a cheaper model.</P>
      <P>A <strong>not responding</strong> notice means the opposite: your provider couldn't
        be reached at all. There's nothing to change on your side — scoring picks up again
        once they're back.</P>

      <Separator />

      <H2>Recommended</H2>
      <H3>Tavily — company research</H3>
      <P>Tavily gives the AI up-to-date web info about companies and roles, improving research
        summaries and interview prep. Optional, but worth it. Get a free key at{" "}
        <a href="https://tavily.com/" target="_blank" rel="noreferrer" className="underline">tavily.com</a>.</P>
    </div>
  );
}

export function HelpPage() {
  const [searchParams] = useSearchParams();
  const defaultTab = searchParams.get("tab") ?? "start";
  const { user } = useAuthStore();
  const agentEnabled = !!user?.email_agent_enabled;

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold">Help</h1>
      <Callout>
        Job Radar is a personal AI-assisted job hunting tool. It scrapes job boards, scores
        each posting against your profile and criteria, helps you research, tailor your
        résumé, and apply, and tracks recruiters{agentEnabled && " — and can watch your inbox"}.
        All driven by your own AI API key.
      </Callout>
      <Tabs defaultValue={defaultTab}>
        <TabsList className="flex-wrap h-auto gap-1">
          <TabsTrigger value="start">Getting started</TabsTrigger>
          <TabsTrigger value="keys">API keys</TabsTrigger>
          <TabsTrigger value="pipeline">Job pipeline</TabsTrigger>
          <TabsTrigger value="scoring">Scoring</TabsTrigger>
          <TabsTrigger value="tools">Application tools</TabsTrigger>
          <TabsTrigger value="inbox">{agentEnabled ? <>Inbox &amp; recruiters</> : "Recruiters"}</TabsTrigger>
          <TabsTrigger value="prompts">Prompts</TabsTrigger>
          <TabsTrigger value="whats-new">What's new</TabsTrigger>
        </TabsList>
        <TabsContent value="start"    className="mt-6"><GettingStartedTab /></TabsContent>
        <TabsContent value="keys"     className="mt-6"><ApiKeysTab /></TabsContent>
        <TabsContent value="pipeline" className="mt-6"><JobPipelineTab /></TabsContent>
        <TabsContent value="scoring"  className="mt-6"><ScoringTab /></TabsContent>
        <TabsContent value="tools"    className="mt-6"><ApplicationToolsTab /></TabsContent>
        <TabsContent value="inbox"    className="mt-6"><InboxRecruitersTab agentEnabled={agentEnabled} /></TabsContent>
        <TabsContent value="whats-new" className="mt-6"><WhatsNewTab /></TabsContent>
        <TabsContent value="prompts"  className="mt-6"><PromptsTab /></TabsContent>
      </Tabs>
    </div>
  );
}
