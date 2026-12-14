# Frontend Architecture

> Owner: `frontend-architect` (Task 4.5, retry 2)  
> Date: 2026-12-11 (UTC)  
> Status: implementation-ready baseline (aligned to `DECISIONS.md` D-002, `ARCHITECTURE.md`, `docs/design/UI_UX.md`, `docs/product/acceptance/ACCEPTANCE.md`).
>
> Scope: single React web SPA for the Smart Campus Assistant MVP. No React Native, no admin console, no cron/push UI, no micro-frontend/monorepo tooling.

## 1. Stack decision

| Choice | Decision | Rationale |
|---|---|---|
| Framework | **React 18 + TypeScript** (Vite) | Matches brief/stack; fastest path to a typed SPA; already assumed by system architecture. No meta-framework added. |
| Rendering | **CSR SPA** (static build) | Static-compatible for Vercel free tier; no SSR complexity; backend is separate Render API. Avoids cold-start coupling beyond API calls. |
| Routing | **React Router v6** | Small, standard; supports 2 public + 1 protected route and optional deep links without framework lock-in. |
| Server-state/data fetching | **TanStack Query v5** (`@tanstack/react-query`) | Handles cache, refetch, loading/error states, invalidation after profile save/register/track/assistant actions; keeps API state out of global store. |
| Client/UI state | **React local state + small Contexts** (`AuthContext`, `ToastContext`) | Global state minimal (auth session + toasts only). Everything else is server state or local component state. |
| Forms/validation | **Native React + lightweight field checks** (no form library) | Only 2 forms (login/register) + profile editor; avoids dependency bloat. |
| Styling | **Plain CSS with CSS variables** (`styles/tokens.css`, `styles/app.css`) | Matches UI_UX tokens; zero runtime styling dependency; easy to keep accessible. (Tailwind not used to avoid config/tooling churn in 24h.) |
| HTTP | **Small typed `fetch` wrapper** (`lib/apiClient.ts`) | Single place for base URL, JSON parsing, auth header, 401 handling, error envelope normalization. No axios dependency needed. |
| Icons | **Inline SVG / simple text icons** (optional `lucide-react` only if already needed) | Avoid heavy icon packs; icons decorative must be `aria-hidden`. |
| Tests | **Vitest + React Testing Library + jsdom** (unit/component), **Playwright** optional smoke only if time allows | Fast, Vite-native. Minimum: unit tests for adapters/score-delta logic + component smoke for key states. |
| Lint/format | **ESLint (typescript-eslint + react hooks) + Prettier** | Single commands; CI-friendly. |

**Not used (intentional):** Next.js/Remix, Redux/MobX, axios, UI component framework, SSR, websocket client, service worker. These add setup risk without MVP value.

## 2. Routes and layouts

### Route table

| Route | Auth | Layout | Screen | Purpose | Demo path |
|---|---:|---|---|---|---:|
| `/login` | public | `AuthLayout` | `LoginPage` | Sign in (demo pre-filled). | Yes (step 1) |
| `/register` | public | `AuthLayout` | `RegisterPage` | Create account (release-critical). | No |
| `/` | protected | `AppShell` | `DashboardPage` | Command Center: profile, deadlines, ranked events/opps, assistant, team drawer. | Yes (steps 2-6) |
| `/events/:id` | protected | `AppShell` | `DashboardPage` + `EventDrawer` open | Optional deep-link; drawer on dashboard (no separate page required). | No (drawer default) |
| `/opportunities/:id` | protected | `AppShell` | `DashboardPage` + `OpportunityDrawer` open | Optional deep-link; drawer on dashboard. | No |

**Route decision (matches UI_UX §3):** one authenticated dashboard route (`/`) with drawers/panels. This keeps demo to 2 routes / 3 surfaces and avoids navigation risk. Deep-link routes are progressive enhancement; if not implemented, links can scroll/focus the card on `/`.

### Layouts

- `AuthLayout`: centered card, app wordmark/tagline, sample-content note, no authenticated nav.
- `AppShell`: top bar (`TopBar`) + `<main>` container (`max-width: 1360px`) + footer + global `ToastRegion` + `ColdStartBanner` (when waking up). Protected by `ProtectedRoute`.
- `ProtectedRoute`: checks auth state; if no valid session token, redirects to `/login` with `state.from` and shows "Session expired" message when redirected by 401.

### Navigation

- Public: Login <-> Register links.
- Authenticated: no multi-page nav required. Top bar shows user name and Logout. Card CTAs/links scroll/focus or open drawers. Logo/title links to `/`.
- Logout: clears client session, cancels/clears auth-sensitive queries, navigates to `/login`.

## 3. State model (server vs client)

### Server state (TanStack Query) — source of truth for domain data

| Key | Endpoint (contract-level; S4 freezes names) | Used by | Invalidation/refetch |
|---|---|---|---|
| `['me']` | `GET /api/me` | AppShell/ProfilePanel | after profile save, login/register |
| `['dashboard']` | `GET /api/dashboard` (preferred aggregate) | Dashboard lists | after profile save, register, track, assistant action that creates work (if any) |
| `['deadlines']` | `GET /api/deadlines` (if not using aggregate only) | DeadlineList | after register/track/profile? (profile may not change urgency but safe to refetch) |
| `['events']` | `GET /api/events` | Event cards | after profile save |
| `['opportunities']` | `GET /api/opportunities` | Opportunity cards | after profile save |
| `['team', targetId]` | `GET /api/teams/suggest?target_id=...` | TeamDrawer | on open/target change; no cache reuse across targets |
| assistant mutation result | `POST /api/assistant/ask` | AssistantPanel | mutation (not cached as page query except optional last-answer local state) |

**Rule:** prefer `GET /api/dashboard` as the primary dashboard query to minimize round trips and keep one-screen render consistent. If S4 splits endpoints, use parallel queries (`useQueries`) with the same invalidation rules. Do not compute ranking/urgency client-side.

### Client state (local / context)

| State | Where | Reason |
|---|---|---|
| `auth` (`token`, `user` summary, `status`) | `AuthContext` | Needed for route guard and Authorization header. |
| `toasts[]` | `ToastContext` | Global feedback (save/register/error). |
| `profileDraft` (selected skills/interests before save) | `ProfilePanel` local state | Allows one-click add then explicit Save; prevents accidental writes. |
| `assistantInput`, `lastAnswer`, `assistantStatus` | `AssistantPanel` local state | Ephemeral UI; server returns answer. |
| `teamDrawer` (`open`, `targetId/type`) | `DashboardPage` local state | UI-only overlay state. |
| `previousScoresRef` (`Record<itemId, number>`) | `useScoreDeltas` hook (ref) | Computes transient delta badges after refetch (G5 proof). Not persisted. |
| `coldStart` banner visibility | `AppShell` local state | Set when initial health/data request exceeds threshold (e.g. 3s) or health probe slow. |

**No global store** (no Redux). Derived values (score delta, urgency level label, "already tracked" button state) are computed in hooks/selectors at render time.

## 4. Data fetching and caching

### API integration shape

- `VITE_API_BASE_URL` (public) is the only frontend env var. Example local: `http://localhost:8000`; prod: Render URL.
- `apiClient<T>(path, {method, body, auth})`:
  - prefixes base URL (`${VITE_API_BASE_URL}${path}`)
  - sets `Content-Type: application/json` for JSON bodies
  - attaches `Authorization: Bearer <token>` when `auth: true`
  - parses JSON; throws normalized `ApiError` with `status`, `code`, `message`, `details`
  - treats non-2xx as errors except documented idempotent conflicts handled by caller
- Expected error envelope (per ARCHITECTURE/S4 assumption): `{ "error": { "code": "STRING", "message": "human readable", "details": {} } }`. Adapter tolerates missing fields with safe fallback message.

### Data fetching rules

| Concern | Strategy |
|---|---|
| Query library defaults | `staleTime: 15_000`, `retry: 1` for GETs (except 401/4xx validation), `refetchOnWindowFocus: false` (avoids noisy demo refetch). |
| Dashboard load | On mount fetch dashboard aggregate. Show skeletons per panel (not blank page). |
| Profile save -> re-rank (G5/P1) | Mutation `PUT/POST /api/me/skills` (name per S4). On success: update `['me']`, invalidate/refetch `['dashboard']` (or events/opportunities/deadlines queries), show toast "Profile updated — recommendations refreshed." Preserve scroll position. Compute score deltas against previous scores ref. |
| Register event (C2/G3) | Mutation `POST /api/events/{id}/register`. Optimistic button state to `Registering…`; on success set `Registered ✓`, invalidate `dashboard`/`deadlines` so new deadline row appears. On 409, treat as success (`Already registered`) and refetch. On error, revert and toast. |
| Track opportunity | Mutation `POST /api/opportunities/{id}/track`. Same idempotent pattern as register. |
| Assistant ask (C3/G4/P6) | Mutation `POST /api/assistant/ask` with `{question}`. Disable input/button while pending (max 10s UI timeout guard via abort controller for UX only; server enforces 8s+fallback). Render `mode` badge from response (`live`/`fallback`/`cached` treated as live-like but labeled per API; `fallback` => `Offline answer`). Never fabricate mode. |
| Team suggest (C4) | Query on drawer open: `GET /api/teams/suggest?target_id=...`. Loading skeleton cards. Cache per target for session. |
| 401 handling | Global query/mutation error handler: clear auth session, redirect to `/login`, toast/banner "Session expired. Please sign in." |
| 5xx/network | Panel-level error state with Retry (`refetch()`). No raw stack traces. |
| Cold start (D3) | On app load, fire `GET /health` (or first dashboard request) with a 3s "slow" threshold: show `ColdStartBanner` "Waking up the campus server… this can take up to a minute on free hosting." Keep skeletons visible. Hide banner on first successful data response. |

### Caching / invalidation matrix

| User action | Invalidates/refetches | UI effect |
|---|---|---|
| Login/register | `me`, `dashboard` | lands on dashboard |
| Save profile skills/interests | `me`, `dashboard` (and/or `events`,`opportunities`,`deadlines`) | score deltas + "why you" updates |
| Register event | `dashboard`/`deadlines`/`events` | button -> Registered, deadline row appears |
| Track opportunity | `dashboard`/`deadlines`/`opportunities` | button -> Tracked, deadline row appears |
| Ask assistant | none (local answer) | answer card rendered; optional dashboard refetch not needed |
| Logout | clear all query cache | clean session |

## 5. Component tree

```text
App
└─ QueryClientProvider
   └─ AuthProvider
      └─ ToastProvider
         └─ BrowserRouter
            ├─ AuthLayout
            │  ├─ LoginPage
            │  │  └─ AuthForm(mode="login")
            │  └─ RegisterPage
            │     └─ AuthForm(mode="register")
            └─ ProtectedRoute
               └─ AppShell
                  ├─ TopBar
                  ├─ ColdStartBanner (conditional)
                  ├─ DashboardPage
                  │  ├─ ProfilePanel
                  │  │  └─ SkillChip*
                  │  ├─ AssistantPanel
                  │  │  ├─ ModeBadge
                  │  │  ├─ CitationChip*
                  │  │  └─ RankedCard (linked card, compact) 
                  │  ├─ DeadlineList
                  │  │  └─ DeadlineRow*
                  │  │     ├─ UrgencyBadge
                  │  │     └─ WhyBlock
                  │  ├─ CardList (events)
                  │  │  └─ RankedCard*
                  │  │     ├─ ScoreBadge
                  │  │     ├─ WhyBlock
                  │  │     └─ SkillChip (reason highlight)
                  │  ├─ CardList (opportunities)
                  │  │  └─ RankedCard*
                  │  └─ TeamDrawer (overlay)
                  │     ├─ MissingSkillsList
                  │     └─ PeerCard*
                  ├─ Footer
                  └─ ToastRegion
```

### Component boundaries (implementation contract)

| Component | Type | Responsibility | Key props / notes |
|---|---|---|---|
| `apiClient` | lib | HTTP, auth header, error normalization | no UI |
| `useAuth` / `AuthProvider` | hook/context | token/user session, login/logout/register helpers | token in memory + `localStorage` (key: `sca_token`); clear on 401/logout |
| `useDashboard` | hook | loads dashboard aggregate/split queries | returns typed data + loading/error/refetch |
| `useProfileMutation` | hook | save skills/interests; invalidation | accepts canonical skill names |
| `useRegisterEvent` / `useTrackOpportunity` | hooks | idempotent mutations | handle 409 as success |
| `useAssistantAsk` | hook | assistant mutation, abort/timeout UI guard | returns answer + mode |
| `useScoreDeltas` | hook | previous-score ref -> delta map | pure client derivation, no score math beyond subtraction |
| `AuthForm` | presentational+local form | login/register fields, validation, submit | `mode`, `onSubmit`, `loading`, `error`, `prefill` |
| `ProfilePanel` | container | profile edit UX | renders suggested `+ Flutter` one-click chip when missing |
| `DeadlineList`/`DeadlineRow` | presentational | render server urgency/components | no urgency calculation |
| `RankedCard` | presentational | generic event/opportunity card | renders score/components/reasons from server; primary/secondary actions |
| `AssistantPanel` | container | question input, answer/citations/mode states | shows `Live`/`Offline answer` text badge |
| `TeamDrawer` | container | team suggestions for target | focus trap, Esc closes, returns focus to trigger |
| `ToastRegion` | presentational | aria-live polite toasts | auto-dismiss 4s |
| `ErrorBoundary` | utility | catches render errors | friendly reload UI, no stack trace |

Boundary rule: containers/hooks own data fetching and mutations; presentational components render typed props. No component except `lib/apiClient` knows URL/auth header details.

## 6. Error/loading/empty strategy

| Surface | Loading | Empty | Error | Success |
|---|---|---|---|---|
| Login/Register | button spinner + disabled inputs | N/A | inline message (401/409/validation/network) | redirect/login |
| Dashboard shell | skeleton blocks (profile, deadlines, 2 card lists, assistant) | N/A | panel-level "Couldn't load..." + Retry | populated panels |
| Cold start | `ColdStartBanner` + skeletons | N/A | if health/request fails: banner becomes retryable error state | banner hides |
| Deadlines | 4 skeleton rows | "No deadlines yet — track an event or add one." | Retry | rows with urgency + factors |
| Events/Opportunities | 2 skeleton cards | honest empty copy (UI_UX §11) | Retry | ranked cards |
| Assistant | "Thinking…" skeleton, ask disabled (10s cap) | idle suggested question | "Couldn't get an answer." + Retry (only hard failure) | `Live` or `Offline answer` answer with citations/cards |
| Team drawer | 3 skeleton peer cards | "No teammate suggestions available." / coverage-complete state | Retry | peers + missing/covered lists |
| Register/Track action | button spinner | N/A | toast + revert optimistic state | `Registered ✓` / `Tracked ✓`; 409 treated as success |
| Global render crash | N/A | N/A | ErrorBoundary "Something went wrong. Please reload." | N/A |

Rules:
- Skeletons for content regions; spinners only inside buttons.
- No raw stack traces/SQL/provider errors shown to user (AC-G-06).
- All async actions disable repeated submission.
- Error messages are actionable and neutral (UI_UX copy).

## 7. Accessibility baseline

- Semantic landmarks: `header`, `main`, `aside` (profile/assistant column), `footer`; lists as `<ul>`.
- Heading order: H1 app name, H2 sections, H3 cards.
- Visible labels for all inputs; `aria-invalid` + `aria-describedby` for errors.
- Keyboard operable: tab order top bar -> profile -> assistant -> deadlines -> event cards -> opportunity cards. Drawer uses focus trap; `Esc` closes; focus returns to trigger.
- `:focus-visible` outline: `2px solid #1D4ED8`, `outline-offset: 2px`; never removed.
- Color not sole meaning: urgency has number + label + icon; Live/Offline is text badge; Registered/Tracked has checkmark + text.
- `aria-live="polite"` for toast region and assistant answer updates; `role="status"` for cold-start banner.
- Contrast per UI_UX tokens (text >=4.5:1 normal). Use `#1D4ED8` for small button text on white where needed.
- `prefers-reduced-motion: reduce`: disable shimmer/delta animation/drawer slide.
- Touch targets >=44x44px on mobile. No horizontal scroll at 390px/768px/1280px.
- `<html lang="en">`.

## 8. Folder structure

```text
apps/web/
  index.html
  package.json
  tsconfig.json
  vite.config.ts
  .env.example                 # VITE_API_BASE_URL=http://localhost:8000
  public/
  src/
    main.tsx
    App.tsx
    app/
      router.tsx               # route definitions
      queryClient.ts           # TanStack Query client defaults
      providers.tsx
    layouts/
      AppShell.tsx
      AuthLayout.tsx
      ProtectedRoute.tsx
    pages/
      LoginPage.tsx
      RegisterPage.tsx
      DashboardPage.tsx
    features/
      auth/
        AuthContext.tsx
        useAuth.ts
        AuthForm.tsx
        authTypes.ts
      profile/
        ProfilePanel.tsx
        SkillChip.tsx
        useProfileMutation.ts
      dashboard/
        useDashboard.ts
        dashboardTypes.ts
        scoreDelta.ts          # pure delta helper (no ranking math)
      deadlines/
        DeadlineList.tsx
        DeadlineRow.tsx
        UrgencyBadge.tsx
      recommendations/
        CardList.tsx
        RankedCard.tsx
        ScoreBadge.tsx
        WhyBlock.tsx
        useRegistrationMutations.ts
      assistant/
        AssistantPanel.tsx
        ModeBadge.tsx
        CitationChip.tsx
        useAssistantAsk.ts
      team/
        TeamDrawer.tsx
        PeerCard.tsx
        MissingSkillsList.tsx
        useTeamSuggest.ts
    components/
      ToastRegion.tsx
      Skeleton.tsx
      EmptyState.tsx
      ErrorState.tsx
      ColdStartBanner.tsx
      ErrorBoundary.tsx
    lib/
      apiClient.ts
      errors.ts
      format.ts                # date/relative time formatting only
      storage.ts               # localStorage token helpers
    styles/
      tokens.css
      app.css
    test/
      setup.ts
      scoreDelta.test.ts
      apiClient.test.ts
```

Notes: single deployable frontend (`apps/web`). No monorepo tooling required beyond a normal folder; can also live at repo root if S4/repo skeleton chooses, but paths/commands stay the same.

## 9. Commands (dev, build, test, lint)

All commands are copy-pasteable on Windows PowerShell from `apps/web` (or the chosen frontend root).

```powershell
# install
npm ci

# local dev (Vite)
$env:VITE_API_BASE_URL="http://localhost:8000"
npm run dev -- --port 5173

# production build
npm run build

# preview built app locally
npm run preview -- --port 4173

# lint
npm run lint

# format check (optional but recommended)
npm run format:check

# unit/component tests (CI mode)
npm run test

# type check
npm run typecheck
```

`package.json` scripts (expected):

```json
{
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview",
    "lint": "eslint . --ext .ts,.tsx --max-warnings 0",
    "format:check": "prettier --check .",
    "format": "prettier --write .",
    "test": "vitest run",
    "test:watch": "vitest",
    "typecheck": "tsc --noEmit"
  }
}
```

**Env files:** commit `.env.example`; never commit `.env`. Vercel sets `VITE_API_BASE_URL` in project env.

## 10. Risks and fallbacks

| Risk | Impact | Fallback / control |
|---|---|---|
| API contract field names drift from S4 (`ASSUMPTION`) | UI mapping breaks | Use thin adapter types/mappers in `dashboardTypes.ts`/feature types; bind UI to behavior (score/components/reasons/mode) not exact names until S4 freeze. Mark unknown fields optional. |
| Render cold start (~60s) | Blank/broken first impression | Static Vercel shell loads instantly; `ColdStartBanner` + skeletons on slow first request; warm `/health` before demo (ops). |
| Groq slow/429/unavailable | Assistant feels broken | Render `mode=fallback` as `Offline answer` with same schema/layout; 10s UI cap then show answer/error state; never claim live. |
| CORS/env misconfig on deploy | Frontend cannot call API | Single `VITE_API_BASE_URL` env; show clear network error + retry; verify CORS origins in S9. |
| Profile re-rank not visibly obvious | P1 demo fails perception | One-click `+ Flutter` suggested chip; delta badges (`+12`) and highlight "Flutter" in reasons; toast confirms refresh; preserve scroll. |
| Large bundle / slow network | Poor demo load | No heavy UI framework; code-split TeamDrawer/optional routes with `React.lazy`; static assets on Vercel CDN. |
| Auth token expiry/401 during demo | Abrupt failure | Global 401 handler clears session and redirects with "Session expired" message; demo account can re-login quickly. |
| Duplicate register/track clicks | Duplicate rows/confusing UI | Disable button in-flight; treat 409 as already-registered/tracked success; refetch dashboard. |
| Missing `load` urgency factor (open item) | UI expects 3 factors | Render factors array dynamically; hide missing factors (per AC §2.5). |
| Deep-link routes not implemented in time | Minor nav gap | Default to drawer on `/`; deep links optional. |

## 11. API integration notes (for S4 / backend-architect)

The frontend needs these response behaviors/fields (names `PENDING` S4 freeze; adapter will map):

- Auth: token + user object; 401/409/422 use `{error:{code,message,details}}`.
- `me/profile`: `skills[]`, `interests[]`, name/year/department (display fields optional).
- Ranked items (events/opportunities): `id`, `title`, `type/kind`, `date/deadline`, `score` (number), `components` (numeric map), `reasons[]` (strings naming profile facts), registration/tracked state.
- Deadlines: `id`, `title`, `type`, `due_at/date`, `urgency.value` (number), `urgency.components` (`days_left`, `type_weight`, optional `load`), `urgency.computed_at`, optional `source` link.
- Assistant: `answer_text`, `mode` (`live`|`fallback`|`cached`), `citations[]` (`type,id,name,date`), optional `cards[]`.
- Team suggest: `peers[]` (name, score/gain, covers[], reason), `missing_skills[]`, `covered_skills[]`.
- Health: `GET /health` -> `{status, db}` for cold-start probe.

All browser calls go to `VITE_API_BASE_URL` over HTTPS in prod. No secret or privileged call in browser (no Groq key, no DB URL, no JWT secret).

## 12. Verification

- [x] Every MVP screen maps to a route/component: `/login` (AuthForm), `/register` (AuthForm), `/` (DashboardPage with ProfilePanel, DeadlineList, CardList events/opps, AssistantPanel, TeamDrawer).
- [x] Every API call has loading/error/success handling: query skeleton/error/retry states; mutations have in-flight/optimistic/409/idempotent/error handling; assistant has live/offline/error states.
- [x] Commands are copy-pasteable on Windows PowerShell (`npm ci`, `npm run dev -- --port 5173`, `npm run build`, `npm run test`, `npm run lint`, `npm run typecheck`).
- [x] No browser-side secret or privileged operation: only `VITE_API_BASE_URL`; JWT used as bearer; Groq/DB/secrets remain server-side.
- [x] Plan is implementable by `frontend-developer` without further design work: route table, state model, data-fetching/invalidation matrix, component boundaries, folder structure, scripts, and API adapter contract are specified.
- [x] Demo-critical moments supported: one-click `+ Flutter` profile edit -> refetch -> score deltas; register/track -> deadline row; assistant mode badge (`Live`/`Offline answer`); cold-start banner.
- [x] Accessibility baseline and responsive behavior align with `docs/design/UI_UX.md` (§9, §10).

**Remaining risks / dependencies:** S4 must freeze endpoint/field names and error envelope; `load` urgency component may be absent (UI renders factor array dynamically); backend CORS must allow Vercel origin. No blocking frontend design decision remains.
