import React, { useCallback, useEffect, useRef, useState } from "react";
import { useAuth, useUser, UserButton } from "@clerk/clerk-react";
import {
  approveItem, createLead, getApprovals, getLeadDetail, getLeads, getMe, getStats,
  importLeads, rejectItem, runAgent, setTokenGetter, submitCommunication, submitProposal,
  updateLeadStatus,
} from "./api.js";
import StatCards from "./components/StatCards.jsx";
import LeadProgress from "./components/LeadProgress.jsx";
import Approvals from "./components/Approvals.jsx";
import LeadsTable from "./components/LeadsTable.jsx";
import LeadDrawer from "./components/LeadDrawer.jsx";
import AddLeadModal from "./components/AddLeadModal.jsx";
import AdminPanel from "./components/AdminPanel.jsx";
import MarketingContent from "./components/MarketingContent.jsx";

const TOAST_COLORS = { info: "bg-slate-800", ok: "bg-emerald-600", warn: "bg-amber-600", err: "bg-red-600" };

export default function App() {
  const { getToken, isLoaded } = useAuth();
  const { user } = useUser();

  // Register the token getter once Clerk is ready — api.js has no hook
  // access of its own, so every request pulls the current token through this.
  useEffect(() => {
    if (isLoaded) setTokenGetter(getToken);
  }, [isLoaded, getToken]);

  const [role, setRole] = useState(null);
  const [adminOpen, setAdminOpen] = useState(false);
  useEffect(() => {
    if (!isLoaded) return;
    getMe().then((me) => setRole(me.role)).catch(() => setRole(null));
  }, [isLoaded]);

  const [stats, setStats] = useState(null);
  const [leads, setLeads] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [query, setQuery] = useState("");
  const [toasts, setToasts] = useState([]);
  const [newCount, setNewCount] = useState(0);
  const [lastUpdated, setLastUpdated] = useState("—");

  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [openId, setOpenId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [addLeadOpen, setAddLeadOpen] = useState(false);
  const [importing, setImporting] = useState(false);

  const knownLeads = useRef(new Set());
  const firstLoad = useRef(true);

  const toast = useCallback((msg, kind = "info") => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t, { id, msg, kind }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 5000);
  }, []);

  const refresh = useCallback(async () => {
    try {
      const [s, l, a] = await Promise.all([
        getStats(), getLeads(statusFilter, sourceFilter), getApprovals(),
      ]);
      setStats(s);
      setApprovals(a.items);
      // new-lead detection
      l.items.forEach((lead) => {
        if (!knownLeads.current.has(lead.id)) {
          if (!firstLoad.current) {
            toast(`New lead: ${lead.business_info.company_name}`, "ok");
            setNewCount((n) => n + 1);
          }
          knownLeads.current.add(lead.id);
        }
      });
      firstLoad.current = false;
      setLeads(l.items);
      setLastUpdated("Updated " + new Date().toLocaleTimeString());
    } catch (e) {
      toast("Load error: " + e.message, "err");
    }
  }, [statusFilter, sourceFilter, toast]);

  useEffect(() => {
    if (!isLoaded) return; // wait for the token getter to be registered first
    refresh();
    const t = setInterval(refresh, 10000);
    return () => clearInterval(t);
  }, [refresh, isLoaded]);

  const openLead = useCallback(async (id) => {
    setOpenId(id);
    setDetail(null);
    setDetailLoading(true);
    try {
      setDetail(await getLeadDetail(id));
    } catch (e) {
      toast("Failed to load lead: " + e.message, "err");
    } finally {
      setDetailLoading(false);
    }
  }, [toast]);

  const closeDrawer = () => { setOpenId(null); setDetail(null); };

  const onApprove = async (id) => {
    try { await approveItem(id); toast("Approved", "ok"); refresh(); if (openId) openLead(openId); }
    catch (e) { toast("Approve failed: " + e.message, "err"); }
  };
  const onReject = async (id) => {
    const reason = prompt("Reason for rejection:");
    if (!reason) return;
    try { await rejectItem(id, reason); toast("Rejected", "warn"); refresh(); if (openId) openLead(openId); }
    catch (e) { toast("Reject failed: " + e.message, "err"); }
  };

  const onAct = async (kind) => {
    if (!openId) return;
    setBusy(true); toast(`Running ${kind}…`);
    try { await runAgent(openId, kind); toast(`${kind} done`, "ok"); await openLead(openId); refresh(); }
    catch (e) { toast(`${kind} failed: ${e.message}`, "err"); }
    finally { setBusy(false); }
  };
  const onSubmitProposal = async (pid) => {
    setBusy(true);
    try { await submitProposal(pid); toast("Proposal queued", "ok"); refresh(); if (openId) openLead(openId); }
    catch (e) { toast(e.message, "err"); } finally { setBusy(false); }
  };
  const onCreateLead = async (payload) => {
    await createLead(payload);
    toast("Lead created", "ok");
    refresh();
  };
  const onImportFile = async (file) => {
    setImporting(true);
    toast(`Uploading ${file.name}…`);
    try {
      const result = await importLeads(file);
      const parts = [`${result.created_count} lead(s) created`];
      if (result.failed_count) parts.push(`${result.failed_count} row(s) skipped`);
      toast(parts.join(", "), result.failed_count ? "warn" : "ok");
      refresh();
    } catch (e) {
      toast("Import failed: " + e.message, "err");
    } finally {
      setImporting(false);
    }
  };
  const onUpdateStatus = async (newStatus) => {
    if (!openId) return;
    setBusy(true);
    try {
      await updateLeadStatus(openId, newStatus);
      toast(`Status → ${newStatus}`, "ok");
      await openLead(openId);
      refresh();
    } catch (e) {
      toast("Status change failed: " + e.message, "err");
    } finally {
      setBusy(false);
    }
  };
  const onSubmitCommunication = async (cid) => {
    setBusy(true);
    try { await submitCommunication(cid); toast("Email queued", "ok"); refresh(); if (openId) openLead(openId); }
    catch (e) { toast(e.message, "err"); } finally { setBusy(false); }
  };

  return (
    <div className="min-h-screen">
      {/* Toasts */}
      <div className="fixed top-4 right-4 z-50 space-y-2 w-80">
        {toasts.map((t) => (
          <div key={t.id} className={`${TOAST_COLORS[t.kind]} text-white px-4 py-3 rounded-lg shadow text-sm`}>
            {t.msg}
          </div>
        ))}
      </div>

      {/* Header */}
      <header className="bg-slate-900 text-white px-6 py-4 flex items-center justify-between sticky top-0 z-30">
        <div>
          <h1 className="text-xl font-semibold">Cravent AI — CEO Dashboard</h1>
          <p className="text-xs text-slate-400">Lead intelligence · Research · Proposals · Approvals</p>
        </div>
        <div className="flex items-center gap-4">
          <span className="text-xs text-slate-400">{lastUpdated}</span>
          <div className="relative">
            <span className="text-2xl">🔔</span>
            {newCount > 0 && (
              <span className="absolute -top-2 -right-2 bg-red-500 text-white text-xs rounded-full px-1.5">
                {newCount}
              </span>
            )}
          </div>
          {role === "admin" && (
            <button
              onClick={() => setAdminOpen(true)}
              className="text-xs bg-white/15 hover:bg-white/25 px-2 py-1 rounded"
            >
              ⚙ Admin
            </button>
          )}
          <span className="text-xs text-slate-400">
            {user?.primaryEmailAddress?.emailAddress || user?.fullName}
          </span>
          <UserButton afterSignOutUrl="/" />
        </div>
      </header>

      <main className="p-6 max-w-7xl mx-auto space-y-6">
        <StatCards stats={stats} />
        <div className="grid lg:grid-cols-3 gap-6">
          <LeadProgress stats={stats} />
          <Approvals approvals={approvals} onApprove={onApprove} onReject={onReject} />
        </div>
        <MarketingContent toast={toast} />
        <LeadsTable
          leads={leads}
          statusFilter={statusFilter}
          onFilter={setStatusFilter}
          sourceFilter={sourceFilter}
          onSourceFilter={setSourceFilter}
          onOpen={openLead}
          onRefresh={refresh}
          query={query}
          onQuery={setQuery}
          onAddLead={() => setAddLeadOpen(true)}
          onImportFile={onImportFile}
          importing={importing}
        />
      </main>

      {addLeadOpen && (
        <AddLeadModal onClose={() => setAddLeadOpen(false)} onCreate={onCreateLead} />
      )}

      {adminOpen && <AdminPanel onClose={() => setAdminOpen(false)} toast={toast} />}

      {openId && (
        <LeadDrawer
          detail={detail}
          loading={detailLoading}
          onClose={closeDrawer}
          onAct={onAct}
          onSubmitProposal={onSubmitProposal}
          onSubmitCommunication={onSubmitCommunication}
          onUpdateStatus={onUpdateStatus}
          busy={busy}
        />
      )}
    </div>
  );
}
