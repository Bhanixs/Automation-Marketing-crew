// Thin API client for the Cravent FastAPI backend.
const BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000/api/v1";

async function api(path, opts = {}) {
  const res = await fetch(BASE + path, {
    headers: { "Content-Type": "application/json" },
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

export const importLeads = async (file) => {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(BASE + "/leads/import", { method: "POST", body: form });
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
