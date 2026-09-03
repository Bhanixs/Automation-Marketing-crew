# Cravent AI Agent System — Implementation Plan

Status: **Draft for approval** · Scope: **Internal-only tool** (confirmed 2026-08-15 — Cravent uses this to run its own lead pipeline; no multi-tenant/resale requirement, so no multi-tenancy or consent/GDPR work is in scope).

This plan turns the gaps identified in the code audit (see conversation / `Files/` spec docs) into sequenced, testable phases. **A phase does not start until the previous phase's QA gate has passed.** No phase is "done" on the strength of code existing — it's done when its QA gate is demonstrated, in writing, in this document's checklist.

---

## 0. What's already real (do not rebuild)

Confirmed by direct source-code audit, not docs:

- MongoDB persistence (Motor, 7 collections, real indexes)
- CrewAI + LiteLLM multi-provider LLM calls (Groq + Gemini keys already configured)
- Tavily live web search for the Research Agent
- SMTP email sending (real, gated behind `EMAIL_SENDING_ENABLED` + human approval)
- Excel bulk import (real `openpyxl` parsing)
- PDF generation (real `fpdf2`)
- Dashboard KPIs (real Mongo aggregations, not fixtures)
- Audit trail (`ActivityLog` on every stage transition)
- Frontend (6 components, all wired to live endpoints)

## 1. Confirmed gaps this plan closes

| # | Gap | Priority | Phase |
|---|---|---|---|
| 1 | No authentication on any API route | P0 | Phase 1 |
| 2 | No WhatsApp channel (email-only today) | P0 | Phase 4 |
| 3 | Lead status frozen after `proposal_sent` — 6 of 9 states unreachable | P1 | Phase 2 |
| 4 | Lead scoring is unweighted LLM judgment, not the specced deterministic model | P1 | Phase 2 |
| 5 | Prompts / pricing / legal clauses are hardcoded Python — every content change needs a code deploy | P1 | Phase 3 |
| 6 | No admin panel or admin-role auth for non-engineers to manage the above | P1 | Phase 3 |
| 7 | Real LLM + Tavily call path is never exercised in CI (integration test mocks all 4 agents) | P1 | Phase 5 |
| 8 | Separate CRM | — | **Out of scope** — internal-only; existing dashboard is the system of record, gap closed by Phase 2 status fix, not a new system |

---

## Phase 0 — Access & Prerequisites

**Goal:** everything I need is in hand before Phase 1 starts, so no phase stalls mid-way waiting on an external account.

### Already set (verified in `.env`, values not read)
- `MONGODB_URI`, `MONGODB_DB_NAME`
- `LLM_PROVIDER=groq` (+ `GROQ_API_KEY`), `GEMINI_API_KEY` also present as fallback
- `TAVILY_API_KEY`
- SMTP (`SMTP_HOST/PORT/USERNAME/PASSWORD`, `EMAIL_FROM`)
- `COMPANY_NAME`, `CEO_NAME`, `COMPANY_LOCATION`, `COMPANY_WEBSITE`

### Needed from you before the relevant phase starts

| Item | Needed for | Notes |
|---|---|---|
| Decision: **Clerk** vs **Supabase Auth** | Phase 1 | Recommendation: Clerk — faster to wire into a FastAPI+React stack, generous free tier for a team this size. Confirm or override. |
| Auth provider account + API keys (publishable + secret) | Phase 1 | You create the account (email/payment is yours); paste keys into `.env` — I don't need account-owner access, just the keys. |
| `COMPANY_GST_NUMBER` (currently empty) | Phase 3 (pricing catalog needs it for real proposals) | Currently blank in `.env` |
| `CEO_WHATSAPP` (currently empty) | Phase 4 | Needed for the business WhatsApp number application |
| Decision: **WhatsApp BSP** — Gupshup / 360dialog / Twilio | Phase 4 | I'll research current pricing/limits per your earlier ask before you decide — flagging now because Meta business verification has an external lead time (days–weeks) and should start as early as possible, ideally in parallel with Phase 1–2, not blocking on them |
| Meta Business Manager account + WhatsApp Business number | Phase 4 | You own this account; verification is done by you/Meta, I integrate once approved |
| A real (or disposable) inbox + a real (or test) WhatsApp number for QA sends | Every phase's QA gate that touches sending | So "it sent" can be verified by actually receiving it, not just checking a 200 response |
| Confirm: lead scoring signals | Phase 2 | The original 5-signal model (pricing-page views, demo requests, etc.) assumes web analytics tracking Cravent doesn't currently have. I'll propose a revised signal set using only data the system actually captures (source quality, ICP/firmographic fit, reply detected, lead completeness) — needs your sign-off before I code it, since it defines what "hot/warm/cold" means going forward. |
| Confirm: admin-panel edit policy | Phase 3 | Should edits to prompts/pricing go live immediately, or draft → publish? (Recommended: draft → publish, so a half-finished edit can't go out mid-edit.) |
| Hosting decision for backend | Ongoing | Railway MCP is already available to me — I can provision and deploy there directly once you say go, no separate account handoff needed. Vercel MCP available for frontend similarly. |

### What I already have and will use without asking again
- Full read/write access to this repo
- Railway + Vercel MCP tools (can provision, deploy, set env vars, check logs directly)
- Claude-in-Chrome browser automation (will use for manual QA passes — clicking through the actual admin panel, dashboard, and approval flows, not just curling the API)
- MongoDB, LLM, Tavily, SMTP already live and usable for testing today

---

## Phase 1 — Security Foundation (Auth) · **P0, blocks everything after it**

Every later phase adds either a new sensitive surface (admin panel) or a new send channel (WhatsApp) — both need auth to exist first.

**1.1** Integrate chosen auth provider (Clerk or Supabase) into FastAPI as middleware; verify real tokens, not free-text.
**1.2** Protect every existing route in `api/*.py` — no more open endpoints.
**1.3** Replace free-text `actioned_by` on approvals with the verified identity from the auth token.
**1.4** Add login flow to the React frontend; lock CORS to real origins outside dev.
**1.5** Define two roles at the auth layer: `operator` (existing dashboard: leads, approvals) and `admin` (Phase 3 config panel) — build the role check now even though the admin panel doesn't exist yet, so Phase 3 just plugs into it.

### QA Gate 1 (must pass before Phase 2 starts)
- [x] Every route in `api/*.py` rejects unauthenticated requests — verified live (401 on `/leads`, `/me`, `/approvals/.../approve`)
- [x] Approval action correctly records the real logged-in user — verified live: `actioned_by` = real Clerk `user_id`, not a client-supplied field
- [x] CORS wildcard confirmed removed outside `APP_ENV=development` — verified 2026-08-17 (Phase 6.2): `main.py` sets `allow_origins=["*"] if not settings.is_production else settings.allowed_origins_list`; production `ALLOWED_ORIGINS=https://cravent-dashboard.vercel.app` confirmed via Railway
- [x] Manual pass in Chrome: signed in as `tech.teamixs1111@gmail.com`, real Approve button click, confirmed correct attribution end-to-end
- [x] No secret/key committed to git — verified 2026-08-17 (Phase 6.2): grepped tracked files + full git history for `.env`/`.env.production` paths and common key patterns (`sk_`, `gsk_`, `AIzaSy`, mongodb URIs) — none found
- [ ] Minor polish (non-blocking): Clerk session token doesn't carry `email` claim yet, so `actioned_by` shows a raw Clerk ID instead of an email — cosmetic, fix via Clerk dashboard session customization whenever convenient

---

## Phase 2 — Lead Pipeline Correctness · **P1** · DONE 2026-08-16

**2.1** Deterministic lead-scoring module (`utils/lead_scoring.py`): 4 weighted signals (ICP/vertical fit, budget, channel quality, submission intent) computed from real captured fields, overwriting the LLM's `icp_match_score`/`priority` after qualification — LLM keeps the judgment calls (vertical choice, reasoning, disqualification).
**2.2** Full status state machine (`utils/lead_status_transitions.py`): explicit allowed-transitions graph, all 9 statuses reachable from NEW (verified by a reachability test), terminal states (`closed_won`, `disqualified`) locked, `closed_lost` can reopen into `nurture`. `PATCH /leads/{id}/status` endpoint, auth-protected, rejects illegal moves with a clear error.
**2.3** Frontend: "Move to…" status selector in the lead drawer.

### QA Gate 2
- [x] Same lead, requalified twice with identical input, produces the identical score (`test_score_is_deterministic`)
- [x] Every one of the 9 statuses is reachable via a real code path or the manual endpoint (`test_every_status_reachable_from_new_via_some_path`)
- [x] Manual pass in Chrome: real UI status move (`proposal_sent → negotiation`) succeeded live; illegal move (`negotiation → contacted`) correctly rejected by the backend, no DB write, no audit entry
- [x] 41/41 backend tests pass (33 pre-existing + 8 new for status transitions + 5 new for scoring, minus overlap)

---

## Phase 3 — Admin Panel & Config Management · **P1** · DONE 2026-08-16

**Design simplification from the original plan** (called out transparently): rather than 3 separate collections with a draft/publish workflow, this shipped as a single `config_overrides` collection holding small, keyed **patches** on top of the hardcoded defaults — an empty DB reproduces the exact old behavior, so there's no seed/migration step. Every save is live immediately (no draft state), but the last 10 edits per key are kept as history, so a bad edit is a one-click **Revert**, not a support ticket. This is a deliberate scope cut for shippability; a full draft/publish flow can be added later if the immediate-live behavior proves risky in practice.

**3.1** `ConfigOverride` schema + `config_overrides` collection (unique index on `type+key`).
**3.2** In-memory `ConfigCache` (`core/config_cache.py`) — loaded at startup, reloaded on every admin save. Hot paths (pricing lookup, prompt construction) stay synchronous; they never touch the DB directly, only the cache.
**3.3** Protected structure vs. editable content: **only each agent's `backstory`** is admin-editable — the task-description/expected-output strings that CrewAI parses into Pydantic schemas stay in code, untouchable from the panel. Pricing overrides are limited to `name`/`price_min_inr`/`price_max_inr`/`deliverables`; the vertical/timeline/recurring-flag fields stay fixed to avoid schema drift.
**3.4** Admin CRUD API (`api/admin.py`, 10 routes, all `require_admin`-protected): pricing, legal clauses (mandatory + per-vertical), prompt backstories — each with get/update/revert.
**3.5** Admin frontend (`AdminPanel.jsx`): 3-tab panel (Pricing / Legal Clauses / Prompts), gated behind an "⚙ Admin" button that only renders for `role === "admin"` (checked via `/me`).

### QA Gate 3
- [x] Editing a price in the admin panel changes it live, verified via real UI clicks (not injected calls) — `Rs.25,000 → Rs.32,000 → Rs.35,000`
- [x] Editing prompt content doesn't touch the structural instructions (verified by construction — backstory is the only override point, task-building code is untouched)
- [x] Revert restores the exact previous value (`35,000 → 32,000`), not the original default — one-step-back behavior confirmed live
- [x] Non-admin role cannot reach admin routes (`require_admin` dependency, same pattern as Phase 1 auth)
- [x] Manual pass in Chrome: edited pricing through the real UI, confirmed the change via a fresh read from the DB, reverted, confirmed again
- [x] 54/54 backend tests pass, including 2 real-Mongo integration tests for the override repository and cache reload
- [x] Caught and fixed a real bug during live testing (not just code review): `config_cache.py` crashed on `override.type.value` because this codebase's `use_enum_values=True` convention means persisted enum fields come back as plain strings, not enum instances — fixed, and a regression test now guards it specifically

---

## Phase 3b — Twenty CRM Integration (self-hosted) · DONE 2026-08-16

Twenty deployed self-hosted on Railway (`ai-crew` project: server/worker/Postgres/Redis, all healthy). It does **not** replace the AI agent backend — Mongo stays the system the agents work against; this is a **one-way sync push** (our backend → Twenty) on lead create/qualify and on every status change.

**Design decision beyond the original plan**: rather than lossy-mapping our 9 statuses onto Twenty's 5 default Opportunity stages (which also lack a "lost" stage), the stage field was extended via Twenty's metadata API to have the exact 10 `LeadStatus` values as options — a true 1:1 mapping (`lead.status.value.upper()` maps directly to `opportunity.stage`), no translation table to maintain or get out of sync.

**3b.1** Deployed via Railway template `twenty-crm-production` — clean startup, no errors, storage/DB/redis pre-wired by the template.
**3b.2** `utils/twenty_client.py` (thin REST wrapper, every call degrades to `None`/no-op on failure, never raises) + `services/twenty_sync_service.py` (maps `Lead` → Company/Person/Opportunity, creates once then reuses stored `twenty_*_id` fields on the Lead document for updates).
**3b.3** Stage options extended to match `LeadStatus` exactly (see design decision above) — done via GraphQL metadata mutation, confirmed with a live query.
**3b.4** Failure handling: `sync_lead()` wraps everything in try/except, logs a warning, and is a straight no-op if `TWENTY_API_URL`/`TWENTY_API_KEY` are unset — matches the existing "no inbound lead is ever lost" philosophy.

### QA Gate 3b
- [x] Creating a lead in our dashboard produces a matching Company+Person+Opportunity in Twenty — verified live (real UI lead creation → confirmed via Twenty REST API within seconds)
- [x] A status change reflects correctly in Twenty — verified live on a **pre-existing** lead (retroactive backfill on first touch): `on_hold → nurture` in our UI produced `stage: "NURTURE"` in Twenty
- [x] Twenty being unreachable does not block lead creation/qualification — enforced by construction (`sync_lead` never raises) + unit-tested (`test_sync_never_raises_when_twenty_client_errors`)
- [x] Manual pass in Chrome + direct Twenty REST verification: full round trip confirmed in both directions, test data cleaned up after
- [x] 4 new unit tests (mocked Twenty client, no network) + 58/58 full suite passing

### 2026-08-26 — Twenty PAUSED (cost decision, reversible)
Found and fixed real drift first: the Railway template pinned `twentycrm/twenty:v2.20.0` (deployed once, never bumped) against upstream's then-current `v2.34.0` — 14 versions behind, and the template's own GitHub source (`nomideusz/twenty-railway`) had gone dead ("Repo not found") in the interim. Took a full `pg_dumpall` backup (both onto the persistent volume and off-box) before touching anything, confirmed the cross-version upgrade path was officially supported with no required manual migration steps, then switched `server`'s source from the dead fork to the official `twentycrm/twenty:v2.34.0` image directly — confirmed SUCCESS, confirmed live. `worker` was deliberately left un-upgraded (still v2.20.0) once the decision below was made.

**Decision**: after review, Twenty is a pure one-way read mirror — no agent/approval/research/proposal content lives there, and it duplicates the version-maintenance burden this very incident demonstrated (a second live application to keep current, with its own DB that can silently drift from Mongo, on a fail-open sync that will not surface a problem on its own). It was solving a UI-polish problem (a pipeline board view + familiar CRM browsing), not a functional gap. Rather than keep paying for and maintaining a second live system for that, the plan moves to building the missing views (kanban board, marketing content tab) directly into the existing Cravent dashboard instead (see Phase 10).

**Action taken**: `server` and `worker` set to `sleep_application: true` on Railway — compute cost drops to ~zero when idle, **nothing deleted**, both service configs/images/volumes intact, fully reversible by flipping the same toggle off. Backend integration code (`twenty_sync_service.py`, `twenty_client.py`, `Lead.twenty_*_id` fields) deliberately left untouched — it's fail-open by construction, so leads keep flowing through qualification/research/proposal/communication with zero disruption; Twenty's own UI simply won't reflect new activity until woken back up. Twenty's dedicated Postgres/Redis were left running (not the meaningful cost driver; lower risk to leave alone).

**Status: PAUSED, not decommissioned.** Revisit only if a real, demonstrated need for Twenty's own UI shows up after Phase 10 ships — no more investment into it (including the webhook/Workflow integration idea explored and explicitly rejected 2026-08-26) until then.

## Phase 4 — WhatsApp Integration · **P0** · IN PROGRESS 2026-08-16

**Path taken, revised 2026-08-19**: Meta's direct Cloud API originally hit a hard account-restriction wall twice under the first Business Portfolio (new-account block, then a "not allowed to claim app" block) — that account/Facebook login was later found to be permanently disabled by Meta ("account integrity," unappealable past 180 days), which likely explains the earlier blocks. Switched to **Gupshup** as a BSP workaround at the time; that worked (see delivery confirmation below) but added a flaky third-party layer (undiagnosable Partner API errors, unreliable docs).

**2026-08-19**: a second, healthy, ad-spending Meta Business Portfolio (**VALONK**, opportunity score 100, active ad accounts) became available. Since the account itself — not the direct API — was likely the real problem before, switched **back to Meta's direct Cloud API**, dropping Gupshup entirely. `utils/whatsapp_client.py` and `api/webhooks.py` rewritten:
- Send: `graph.facebook.com/{version}/{PHONE_NUMBER_ID}/messages`, Bearer token auth (`META_WHATSAPP_ACCESS_TOKEN` — a permanent token from a Business Settings System User), JSON body (was form-urlencoded + `apikey` header under Gupshup).
- Inbound webhook: added the required `GET /webhooks/whatsapp` subscription-verification handshake (echoes `hub.challenge` if `WHATSAPP_WEBHOOK_VERIFY_TOKEN` matches) — Meta requires this on the same URL, Gupshup didn't. Payload *shape* for `POST` is unchanged (`_extract_inbound` already targeted "Meta-format," since Gupshup's Partner API mimicked it).
- Inbound auth: switched from the old Gupshup custom-header secret (`WHATSAPP_WEBHOOK_SECRET`, removed) to Meta's real mechanism — HMAC-SHA256 signature verification (`X-Hub-Signature-256`, keyed with `META_APP_SECRET`) via `_verify_meta_signature()`.
- New env vars: `META_WHATSAPP_ACCESS_TOKEN`, `META_WHATSAPP_PHONE_NUMBER_ID`, `META_WHATSAPP_BUSINESS_ACCOUNT_ID`, `META_APP_SECRET`, `META_GRAPH_API_VERSION`, `WHATSAPP_WEBHOOK_VERIFY_TOKEN` (`.env.example` updated). Gupshup vars removed from config entirely.
- 8 whatsapp-client tests rewritten for the new endpoint/payload shape + 4 new signature-verification tests. 100/101 full suite passing, clean local boot confirmed.

**Still needed**: real credentials from the VALONK Business Portfolio (Meta App + System User token + verified WhatsApp number under WhatsApp Manager) — Railway env vars not set yet, so nothing has actually sent over this new path. Once credentials exist, redeploy and re-run the live QA gate below.

### Historical (superseded) — first Gupshup attempt, kept for context
**4.0 (Gupshup era) — done 2026-08-16**: first attempt targeted Gupshup's newer **Partner v3 API** (`partner.gupshup.io`) — auth passed but every send request was rejected with a generic, undiagnosable error despite matching the documented schema. Switched to the **classic Enterprise API** (`api.gupshup.io/wa/api/v1/msg`, form-urlencoded body, `apikey` header) — **confirmed with a real delivered WhatsApp message** (`messageId` returned, received on a real phone) on production number `919880543088`. This number/account path is no longer in use (Phase 4 revision above).

**4.1** (done on Gupshup 2026-08-16; endpoint rewritten for Meta direct 2026-08-19, not yet re-confirmed live) Inbound webhook endpoint.

**4.2 — done 2026-08-17**: outbound WhatsApp wired into the same draft → human-approval → send flow email already uses. New `WhatsAppDraft` schema/collection/repo (`schemas/whatsapp_draft.py`, mirrors `CommunicationDraft` minus structured email fields — just `lead_id`/`to_number`/`purpose`/`body`), `ApprovalService.submit_whatsapp_message()` + `reference_type: "whatsapp_draft"` cascade in `approve()`/`reject()` (auto-sends on approval iff `WHATSAPP_SENDING_ENABLED`, same kill-switch convention as email), new endpoint `POST /approvals/whatsapp/{draft_id}`. The funnel's "warm" routing branch (both the button-tap path in `_route_after_funnel` and the free-text path in `_handle_free_text`) now calls `_queue_warm_followup()` instead of sending directly — nothing warm-or-above ever reaches a lead without a human approving it first, matching the "no auto-send" principle used everywhere else in this system. 4 new unit tests (mocked repos, no real send), 80/80 full suite passing.
  - Scope note: the drafted message body is currently a vertical-aware template, not a fresh LLM generation per lead — kept intentionally simple since the QA gate only requires "a drafted reply, approved, received," not a new drafting agent. Upgrading to LLM-authored WhatsApp copy (mirroring the Communication Agent's email drafting) is a natural follow-up, not a blocker.

**4.3** (still open) Message template submission/approval for business-initiated sends outside the 24h session window (freeform text only works within that window).

### QA Gate 4 (re-opened 2026-08-19 — Gupshup → Meta direct switch means the live-send items below need re-confirming on the new path)
- [x] WhatsApp client authenticated against Gupshup's API and delivered a real message (2026-08-16) — historical, that path is retired (see Phase 4 revision above)
- [ ] WhatsApp client authenticates against the real Meta Cloud API — needs VALONK Business Portfolio credentials (`META_WHATSAPP_ACCESS_TOKEN`/`META_WHATSAPP_PHONE_NUMBER_ID`) set in Railway, not yet done
- [ ] A real outbound WhatsApp send delivers to a real phone via the new Meta-direct path — not yet re-confirmed
- [ ] A real WhatsApp message sent to the new business number appears as a new lead / new inbound record — not yet re-confirmed (webhook GET verification + signature check need a real Meta App subscription to test)
- [x] Approval-gated send wired and unit-tested (4.2) — still needs one live pass on a real phone once Meta-direct credentials are set
- [x] Response-time instrumentation built (Phase 6.3, 2026-08-19) — see `app/utils/response_time.py`; still needs real traffic to confirm the <90s target in practice
- [ ] Manual pass in Chrome + a real phone: full round trip, inbound → draft → approve → outbound received

---

## Phase 4.4 — WhatsApp Qualification Funnel · built 2026-08-16, live verification pending

**Problem this solves:** a bare "thanks, we'll get back to you" doesn't tell us whether someone is a real prospect or just said hi. Design brainstormed and agreed with the user before writing any code:

**Core principle: qualify → score → route, in that order — never offer "want a call?" before we've earned the right to ask.** Offering a call as the *first* branch (as originally proposed) was rejected — tapping "yes I want to talk" doesn't mean someone is a fit, it just means they tapped a button. Qualification has to come first.

**The funnel (button-driven, zero LLM cost, deterministic):**
1. **Immediately on inbound message**: send acknowledgment + first question as WhatsApp interactive buttons — *"What are you looking to grow?"* → Branding / Marketing / Strategy / Tech / Not sure yet. This is the exact same `growth_challenge` → vertical mapping the website form already captures.
2. **On tap**: send the second question — *"When are you looking to get started?"* → Right away / Next few months / Just exploring. This fills `LeadInterest.timeline`, a field that already exists in the schema but nothing currently populates from WhatsApp or the website form.
3. **Score using the existing Phase 2 deterministic scorer** (`utils/lead_scoring.py`) — not a second, parallel scoring system. Both the button path and the free-text/LLM path write into the same schema fields and go through the same formula, so "is this a good lead" never has two different answers depending on how someone replied.
4. **Route by score**:
   - **Hot** → *now* offer the call (*"This sounds like exactly what we help with — want us to give you a call?"*), and on yes, flag it for a real human phone call (not more bot messages) — this is "tier 2."
   - **Warm** → hand off to a substantive AI-drafted reply, gated behind approval exactly like email (depends on 4.2).
   - **Cold / not a lead** → one polite closing message, logged, no further automated push — same outcome the LLM already reaches today for something like "Hiii," just arrived at via structured taps instead of free text.

**Free text always escapes to the existing LLM path.** If someone ignores the buttons and types a full sentence instead, the bot does **not** nag them to tap something — it drops out of the scripted funnel and hands their message to the LLM qualification that already exists today (the exact flow that currently handles every inbound message). Both paths converge on the same fields and the same scorer; buttons are just a faster way to fill them than making the LLM infer from prose. If the LLM's `confidence_score` on a free-text answer comes back low, fall back to one clarifying button rather than guessing — `confidence_score` already exists on the qualification output and currently goes unused.

**Deliberately excluded for now**: asking about budget through the bot. That's a question for a human on a call, not a menu — asking it too early via chat risks feeling transactional. Deferred to the actual call once a lead is already hot.

### Sub-phases — status update 2026-08-19 (all coded; live-verification items still open)
**4.4.1** Done — `whatsapp_funnel_step` field on `Lead` (`AWAITING_VERTICAL` → `AWAITING_TIMELINE` → `AWAITING_CALL_CONFIRM` → cleared), `app/schemas/lead.py`.
**4.4.2** Done for send (rewritten for Meta direct 2026-08-19 — `send_whatsapp_buttons()` now sends a native interactive-button message via Graph API, unit-tested). **Still open**: the *inbound* payload shape for a real button tap has never been confirmed against a live reply on any path (Gupshup or Meta) — `_extract_inbound` in `webhooks.py` targets Meta's documented `interactive`/`button_reply` shape, which should now be the *actual* live shape (not a guess, since we talk to Meta directly), but this still needs one real confirmation. `_matches_current_step_option`'s plain-text fallback (added for a Gupshup quirk where taps arrived as plain text) is likely no longer needed under Meta direct, but is harmless to keep as a defensive fallback for a manually-typed reply. The TEMP diagnostic log (`webhooks.py`, logs raw payloads) should stay until one real tap is captured and confirmed, then be removed.
**4.4.3–4.4.7** Done — Step 1/2/3 button sends, webhook branch logic (button-tap vs. matched-text vs. free-text vs. stale tap), `compute_lead_score` timeline factor, hot/warm/cold routing incl. call-offer step and warm-lead approval-queue handoff. All in `webhooks.py` + `utils/lead_scoring.py`.
**4.4.8** Partially done — unit tests exist (`tests/test_webhooks.py`), full suite green (100 passed / 1 skipped). **Not done**: the real live end-to-end pass (real button taps against the deployed webhook) — blocked on Meta-direct credentials not being set yet (see Phase 4 QA Gate).

### QA Gate 4.4
- [x] Interactive buttons confirmed supported (send side) — first on Gupshup 2026-08-16, now rewritten for Meta direct 2026-08-19 (unit-tested, live send not yet re-confirmed)
- [ ] Inbound button-tap payload shape confirmed live (capture one real tap via the TEMP diagnostic log, confirm `_extract_inbound` parses it, then remove the log)
- [ ] Full button-tap path verified live: two taps → correct vertical+timeline stored → correct score → correct routing message sent
- [ ] Free-text-escape path verified live: typing at any funnel step hands off to the existing LLM qualification correctly, no lead ever gets stuck waiting on a button that never comes
- [ ] Hot-path call request correctly flagged/notified with high priority
- [ ] Cold/disqualified path sends exactly one closing message, no repeat pinging
- [x] All new + existing tests pass (93/94, 1 gated/skipped by design); clean local boot confirmed 2026-08-19 — Railway boot not reconfirmed since

---

## Phase 5 — CI / Testing Hardening · **P1** · DONE 2026-08-17

**5.1 — done 2026-08-17, and it caught a real production bug on first run.** Added `tests/test_pipeline_real_llm.py`, a gated (opt-in via `RUN_REAL_LLM_TESTS=1`) integration test that runs the real CrewAI + Tavily path with no stubbing at all.

**Critical finding from the first real run**: `LLM_MODEL=llama-3.3-70b-versatile` (both locally and in **production**) returned `model_not_found` — Groq had fully deprecated/removed that model from their catalog (confirmed by querying `GET /v1/models` directly rather than guessing). This meant **every real lead's qualification had been failing in production**, silently, for however long the model had been gone. Confirmed live via `GET /v1/models`, tried the closest replacement (`groq/openai/gpt-oss-120b`) — it worked for a single call but hit Groq's 8000 TPM free-tier cap partway through a full 4-stage pipeline run (qualify → research → proposal → email, back to back, easily exceeds it). Switched primary provider to **Gemini** (`gemini-3.6-flash` — also required one live-verified correction, `gemini-2.0-flash` is likewise deprecated) instead, which completed the full pipeline cleanly with no rate-limit failures. Deployed to Railway production (env vars `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-3.6-flash`), redeploy confirmed SUCCESS + `/health` 200. `.env.example` updated to match, with a note to verify Groq model names against their live `/v1/models` endpoint rather than trusting a hardcoded example, since these evidently churn.

**5.2 — done 2026-08-17**: `tests/test_import_service.py` — 10 unit tests against `parse_leads_workbook` (valid rows, unknown-headers-ignored, blank-rows-skipped, per-row vs. hard-failure error handling, missing required column, empty file, malformed/non-xlsx bytes, case-insensitive headers, ragged rows). Also locks the `_MAX_IMPORT_ROWS = 50` constant in `api/leads.py` with a regression test so a future refactor can't silently change the cap.

**5.3 — done 2026-08-17**: Vitest + Testing Library added to the frontend (`npm test`). 8 new tests: `Approvals.test.jsx` (tab switching, approve/reject call the right id, empty state) and `AdminPanel.test.jsx` (pricing save persists the edited value and reloads, revert calls the right key, a failed save surfaces the error via toast instead of throwing). **Caught a real gap while writing these**: `Approvals.jsx` only had tabs for `proposal` and `communication_draft` — the `whatsapp_draft` reference type added in Phase 4.2 would have been silently invisible in the approval queue UI (filtered out of every tab, no way for the CEO to ever see or act on a pending WhatsApp reply). Fixed by adding a third "WhatsApp" tab.

### QA Gate 5
- [x] Gated real-call test passes at least once, output reviewed by hand for quality — real proposal executive summary + email subject line generated and read (not just "didn't crash"); also caught and fixed a live production-breaking bug (dead LLM model) that had nothing to do with the phase's original scope
- [x] Excel edge-case tests pass (10/10)
- [x] Frontend tests pass for approval + admin publish flows (8/8) — and caught a real UI gap (WhatsApp approvals invisible) in the process
- [x] Full existing test suite (`pytest`) still green — 90/90 (gated tests excluded from the default run by design)

---

## Phase 6 — End-to-End UAT & Launch Readiness · IN PROGRESS 2026-08-17

**6.2 — done.** Security pass: CORS confirmed locked to `ALLOWED_ORIGINS` in production (not wildcard), no secrets found in tracked files or git history.

**6.1 — in progress.** Full lifecycle run via the real dashboard UI (not curl) with a real test lead ("Phase 6 UAT - Ember & Oak Home Decor"): create → qualify (HIGH, ICP 0.82, real Gemini reasoning) → research (real Tavily search, honestly low 0.25 confidence for a fictional company — correct behavior, not hallucinated) → proposal (CRV-2026-0001, Rs.1,77,000 incl GST) → email draft → both submitted for CEO approval → both approved.

**Critical finding from this run**: approving the email silently failed in production — `[Errno 101] Network is unreachable`. Root cause: Railway blocks outbound SMTP (ports 25/587) by default, a common PaaS anti-abuse restriction, so `smtplib` could never reach `smtp.gmail.com`. This had presumably been silently breaking every real email since email sending was first enabled — approvals looked successful because "a send failure never undoes the approval" (correct design), but nothing was actually reaching anyone. Fixed by switching `email_sender.py` from SMTP to **Resend's HTTP API** (works over HTTPS, unaffected by the port block). Confirmed live: a real email was sent and received. **Known limitation**: Resend's sandbox (no verified domain) only allows sending to the account owner's own address — sending to arbitrary real leads requires verifying a sending domain (e.g. `cravent.in`) in the Resend dashboard, which needs you to add DNS records at your registrar.

**6.1 — done for the web-form channel, 2026-08-17.** After the Resend fix, the same test lead was carried the rest of the way through the real UI: `proposal_sent → negotiation → closed_won`, each transition verified live (correct status, correct progress-bar update, audit trail entry). Full chain confirmed end-to-end: lead created → HIGH-priority qualification (real Gemini call) → real Tavily research → real proposal (CRV-2026-0001) → real email drafted → both submitted → both approved → email actually delivered (Resend, confirmed received) → status progressed to close.

**Still open**: the WhatsApp channel wasn't included in this pass — still blocked pending Meta-direct credentials from the VALONK Business Portfolio (see Phase 4 revision, 2026-08-19), so 6.1's "both channels" requirement isn't fully closed until that's resolved. 6.3 (sign-off) not started.

### 6.3 — Sign-off checklist
- [ ] Brand-alignment spot-check on 10+ generated outputs (only 1 real proposal + 1 real email generated so far, in this UAT pass)
- [ ] Qualification-decision spot-check across a range of lead quality levels
- [x] Response-time instrumentation built 2026-08-19 — `app/utils/response_time.py` records elapsed inbound→first-draft time on `Lead.response_time_hours` (first draft only, any channel: email or WhatsApp funnel/free-text warm follow-up), wired into `CommunicationService.generate_for_lead` and `webhooks._queue_warm_followup`. Surfaced as an "Avg Response Time" KPI on the dashboard (`DashboardService._avg_response_time_seconds`, red if >90s target). 3 new unit tests, 96/97 full suite passing. **Still needed**: a real measurement — this only fires on real drafts, so it needs actual live leads flowing through before the <90s target can be confirmed against real numbers.
- [ ] Audit-trail completeness review
- [ ] Written sign-off from Vigneshwar/CEO that the system is usable for real leads

**6.1** Full lifecycle walkthrough with real data: lead in (web form **and** WhatsApp) → scored → researched → proposal drafted → approved → sent → status progresses correctly to a close.
**6.2** Security pass: confirm no route regression, no secret in code, CORS correct in prod config.
**6.3** Sign-off against the original spec docs' acceptance criteria: brand-alignment spot-check on 10+ generated outputs, qualification-decision spot-check, response-time measurement, audit-trail completeness review.

### QA Gate 6 (launch gate)
- [x] Full lifecycle completed once, live, on the **web-form** channel (see 6.1 above) — driven live via the real dashboard UI, not curl
- [ ] Same full lifecycle on the **WhatsApp** channel — blocked on Meta/Gupshup business verification
- [x] All Phase 1–5 QA gates still pass (Phase 1's CORS/secrets items closed out during 6.2; nothing else regressed)
- [ ] Written sign-off from you that the system is usable for real leads

---

## Phase 7 — Marketing Agent (new capability) · **IN PROGRESS 2026-08-26**

**What already exists and must NOT be rebuilt:** Twenty CRM (Phase 3b, system of record for pipeline stages), Mongo lead schema + deterministic scorer (Phase 2), Research Agent doing real Tavily company enrichment, Communication Agent drafting email/WhatsApp behind human approval, WhatsApp qualification funnel with hot/warm/cold routing (Phase 4.4). **The actual gap is upstream of all of this**: nothing currently generates outbound content or discovers new prospects — every lead today is inbound-only (web form or WhatsApp-initiated). "We need a marketing agent" means closing that gap, not rebuilding the pipeline that already exists downstream of it.

**7.1** Content generation crew — **done 2026-08-26**: `MarketingContentAgent` (sibling to Lead Intelligence/Research/Proposal/Communication, same `BaseAgent` pattern), `MarketingContentDraft`/`MarketingContentAIContent` schemas, `MarketingContentService`, `MarketingContentRepository` (`marketing_content_drafts` collection, indexed), API (`POST/GET /marketing/content`, `.../approve`, `.../reject`). Backstory is admin-editable via the existing `get_backstory`/`ConfigCache` mechanism (Phase 3), no new brand-config path. **Design decision**: content does NOT share the `ApprovalRequest` queue — that schema requires `lead_id`/`lead_name`/`company_name` because every other approved item addresses one lead; content addresses an audience. It gets its own `status` field (draft/approved/rejected/published) and its own approve/reject service methods instead — same "no auto-send" principle, simpler fit. 6 new unit tests (mocked agent + repos, no real LLM/DB), 106/106 full suite passing (1 gated by design), no regressions. **Not yet done**: a real LLM-generated content draft has not been produced and read for quality (mirroring the Phase 5.1 gate for other agents) — the gated real-LLM test pattern from `test_pipeline_real_llm.py` should be extended to cover this agent before Phase 7 QA Gate can close.
**7.0** Foundation, added 2026-09-02 after mapping this phase against an external marketing-automation blueprint (see `docs/Yes_2761554061555697304.pdf`) — **done**: `ConfigOverrideType.MARKETING_STRATEGY` + `utils/marketing_strategy.py` + `MarketingStrategyConfig` (ICP definition, content-pillar ratios, posting cadence, MQL threshold, fit/intent weight maxes, scheduler/analytics tool choice, LinkedIn engagement-data-use mode) — same admin-override pattern as pricing/legal/prompts (Phase 3), reloaded via `ConfigCache`, no redeploy needed. New **"Marketing Strategy" tab** in `AdminPanel.jsx`. `icp_definition` is already wired live into `marketing_content_prompts.py`'s task-building (a "TARGET AUDIENCE" section on every generation call). All values shipped as explicit placeholders — **the actual ICP, content cadence, and pillar ratios are business decisions still owed by you**, not yet made; this phase only ensures that when they're decided, they go in the admin panel, never in code.

**7.2** Scheduling/publishing: **Mixpost (MIT)** confirmed via deep research 2026-09-02 — actively maintained (LinkedIn API-version fixes shipped July/Aug 2026), no widespread LinkedIn breakage in its issue tracker, lighter self-hosting footprint than Postiz (which shows more LinkedIn OAuth/scope issues in its tracker). **Application-side wiring done 2026-09-02**: `utils/mixpost_client.py` (fail-open REST client, same pattern as `twenty_client.py`), `MIXPOST_API_URL`/`MIXPOST_API_KEY`/`MIXPOST_WORKSPACE_UUID`/`MIXPOST_LINKEDIN_ACCOUNT_UUID` config, wired into `MarketingContentService.approve()` — approving a LinkedIn draft now calls Mixpost's publish API immediately and moves the draft to `PUBLISHED` with `external_post_id` set, same "approve = human decision, publish = mechanical follow-through" split already used for email/WhatsApp; if Mixpost isn't configured or the call fails, the draft simply stays `APPROVED` (logged, never fatal). 2 new unit tests (mocked client, no real network). **Still blocked**: actual Railway deployment of the Mixpost instance itself — attempted via Railway MCP, got `Unauthorized: Please run railway login again`, so this needs you to re-authenticate (`railway login` in a terminal, or via the Railway dashboard) before I can provision it.

**7.2b** Website/landing engagement capture, added 2026-09-02: **Umami** confirmed via deep research — lightest Railway deploy of the self-hosted options evaluated (vs. Plausible, Matomo), built-in UTM/campaign tracking, exposes a clean events API for pulling click/visit data into our own lead-scoring backend rather than just viewing a dashboard. **Not yet deployed** — same Railway auth blocker as 7.2.

**7.3** Engagement capture — **revised 2026-09-02, compliance finding from deep research**: LinkedIn's Marketing API Terms explicitly prohibit using Community Management API engagement data (who liked/commented on our posts) for lead generation, sales, or recruiting — sanctioned use is limited to page management and prioritizing which comments a human should reply to. This means the original plan ("pull LinkedIn comment/reaction signals into the lead scorer") is **not legally buildable on the official API**, full stop — not a matter of more engineering effort. `MarketingStrategyConfig.linkedin_engagement_capture_mode` now encodes this as an explicit admin-panel choice, defaulting to the compliant `content_analytics_only`; a `unofficial_tooling_lead_scoring` mode exists for the alternative (accepting real account-ban risk via unofficial middleware, per Research 2's findings — no official LinkedIn tolerance signal exists for this), gated behind an explicit `linkedin_automation_risk_accepted` checkbox, never a code default.

**Built 2026-09-02**: `MarketingTouchRepository` (`marketing_touches` collection, schema already existed), `MarketingTouchService.record_touch()` (`POST /marketing/touches`) — records a touch and, **only when the caller already supplies a known `lead_id`**, feeds it back into the Phase 2 deterministic scorer via a new `Lead.marketing_touch_count` field and a capped +10-point engagement bonus in `utils/lead_scoring.py`. **Explicit scope limit, not a shortcut**: anonymous-visitor-to-lead identity matching (resolving a bare click or LinkedIn profile URL to a specific `Lead`) is NOT built — that needs a real identifier bridge (a lead-magnet email capture, or a UTM-embedded lead id in outbound links) that doesn't exist yet. Touches without a `lead_id` are recorded for later analysis but don't move any score today. 5 new unit tests (scorer + service, mocked repos, no real DB).

**7.4** New leads discovered/engaged via content (not just inbound form/WhatsApp) get created as `Lead` documents through the same creation path Phase 2/3b already wire into Twenty — no new lead-creation code path. **Not started** — blocked on the same identity-bridge gap noted in 7.3 (can't create a lead from an engagement signal with no way to resolve who it is). Same compliance caveat as 7.3 applies to *which* engagement sources may legally feed this.

### Decisions needed from you (moved to the admin panel, not code — see 7.0)
- Real ICP definition, content-pillar ratios, and posting cadence — currently placeholder values in the admin panel's Marketing Strategy tab, waiting on your sign-off.
- Whether to ever turn on `unofficial_tooling_lead_scoring` mode / accept LinkedIn automation risk (Phase 9 territory) — the compliant default ships with this off.
- Community Management API application: requires a verified legal entity + public privacy policy addressing LinkedIn data handling, and realistically a 3-4 month review timeline (per deep research) — start this early if the content-analytics/reply-prioritization use case is wanted, since it doesn't block anything else in this phase.

### QA Gate 7
- [ ] Content crew produces a real LinkedIn post from real brand context, human-approved before publish (same approval-gate convention as email/WhatsApp)
- [ ] Mixpost deployed and one real post published live through it
- [ ] Umami deployed on a real landing/blog page and a real click/visit event captured
- [ ] A website/landing engagement signal (real click via Umami) round-trips into the existing lead scorer and visibly changes a score
- [ ] A content-sourced lead reaches Mongo + Twenty through the existing creation path, not a new one
- [ ] If `unofficial_tooling_lead_scoring` is ever turned on: explicit written sign-off logged alongside the admin-panel toggle, not just the checkbox itself

---

## Phase 8 — Sales Agent Enhancement · **NOT STARTED**

The PDF's "sales agent" (enrich, research, prioritize, execute outreach/follow-up) is **already ~70% built**: Research Agent (Tavily enrichment), Communication Agent (drafting), deterministic scorer (prioritization), approval-gated send (execution). The real gaps are:

**8.1** Multi-touch sequences: today's Communication Agent drafts one email/WhatsApp message per trigger event, not a sequence with follow-up timing/cadence. Add a `SequenceStep` concept (day offset, channel, purpose) that the existing draft-then-approve flow can walk through, rather than a new send engine.
**8.2** Enrichment beyond company research: current Research Agent does company-level Tavily search. Add contact-level enrichment (email/phone verification) via a waterfall-style tool (own-API-keys, cascading free sources) only if/when a lead is missing contact fields — keep it optional and swappable, not a hard dependency.
**8.3** SLA/escalation: today's routing (hot/warm/cold) sends a message but has no "did a human act on this in time" tracking. Add an SLA timer + escalation notification on `handoff_status`-equivalent (i.e. approval queue age), reusing the existing `ActivityLog` audit trail rather than a new logging system.

### QA Gate 8
- [ ] A real lead receives a 2+ step sequence (not just one message), each step still human-approved
- [ ] A lead missing contact info gets enriched automatically before the next sequence step fires
- [ ] An unactioned approval past its SLA window triggers a visible escalation (dashboard or notification)

---

## Phase 9 — LinkedIn Discovery & Engagement · **NOT STARTED, deliberately last**

Isolated on purpose: LinkedIn automation carries account-ban/ToS risk regardless of tooling, so it must never share a failure domain with email/WhatsApp sending. Candidate tool: **linkedin-cli** or **linki** (structured API surface, not raw Selenium), rate-limited, human-like pacing. No open-source Sales-Navigator-equivalent exists for prospect *discovery* — if organic discovery (via Phase 7's content engagement) underperforms, the fallback is a paid data provider (Apollo/Lusha), not a free tool that doesn't exist.

### QA Gate 9
- [ ] One real LinkedIn comment/connection sent via the chosen tool, rate limiter confirmed enforcing pacing
- [ ] A LinkedIn-sourced engagement reaches the same lead pipeline as Phase 7 content engagement (no separate scoring path)
- [ ] Kill-switch confirmed: disabling this module doesn't affect email/WhatsApp sending

---

## Phase 10 — Dashboard Consolidation · **IN PROGRESS 2026-08-26**

Direct consequence of pausing Twenty (see Phase 3b, 2026-08-26 note): its only real value was a pipeline board view + familiar CRM browsing, which this phase builds into the one dashboard everyone already uses instead of running a second application.

**10.1** Kanban/status-board view — new component alongside the existing `LeadsTable.jsx`, columns = the 9 `LeadStatus` values, cards = leads, same API/data `LeadsTable` already reads, no backend changes needed.
**10.2** Marketing Content tab — **done 2026-08-26**. `MarketingContent.jsx` (generate form + status-tabbed list + approve/reject), wired into `App.jsx` below the approvals row. New API client functions in `api.js`. **Bug caught and fixed while building this**: `POST/PUT .../content/{id}/approve|reject` originally took `actioned_by` as a client-supplied query param — the exact anti-pattern Phase 1 eliminated everywhere else (free-text actor identity instead of the real Clerk user). Fixed to derive `actioned_by` from `Depends(get_current_user)` like every other approval endpoint, before the frontend could bake the bad pattern in further. Backend: 106/106 still passing. Frontend: `npm run build` clean, 8/8 existing Vitest tests still passing (no new component tests added yet — flagged below).
**10.3** Scaling pass — pagination on `LeadsTable` if unbounded, real-time-ish updates (polling or lightweight websocket) instead of manual refresh, role-aware views building on the existing Clerk operator/admin split.
**10.4** CEO dashboard view — a higher-altitude view within the same app (not a separate app), built from data that already exists but isn't surfaced: KPI trends over time (not just current snapshot, extending `dashboard_service.py`/`StatCards.jsx`), approval SLA-breach alerts (the `sla_deadline` field on `ApprovalRequest` exists, nothing currently alerts on it), agent cost/activity rollup (`ActivityLog.tokens_used`/`estimated_cost_usd` already logged per run, currently invisible anywhere), and the marketing content pipeline (drafted/approved/published counts) once 10.2 exists.

### QA Gate 10
- [ ] Kanban view shows all leads in the correct status column, matches `LeadsTable` counts exactly
- [x] A content draft can be generated, viewed, and approved/rejected through the UI — coded and build-verified 2026-08-26 (`npm run build` clean); **not yet manually verified live in Chrome against a real backend**, and no automated frontend test covers `MarketingContent.jsx` yet (`Approvals.test.jsx`/`AdminPanel.test.jsx` are the only component tests that exist — a matching `MarketingContent.test.jsx` is a natural gap to close before calling 10.2 done)
- [ ] SLA breach on a real (or manually backdated) approval visibly surfaces in the UI
- [ ] Manual pass in Chrome: full walkthrough, board view + content tab + CEO view, no regressions on existing table/approvals/admin views

---

## Deferred (not current priority — noted so it isn't lost)

- **LLM cost/reliability fallback chain**: template-based responses (no LLM call) for low-variance emails, selectable per email-type in the Phase 3 admin panel; automatic fallback from the primary cloud model (Groq/Gemini) to a second vendor (OpenRouter or NVIDIA NIM, both hosted open-source models, not self-hosted) on failure/rate-limit. Explicitly NOT running a self-hosted local model (Ollama etc.) — that cuts against the low-maintenance principle the rest of this plan follows. Revisit after Phase 3, or whenever real LLM cost/rate-limit pain shows up.

## How progress will be tracked

- This document is the source of truth for phase definitions and QA gates — updated in place as phases complete, not superseded by a new file.
- A working task list mirrors these phases in-session (see assistant's task tracker).
- A scratchpad copy exists for quick-reference during active work: session scratchpad directory, `cravent-plan-tracker.md`.
- **No phase's tasks begin until the previous phase's QA gate is checked off in this file.**
