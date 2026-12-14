# UI/UX — Smart Campus Assistant

> Owner: `ui-ux-designer` · Task 4.3 · 2026-12-11 (UTC)
> Inputs: `PROJECT_BRIEF.md`, `DECISIONS.md` D-002, `docs/product/acceptance/ACCEPTANCE.md`, `docs/analysis/metrics/SUCCESS_METRICS.md`, `ROADMAP.md`.
> Scope: MVP web app (React/Vite). Design is implementation-ready for a fast build. No mobile-native app. No admin console. No push notifications.

## 1. Design goals (non-negotiable)

- **Value above the fold:** the authenticated dashboard shows the week's priorities and ranked recommendations without scrolling at 1280×800/1440×900 (AC-C1-01).
- **One primary action per screen/panel:** "Register" / "Track this" / "Find teammates" / "Ask" / "Sign in". Secondary actions are visually quieter.
- **Proof beats polish:** the profile-edit → re-rank moment (P1/G5) must be visible in-place with score deltas and a named-skill reason.
- **Honest states:** loading, empty, error, cold-start, and AI-offline states are first-class; the AI fallback is labelled `offline answer` and never presented as live.
- **No hardcoded-feel UI:** every ranked card shows numeric score + components + "why you" reasons sourced from the API.
- **Sample data is labelled:** footer/badge text `Sample content — demo data` visible on catalogue surfaces and noted in README.
- **Max 3 factors** per reason/urgency block. No lorem ipsum. No decorative clutter.

## 2. User journeys

### J1 — Primary 90s demo path (the only mandatory flow)

Persona: **Aarav** (3rd-year CSE), pre-seeded, pre-filled sign-in for demo. No manual data entry except one click to add skill.

| t | Step | Screen | User action | System response (visible) | Evidence |
|---|---:|---|---|---|---|
| 0–10s | Sign in | `/login` | Click "Sign in" (pre-filled) | Authenticated; lands on `/` dashboard showing "Hi, Aarav" + skill chips | G2, AC-C0-02 |
| 10–25s | See the week | `/` Command Center | Scroll 0; scan "This week" | ≥3 content types visible (deadlines, events, opportunities, team ask). Each deadline shows numeric urgency + "why urgent" (≤3 factors) | I3, AC-C1-01/02/03 |
| 25–40s | Ask assistant | `/` Assistant panel | Type/select "What should I focus on this week?" → Ask | Live answer (≤10s) cites ≥2 own rows by name+date; shows structured card/link + "why you"; mode indicator `Live` | G4, AC-C3-01/02 |
| 40–58s | Profile edit (the proof) | `/` Profile panel | Click skill chip `+ Flutter` (one click) | Profile updates; **3 ranked surfaces re-order** with visible score delta (e.g. `+12`) and `Flutter` named in reason. "Updated" toast. No deploy/restart | G5, P1, AC-C2-04 |
| 58–75s | Find teammates | `/` or event detail drawer | Click "Find teammates" on scripted competition | 2–3 peers with complementary skill + one-line reason; `Missing` list names gap (e.g. `UI/UX design`) separately from `Team covers` | P8, AC-C4-01/02 |
| 75–88s | Register + persist | Event card | Click "Register" | Button → `Registered` state; new deadline row appears with source link + urgency. Hard refresh: registration + Flutter + deadline still present | G3, AC-C1-08, AC-C2-08 |
| 88–90s | Close | `/` | — | Hook visible: "One screen. Re-ranked when your skills change." (optional footer/tagline) | M1 |

**Demo path screen count:** 2 screens (`/login`, `/`) + 1 inline drawer/panel for team details = **2 routes, 3 surfaces**. Within the ≤5-screen rule.

### J2 — New user registration (release-critical, not staged)

1. `/register` → enter name, email, password → submit.
2. Success (201): auto-sign-in → `/onboarding/profile` (lightweight) or `/` with profile prompt.
3. User adds skills/interests (chips/typeahead) → saves → dashboard shows ranked results (may differ from Aarav, P3).
4. Empty states are honest ("no deadlines yet — track an event or add one").

### J3 — Opportunity tracking (release-critical)

1. From dashboard Opportunities list, user clicks `Track this`.
2. Card shows `Tracked` state; deadline row created with source link + urgency.
3. Repeat click is idempotent (no duplicate; 409 handled as "Already tracked").
4. Persists across refresh/re-login/second browser.

### J4 — Assistant fallback (failure drill, rehearsed)

1. User asks question.
2. If provider slow/fails/429 (forced via documented switch): response returns in same schema within 2s.
3. UI shows amber `offline answer` badge, same card/citation layout, no spinner >10s, no "AI-generated" claim.
4. Demo continues; user can still click cited cards.

### J5 — Cold start (Render spin-down)

1. User opens deployed URL after idle.
2. App shell loads immediately (static Vercel). API calls show "Waking up the campus server…" skeleton state (not blank).
3. First response ≤60s; then data renders. Pre-warm `/health` 2 min before judging (ops).

## 3. Information architecture & routes

Minimal routes to keep demo fast and build small.

| Route | Purpose | Auth | In demo path |
|---|---|---:|---:|
| `/login` | Sign in (pre-filled demo) | public | yes |
| `/register` | Create account | public | no (release) |
| `/` | Command Center dashboard (all 5 features reachable) | protected | yes |
| `/events/:id` (optional) | Event detail deep-link; may be inline drawer on `/` | protected | no (drawer preferred) |
| `/opportunities/:id` (optional) | Opportunity detail; inline drawer preferred | protected | no |

**Decision:** use a **single authenticated dashboard route (`/`)** with panels/drawers. This keeps the demo to 2 routes, avoids navigation risk, and satisfies "one screen" claim. Deep links are optional enhancement; drawer is default.

### Dashboard layout (desktop 1280×720+)

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ TOP BAR  [logo] Smart Campus Assistant   [Sample content]   Hi, Aarav ▾  [Logout] │
├───────────────────────┬──────────────────────────────────────────────────────┤
│ LEFT (360px)          │ MAIN (fluid)                                         │
│ ┌─ Profile ─────────┐ │ ┌─ This week / Deadlines (C1) ────────────────────┐ │
│ │ Aarav · 3rd yr CSE │ │ │ [filter: All|Assignments|Exams|Apps|Regs]        │ │
│ │ Skills: [Python]   │ │ │ ! 12  DSA Assignment      due tomorrow  (due)    │ │
│ │ [React] [ML] [+]   │ │ │   why urgent: 1 day left · assignment · 3 open   │ │
│ │ Interests: [AI]    │ │ │ !  8  Hackathon reg       due in 2 days          │ │
│ │ [Hackathons]       │ │ │ !  6  Scholarship app     due in 5 days          │ │
│ │ [Save profile]     │ │ │ ...                                              │ │
│ └────────────────────┘ │ └──────────────────────────────────────────────────┘ │
│ ┌─ Assistant (C3) ───┐ │ ┌─ Recommended for you (C2) ──────────┬───────────┐ │
│ │ "What should I..." │ │ │ Events                 [score]       │ Opps      │ │
│ │ [Ask]  [Live ●]    │ │ │ ┌──────────────────────────────┐     │ ┌───────┐ │ │
│ │ ┌ answer ─────────┐│ │ │ │ Flutter Build Fest   86  ▲+12│     │ │SIH    │ │ │
│ │ │ Focus on DSA... ││ │ │ │ why you: Flutter (new) · AI  │     │ │82     │ │ │
│ │ │ • DSA (Feb 14)  ││ │ │ │ interest · due in 3 days     │     │ │why you│ │ │
│ │ │ • SIH (Feb 16)  ││ │ │ │ [Register]  [Find teammates] │     │ │[Track]│ │ │
│ │ │ [why you]       ││ │ │ └──────────────────────────────┘     │ └───────┘ │ │
│ │ └─────────────────┘│ │ │ (more cards...)                      │ ...       │ │
│ └────────────────────┘ │ └──────────────────────────────────────┴───────────┘ │
├───────────────────────┴──────────────────────────────────────────────────────┤
│ FOOTER  Sample content — demo data · One screen. Re-ranked when your skills change. │
└──────────────────────────────────────────────────────────────────────────────┘
```

Notes:
- "This week / Deadlines" spans full main width (primary C1 surface). Ranked Events and Opportunities sit below in two columns (or tabbed on narrow widths). This keeps ≥3 types visible above fold.
- Team formation opens as a **right-side drawer** over the dashboard (keeps context, avoids route change).
- Assistant is persistent in left column so the answer and cards remain visible while scanning.

### Mobile layout (390px)

Single column, stacked, no horizontal scroll:
1. Top bar (compact) + profile summary chip row.
2. "This week" deadlines (top 3 + "Show all").
3. Assistant (collapsed input → expands on focus/answer).
4. Events (horizontal-safe cards, stacked) then Opportunities.
5. Team drawer becomes full-screen sheet.

Primary action remains one per card. Sticky bottom not needed.

## 4. Key screens & wireframes

### S1 — Login (`/login`)

```
┌──────────────────────────────────────────────┐
│  Smart Campus Assistant                      │
│  One screen for your whole campus week.      │
│                                              │
│  ┌─ Sign in ───────────────────────────────┐ │
│  │ Email    [ aarav@demo.campus.test     ] │ │
│  │ Password [ ••••••••                   ] │ │
│  │ [ Sign in ]  (primary)                  │ │
│  │                                         │ │
│  │ No account? Create one                  │ │
│  │ ─────────────────────────────────────── │ │
│  │ Demo note: sample account pre-filled    │ │
│  └─────────────────────────────────────────┘ │
│                                              │
│  [Sample content — demo data]                │
└──────────────────────────────────────────────┘
```
- Pre-filled for demo (AC-C0-02). Password field still real (no fake bypass).
- Error inline: "Incorrect email or password." (no raw stack). 
- Loading: button shows spinner + "Signing in…" and disables double submit.

### S2 — Register (`/register`)

```
┌─ Create account ─────────────────────────────┐
│ Name     [                         ]         │
│ Email    [                         ]         │
│ Password [                         ] (min 8) │
│ [ Create account ]                           │
│ Already have an account? Sign in             │
└──────────────────────────────────────────────┘
```
- Field-level validation (invalid email, short password, duplicate 409 → "Email already registered").
- No extra fields (no phone, no college dropdown) — minimum for C0.

### S3 — Command Center (`/`) (primary)

See layout in §3. Component detail:

**S3a. Profile panel**
```
┌─ Your profile ──────────────────────────────┐
│ Aarav Mehta · 3rd year CSE                  │
│ Skills                                      │
│ [Python ×] [React ×] [ML ×] [+ Add skill ▾] │
│ Interests                                   │
│ [AI ×] [Hackathons ×] [+ Add interest ▾]    │
│                         [Save changes]      │
│ Last updated: just now                      │
└─────────────────────────────────────────────┘
```
- `+ Add skill` opens a small typeahead/dropdown of canonical skills (includes `Flutter`). Selecting adds chip; Save triggers profile update.
- The demo action is a single click on a pre-surfaced `+ Flutter` chip/button (no typing). Implementation: show suggested skill `Flutter` as a one-click add when not present.
- On save success: toast "Profile updated — recommendations refreshed" and ranked lists refetch.

**S3b. Deadlines / This week**
```
┌─ This week ─────────────────────────── [All ▾] ┐
│ URGENCY  TITLE                    DUE       TYPE│
│  12 ▲    DSA Assignment 2         tomorrow  Asg │
│          why urgent: 1 day left · assignment · 3 open items │
│   8      Hackathon registration   in 2 days Reg │
│          why urgent: 2 days left · registration · 3 open    │
│   6      Scholarship application  in 5 days App │
│          why urgent: 5 days left · application · 3 open     │
│   3      ML midterm               in 10 days Exam│
│          why urgent: 10 days left · exam · 3 open           │
└─────────────────────────────────────────────────┘
```
- Urgency is numeric + text factors (not color-only). Color may supplement (red/amber/green tint) but number/text is authoritative.
- Type badge uses icon + label (not color alone).
- Sorted by urgency desc (or the published score order). `computed_at` used by API; UI shows relative time.
- Source link on registration-sourced rows: "from: Flutter Build Fest".

**S3c. Ranked card (Event / Opportunity)**
```
┌─ Flutter Build Fest ────────────────── score 86 ▲+12 ┐
│ Event · Mar 20 · campus                               │
│ why you: [Flutter ✓ matches new skill] [AI interest]  │
│          [due in 3 days]                              │
│ Match: skill 40  interest 30  timing 16   (total 86)  │
│ [Register]                          [Find teammates]  │
└───────────────────────────────────────────────────────┘
```
- Score is numeric. Delta badge `▲+12` appears after a profile-driven re-rank (transient, until next change or 30s). 
- "why you" shows max 3 factors; each names a profile fact. The added skill is named explicitly.
- Components row shows the numeric breakdown (hand-recomputable, T4). Can be collapsed to "Why this rank?" on small screens.
- Primary action: `Register` (event) / `Track this` (opportunity). Secondary: `Find teammates` (competition/event). 
- After register: button becomes disabled `Registered ✓` with link "View deadline".

**S3d. Assistant panel**
```
┌─ Campus Copilot ─────────────────── [Live ●] ┐
│ Ask about your deadlines, events, or options  │
│ ┌───────────────────────────────────────────┐ │
│ │ What should I focus on this week?         │ │
│ └───────────────────────────────────────────┘ │
│ [Ask]                                         │
│                                               │
│ Answer (Live)                                 │
│ Focus on your DSA Assignment 2 (due tomorrow, │
│ Feb 14) — highest urgency. Also consider      │
│ tracking SIH Internal Hackathon (Feb 16)      │
│ which matches your React and AI skills.       │
│                                               │
│ Citations: [DSA Assignment 2 · Feb 14]        │
│            [SIH Internal Hackathon · Feb 16]  │
│ ┌ linked card ─────────────────────────────┐  │
│ │ SIH Internal Hackathon  score 82  [Track]│  │
│ └──────────────────────────────────────────┘  │
└───────────────────────────────────────────────┘
```
- Mode badge: `Live ●` (green dot + text) or `Offline answer ●` (amber dot + text). Never color-only; text is the label.
- Citations rendered as clickable chips linking to the referenced row/card.
- Structured element present (linked card / action button / why-you block) — satisfies AC-C3-02.
- While loading: input disabled, button shows "Thinking…" with spinner, skeleton answer lines (max 10s). 
- On fallback: same layout, badge switches to `Offline answer`, subtext "Based on your saved campus data."

**S3e. Team builder drawer (right drawer / mobile sheet)**

```
┌─ Find teammates ─────────────── for: Flutter Build Fest ─ [X] ┐
│ Team covers: [React] [ML] [Flutter]                           │
│ Missing: [UI/UX design] [Pitching]          ← named, visible  │
│                                                               │
│ Suggested teammates (3)                                       │
│ ┌───────────────────────────────────────────────────────────┐ │
│ │ Priya N.  score 74                                        │ │
│ │ Covers: UI/UX design (missing)                            │ │
│ │ why: adds UI/UX design your team lacks · shares AI        │ │
│ │ [Invite copy] (secondary, copies text)                    │ │
│ └───────────────────────────────────────────────────────────┘ │
│ ┌───────────────────────────────────────────────────────────┐ │
│ │ Rohan K.  score 61                                        │ │
│ │ Covers: Pitching (missing)                                │ │
│ │ why: adds Pitching your team lacks · strong backend       │ │
│ └───────────────────────────────────────────────────────────┘ │
│                                                               │
│ sample profiles · deterministic skill-coverage match          │
└───────────────────────────────────────────────────────────────┘
```
- `Missing` is always a named list (or explicit "Team coverage complete" + covered set). Never empty without explanation (AC-C4-06).
- Each peer shows: name, score/gain, covered missing skill, one-line reason. No real identities.
- No chat/messaging (non-goal). "Invite copy" is optional stretch (copies a templated message) — not required.

## 5. Component inventory

Implementation-ready React component list. Props show the contract; names are suggestions (frontend-architect may adjust).

| Component | Used in | Key props / contract | States |
|---|---|---|---|
| `AppShell` | all protected | `user`, `onLogout`, `children` | loading, error |
| `TopBar` | AppShell | `userName`, `sampleLabel`, `onLogout` | default |
| `ProtectedRoute` | router | `token`, `redirectTo=/login` | unauth redirect |
| `AuthForm` | login/register | `mode:'login'|'register'`, `onSubmit`, `error`, `loading`, `prefill?` | default, loading, field-error, form-error, success |
| `ProfilePanel` | dashboard left | `profile`, `suggestedSkills[]`, `onAddSkill`, `onRemoveSkill`, `onSave`, `saving` | loading skeleton, empty(new user), saving, saved, error |
| `SkillChip` | profile/cards | `label`, `selected`, `onToggle?`, `removable?`, `highlighted?` (for newly added) | default, selected, highlighted-new, disabled |
| `DeadlineList` | dashboard main | `items[]`, `loading`, `error`, `filter`, `onFilter` | loading, empty, error, populated |
| `DeadlineRow` | DeadlineList | `id`, `title`, `dueDate`, `type`, `urgency{value,components{days_left,type_weight,load},computed_at}`, `sourceLink?` | default, overdue, newly-added highlight |
| `UrgencyBadge` | DeadlineRow/card | `value:number`, `level:'high'|'medium'|'low'` (derived) | high/med/low (text+icon+number, not color-only) |
| `WhyBlock` | cards/deadline | `title:'why you'|'why urgent'`, `factors:string[]` (max 3) | default, empty(hidden) |
| `ScoreBadge` | ranked cards | `score:number`, `delta?:number` | default, positive-delta, negative-delta |
| `RankedCard` | events/opps list | `item{type,id,title,meta,score,components,reasons[],state}`, `primaryAction`, `secondaryAction?`, `onPrimary`, `onSecondary` | default, loading, registered/tracked, disabled(past), error |
| `CardList` | dashboard | `title`, `items[]`, `type:'event'|'opportunity'`, `loading`, `error`, `emptyMessage` | loading, empty, error, populated |
| `AssistantPanel` | dashboard left | `onAsk`, `answer?{answer_text,mode,citations[],cards[]}`, `loading`, `error` | idle, loading, live-answer, offline-answer, error, empty-history |
| `CitationChip` | assistant | `type`, `id`, `name`, `date`, `onClick` | default, hover/focus |
| `ModeBadge` | assistant | `mode:'live'|'fallback'` | live, offline |
| `TeamDrawer` | overlay | `open`, `target`, `result?{peers[],covered_skills[],missing_skills[],gains{}}`, `loading`, `error`, `onClose` | loading, populated, coverage-complete, error, empty |
| `PeerCard` | TeamDrawer | `peer{name,score,covers[],reason,gains}` | default |
| `MissingSkillsList` | TeamDrawer | `missing[]`, `covered[]` | has-gaps, complete |
| `Toast` | global | `kind:'success'|'error'|'info'`, `message` | show/hide (aria-live polite) |
| `Skeleton` | all lists | `variant:'row'|'card'|'panel'` | animating/static(reduced-motion) |
| `EmptyState` | all lists | `icon`, `title`, `body`, `action?` | default |
| `ErrorState` | all panels | `title`, `body`, `onRetry?` | default |
| `ColdStartBanner` | global | `visible` | waking-up, ready(hidden) |
| `Footer` | AppShell | `sampleLabel`, `hook` | default |

**Component rules:**
- Cards are dumb/presentational where possible; data fetching in page/container hooks (`useDashboard`, `useAssistant`, `useTeamSuggest`).
- One ranking module on backend; frontend never computes scores, only renders them.
- `RankedCard` renders any ranked entity (event/opportunity) by prop shape to avoid duplication.

## 6. Design tokens (small, neutral, accessible)

Use CSS variables in `:root`. No brand assets required; neutral system with one accent.

| Token | Value | Use |
|---|---|---|
| `--font-sans` | `"Inter", "Segoe UI", system-ui, -apple-system, sans-serif` | all UI |
| `--font-mono` | `ui-monospace, "SFMono-Regular", Consolas, monospace` | score/urgency numbers (optional) |
| `--bg` | `#F7F8FA` | page background |
| `--surface` | `#FFFFFF` | cards/panels |
| `--surface-alt` | `#F1F5F9` | subtle sections |
| `--text` | `#111827` | primary text (contrast on white 15.4:1) |
| `--text-muted` | `#4B5563` | secondary text (7.0:1 on white) |
| `--border` | `#D1D5DB` | dividers/borders |
| `--accent` | `#2563EB` | primary action/link/focus (4.56:1 on white for large text; use `#1D4ED8` for small text on white = 5.9:1) |
| `--accent-soft` | `#EFF6FF` | selected/highlight bg |
| `--success` | `#166534` | success text/icon (7.1:1) |
| `--success-bg` | `#F0FDF4` | success tint |
| `--warn` | `#92400E` | warning/urgency text (5.9:1) |
| `--warn-bg` | `#FFFBEB` | warning tint / offline badge bg |
| `--danger` | `#B91C1C` | error/overdue text (5.7:1) |
| `--danger-bg` | `#FEF2F2` | error tint |
| `--radius` | `10px` | cards/buttons/inputs |
| `--radius-sm` | `6px` | chips/badges |
| `--shadow` | `0 1px 2px rgba(0,0,0,.06), 0 1px 3px rgba(0,0,0,.08)` | cards |
| `--space-1..6` | `4/8/12/16/24/32px` | spacing scale |
| `--max-width` | `1360px` | dashboard container |
| `--focus` | `2px solid #1D4ED8` + `outline-offset: 2px` | keyboard focus |

**Typography scale (max 2 families, 1 primary):**
- H1 28/36 semibold (page title, used rarely)
- H2 20/28 semibold (section: "This week", "Recommended for you")
- H3 16/24 semibold (card title)
- Body 14/20 regular
- Small 12/16 regular (meta, timestamps, "sample content")
- Number/badge 14/20 semibold tabular-nums

**Usage rules:** one accent color. Urgency/severity uses icon + number + text + optional tint; never color alone. Primary button = accent fill; secondary = outline/ghost.

## 7. States per key surface (required)

Each surface must implement these states. "N/A" only where justified.

| Surface | Loading | Empty | Error | Success / populated | Special |
|---|---|---|---|---|---|
| **S1 Login** | Button "Signing in…" + spinner; inputs disabled | N/A (form) | Inline "Incorrect email or password." (401) / "Could not sign in. Try again." (network) | Redirect to `/` | Pre-filled demo creds; no token in URL |
| **S2 Register** | "Creating account…" | N/A | Field errors (email invalid, password short), 409 "Email already registered", network error | Auto sign-in → dashboard | Password min 8 shown |
| **S3 Dashboard shell** | Page skeleton (left panel + 3 content blocks) | N/A | "Couldn't load dashboard." + Retry | Full dashboard | **Cold start:** top banner "Waking up the campus server… this can take up to a minute on free hosting." + skeletons (D3) |
| **Profile panel** | Skeleton lines | New user: "Add your skills and interests to get personalized picks." + suggested chips | "Couldn't save profile." + Retry; keep previous values | Skills/interests chips; "Saved" toast | Save in-flight disables button |
| **Deadlines list (C1)** | 4 skeleton rows | "No deadlines yet — track an event or add one." (honest, actionable) | "Couldn't load deadlines." + Retry | Rows with urgency + why-urgent | Filter empty: "No deadlines in this filter." |
| **Events list (C2)** | 2 skeleton cards | "No events match your profile yet. Add interests or check back." | "Couldn't load events." + Retry | Ranked cards with score/components/reasons | 0-results after filter: clear-filter action |
| **Opportunities list (C2)** | 2 skeleton cards | "No opportunities yet. Update your skills to see matches." | "Couldn't load opportunities." + Retry | Ranked cards | same as events |
| **Assistant (C3)** | "Thinking…" + skeleton answer lines; ask disabled; 10s max before fallback/error | Idle: prompt placeholder + suggested question chip "What should I focus on this week?" | "Couldn't get an answer." + Retry (only if both live+fallback fail, 503) | Live answer with citations/cards | **Offline/fallback:** amber `Offline answer` badge, "Based on your saved campus data." same layout. **No-row refusal:** explicit "I don't have that record" (AC-C3-03) |
| **Team drawer (C4)** | Drawer opens with 3 peer skeleton cards | "No teammates found for this target." (rare) | "Couldn't load teammate suggestions." + Retry | 2-3 peer cards + missing/covered lists | **Coverage complete:** `Missing: none` + "Team coverage complete" + covered set named (AC-C4-06) |
| **Register/Track action** | Button spinner "Registering…" / "Tracking…" | N/A | Toast error "Couldn't register. Try again." (no duplicate created) | Button → `Registered ✓` / `Tracked ✓`; deadline row appears | Repeat/idempotent: treat 409 as success state "Already registered/tracked" (AC-C2-08/09). Past deadline: disabled + "Registration closed" (S-06 if built) |
| **Logout / 401** | N/A | N/A | Session expired: redirect to `/login` with "Session expired. Please sign in." | Clean redirect | Clear token client-side |
| **Global network/server** | — | — | Error boundary: "Something went wrong" + Reload (no stack trace) | — | Console clean in demo (D4) |

### Copy rules for states
- Say what happened + what to do next. No blame, no raw errors, no "Oops".
- Loading text names the thing: "Loading your deadlines…" / "Waking up the campus server…".
- Offline AI is labelled `offline answer` (lowercase badge text as specified in metrics) — never "AI unavailable" in a scary way, never "live".

## 8. Interaction & feedback rules

- **Profile re-rank (G5 moment):** after Save, refetch dashboard data. When new scores arrive, animate score delta badges (`▲+12` / `▼-4`) for 1.5s (respect `prefers-reduced-motion`: no animation, just show delta). Scroll position preserved.
- **Optimistic UI:** only for registration/tracking button state (revert on error). Profile save and assistant are not optimistic.
- **Toasts:** bottom-right (desktop) / bottom-center (mobile), auto-dismiss 4s, `aria-live="polite"`. Used for save success, register success, copy, non-blocking errors.
- **Skeletons over spinners** for content regions; spinners only inside buttons.
- **No modal login wall** before demo moment; login is the first screen but pre-filled.
- **One primary button per card/panel.** Secondary actions are text/outline buttons.

## 9. Accessibility (WCAG 2.1 AA basics)

- **Contrast:** text meets 4.5:1 (normal) / 3:1 (large, >=18px or 14px bold). Tokens above satisfy this on white surfaces. Verify accent button text (white on `#1D4ED8` = 4.56:1 passes).
- **Focus:** visible `:focus-visible` outline on all interactive elements (2px accent, offset 2px). Never remove outline.
- **Keyboard:** full flow operable by keyboard. Tab order: top bar → profile → assistant input/ask → deadlines → event cards/actions → opportunity cards/actions. Drawer traps focus when open; `Esc` closes; focus returns to trigger button.
- **Semantics:** landmarks (`header`, `main`, `nav`, `aside`, `footer`); lists as `<ul>`; buttons as `<button>`; links as `<a>`. Headings in order (H1 app, H2 sections, H3 cards).
- **Forms:** every input has a visible `<label>`; errors linked with `aria-describedby`; invalid fields set `aria-invalid="true"`.
- **Live regions:** toast container `aria-live="polite"`. Assistant answer region `aria-live="polite"` when answer arrives. Cold-start banner `role="status"`.
- **Color independence:** urgency conveyed by number + label + icon (e.g. `▲ 12` / "High"). Live/offline conveyed by text badge. Registered/tracked conveyed by checkmark + text.
- **Motion:** respect `prefers-reduced-motion: reduce` — disable skeleton shimmer, delta animation, drawer slide (instant).
- **Touch targets:** min 44×44px on mobile for buttons/chips.
- **Images/icons:** decorative icons `aria-hidden="true"`; meaningful icons have text label.
- **Language:** `<html lang="en">`.

## 10. Responsive behavior

| Breakpoint | Layout | Notes |
|---|---|---|
| `>=1280px` (demo projector) | 2-column: 360px left + fluid main; events/opps side-by-side | Primary demo target. No scroll for top summary. |
| `768–1279px` (laptop/tablet) | 2-column collapses to stacked; profile+assistant above, then deadlines, then events, then opps | No horizontal scroll. |
| `<=767px` (390px phone) | Single column; cards full width; drawer becomes full-screen sheet; score components collapsible | Primary actions remain visible; no hover-only affordances. |

Rules: no horizontal scrolling at any breakpoint. Tables (deadlines) switch to stacked rows/cards on mobile. Tap targets >=44px.

## 11. Content & microcopy (ready to use)

| Place | Copy |
|---|---|
| App name | Smart Campus Assistant |
| Tagline | One screen for your whole campus week. |
| Hook/footer | One screen. Re-ranked when your skills change. |
| Sample label | Sample content — demo data |
| Sign in CTA | Sign in |
| Register CTA | Create account |
| Ask CTA | Ask |
| Ask placeholder | What should I focus on this week? |
| Suggested question | "What should I focus on this week?" |
| Register CTA (event) | Register |
| Registered state | Registered ✓ |
| Track CTA | Track this |
| Tracked state | Tracked ✓ |
| Find teammates | Find teammates |
| Save profile | Save changes |
| Profile saved toast | Profile updated — recommendations refreshed. |
| Registration toast | Registered. Added to your deadlines. |
| Track toast | Tracked. Added to your deadlines. |
| Live badge | Live |
| Offline badge | Offline answer |
| Offline subtext | Based on your saved campus data. |
| Refusal | I don't have that record in your campus data. |
| Cold start | Waking up the campus server… this can take up to a minute on free hosting. |
| Empty deadlines | No deadlines yet — track an event or add one. |
| Empty events | No events match your profile yet. Add interests or skills to see better matches. |
| Empty opportunities | No opportunities to show yet. Update your profile to get matches. |
| Empty team | No teammate suggestions available. |
| Coverage complete | Team coverage complete. |
| Missing label | Missing: |
| Covers label | Team covers: |
| Generic error | Something went wrong. Please try again. |
| Session expired | Session expired. Please sign in. |

## 12. Mapping to acceptance criteria

| AC / Gate | Design response |
|---|---|
| AC-C0-01/02 | S1/S2 forms, pre-filled demo login, no manual DB edits |
| AC-C0-04/05 | Profile panel + registration persist; states survive refresh (server source of truth) |
| AC-C1-01 | Dashboard shows ≥3 types above fold at 1280×800; type labels visible |
| AC-C1-02/03/05/07 | DeadlineRow shows type/date/numeric urgency + why-urgent (≤3 factors) + relative countdown |
| AC-C2-01/02/03 | RankedCard shows score, components, 1-3 reasons naming profile facts |
| AC-C2-04 (P1) | One-click `+ Flutter` chip → refetch → delta badges + Flutter named in reason across 3 surfaces |
| AC-C2-08/09 | Register/Track primary action → Registered/Tracked state + deadline row; idempotent |
| AC-C3-01/02 | Assistant panel: live answer, citations chips, linked card/action (structured element) |
| AC-C3-03 | Refusal copy shown in answer area (not error state) |
| AC-C3-04 (P6) | `Offline answer` badge + same layout + no scary error |
| AC-C4-01/02/06 | TeamDrawer: 2-3 peers, reason per peer, Missing/Covers named lists, coverage-complete state |
| G1/G? (D3 cold start) | ColdStartBanner with waking-up copy + skeletons |
| G6 | "Sample content — demo data" label in top bar/footer |
| D4 | Error boundary, no raw stack traces, console-clean states |
| Accessibility | §9 keyboard/focus/contrast/aria/color-independence |

## 13. Build notes for frontend-developer

- **Suggested stack:** React + Vite + React Router + TanStack Query (or simple fetch hooks) + plain CSS variables / Tailwind optional. Keep dependencies minimal.
- **Data flow:** fetch dashboard payload on mount; refetch after profile save, register, track, or assistant action as needed. TanStack Query invalidation fits well.
- **Score delta:** store previous scores by item id in ref; compute delta on refetch for transient badge.
- **Drawer:** accessible focus trap (small util or Radix Dialog/Sheet if allowed); Esc closes.
- **Canonical skills typeahead:** static list from seed/config endpoint or bundled constant matching backend canonical names (React/ReactJS normalization handled backend; UI shows canonical).
- **Do not compute ranking/urgency client-side.** Render server values.
- **Auth:** store JWT in memory + localStorage (or httpOnly cookie if backend supports); attach `Authorization: Bearer`. Handle 401 globally.
- **Env:** `VITE_API_BASE_URL` only. No secrets.

## 14. Assumptions & open items

| Item | Status | Impact | Mitigation |
|---|---|---|---|
| API field names (§2.9) not frozen until S4 | ASSUMPTION | prop names may shift | components map via a thin adapter; criteria bind to behaviour |
| `load` factor definition unresolved | UNRESOLVED (backend) | why-urgent may show 2 or 3 factors | UI renders factors array dynamically; hide if absent |
| Manual deadline add (S-03) not in MVP | out of scope | no add-deadline form | empty state points to track/register |
| Team "Invite copy" | stretch | nice but unnecessary | omit unless free time |
| Exact score component names (`skill_match`, `interest_match`, `deadline_proximity`) | ASSUMPTION | label mapping | render keys humanized; support any numeric components |
| No design assets/logo | placeholder | neutral wordmark | text logo "Smart Campus Assistant" |

## 15. Verification checklist

- [x] Every MVP capability has a screen or visible state (C0 login/register/profile, C1 dashboard/deadlines, C2 events/opps cards, C3 assistant panel, C4 team drawer).
- [x] Empty, loading, error, success states specified per key surface (§7 table).
- [x] Demo path is 2 routes / 3 surfaces (≤5) with no dead ends (§2 J1, §3).
- [x] Contrast, focus, keyboard, aria, color-independence, reduced-motion addressed (§9).
- [x] Component inventory implementable with React/Vite; props/contracts noted (§5).
- [x] No lorem ipsum; realistic demo persona/content (Aarav, DSA Assignment 2, Flutter Build Fest, SIH, Priya/Rohan synthetic).
- [x] Sample-content label, offline-answer label, no-secret/no-PII cues included.
- [x] Responsive behavior defined for 1280×720 and 390px (§10).

*End of document.*