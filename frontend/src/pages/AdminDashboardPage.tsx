import React, { useEffect, useState } from 'react';
import { Shield } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api, getErrorMessage } from '../api/client';
import { AdminAuditLocationsPanel } from '../components/AdminAuditLocationsPanel';
import { AlertBanner } from '../components/AlertBanner';
import { RecoveryQueuePanel } from '../components/RecoveryQueuePanel';
import { DEFAULT_CAMPUS_COORDS, DEFAULT_HANDOVER_LOCATION } from '../constants';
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
      setError(getErrorMessage(err, 'Failed to load admin console'));
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleDecision = async (recoveryId: string, decision: 'approve' | 'reject') => {
    try {
      await api.post(`/api/recovery/${recoveryId}/admin-decision`, {
        decision,
        handover_location: DEFAULT_HANDOVER_LOCATION,
      });
      await loadAll();
    } catch (err) {
      setError(getErrorMessage(err, 'Decision failed'));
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
      setError(getErrorMessage(err, 'Handover confirmation failed'));
    }
  };

  const handleAddLocation = async (name: string, zone: string) => {
    await api.post('/api/admin/locations', {
      name,
      zone,
      latitude: DEFAULT_CAMPUS_COORDS.latitude,
      longitude: DEFAULT_CAMPUS_COORDS.longitude,
      handover_desk: true,
    });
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
                <Tooltip contentStyle={{ backgroundColor: '#0B0F14', borderColor: '#0B1A5C', color: '#FFFFFF' }} />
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

      <AdminAuditLocationsPanel
        lostReports={lostReports}
        foundReports={foundReports}
        locations={locations}
        auditLogs={auditLogs}
        onAddLocation={handleAddLocation}
      />
    </main>
  );
};
