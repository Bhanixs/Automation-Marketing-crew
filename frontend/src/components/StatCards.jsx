import React from "react";

function formatResponseTime(seconds) {
  if (seconds == null) return "—";
  if (seconds < 60) return `${Math.round(seconds)}s`;
  return `${(seconds / 60).toFixed(1)}m`;
}

export default function StatCards({ stats }) {
  if (!stats) return null;
  const avgResponseSeconds = stats.leads.avg_response_time_seconds;
  const cards = [
    ["Total Leads", stats.leads.total, "bg-slate-900"],
    ["Proposals", stats.proposals.total, "bg-violet-600"],
    ["Pending Approvals", stats.approvals.pending, "bg-amber-600"],
    ["Approved", stats.approvals.by_status?.approved || 0, "bg-emerald-600"],
    ["Rejected", stats.approvals.by_status?.rejected || 0, "bg-red-600"],
    ["Disqualified", stats.leads.by_status?.disqualified || 0, "bg-slate-500"],
    [
      "Avg Response Time",
      formatResponseTime(avgResponseSeconds),
      avgResponseSeconds != null && avgResponseSeconds > 90 ? "bg-red-600" : "bg-emerald-700",
    ],
  ];
  return (
    <section className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
      {cards.map(([label, value, color]) => (
        <div key={label} className={`${color} text-white rounded-xl shadow p-4`}>
          <div className="text-3xl font-bold">{value}</div>
          <div className="text-xs opacity-80 mt-1">{label}</div>
        </div>
      ))}
    </section>
  );
}
