import React from "react";
import { downloadFile, leadPdfUrl } from "../api.js";
import { Badge, Card, fmtDate, fmtMoney } from "../ui.jsx";

const ALL_STATUSES = [
  "new", "contacted", "in_discussion", "proposal_sent", "negotiation",
  "closed_won", "closed_lost", "on_hold", "nurture", "disqualified",
];

export default function LeadDrawer({ detail, loading, onClose, onAct, onSubmitProposal, onSubmitCommunication, onUpdateStatus, busy }) {
  if (!detail && !loading) return null;
  const lead = detail?.lead;
  const q = lead?.qualification;
  const research = detail?.research_reports?.[0];
  const proposal = detail?.proposals?.[0];
  const comm = detail?.communications?.[0];
  const activity = detail?.activity || [];

  return (
    <div className="fixed inset-0 z-40">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="absolute right-0 top-0 h-full w-full max-w-2xl bg-slate-50 shadow-xl overflow-y-auto">
        <div className="sticky top-0 bg-slate-900 text-white px-5 py-3 flex items-center justify-between">
          <h3 className="font-semibold">
            {loading ? "Loading…" : lead?.business_info.company_name}
          </h3>
          <div className="flex items-center gap-3">
            {lead && (
              <button
                onClick={() => downloadFile(leadPdfUrl(lead.id), `${lead.business_info.company_name}.pdf`)}
                className="text-xs bg-white/15 hover:bg-white/25 px-2 py-1 rounded"
                title="Download this lead's full report as PDF"
              >
                ⬇ PDF
              </button>
            )}
            <button onClick={onClose} className="text-slate-300 hover:text-white">✕</button>
          </div>
        </div>

        {loading || !lead ? (
          <p className="p-5 text-slate-400">Loading…</p>
        ) : (
          <div className="p-5 space-y-4">
            {/* Actions */}
            <Card title="Actions">
              <div className="flex flex-wrap gap-2">
                <button disabled={busy} onClick={() => onAct("research")} className="text-xs bg-blue-600 text-white px-2 py-1 rounded disabled:opacity-50">Run Research</button>
                <button disabled={busy} onClick={() => onAct("proposal")} className="text-xs bg-violet-600 text-white px-2 py-1 rounded disabled:opacity-50">Generate Proposal</button>
                <button disabled={busy} onClick={() => onAct("communication")} className="text-xs bg-teal-600 text-white px-2 py-1 rounded disabled:opacity-50">Draft Email</button>
                {proposal && <button disabled={busy} onClick={() => onSubmitProposal(proposal.id)} className="text-xs bg-amber-600 text-white px-2 py-1 rounded disabled:opacity-50">Submit Proposal</button>}
                {comm && <button disabled={busy} onClick={() => onSubmitCommunication(comm.id)} className="text-xs bg-amber-600 text-white px-2 py-1 rounded disabled:opacity-50">Submit Email</button>}
              </div>
              <p className="text-[11px] text-slate-400 mt-1">Agent calls take ~10–30s on the free tier.</p>
            </Card>

            {/* Lead */}
            <Card title="Lead">
              <p className="text-sm">{lead.contact_info.full_name} · {lead.contact_info.email || ""} · {lead.contact_info.phone || ""}</p>
              <p className="text-xs text-slate-500 mt-1">{lead.business_info.description}</p>
              <p className="text-xs text-slate-500 mt-1">Revenue: {lead.business_info.annual_revenue || "—"} · Challenge: {lead.interest?.growth_challenge || "—"}</p>
              <div className="mt-2 flex gap-2 items-center flex-wrap">
                <Badge value={lead.status} /><Badge value={lead.priority} /><Badge value={lead.assigned_vertical} />
                <select
                  disabled={busy}
                  value=""
                  onChange={(e) => { if (e.target.value) onUpdateStatus(e.target.value); e.target.value = ""; }}
                  className="text-xs border rounded px-1 py-0.5 text-slate-600 disabled:opacity-50"
                  title="Move this lead to a different status"
                >
                  <option value="">Move to…</option>
                  {ALL_STATUSES.filter((s) => s !== lead.status).map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
            </Card>

            {/* 1 Qualification */}
            <Card title="1 · Qualification (Lead Intelligence Agent)">
              {q ? (
                <>
                  <div className="flex flex-wrap gap-2 mb-2">
                    <Badge value={q.is_qualified ? "approved" : "rejected"} />
                    <Badge value={q.priority} />
                    <Badge value={q.recommended_vertical} />
                    <span className="text-xs bg-slate-100 px-2 py-0.5 rounded-full">ICP {q.icp_match_score}</span>
                    <span className="text-xs bg-slate-100 px-2 py-0.5 rounded-full">conf {q.confidence_score}</span>
                  </div>
                  <p className="text-xs text-slate-600">{q.qualification_notes}</p>
                </>
              ) : <p className="text-xs text-slate-400">Not yet qualified</p>}
            </Card>

            {/* 2 Research */}
            <Card title="2 · Research (Research Agent)">
              {research ? (
                <>
                  <p className="text-sm">{research.executive_summary}</p>
                  <p className="text-xs text-slate-500 mt-2">Confidence: {research.confidence_score}</p>
                  <details className="mt-2">
                    <summary className="text-xs text-blue-600 cursor-pointer">
                      Competitors ({research.competitors.length}) · Sources ({research.sources.length})
                    </summary>
                    <ul className="text-xs list-disc ml-4 mt-1">
                      {research.competitors.map((c, i) => <li key={i}>{c.name}</li>)}
                    </ul>
                    <ul className="text-xs list-disc ml-4 mt-1 text-blue-600">
                      {research.sources.map((s, i) => <li key={i}><a href={s.url} target="_blank" rel="noreferrer">{s.url}</a></li>)}
                    </ul>
                  </details>
                </>
              ) : <p className="text-xs text-slate-400">No research yet</p>}
            </Card>

            {/* 3 Proposal */}
            <Card title="3 · Proposal (Proposal Agent)">
              {proposal ? (
                <>
                  <div className="flex justify-between items-center mb-1">
                    <span className="font-medium text-sm">{proposal.proposal_number}</span>
                    <Badge value={proposal.status} />
                  </div>
                  <p className="text-sm">{proposal.pricing_package.package_name} — {fmtMoney(proposal.pricing_package.price_inr_incl_gst)} incl GST</p>
                  <p className="text-xs text-slate-500">Timeline: {proposal.delivery_timeline} · clauses: {proposal.mandatory_clauses_included ? "✓" : "✗"}</p>
                  <details className="mt-2">
                    <summary className="text-xs text-blue-600 cursor-pointer">View sections</summary>
                    <div className="text-xs space-y-1 mt-1">
                      {Object.values(proposal.sections).map((s, i) => (
                        <div key={i}><b>{s.section_title}:</b> {s.content}</div>
                      ))}
                    </div>
                  </details>
                </>
              ) : <p className="text-xs text-slate-400">No proposal yet</p>}
            </Card>

            {/* 4 Communication */}
            <Card title="4 · Communication (Communication Agent)">
              {comm ? (
                <>
                  <div className="flex justify-between items-center mb-1">
                    <span className="font-medium text-sm">{comm.subject_line}</span>
                    <Badge value={comm.status} />
                  </div>
                  <p className="text-xs text-slate-500">{comm.greeting}</p>
                  <div className="text-xs mt-1 space-y-1">
                    {comm.body_sections.map((b, i) => <p key={i}>{b.content}</p>)}
                  </div>
                  <p className="text-xs mt-1 font-medium">{comm.call_to_action}</p>
                </>
              ) : <p className="text-xs text-slate-400">No email draft yet</p>}
            </Card>

            {/* Activity */}
            <Card title="Activity / Audit Trail">
              {activity.length ? (
                <ol className="text-xs space-y-1">
                  {activity.map((a) => (
                    <li key={a.id} className="flex gap-2">
                      <span className="text-slate-400 whitespace-nowrap">{fmtDate(a.timestamp)}</span>
                      <span><Badge value={a.event_type} /> {a.output_summary}</span>
                    </li>
                  ))}
                </ol>
              ) : <p className="text-xs text-slate-400">No activity</p>}
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
