import React from "react";

const ORDER = [
  "new", "contacted", "in_discussion", "proposal_sent", "negotiation",
  "closed_won", "closed_lost", "on_hold", "nurture", "disqualified",
];

export default function LeadProgress({ stats }) {
  const byStatus = stats?.leads?.by_status || {};
  const total = stats?.leads?.total || 1;
  return (
    <section className="bg-white rounded-xl shadow p-5 lg:col-span-2">
      <h2 className="font-semibold mb-4">Lead Progress</h2>
      <div className="space-y-3">
        {ORDER.map((st) => {
          const n = byStatus[st] || 0;
          const pct = Math.round((n / total) * 100);
          return (
            <div key={st}>
              <div className="flex justify-between text-xs mb-1">
                <span>{st}</span>
                <span>{n} ({pct}%)</span>
              </div>
              <div className="w-full bg-slate-100 rounded-full h-2">
                <div className="h-2 rounded-full bg-slate-800" style={{ width: `${pct}%` }} />
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
