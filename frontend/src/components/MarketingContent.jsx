import React, { useCallback, useEffect, useState } from "react";
import { Badge } from "../ui.jsx";
import {
  approveMarketingContent,
  generateMarketingContent,
  getMarketingContent,
  rejectMarketingContent,
} from "../api.js";

// Phase 10.2 — the frontend for Phase 7.1's Marketing Content Agent, which
// until now only had an API (see docs/IMPLEMENTATION_PLAN.md Phase 7.1).
// Content drafts do NOT share the CEO ApprovalRequest queue (see the design
// note in schemas/marketing_content.py) — they have their own status and
// their own approve/reject actions, surfaced here as a standalone section.

const PLATFORMS = ["linkedin", "website_blog", "seo_landing"];
const PURPOSES = [
  "thought_leadership",
  "behind_the_scenes",
  "case_study",
  "service_awareness",
  "engagement_bait",
];
const VERTICALS = ["branding", "marketing", "strategic", "technology"];
const STATUS_TABS = ["draft", "approved", "rejected", "published"];

export default function MarketingContent({ toast }) {
  const [tab, setTab] = useState("draft");
  const [drafts, setDrafts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [form, setForm] = useState({
    platform: "linkedin",
    purpose: "thought_leadership",
    vertical: "marketing",
    topic_hint: "",
  });

  const refresh = useCallback(async (status) => {
    setLoading(true);
    try {
      setDrafts(await getMarketingContent(status));
    } catch (e) {
      toast?.("Failed to load content: " + e.message, "err");
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => { refresh(tab); }, [tab, refresh]);

  const onGenerate = async () => {
    setGenerating(true);
    toast?.("Drafting content…");
    try {
      await generateMarketingContent(
        form.platform, form.purpose, form.vertical, form.topic_hint || undefined
      );
      toast?.("Draft ready", "ok");
      if (tab === "draft") refresh("draft"); else setTab("draft");
    } catch (e) {
      toast?.("Generation failed: " + e.message, "err");
    } finally {
      setGenerating(false);
    }
  };

  const onApprove = async (id) => {
    try { await approveMarketingContent(id); toast?.("Approved", "ok"); refresh(tab); }
    catch (e) { toast?.("Approve failed: " + e.message, "err"); }
  };
  const onReject = async (id) => {
    const reason = prompt("Reason for rejection:");
    if (!reason) return;
    try { await rejectMarketingContent(id, reason); toast?.("Rejected", "warn"); refresh(tab); }
    catch (e) { toast?.("Reject failed: " + e.message, "err"); }
  };

  return (
    <section className="bg-white rounded-xl shadow p-5">
      <h2 className="font-semibold mb-3">Marketing Content</h2>

      {/* Generate form */}
      <div className="flex flex-wrap gap-2 mb-4 items-end bg-slate-50 rounded-lg p-3">
        <Select label="Platform" value={form.platform} options={PLATFORMS}
          onChange={(v) => setForm((f) => ({ ...f, platform: v }))} />
        <Select label="Purpose" value={form.purpose} options={PURPOSES}
          onChange={(v) => setForm((f) => ({ ...f, purpose: v }))} />
        <Select label="Vertical" value={form.vertical} options={VERTICALS}
          onChange={(v) => setForm((f) => ({ ...f, vertical: v }))} />
        <div className="flex flex-col">
          <label className="text-xs text-slate-500 mb-1">Topic hint (optional)</label>
          <input
            className="border rounded px-2 py-1 text-sm w-56"
            value={form.topic_hint}
            onChange={(e) => setForm((f) => ({ ...f, topic_hint: e.target.value }))}
            placeholder="e.g. recent case study"
          />
        </div>
        <button
          onClick={onGenerate}
          disabled={generating}
          className="text-sm bg-slate-900 text-white px-3 py-1.5 rounded disabled:opacity-50"
        >
          {generating ? "Drafting…" : "Generate"}
        </button>
      </div>

      {/* Status tabs */}
      <div className="flex gap-1 mb-4 bg-slate-100 rounded-lg p-1">
        {STATUS_TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`flex-1 text-sm py-1.5 rounded-md transition capitalize ${
              tab === t ? "bg-white shadow font-medium" : "text-slate-500"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      <div className="space-y-3 max-h-96 overflow-y-auto">
        {loading && <p className="text-sm text-slate-400">Loading…</p>}
        {!loading && drafts.length === 0 && (
          <p className="text-sm text-slate-400">No {tab} content.</p>
        )}
        {drafts.map((d) => (
          <div key={d.id} className="border rounded-lg p-3">
            <div className="flex justify-between items-start gap-2">
              <div>
                <div className="text-sm font-medium">{d.headline}</div>
                <div className="text-xs text-slate-500">
                  {d.platform} · {d.purpose} · {d.vertical} · confidence {Math.round((d.confidence_score ?? 0) * 100)}%
                </div>
              </div>
              <Badge value={d.status} />
            </div>
            <p className="text-xs text-slate-600 mt-2 whitespace-pre-wrap">{d.body}</p>
            {d.hashtags?.length > 0 && (
              <p className="text-xs text-blue-600 mt-1">{d.hashtags.join(" ")}</p>
            )}
            {d.suggested_cta && (
              <p className="text-xs text-slate-500 mt-1 italic">CTA: {d.suggested_cta}</p>
            )}
            {d.status === "draft" && (
              <div className="flex gap-2 mt-2">
                <button
                  onClick={() => onApprove(d.id)}
                  className="text-xs bg-emerald-600 text-white px-2 py-1 rounded"
                >
                  Approve
                </button>
                <button
                  onClick={() => onReject(d.id)}
                  className="text-xs bg-red-600 text-white px-2 py-1 rounded"
                >
                  Reject
                </button>
              </div>
            )}
            {d.rejection_reason && (
              <p className="text-xs text-red-500 mt-1">Rejected: {d.rejection_reason}</p>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}

function Select({ label, value, options, onChange }) {
  return (
    <div className="flex flex-col">
      <label className="text-xs text-slate-500 mb-1">{label}</label>
      <select
        className="border rounded px-2 py-1 text-sm capitalize"
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {options.map((o) => (
          <option key={o} value={o} className="capitalize">{o.replace(/_/g, " ")}</option>
        ))}
      </select>
    </div>
  );
}
