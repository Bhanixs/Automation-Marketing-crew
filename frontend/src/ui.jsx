// Small shared presentational helpers.
import React from "react";

const STATUS_COLORS = {
  new: "bg-blue-100 text-blue-700",
  contacted: "bg-cyan-100 text-cyan-700",
  in_discussion: "bg-indigo-100 text-indigo-700",
  proposal_sent: "bg-violet-100 text-violet-700",
  negotiation: "bg-fuchsia-100 text-fuchsia-700",
  closed_won: "bg-emerald-100 text-emerald-700",
  closed_lost: "bg-red-100 text-red-700",
  on_hold: "bg-amber-100 text-amber-700",
  nurture: "bg-teal-100 text-teal-700",
  disqualified: "bg-slate-200 text-slate-600",
  pending: "bg-amber-100 text-amber-700",
  pending_approval: "bg-amber-100 text-amber-700",
  approved: "bg-emerald-100 text-emerald-700",
  rejected: "bg-red-100 text-red-700",
  draft: "bg-slate-100 text-slate-600",
  high: "bg-red-100 text-red-700",
  medium: "bg-amber-100 text-amber-700",
  low: "bg-slate-100 text-slate-600",
};

export function Badge({ value }) {
  const cls = STATUS_COLORS[value] || "bg-slate-100 text-slate-600";
  return (
    <span className={`text-xs px-2 py-0.5 rounded-full whitespace-nowrap ${cls}`}>
      {value ?? "—"}
    </span>
  );
}

export function Card({ title, children }) {
  return (
    <div className="bg-white rounded-xl shadow p-4">
      <h4 className="font-semibold mb-2">{title}</h4>
      {children}
    </div>
  );
}

export const fmtDate = (s) => (s ? new Date(s).toLocaleString() : "—");
export const fmtMoney = (n) =>
  n == null ? "—" : "Rs." + Number(n).toLocaleString("en-IN");
