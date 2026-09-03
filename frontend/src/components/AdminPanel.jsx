import React, { useEffect, useState } from "react";
import {
  getAdminPricing, updateAdminPricing, revertAdminPricing,
  getAdminLegalClauses, updateAdminMandatoryClauses, updateAdminVerticalClause, revertAdminLegalClause,
  getAdminPrompts, updateAdminPrompt, revertAdminPrompt,
  getAdminMarketingStrategy, updateAdminMarketingStrategy, revertAdminMarketingStrategy,
} from "../api.js";
import { Card, fmtMoney } from "../ui.jsx";

const TABS = ["Pricing", "Legal Clauses", "Prompts", "Marketing Strategy"];

const PILLAR_LABELS = {
  thought_leadership: "Thought Leadership (Educational)",
  behind_the_scenes: "Behind-the-Scenes",
  case_study: "Case Study (Social Proof)",
  service_awareness: "Service Awareness (Promotional)",
  engagement_bait: "Engagement Bait",
};

const PLATFORM_LABELS = {
  linkedin: "LinkedIn",
  website_blog: "Website Blog",
  seo_landing: "SEO Landing",
};

const MANDATORY_LABELS = {
  validity_period: "Validity period",
  payment_terms: "Payment terms",
  confidentiality: "Confidentiality",
  intellectual_property: "Intellectual property",
  termination_clause: "Termination clause",
  limitation_of_liability: "Limitation of liability",
  scope_changes: "Scope changes",
  approval_process: "Approval process",
};

const AGENT_LABELS = {
  lead_intelligence_agent: "Lead Intelligence Agent",
  research_agent: "Research Agent",
  proposal_agent: "Proposal Agent",
  communication_agent: "Communication Agent",
};

export default function AdminPanel({ onClose, toast }) {
  const [tab, setTab] = useState("Pricing");

  return (
    <div className="fixed inset-0 z-50">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="absolute right-0 top-0 h-full w-full max-w-3xl bg-slate-50 shadow-xl overflow-y-auto">
        <div className="sticky top-0 bg-slate-900 text-white px-5 py-3 flex items-center justify-between z-10">
          <h3 className="font-semibold">Admin — Config Panel</h3>
          <button onClick={onClose} className="text-slate-300 hover:text-white">✕</button>
        </div>
        <div className="sticky top-[45px] bg-white border-b flex gap-1 px-5 z-10">
          {TABS.map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`px-3 py-2 text-sm border-b-2 ${
                tab === t ? "border-indigo-600 text-indigo-700 font-medium" : "border-transparent text-slate-500"
              }`}
            >
              {t}
            </button>
          ))}
        </div>
        <div className="p-5">
          {tab === "Pricing" && <PricingTab toast={toast} />}
          {tab === "Legal Clauses" && <LegalClausesTab toast={toast} />}
          {tab === "Prompts" && <PromptsTab toast={toast} />}
          {tab === "Marketing Strategy" && <MarketingStrategyTab toast={toast} />}
        </div>
      </div>
    </div>
  );
}

// --- Pricing -----------------------------------------------------------------
function PricingTab({ toast }) {
  const [items, setItems] = useState(null);
  const [editing, setEditing] = useState(null); // key of package being edited
  const [form, setForm] = useState({});
  const [busy, setBusy] = useState(false);

  const load = () => getAdminPricing().then((r) => setItems(r.items)).catch((e) => toast(e.message, "err"));
  useEffect(() => { load(); }, []);

  const startEdit = (pkg) => {
    setEditing(pkg.key);
    setForm({
      name: pkg.name,
      price_min_inr: pkg.price_min_inr,
      price_max_inr: pkg.price_max_inr,
      deliverables: pkg.deliverables.join(", "),
    });
  };

  const save = async (key) => {
    setBusy(true);
    try {
      await updateAdminPricing(key, {
        name: form.name,
        price_min_inr: Number(form.price_min_inr),
        price_max_inr: Number(form.price_max_inr),
        deliverables: form.deliverables.split(",").map((s) => s.trim()).filter(Boolean),
      });
      toast("Pricing updated — live immediately", "ok");
      setEditing(null);
      load();
    } catch (e) { toast(e.message, "err"); } finally { setBusy(false); }
  };

  const revert = async (key) => {
    setBusy(true);
    try {
      await revertAdminPricing(key);
      toast("Reverted to previous value", "ok");
      load();
    } catch (e) { toast(e.message, "err"); } finally { setBusy(false); }
  };

  if (!items) return <p className="text-sm text-slate-400">Loading…</p>;

  const byVertical = items.reduce((acc, p) => {
    (acc[p.vertical] ||= []).push(p);
    return acc;
  }, {});

  return (
    <div className="space-y-4">
      {Object.entries(byVertical).map(([vertical, pkgs]) => (
        <Card key={vertical} title={vertical}>
          <div className="space-y-3">
            {pkgs.map((pkg) => (
              <div key={pkg.key} className="border-t pt-3 first:border-t-0 first:pt-0">
                {editing === pkg.key ? (
                  <div className="space-y-2">
                    <input className="border rounded px-2 py-1 text-sm w-full" value={form.name}
                      onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Name" />
                    <div className="flex gap-2">
                      <input type="number" className="border rounded px-2 py-1 text-sm w-1/2" value={form.price_min_inr}
                        onChange={(e) => setForm({ ...form, price_min_inr: e.target.value })} placeholder="Min price (INR)" />
                      <input type="number" className="border rounded px-2 py-1 text-sm w-1/2" value={form.price_max_inr}
                        onChange={(e) => setForm({ ...form, price_max_inr: e.target.value })} placeholder="Max price (INR)" />
                    </div>
                    <textarea className="border rounded px-2 py-1 text-sm w-full" rows={2} value={form.deliverables}
                      onChange={(e) => setForm({ ...form, deliverables: e.target.value })}
                      placeholder="Deliverables, comma-separated" />
                    <div className="flex gap-2">
                      <button disabled={busy} onClick={() => save(pkg.key)} className="text-xs bg-indigo-600 text-white px-2 py-1 rounded disabled:opacity-50">Save</button>
                      <button disabled={busy} onClick={() => setEditing(null)} className="text-xs bg-slate-200 px-2 py-1 rounded">Cancel</button>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-start justify-between">
                    <div>
                      <p className="text-sm font-medium">{pkg.name}</p>
                      <p className="text-xs text-slate-500">
                        {fmtMoney(pkg.price_min_inr)}
                        {pkg.price_min_inr !== pkg.price_max_inr && ` – ${fmtMoney(pkg.price_max_inr)}`}
                        {pkg.is_recurring_monthly && " /mo"}
                      </p>
                      <p className="text-xs text-slate-400">{pkg.deliverables.join(" · ")}</p>
                    </div>
                    <div className="flex gap-2 flex-none">
                      <button onClick={() => startEdit(pkg)} className="text-xs text-indigo-600 hover:underline">Edit</button>
                      <button disabled={busy} onClick={() => revert(pkg.key)} className="text-xs text-slate-400 hover:underline disabled:opacity-50">Revert</button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </Card>
      ))}
    </div>
  );
}

// --- Legal clauses -------------------------------------------------------------
function LegalClausesTab({ toast }) {
  const [data, setData] = useState(null);
  const [editingKey, setEditingKey] = useState(null); // "mandatory" or "vertical:<v>" or a field name
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => getAdminLegalClauses().then(setData).catch((e) => toast(e.message, "err"));
  useEffect(() => { load(); }, []);

  const saveMandatory = async (field) => {
    setBusy(true);
    try {
      await updateAdminMandatoryClauses({ [field]: value });
      toast("Clause updated — live immediately", "ok");
      setEditingKey(null);
      load();
    } catch (e) { toast(e.message, "err"); } finally { setBusy(false); }
  };

  const saveVertical = async (vertical) => {
    setBusy(true);
    try {
      await updateAdminVerticalClause(vertical, value);
      toast("Clause updated — live immediately", "ok");
      setEditingKey(null);
      load();
    } catch (e) { toast(e.message, "err"); } finally { setBusy(false); }
  };

  const revert = async (key) => {
    setBusy(true);
    try {
      await revertAdminLegalClause(key);
      toast("Reverted to previous value", "ok");
      load();
    } catch (e) { toast(e.message, "err"); } finally { setBusy(false); }
  };

  if (!data) return <p className="text-sm text-slate-400">Loading…</p>;

  return (
    <div className="space-y-4">
      <Card title="Mandatory clauses (apply to every proposal)">
        <div className="space-y-3">
          {Object.entries(MANDATORY_LABELS).map(([field, label]) => (
            <div key={field} className="border-t pt-3 first:border-t-0 first:pt-0">
              <p className="text-xs font-medium text-slate-500 mb-1">{label}</p>
              {editingKey === field ? (
                <div className="space-y-2">
                  <textarea className="border rounded px-2 py-1 text-sm w-full" rows={2} value={value}
                    onChange={(e) => setValue(e.target.value)} />
                  <div className="flex gap-2">
                    <button disabled={busy} onClick={() => saveMandatory(field)} className="text-xs bg-indigo-600 text-white px-2 py-1 rounded disabled:opacity-50">Save</button>
                    <button disabled={busy} onClick={() => setEditingKey(null)} className="text-xs bg-slate-200 px-2 py-1 rounded">Cancel</button>
                  </div>
                </div>
              ) : (
                <div className="flex items-start justify-between gap-3">
                  <p className="text-sm">{data.mandatory[field]}</p>
                  <div className="flex gap-2 flex-none">
                    <button onClick={() => { setEditingKey(field); setValue(data.mandatory[field]); }} className="text-xs text-indigo-600 hover:underline">Edit</button>
                    <button disabled={busy} onClick={() => revert("mandatory")} className="text-xs text-slate-400 hover:underline disabled:opacity-50">Revert</button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      </Card>

      <Card title="Vertical-specific clauses">
        <div className="space-y-3">
          {Object.entries(data.vertical_clauses).map(([vertical, text]) => {
            const key = `vertical:${vertical}`;
            return (
              <div key={vertical} className="border-t pt-3 first:border-t-0 first:pt-0">
                <p className="text-xs font-medium text-slate-500 mb-1">{vertical}</p>
                {editingKey === key ? (
                  <div className="space-y-2">
                    <textarea className="border rounded px-2 py-1 text-sm w-full" rows={2} value={value}
                      onChange={(e) => setValue(e.target.value)} />
                    <div className="flex gap-2">
                      <button disabled={busy} onClick={() => saveVertical(vertical)} className="text-xs bg-indigo-600 text-white px-2 py-1 rounded disabled:opacity-50">Save</button>
                      <button disabled={busy} onClick={() => setEditingKey(null)} className="text-xs bg-slate-200 px-2 py-1 rounded">Cancel</button>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-start justify-between gap-3">
                    <p className="text-sm">{text}</p>
                    <div className="flex gap-2 flex-none">
                      <button onClick={() => { setEditingKey(key); setValue(text); }} className="text-xs text-indigo-600 hover:underline">Edit</button>
                      <button disabled={busy} onClick={() => revert(key)} className="text-xs text-slate-400 hover:underline disabled:opacity-50">Revert</button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </Card>
    </div>
  );
}

// --- Prompts ---------------------------------------------------------------
function PromptsTab({ toast }) {
  const [items, setItems] = useState(null);
  const [editing, setEditing] = useState(null);
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => getAdminPrompts().then((r) => setItems(r.items)).catch((e) => toast(e.message, "err"));
  useEffect(() => { load(); }, []);

  const save = async (agentName) => {
    setBusy(true);
    try {
      await updateAdminPrompt(agentName, value);
      toast("Prompt updated — live immediately", "ok");
      setEditing(null);
      load();
    } catch (e) { toast(e.message, "err"); } finally { setBusy(false); }
  };

  const revert = async (agentName) => {
    setBusy(true);
    try {
      await revertAdminPrompt(agentName);
      toast("Reverted to default", "ok");
      load();
    } catch (e) { toast(e.message, "err"); } finally { setBusy(false); }
  };

  if (!items) return <p className="text-sm text-slate-400">Loading…</p>;

  return (
    <div className="space-y-4">
      <p className="text-xs text-slate-400">
        Only the agent's persona/tone (backstory) is editable here — the parts of the
        prompt that control output format are locked in code so an edit can't break parsing.
      </p>
      {items.map((item) => (
        <Card key={item.agent_name} title={AGENT_LABELS[item.agent_name] || item.agent_name}>
          {item.is_overridden && (
            <span className="text-xs bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full mb-2 inline-block">
              customized
            </span>
          )}
          {editing === item.agent_name ? (
            <div className="space-y-2">
              <textarea className="border rounded px-2 py-1 text-sm w-full" rows={6} value={value}
                onChange={(e) => setValue(e.target.value)} />
              <div className="flex gap-2">
                <button disabled={busy} onClick={() => save(item.agent_name)} className="text-xs bg-indigo-600 text-white px-2 py-1 rounded disabled:opacity-50">Save</button>
                <button disabled={busy} onClick={() => setEditing(null)} className="text-xs bg-slate-200 px-2 py-1 rounded">Cancel</button>
              </div>
            </div>
          ) : (
            <>
              <p className="text-sm text-slate-600 whitespace-pre-wrap">{item.current_backstory}</p>
              <div className="flex gap-2 mt-2">
                <button onClick={() => { setEditing(item.agent_name); setValue(item.current_backstory); }} className="text-xs text-indigo-600 hover:underline">Edit</button>
                {item.is_overridden && (
                  <button disabled={busy} onClick={() => revert(item.agent_name)} className="text-xs text-slate-400 hover:underline disabled:opacity-50">Revert to default</button>
                )}
              </div>
            </>
          )}
        </Card>
      ))}
    </div>
  );
}

// --- Marketing strategy (Phase 7.0) -------------------------------------------
function MarketingStrategyTab({ toast }) {
  const [data, setData] = useState(null); // { current, default }
  const [form, setForm] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = () =>
    getAdminMarketingStrategy().then((r) => { setData(r); setForm(r.current); }).catch((e) => toast(e.message, "err"));
  useEffect(() => { load(); }, []);

  if (!data || !form) return <p className="text-sm text-slate-400">Loading…</p>;

  const pillarTotal = Object.values(form.content_pillar_ratios).reduce((a, b) => a + Number(b || 0), 0);

  const save = async () => {
    setBusy(true);
    try {
      await updateAdminMarketingStrategy({
        icp_definition: form.icp_definition,
        content_pillar_ratios: Object.fromEntries(
          Object.entries(form.content_pillar_ratios).map(([k, v]) => [k, Number(v)])
        ),
        posting_cadence: form.posting_cadence,
        mql_threshold: Number(form.mql_threshold),
        fit_weight_max: Number(form.fit_weight_max),
        intent_weight_max: Number(form.intent_weight_max),
        scheduler_tool: form.scheduler_tool,
        analytics_tool: form.analytics_tool,
        linkedin_engagement_capture_mode: form.linkedin_engagement_capture_mode,
        linkedin_automation_risk_accepted: !!form.linkedin_automation_risk_accepted,
      });
      toast("Marketing strategy updated — live immediately, no redeploy needed", "ok");
      load();
    } catch (e) { toast(e.message, "err"); } finally { setBusy(false); }
  };

  const revert = async () => {
    setBusy(true);
    try {
      await revertAdminMarketingStrategy();
      toast("Reverted to previous value", "ok");
      load();
    } catch (e) { toast(e.message, "err"); } finally { setBusy(false); }
  };

  return (
    <div className="space-y-4">
      <p className="text-xs text-slate-400">
        These drive the Marketing Content Agent's audience targeting, content mix, and
        (once Phase 7.3 scoring ships) MQL/SQL thresholds — set here, not in code, per
        docs/IMPLEMENTATION_PLAN.md Phase 7.0.
      </p>

      <Card title="ICP definition">
        <textarea
          className="border rounded px-2 py-1 text-sm w-full"
          rows={4}
          value={form.icp_definition}
          onChange={(e) => setForm({ ...form, icp_definition: e.target.value })}
        />
      </Card>

      <Card title={`Content pillar mix (${pillarTotal.toFixed(0)}% of 100%${pillarTotal !== 100 ? " — must total 100" : ""})`}>
        <div className="space-y-2">
          {Object.entries(form.content_pillar_ratios).map(([key, value]) => (
            <div key={key} className="flex items-center gap-2">
              <label className="text-sm flex-1">{PILLAR_LABELS[key] || key}</label>
              <input
                type="number" min={0} max={100}
                className="border rounded px-2 py-1 text-sm w-20"
                value={value}
                onChange={(e) =>
                  setForm({
                    ...form,
                    content_pillar_ratios: { ...form.content_pillar_ratios, [key]: e.target.value },
                  })
                }
              />
              <span className="text-xs text-slate-400">%</span>
            </div>
          ))}
        </div>
      </Card>

      <Card title="Posting cadence">
        <div className="space-y-2">
          {Object.entries(form.posting_cadence).map(([key, value]) => (
            <div key={key} className="flex items-center gap-2">
              <label className="text-sm w-32">{PLATFORM_LABELS[key] || key}</label>
              <input
                className="border rounded px-2 py-1 text-sm flex-1"
                value={value}
                onChange={(e) =>
                  setForm({ ...form, posting_cadence: { ...form.posting_cadence, [key]: e.target.value } })
                }
              />
            </div>
          ))}
        </div>
      </Card>

      <Card title="Qualification thresholds (used once Phase 7.3 fit/intent scoring ships)">
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <label className="text-sm flex-1">MQL threshold (combined fit+intent)</label>
            <input type="number" min={0} max={100} className="border rounded px-2 py-1 text-sm w-20"
              value={form.mql_threshold} onChange={(e) => setForm({ ...form, mql_threshold: e.target.value })} />
          </div>
          <div className="flex items-center gap-2">
            <label className="text-sm flex-1">Fit score max</label>
            <input type="number" min={0} className="border rounded px-2 py-1 text-sm w-20"
              value={form.fit_weight_max} onChange={(e) => setForm({ ...form, fit_weight_max: e.target.value })} />
          </div>
          <div className="flex items-center gap-2">
            <label className="text-sm flex-1">Intent score max</label>
            <input type="number" min={0} className="border rounded px-2 py-1 text-sm w-20"
              value={form.intent_weight_max} onChange={(e) => setForm({ ...form, intent_weight_max: e.target.value })} />
          </div>
        </div>
      </Card>

      <Card title="Integrations">
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <label className="text-sm flex-1">Scheduler / publisher</label>
            <input className="border rounded px-2 py-1 text-sm w-40"
              value={form.scheduler_tool} onChange={(e) => setForm({ ...form, scheduler_tool: e.target.value })} />
          </div>
          <div className="flex items-center gap-2">
            <label className="text-sm flex-1">Web analytics</label>
            <input className="border rounded px-2 py-1 text-sm w-40"
              value={form.analytics_tool} onChange={(e) => setForm({ ...form, analytics_tool: e.target.value })} />
          </div>
          <div className="border-t pt-3">
            <p className="text-xs font-medium text-slate-500 mb-1">LinkedIn engagement data use</p>
            <p className="text-xs text-slate-400 mb-2">
              LinkedIn's Marketing API Terms prohibit using Community Management API
              engagement data (who liked/commented) for lead generation — sanctioned
              use is content analytics + prioritizing human replies only. Switching to
              lead-scoring input means relying on unofficial tooling and accepting
              real account-ban risk (see research findings) — not a code decision.
            </p>
            <select
              className="border rounded px-2 py-1 text-sm w-full mb-2"
              value={form.linkedin_engagement_capture_mode}
              onChange={(e) => setForm({ ...form, linkedin_engagement_capture_mode: e.target.value })}
            >
              <option value="content_analytics_only">Content analytics only (compliant, default)</option>
              <option value="unofficial_tooling_lead_scoring">Unofficial tooling → lead scoring (ToS risk)</option>
            </select>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={!!form.linkedin_automation_risk_accepted}
                onChange={(e) => setForm({ ...form, linkedin_automation_risk_accepted: e.target.checked })}
              />
              I accept LinkedIn ToS/account-ban risk for unofficial automation (Phase 9 + lead-scoring mode)
            </label>
          </div>
        </div>
      </Card>

      <div className="flex gap-2">
        <button disabled={busy || pillarTotal !== 100} onClick={save}
          className="text-xs bg-indigo-600 text-white px-3 py-1.5 rounded disabled:opacity-50">
          Save
        </button>
        <button disabled={busy} onClick={revert} className="text-xs bg-slate-200 px-3 py-1.5 rounded disabled:opacity-50">
          Revert to previous
        </button>
      </div>
    </div>
  );
}
