import React, { useEffect, useState } from 'react';
import { MapPin, Shield } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api/client';
import { AlertBanner } from '../components/AlertBanner';
import { RecoveryQueuePanel } from '../components/RecoveryQueuePanel';
import { StatusBadge } from '../components/StatusBadge';
import type { Investigation, RecoveryRecord, Report } from '../types';

interface AdminOverview {
  metrics: {
    total_lost_reports: number;
    total_found_reports: number;
    total_investigations: number;
    pending_admin_approvals: number;
    recovered_items: number;
  };
  suspicious_activity: { user_id: string; lost_report_count: number }[];
}

export const AdminDashboardPage: React.FC = () => {
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [recoveries, setRecoveries] = useState<RecoveryRecord[]>([]);
  const [lostReports, setLostReports] = useState<Report[]>([]);
  const [foundReports, setFoundReports] = useState<Report[]>([]);
  const [auditLogs, setAuditLogs] = useState<
    { id: string; actor_id: string; actor_role: string; action: string; target_id: string; created_at: string }[]
  >([]);
  const [locations, setLocations] = useState<{ id: string; name: string; zone: string; handover_desk: boolean }[]>([]);
  const [locName, setLocName] = useState('');
  const [locZone, setLocZone] = useState('');
  const [error, setError] = useState('');

  const loadAll = async () => {
    try {
      const [ov, inv, rec, lost, found, aud, locs] = await Promise.all([
        api.get<AdminOverview>('/api/admin/overview'),
        api.get<{ items: Investigation[] }>('/api/investigations?limit=50'),
        api.get<{ items: RecoveryRecord[] }>('/api/recovery'),
        api.get<{ items: Report[] }>('/api/reports?report_type=lost&limit=50'),
        api.get<{ items: Report[] }>('/api/reports?report_type=found&limit=50'),
        api.get<{ items: { id: string; actor_id: string; actor_role: string; action: string; target_id: string; created_at: string }[] }>('/api/admin/audit-logs'),
        api.get<{ items: { id: string; name: string; zone: string; handover_desk: boolean }[] }>('/api/admin/locations'),
      ]);
      setOverview(ov);
      setInvestigations(inv.items);
      setRecoveries(rec.items);
      setLostReports(lost.items);
      setFoundReports(found.items);
      setAuditLogs(aud.items);
      setLocations(locs.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load admin console');
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleDecision = async (recoveryId: string, decision: 'approve' | 'reject') => {
    try {
      await api.post(`/api/recovery/${recoveryId}/admin-decision`, {
        decision,
        handover_location: 'Central Campus Security Desk',
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Decision failed');
    }
  };

  const handleConfirmHandover = async (recoveryId: string, handoverCode?: string) => {
    try {
      await api.post(
        `/api/recovery/${recoveryId}/confirm-handover`,
        handoverCode ? { handover_code: handoverCode } : undefined
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Handover confirmation failed');
    }
  };

  const handleAddLocation = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!locName.trim() || !locZone.trim()) return;
    await api.post('/api/admin/locations', {
      name: locName,
      zone: locZone,
      latitude: 12.9716,
      longitude: 77.5946,
      handover_desk: true,
    });
    setLocName('');
    setLocZone('');
    await loadAll();
  };

  const chartData = overview
    ? [
        { name: 'Lost', count: overview.metrics.total_lost_reports },
        { name: 'Found', count: overview.metrics.total_found_reports },
        { name: 'Investigations', count: overview.metrics.total_investigations },
        { name: 'Pending', count: overview.metrics.pending_admin_approvals },
        { name: 'Recovered', count: overview.metrics.recovered_items },
      ]
    : [];

  return (
    <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <Shield className="h-6 w-6 text-violet-400" aria-hidden="true" />
          Admin Investigation Center
        </h1>
        <p className="text-sm text-slate-400">
          Review candidate matches, inspect agent logs, approve verified claims, and confirm handovers.
        </p>
      </div>

      <AlertBanner variant="error" message={error} />

      {overview && (
        <div className="grid gap-4 sm:grid-cols-5">
          {[
            ['Lost Reports', overview.metrics.total_lost_reports],
            ['Found Reports', overview.metrics.total_found_reports],
            ['Investigations', overview.metrics.total_investigations],
            ['Pending Approvals', overview.metrics.pending_admin_approvals],
            ['Recovered Items', overview.metrics.recovered_items],
          ].map(([label, val]) => (
            <div key={String(label)} className="glass-card p-4">
              <p className="text-xs text-slate-400">{label}</p>
              <p className="mt-1 text-2xl font-extrabold text-white">{val}</p>
            </div>
          ))}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <RecoveryQueuePanel
          recoveries={recoveries}
          onDecision={handleDecision}
          onConfirmHandover={handleConfirmHandover}
        />

        <section className="glass-card p-5 lg:col-span-5 space-y-3">
          <h2 className="text-base font-bold text-white">Campus Case Analytics</h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0B0F14', borderColor: '#0B1A5C', color: '#FFFFFF' }}
                />
                <Bar dataKey="count" fill="#2F5BFF" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      <section className="glass-card p-5 space-y-4">
        <h2 className="text-base font-bold text-white">All Investigations ({investigations.length})</h2>
        <div className="grid gap-3 md:grid-cols-2">
          {investigations.map((inv) => (
            <Link
              key={inv.id}
              to={`/admin/investigations/${inv.id}`}
              className="rounded-xl border border-slate-800 bg-navy-950/70 p-4 hover:border-electric-500/40 transition block"
            >
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-semibold text-white text-sm">{inv.lost_report.title}</h3>
                <span className="text-xs text-electric-400">Inspect Details →</span>
              </div>
              <p className="text-xs text-slate-400 mt-1">
                {inv.id} • {inv.candidates.length} candidate(s) • {inv.agent_logs.length} agent events
              </p>
            </Link>
          ))}
        </div>
      </section>

      <div className="grid gap-6 md:grid-cols-2">
        <section className="glass-card p-5 space-y-3">
          <h2 className="text-base font-bold text-white">Lost &amp; Found Inventory</h2>
          <p className="text-xs text-slate-400">
            Lost: {lostReports.length} | Found: {foundReports.length}
          </p>
          <div className="max-h-56 overflow-y-auto space-y-2 text-xs">
            {[...lostReports, ...foundReports].map((r) => (
              <div key={r.id} className="flex items-center justify-between border-b border-slate-800/70 pb-1.5">
                <span className="text-slate-200">
                  [{r.report_type.toUpperCase()}] {r.title}
                </span>
                <StatusBadge status={r.status} />
              </div>
            ))}
          </div>
        </section>

        <section className="glass-card p-5 space-y-3">
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <MapPin className="h-4 w-4 text-electric-400" aria-hidden="true" />
            Campus Locations &amp; Handover Desks
          </h2>
          <form onSubmit={handleAddLocation} className="flex gap-2">
            <input
              type="text"
              placeholder="Location name"
              value={locName}
              onChange={(e) => setLocName(e.target.value)}
              className="input-field text-xs"
            />
            <input
              type="text"
              placeholder="Zone"
              value={locZone}
              onChange={(e) => setLocZone(e.target.value)}
              className="input-field text-xs"
            />
            <button type="submit" className="btn-secondary text-xs shrink-0">
              Add
            </button>
          </form>
          <ul className="space-y-1.5 text-xs text-slate-300">
            {locations.map((l) => (
              <li key={l.id} className="flex justify-between border-b border-slate-800/60 pb-1">
                <span>{l.name} ({l.zone})</span>
                {l.handover_desk && <span className="text-emerald-400">Handover Desk</span>}
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="glass-card p-5 space-y-3">
        <h2 className="text-base font-bold text-white">Security Audit Trail</h2>
        <div className="max-h-60 overflow-y-auto space-y-1.5 text-xs">
          {auditLogs.map((a) => (
            <div key={a.id} className="flex flex-wrap justify-between gap-2 border-b border-slate-800/60 pb-1.5 text-slate-300">
              <span>
                <strong className="text-electric-400">{a.action}</strong> by {a.actor_id} ({a.actor_role}) → {a.target_id}
              </span>
              <span className="text-slate-500">{new Date(a.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
};
