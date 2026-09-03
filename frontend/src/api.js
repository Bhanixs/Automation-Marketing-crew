// Thin API client for the Cravent FastAPI backend.
const BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000/api/v1";

// Every request needs a Clerk session token. App.jsx calls setTokenGetter()
// once, right after Clerk loads, with useAuth().getToken — api.js has no
// hook access of its own, so this is how the token gets in.
let getToken = null;
export const setTokenGetter = (fn) => { getToken = fn; };

async function authHeaders() {
  const token = getToken ? await getToken() : null;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function api(path, opts = {}) {
  const res = await fetch(BASE + path, {
    headers: { "Content-Type": "application/json", ...(await authHeaders()) },
    ...opts,
  });
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      message = (await res.json()).error?.message || message;
    } catch {
      /* ignore */
    }
    throw new Error(message);
  }
  return res.status === 204 ? null : res.json();
}

// Build a direct download URL for the .xlsx export (respects current filters).
export const leadsExportUrl = (status, source) => {
  const p = new URLSearchParams();
  if (status) p.set("status", status);
  if (source) p.set("source", source);
  const qs = p.toString();
  return `${BASE}/dashboard/export${qs ? `?${qs}` : ""}`;
};

// Direct download URL for a single lead's full PDF report.
export const leadPdfUrl = (leadId) => `${BASE}/dashboard/leads/${leadId}/pdf`;

// Downloads now require auth, so a plain `window.open(url)` 401s — the
// browser has no way to attach our Authorization header to a bare navigation.
// Fetch with the header instead, then hand the browser a local blob to save.
export async function downloadFile(url, filename) {
  const res = await fetch(url, { headers: await authHeaders() });
  if (!res.ok) throw new Error(`Download failed (HTTP ${res.status})`);
  const blob = await res.blob();
  const objectUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objectUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objectUrl);
}

export const getStats = () => api("/dashboard/stats");
export const getLeads = (status, source) => {
  const p = new URLSearchParams();
  if (status) p.set("status", status);
  if (source) p.set("source", source);
  const qs = p.toString();
  return api("/dashboard/leads" + (qs ? `?${qs}` : ""));
};
export const getLeadDetail = (id) => api(`/dashboard/leads/${id}`);
export const createLead = (payload) =>
  api("/leads", { method: "POST", body: JSON.stringify(payload) });

export const updateLeadStatus = (id, newStatus, notes) =>
  api(`/leads/${id}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status: newStatus, notes: notes || undefined }),
  });

export const importLeads = async (file) => {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(BASE + "/leads/import", {
    method: "POST",
    body: form,
    headers: await authHeaders(),
  });
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      message = (await res.json()).error?.message || message;
    } catch {
      /* ignore */
    }
    throw new Error(message);
  }
  return res.json();
};
export const getApprovals = () => api("/approvals");

export const approveItem = (id) =>
  api(`/approvals/${id}/approve`, {
    method: "PUT",
    body: JSON.stringify({ notes: "Approved from dashboard" }),
  });
export const rejectItem = (id, reason) =>
  api(`/approvals/${id}/reject`, {
    method: "PUT",
    body: JSON.stringify({ reason }),
  });

export const runAgent = (id, kind) =>
  kind === "communication"
    ? api(`/leads/${id}/communication?email_type=lead_follow_up`, { method: "POST" })
    : api(`/leads/${id}/${kind}`, { method: "POST" });

export const submitProposal = (pid) =>
  api(`/approvals/proposals/${pid}`, { method: "POST" });
export const submitCommunication = (cid) =>
  api(`/approvals/communications/${cid}`, { method: "POST" });
export const submitWhatsAppMessage = (wid) =>
  api(`/approvals/whatsapp/${wid}`, { method: "POST" });

// --- Auth / role ------------------------------------------------------------
export const getMe = () => api("/me");

// --- Admin config panel ------------------------------------------------------
export const getAdminPricing = () => api("/admin/pricing");
export const updateAdminPricing = (key, patch) =>
  api(`/admin/pricing/${key}`, { method: "PUT", body: JSON.stringify(patch) });
export const revertAdminPricing = (key) =>
  api(`/admin/pricing/${key}/revert`, { method: "POST" });

export const getAdminLegalClauses = () => api("/admin/legal-clauses");
export const updateAdminMandatoryClauses = (patch) =>
  api("/admin/legal-clauses/mandatory", { method: "PUT", body: JSON.stringify(patch) });
export const updateAdminVerticalClause = (vertical, text) =>
  api(`/admin/legal-clauses/vertical/${vertical}`, {
    method: "PUT",
    body: JSON.stringify({ industry_specific_clause: text }),
  });
export const revertAdminLegalClause = (key) =>
  api(`/admin/legal-clauses/${key}/revert`, { method: "POST" });

// --- Marketing content (Phase 7.1 / 10.2) ------------------------------------
export const getMarketingContent = (status) => {
  const qs = status ? `?status=${status}` : "";
  return api(`/marketing/content${qs}`);
};
export const generateMarketingContent = (platform, purpose, vertical, topicHint) => {
  const p = new URLSearchParams({ platform, purpose, vertical });
  if (topicHint) p.set("topic_hint", topicHint);
  return api(`/marketing/content?${p.toString()}`, { method: "POST" });
};
export const approveMarketingContent = (id) =>
  api(`/marketing/content/${id}/approve`, { method: "POST" });
export const rejectMarketingContent = (id, reason) =>
  api(`/marketing/content/${id}/reject`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });

export const getAdminPrompts = () => api("/admin/prompts");
export const updateAdminPrompt = (agentName, backstory) =>
  api(`/admin/prompts/${agentName}`, { method: "PUT", body: JSON.stringify({ backstory }) });
export const revertAdminPrompt = (agentName) =>
  api(`/admin/prompts/${agentName}/revert`, { method: "POST" });

// --- Marketing strategy (Phase 7.0) ------------------------------------------
export const getAdminMarketingStrategy = () => api("/admin/marketing-strategy");
export const updateAdminMarketingStrategy = (patch) =>
  api("/admin/marketing-strategy", { method: "PUT", body: JSON.stringify(patch) });
export const revertAdminMarketingStrategy = () =>
  api("/admin/marketing-strategy/revert", { method: "POST" });
