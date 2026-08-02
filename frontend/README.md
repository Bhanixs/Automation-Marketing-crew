# Cravent AI — CEO Dashboard (React)

A Vite + React dashboard for the Cravent AI backend. Shows leads, lead progress,
the CEO approval queue, and a per-lead view of every agent's output.

## Prerequisites
- Node.js 18+ (`node -v` to check)
- The FastAPI backend running on http://localhost:8000

## Setup

```powershell
cd frontend
npm install
Copy-Item .env.example .env   # optional; default points at localhost:8000
npm run dev
```

Vite opens http://localhost:5173 automatically.

## Configuration
- `VITE_API_BASE` (in `.env`) — backend API base. Default
  `http://localhost:8000/api/v1`. Set this to your deployed backend URL in prod.

## Features
- **Stat cards** — total leads, proposals, pending approvals, approved, rejected,
  disqualified.
- **Lead Progress** — a bar per lead status with counts and percentages.
- **Pending Approvals** — approve / reject (with reason) directly; cascades to the
  proposal/email and the lead status.
- **Leads table** — main details of every lead (company, contact, email, phone,
  revenue, growth challenge, vertical, priority, status, created) with search +
  status filter.
- **Lead drawer** — click any lead to see all four agents' output in order
  (Qualification → Research → Proposal → Communication) plus the audit timeline,
  and trigger agents manually.
- **New-lead notifications** — polls every 10s; new leads raise a toast + 🔔 badge.

## Structure
```
src/
├── api.js                  # backend API client
├── ui.jsx                  # shared Badge / Card / formatters
├── App.jsx                 # state, polling, handlers
└── components/
    ├── StatCards.jsx
    ├── LeadProgress.jsx
    ├── Approvals.jsx
    ├── LeadsTable.jsx       # all leads + main details
    └── LeadDrawer.jsx       # per-lead, per-agent detail
```

## Notes
- Tailwind is loaded via CDN (in `index.html`) to keep the Phase-1 build simple.
  For production, install Tailwind as a dev dependency and purge unused classes.
- This consumes the backend's `/dashboard/*`, `/approvals/*`, and `/leads/*`
  endpoints — no backend changes needed.
