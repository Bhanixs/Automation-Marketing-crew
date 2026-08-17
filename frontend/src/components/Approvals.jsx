import React, { useState } from "react";
import { Badge } from "../ui.jsx";

const TABS = [
  { key: "proposal", label: "Proposals" },
  { key: "communication_draft", label: "Emails" },
  { key: "whatsapp_draft", label: "WhatsApp" },
];

export default function Approvals({ approvals, onApprove, onReject }) {
  const [tab, setTab] = useState("proposal");

  const counts = {
    proposal: approvals.filter((a) => a.reference_type === "proposal").length,
    communication_draft: approvals.filter((a) => a.reference_type === "communication_draft").length,
    whatsapp_draft: approvals.filter((a) => a.reference_type === "whatsapp_draft").length,
  };
  const visible = approvals.filter((a) => a.reference_type === tab);

  return (
    <section className="bg-white rounded-xl shadow p-5">
      <h2 className="font-semibold mb-3">Pending Approvals</h2>

      {/* Tabs */}
      <div className="flex gap-1 mb-4 bg-slate-100 rounded-lg p-1">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`flex-1 text-sm py-1.5 rounded-md transition ${
              tab === t.key ? "bg-white shadow font-medium" : "text-slate-500"
            }`}
          >
            {t.label}
            <span className="ml-1 text-xs bg-amber-100 text-amber-700 px-1.5 rounded-full">
              {counts[t.key]}
            </span>
          </button>
        ))}
      </div>

      <div className="space-y-3 max-h-80 overflow-y-auto">
        {visible.length === 0 && (
          <p className="text-sm text-slate-400">
            No pending {tab === "proposal" ? "proposals" : tab === "communication_draft" ? "emails" : "WhatsApp messages"} 🎉
          </p>
        )}
        {visible.map((a) => (
          <div key={a.id} className="border rounded-lg p-3">
            <div className="flex justify-between items-start">
              <div>
                <div className="text-sm font-medium">{a.company_name}</div>
                <div className="text-xs text-slate-500">SLA {a.sla_hours}h · {a.vertical}</div>
              </div>
              <Badge value={a.status} />
            </div>
            <p className="text-xs text-slate-600 mt-1">{a.summary}</p>
            <div className="flex gap-2 mt-2">
              <button
                onClick={() => onApprove(a.id)}
                className="text-xs bg-emerald-600 text-white px-2 py-1 rounded"
              >
                Approve
              </button>
              <button
                onClick={() => onReject(a.id)}
                className="text-xs bg-red-600 text-white px-2 py-1 rounded"
              >
                Reject
              </button>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
