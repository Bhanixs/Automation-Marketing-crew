import React, { useRef } from "react";
import { downloadFile, leadsExportUrl, leadPdfUrl } from "../api.js";
import { Badge, fmtDate } from "../ui.jsx";

const STATUSES = [
  "new", "contacted", "in_discussion", "proposal_sent", "negotiation",
  "closed_won", "closed_lost", "on_hold", "nurture", "disqualified",
];

const SOURCES = [
  "website_form", "linkedin", "whatsapp", "instagram", "email",
  "referral", "google_ads", "meta_ads", "social_media", "manual",
];

export default function LeadsTable({ leads, statusFilter, onFilter, sourceFilter, onSourceFilter, onOpen, onRefresh, query, onQuery, onAddLead, onImportFile, importing }) {
  const fileInputRef = useRef(null);
  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // allow re-selecting the same file
    if (file) onImportFile(file);
  };

  const q = (query || "").toLowerCase();
  const filtered = leads.filter(
    (l) =>
      !q ||
      l.business_info.company_name.toLowerCase().includes(q) ||
      (l.contact_info.full_name || "").toLowerCase().includes(q) ||
      (l.contact_info.email || "").toLowerCase().includes(q)
  );

  return (
    <section className="bg-white rounded-xl shadow p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <h2 className="font-semibold">Leads ({filtered.length})</h2>
        <div className="flex items-center gap-2">
          <input
            value={query}
            onChange={(e) => onQuery(e.target.value)}
            placeholder="Search company / name / email"
            className="border rounded px-2 py-1 text-sm w-56"
          />
          <select
            value={sourceFilter}
            onChange={(e) => onSourceFilter(e.target.value)}
            className="border rounded px-2 py-1 text-sm"
            title="Filter by lead source"
          >
            <option value="">All sources</option>
            {SOURCES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => onFilter(e.target.value)}
            className="border rounded px-2 py-1 text-sm"
          >
            <option value="">All statuses</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <button onClick={onRefresh} className="text-sm bg-slate-900 text-white px-3 py-1 rounded">
            Refresh
          </button>
          <button onClick={onAddLead} className="text-sm bg-blue-600 text-white px-3 py-1 rounded">
            + Add Lead
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".xlsx,.xlsm"
            onChange={handleFileChange}
            className="hidden"
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={importing}
            className="text-sm bg-indigo-600 text-white px-3 py-1 rounded disabled:opacity-50"
            title="Upload an .xlsx with columns: full_name, company_name, email, phone, annual_revenue, growth_challenge, lead_source"
          >
            {importing ? "Uploading…" : "⬆ Upload Excel"}
          </button>
          <button
            onClick={() => downloadFile(leadsExportUrl(statusFilter, sourceFilter), "cravent-leads.xlsx")}
            className="text-sm bg-emerald-600 text-white px-3 py-1 rounded"
            title="Download a full per-lead report (.xlsx) for the current filters"
          >
            ⬇ Export to Excel
          </button>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-slate-500 border-b">
            <tr>
              <th className="py-2 pr-3">Company</th>
              <th className="pr-3">Contact</th>
              <th className="pr-3">Email</th>
              <th className="pr-3">Phone</th>
              <th className="pr-3">Revenue</th>
              <th className="pr-3">Challenge</th>
              <th className="pr-3">Vertical</th>
              <th className="pr-3">Priority</th>
              <th className="pr-3">Status</th>
              <th className="pr-3">Created</th>
              <th className="pr-3">PDF</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((l) => (
              <tr
                key={l.id}
                onClick={() => onOpen(l.id)}
                className="border-b hover:bg-slate-50 cursor-pointer"
              >
                <td className="py-2 pr-3 font-medium">{l.business_info.company_name}</td>
                <td className="pr-3">{l.contact_info.full_name}</td>
                <td className="pr-3 text-slate-500">{l.contact_info.email || "—"}</td>
                <td className="pr-3 text-slate-500">{l.contact_info.phone || "—"}</td>
                <td className="pr-3">{l.business_info.annual_revenue || "—"}</td>
                <td className="pr-3 text-slate-500">{l.interest?.growth_challenge || "—"}</td>
                <td className="pr-3">{l.assigned_vertical || "—"}</td>
                <td className="pr-3"><Badge value={l.priority} /></td>
                <td className="pr-3"><Badge value={l.status} /></td>
                <td className="pr-3 text-xs text-slate-500">{fmtDate(l.created_at)}</td>
                <td className="pr-3">
                  <button
                    onClick={(e) => { e.stopPropagation(); downloadFile(leadPdfUrl(l.id), `${l.business_info.company_name}.pdf`); }}
                    className="text-xs text-blue-600 hover:underline"
                    title="Download this lead's PDF report"
                  >
                    ⬇ PDF
                  </button>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan="11" className="py-4 text-slate-400 text-sm">No leads</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
