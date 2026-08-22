# AI Automation Agency — Multi-Vertical Roadmap

Status: **Draft for approval**. This is the CTO-level plan sitting above `IMPLEMENTATION_PLAN.md` (which stays scoped to the Sales vertical / Cravent only). This document decides how Sales, Marketing, Branding, Operations, and Tech-audit fit together as one agency platform, in what order they get built, and what shared infrastructure gets built once instead of five times.

---

## 0. Operating principles (agency-wide, not just Cravent)

These carry forward from Cravent because they were the right calls there and nothing about the agency's model changes them:

1. **Augmentation, not headcount replacement.** Every vertical exists so one founder + interns can run what would normally need a much bigger team. AI drafts, a human approves anything that leaves the building (a send, a post, a signed contract) — this is non-negotiable and applies to every future vertical, not just sales.
2. **One stack, not one-stack-per-vertical.** The team is lean; every new tool is a new thing someone has to patch, monitor, and remember exists. Default to extending the existing FastAPI + MongoDB + CrewAI/LiteLLM + Railway/Vercel stack with a new module, not standing up a new framework per vertical. A new tool only gets adopted when it replaces something genuinely hard to rebuild (see Marketing vertical below for the one exception).
3. **No self-hosted LLMs.** Already decided and logged in the Cravent plan's Deferred section — maintenance cost exceeds the benefit at this scale. Stays true agency-wide.
4. **Twenty CRM is the one shared system of record.** Already deployed, already synced from Cravent. Every vertical that touches a lead/client/deal writes into the same Twenty instance rather than each vertical inventing its own client database. This is what lets one dashboard eventually show "this client's whole relationship," not five disconnected silos.
5. **Shared infra gets built once, in the existing backend, and reused:** Clerk auth, the approval-gate + audit-log pattern (`ApprovalService`, `ActivityLog`), the admin config-panel pattern, the LiteLLM provider abstraction, the dashboard shell/KPI pattern. Every vertical plugs into these instead of re-solving auth or "how do I show a human something to approve" from scratch.
6. **Everything ships in phases with a written QA gate**, same discipline as `IMPLEMENTATION_PLAN.md`. A vertical is not "done" because code exists — it's done when a human has run a real case through it live and signed off.
7. **Internal tooling first, not a resold product — but built modular enough to not need a rewrite if that changes.** Confirmed 2026-08-21: this system is being built to run Cravent's own operations, not designed for external multi-tenant customers today. Practical effect: each vertical's automation logic (agents, scoring, drafting) stays cleanly separated from the specific CRM/ERP it happens to write to (Twenty) — so if resale is ever pursued later, the automation layer (the actual IP) can be pointed at a different backend without a rewrite. No multi-tenancy, per-client config, or white-label work is done now; it's a possible future extension, not a current requirement.

---

## 1. Vertical priority order

Per your original framing (branding, marketing, sales, operations — with light technology/website-audit work as lowest priority):

| Order | Vertical | Status |
|---|---|---|
| 1 | **Sales** (Cravent) | Code-complete; tail work only (live WhatsApp credentials + Phase 6.3 sign-off) — see `IMPLEMENTATION_PLAN.md` |
| 2 | **Marketing** | Next build — this document's Phase M |
| 3 | **Branding / PR** | After Marketing ships and is running unattended |
| 4 | **Operations** | After Branding |
| 5 | **Technology / website audit** | Deferred indefinitely — explicitly lowest priority, revisit only once 1–4 run with minimal supervision |

Sequencing reason: Marketing and Branding share almost all their infrastructure (content generation, brand-voice RAG, publishing/monitoring loop), so building Marketing first makes Branding mostly configuration, not a new build. Operations is the odd one out — it's not content-generation shaped, it's workflow-automation shaped — so it comes after, once the team has bandwidth to build a different kind of system.

---

## 2. Sales vertical (Cravent) — no change here

Tracked entirely in `IMPLEMENTATION_PLAN.md`. Current state: code-complete through Phase 5, WhatsApp integration built but not live-verified (blocked on Meta credentials, deliberately parked), Phase 6.3 sign-off open. Nothing in this roadmap changes that plan — this section exists only to record that Sales is vertical #1 and its infra (auth, approval pattern, Twenty sync, dashboard) is the foundation everything below reuses.

---

## 3. Marketing vertical — the next build

### 3.1 Scope defaults (proposed, needs your confirm/override before Phase M0 starts)

- **Whose content first: Cravent's own marketing.** Dogfooding the agency's own LinkedIn/Instagram before this becomes a client-facing service avoids taking on multi-tenant complexity (separate brand voices, separate approval queues per client) on day one. Multi-client support is a real extension later, not a rewrite, if the shared-infra decisions below hold.
- **Platforms first: LinkedIn + Instagram.** Matches your stated focus areas; X/Facebook/others added later by extending the same Postiz integration, not new code.
- **Approval gate: same draft → approve → publish pattern as Cravent, no exceptions.** A generated post sits in the same kind of approval queue email/WhatsApp drafts already use — reusing `ApprovalService`, not inventing a second approval system.

### 3.2 Architecture — where this deliberately deviates from the reference docs, and why

The two docs you shared (Postiz/n8n/Dify/Qdrant stack, LinkedIn tooling survey) are good catalogs but assume a team that wants to run 5+ self-hosted platforms. That's the wrong shape for one founder + interns. CTO calls, with reasoning:

| Component | Reference docs suggest | Decision | Why |
|---|---|---|---|
| Orchestration | n8n (visual workflows) | **Skip. Use the existing FastAPI backend + Railway cron**, same as everywhere else in this codebase | n8n is a second orchestration paradigm (visual, its own DB, its own auth, its own upgrade cadence) duplicating what CrewAI + Python already does. One more system to patch and remember for near-zero benefit at this team size. |
| RAG / brand-voice content generation | Dify (separate LLMOps platform) | **Skip. Do RAG directly in the existing CrewAI crew** (LangChain/CrewAI native retrieval against a vector DB) | Dify is a whole extra admin surface (its own UI, users, deploy, backups) to do something ~200 lines of Python + a vector DB call already does inside the stack you're running. |
| Vector DB | Qdrant / Milvus / Chroma | **Qdrant**, new Railway service | Genuinely needed (brand-voice retrieval has no equivalent in the current stack) and Qdrant is the lightest-ops option of the three with solid LangChain/CrewAI support. |
| Multi-platform publishing (LinkedIn/IG/X OAuth, rate limits, per-platform payload shape) | Postiz / TryPost / BrightBean | **Postiz**, self-hosted on Railway, called via its MCP server | This is the one place a reference-doc tool earns its keep — reimplementing OAuth + rate-limit handling + payload quirks for 2–3 platforms is real, tedious, security-sensitive work Postiz has already solved and keeps solving as platforms change their APIs. Not worth rebuilding. |
| Scheduling | n8n cron nodes | **Railway cron / APScheduler**, same pattern as any other backend job | Consistent with "no new orchestration system." |
| Content agents | LangChain + CrewAI (Researcher/Writer/Editor) | **CrewAI**, new `marketing` module in the existing repo, mirrors Cravent's 4-agent pattern | Already the established, working pattern — Researcher (Tavily, already integrated) → Writer (RAG against Qdrant) → Editor (readability/plagiarism, plain Python libs, no new service) → approval queue. |

Net effect: **one new self-hosted service (Postiz) and one new database (Qdrant)** get added to the agency's infrastructure — not five. Everything else extends what's already running.

### 3.3 Phased plan

**Phase M0 — Access & decisions**
- Deploy Postiz on Railway (self-hosted, Docker — same pattern as the Twenty deployment)
- Deploy Qdrant on Railway
- Platform API access: LinkedIn (Marketing API / Postiz's OAuth flow), Instagram (via Meta, reuse the App/Business Portfolio work already done for WhatsApp where possible)
- Brand-voice source material: you provide past posts, brand guidelines, tone examples to seed the Qdrant corpus

**Phase M1 — Postiz deployment + manual proof**
- Get Postiz live, connect LinkedIn + Instagram accounts, publish one real post manually through Postiz's own UI (not agents yet) — proves the "muscle" works before wiring agents to it

**Phase M2 — Brand-voice RAG + content drafting**
- Ingest brand corpus into Qdrant
- Build the Researcher → Writer → Editor CrewAI crew, draft-only (no publish), quality-reviewed by hand

**Phase M3 — Approval gate + scheduled publish**
- Wire drafts into the existing approval queue (new reference type, same pattern as `whatsapp_draft`)
- On approval, publish via Postiz's MCP/API, on the schedule Railway cron drives

**Phase M4 — Live UAT + sign-off**
- Real posts, live, spot-checked for brand alignment — same rigor as Cravent's Phase 6.3

### 3.4 Open decisions needed from you before Phase M0 starts

1. Confirm Cravent-first (not client-facing yet) and LinkedIn+Instagram-first — or override.
2. Who provides the brand corpus (past posts, tone/style guide) for the RAG seed, and roughly how much exists today?
3. Any existing LinkedIn/Instagram business accounts to connect, or do these need to be created (same lead-time consideration as the WhatsApp Business verification — worth starting early if so)?

---

## 4. Branding / PR vertical — sketch (after Marketing)

Reuses Marketing's brand-voice Qdrant corpus and CrewAI pattern almost entirely. New pieces: a monitoring agent (news/Reddit scan via RSS/API, local sentiment classification — no new paid service needed) producing a weekly digest, and a "crisis detection" alert path (reuse the approval/notification pattern, routed to you directly rather than a routine queue). Not detailed further until Marketing ships — most of this vertical's plan will fall out of decisions already made there.

## 5. Operations vertical — sketch (after Branding)

Different shape from the two above: not content generation, it's workflow automation triggered by Twenty CRM stage changes (which the backend already pushes to). When a deal hits `closed_won` in Twenty, trigger: contract generation (reuse the existing PDF pattern from Cravent's proposals), welcome sequence (reuse email/WhatsApp draft + approval pattern), project/task setup. This is the vertical most likely to need close scoping with you on what "operations" concretely means for your client engagements before a plan is worth writing.

## 6. Technology / website-audit vertical — deferred

Explicitly lowest priority per your original framing. No plan until verticals 1–4 are running with minimal day-to-day supervision.

---

## 7. Cross-vertical systems: CRM, ERP, and the Business Dashboard

The reference docs you shared spend real space comparing full CRM/ERP platforms (Relaticle, Odoo, SuiteCRM) and BI dashboards. Explicit decision on each, so it isn't left ambiguous while building the verticals above:

### CRM — decided, no new work
**Twenty**, already self-hosted on Railway, already the system of record. Not revisited. Rule going forward: **anything client/deal-shaped writes to Twenty; anything content/asset-shaped does not.**
- Sales (Cravent) → already syncs leads/deals. Unchanged.
- Operations → deal `closed_won` in Twenty is the trigger for onboarding automation (§5) — Operations is built *on top of* Twenty webhooks, not a separate client list.
- Marketing / Branding → posts, drafts, and brand-monitoring digests are **not** CRM records. They only touch Twenty if/when Marketing becomes client-facing (§3.1 default is Cravent's own content first) — at that point a campaign links to the relevant Twenty Company, nothing more.
No second CRM (Relaticle/SuiteCRM/HubSpot/etc.) gets evaluated or adopted. That question is closed.

### ERP — explicitly not adopted, deferred
Odoo (or any full ERP: accounting, HR, inventory, invoicing-as-a-module) is **not** part of this build. Reasoning: an ERP is a multi-week configuration project and an ongoing maintenance surface (upgrades, module config, user training) sized for a company with actual accounting/HR/inventory complexity. A 1-founder+interns agency doesn't have that complexity yet — adopting Odoo now would be solving a problem you don't have at the cost of one you do (limited time).
- **Invoicing/proposals**: already solved for Sales via the existing `fpdf2` PDF generation in Cravent — extend that pattern (not Odoo) if Marketing/Operations ever need a billable-deliverable document.
- **Accounting/bookkeeping**: out of scope for this engineering roadmap entirely — that's a finance-tool decision (e.g. a lightweight SaaS like Zoho Books/QuickBooks, or your accountant's existing process), not something this system should own.
- **HR/payroll**: not relevant at current team size (founder + interns); revisit only if the team grows enough that this becomes real pain — same "revisit when it actually hurts" pattern as the deferred LLM fallback chain in `IMPLEMENTATION_PLAN.md`.
This is a deliberate scope cut, not an oversight — flagging it so it doesn't silently get re-proposed later by another reference doc.

### Business Dashboard — extend what exists, don't adopt a BI tool
No Power BI / Tableau / Metabase / new BI platform. The Cravent dashboard already has the right shape for this (`DashboardService`, real Mongo aggregations, KPI cards) — it becomes the **agency-wide dashboard** by extending it, not replacing it:
- Each vertical's backend module exposes its own stats the same way `DashboardService._avg_response_time_seconds()` does today (a small aggregation method, not a new service).
- The frontend gets new KPI cards/sections per vertical (Sales KPIs already exist; Marketing adds post-approval-queue depth, engagement stats pulled back from Postiz; Branding adds sentiment/mentions; Operations adds onboarding-pipeline status) — same `StatCards.jsx` pattern already used for the response-time card.
- One login, one dashboard, sectioned by vertical — not five separate admin UIs. This is the actual "single screen for business data" outcome the reference doc describes, achieved by extension instead of introducing a new tool.

---

## How this doc relates to `IMPLEMENTATION_PLAN.md`

This roadmap sequences and architects across verticals; `IMPLEMENTATION_PLAN.md` (and a future `MARKETING_IMPLEMENTATION_PLAN.md`, etc.) carries the phase-by-phase, QA-gated execution detail for each vertical, same rigor as Cravent's plan. This doc gets updated when priorities or shared-infra decisions change; it does not track day-to-day task status.
