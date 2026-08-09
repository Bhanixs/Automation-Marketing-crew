import React, { useState } from "react";

const REVENUE_OPTIONS = ["<10L", "10L-50L", "50L-5cr", ">5cr"];
const CHALLENGE_OPTIONS = [
  "branding_positioning", "marketing_seo_social", "business_strategy_pitch",
  "website_crm_ecom_tech", "scaling_operations", "other",
];
const SOURCE_OPTIONS = [
  "manual", "linkedin", "whatsapp", "instagram", "email",
  "referral", "google_ads", "meta_ads", "social_media", "website_form",
];

const EMPTY = {
  full_name: "", email: "", phone: "",
  company_name: "", description: "",
  annual_revenue: "", growth_challenge: "",
  lead_source: "manual",
};

export default function AddLeadModal({ onClose, onCreate }) {
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (!form.full_name || !form.company_name) {
      setError("Full name and company name are required.");
      return;
    }
    setSaving(true);
    try {
      await onCreate({
        contact_info: {
          full_name: form.full_name,
          email: form.email || null,
          phone: form.phone || null,
          preferred_contact_method: "whatsapp",
        },
        business_info: {
          company_name: form.company_name,
          description: form.description || null,
          annual_revenue: form.annual_revenue || null,
        },
        lead_source: form.lead_source,
        interest: form.growth_challenge ? { growth_challenge: form.growth_challenge } : {},
      });
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 bg-white rounded-xl shadow-xl w-full max-w-lg max-h-[90vh] overflow-y-auto">
        <div className="sticky top-0 bg-slate-900 text-white px-5 py-3 flex items-center justify-between">
          <h3 className="font-semibold">Add Lead</h3>
          <button onClick={onClose} className="text-slate-300 hover:text-white">✕</button>
        </div>

        <form onSubmit={submit} className="p-5 space-y-3 text-sm">
          {error && <p className="text-red-600 text-xs">{error}</p>}

          <div>
            <label className="block text-xs text-slate-500 mb-1">Full name *</label>
            <input value={form.full_name} onChange={set("full_name")} className="border rounded px-2 py-1 w-full" required />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-500 mb-1">Email</label>
              <input type="email" value={form.email} onChange={set("email")} className="border rounded px-2 py-1 w-full" />
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Phone</label>
              <input value={form.phone} onChange={set("phone")} className="border rounded px-2 py-1 w-full" />
            </div>
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Company / product name *</label>
            <input value={form.company_name} onChange={set("company_name")} className="border rounded px-2 py-1 w-full" required />
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Description</label>
            <textarea value={form.description} onChange={set("description")} className="border rounded px-2 py-1 w-full" rows={2} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-slate-500 mb-1">Annual revenue</label>
              <select value={form.annual_revenue} onChange={set("annual_revenue")} className="border rounded px-2 py-1 w-full">
                <option value="">—</option>
                {REVENUE_OPTIONS.map((o) => <option key={o} value={o}>{o}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1">Growth challenge</label>
              <select value={form.growth_challenge} onChange={set("growth_challenge")} className="border rounded px-2 py-1 w-full">
                <option value="">—</option>
                {CHALLENGE_OPTIONS.map((o) => <option key={o} value={o}>{o}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs text-slate-500 mb-1">Source</label>
            <select value={form.lead_source} onChange={set("lead_source")} className="border rounded px-2 py-1 w-full">
              {SOURCE_OPTIONS.map((o) => <option key={o} value={o}>{o}</option>)}
            </select>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className="text-sm px-3 py-1 rounded border">Cancel</button>
            <button type="submit" disabled={saving} className="text-sm bg-slate-900 text-white px-3 py-1 rounded disabled:opacity-50">
              {saving ? "Saving…" : "Create Lead"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
