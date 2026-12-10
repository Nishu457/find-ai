import React, { useEffect, useState } from 'react';
import { Bot, FilePlus2, PackageCheck, Play, Search } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import type { Investigation, Report } from '../types';

export const DashboardPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [reports, setReports] = useState<Report[]>([]);
  const [investigations, setInvestigations] = useState<Investigation[]>([]);
  const [runningId, setRunningId] = useState<string | null>(null);
  const [error, setError] = useState('');

  const load = async () => {
    try {
      const [repRes, invRes] = await Promise.all([
        api.get<{ items: Report[] }>('/api/reports?mine=true&limit=50'),
        api.get<{ items: Investigation[] }>('/api/investigations?limit=20'),
      ]);
      setReports(repRes.items);
      setInvestigations(invRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard');
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleInvestigate = async (lostReportId: string) => {
    setRunningId(lostReportId);
    setError('');
    try {
      const inv = await api.post<Investigation>(`/api/investigations/run/${lostReportId}`);
      navigate(`/investigations/${inv.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to run investigation');
    } finally {
      setRunningId(null);
    }
  };

  const lostReports = reports.filter((r) => r.report_type === 'lost');
  const foundReports = reports.filter((r) => r.report_type === 'found');

  return (
    <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Welcome back, {user?.name}</h1>
          <p className="text-sm text-slate-400">
            Submit lost or found reports, launch multi-agent investigations, and track recovery.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link to="/report/lost" className="btn-primary">
            <FilePlus2 className="h-4 w-4" aria-hidden="true" />
            Report Lost Item
          </Link>
          <Link to="/report/found" className="btn-secondary">
            <PackageCheck className="h-4 w-4" aria-hidden="true" />
            Report Found Item
          </Link>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-200">
          {error}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="glass-card p-5">
          <p className="text-xs uppercase tracking-wider text-slate-400">My Lost Reports</p>
          <p className="mt-2 text-3xl font-bold text-white">{lostReports.length}</p>
        </div>
        <div className="glass-card p-5">
          <p className="text-xs uppercase tracking-wider text-slate-400">My Found Reports</p>
          <p className="mt-2 text-3xl font-bold text-white">{foundReports.length}</p>
        </div>
        <div className="glass-card p-5">
          <p className="text-xs uppercase tracking-wider text-slate-400">Active Investigations</p>
          <p className="mt-2 text-3xl font-bold text-electric-400">{investigations.length}</p>
        </div>
      </div>

      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-white">Your Reports</h2>
          <Link to="/matches" className="text-sm text-electric-400 hover:underline flex items-center gap-1">
            <Search className="h-3.5 w-3.5" aria-hidden="true" /> View Match Discovery
          </Link>
        </div>
        {reports.length === 0 ? (
          <div className="glass-card p-8 text-center text-sm text-slate-400">
            You haven&apos;t submitted any reports yet.
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {reports.map((rep) => (
              <article key={rep.id} className="glass-card p-5 flex flex-col justify-between gap-4">
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-md bg-navy-800 px-2 py-0.5 text-[11px] font-semibold uppercase text-electric-400">
                      {rep.report_type} • {rep.category}
                    </span>
                    <StatusBadge status={rep.status} />
                  </div>
                  <h3 className="text-base font-semibold text-white">{rep.title}</h3>
                  <p className="text-xs text-slate-300 line-clamp-2">{rep.description}</p>
                  <p className="text-xs text-slate-400">
                    Location: {rep.location_name} {rep.campus_zone ? `(${rep.campus_zone})` : ''}
                  </p>
                </div>
                {rep.report_type === 'lost' && (
                  <button
                    type="button"
                    disabled={runningId === rep.id}
                    onClick={() => handleInvestigate(rep.id)}
                    className="btn-primary w-full"
                  >
                    <Play className="h-4 w-4" aria-hidden="true" />
                    {runningId === rep.id ? 'Running 8 AI Agents...' : 'Run AI Investigation'}
                  </button>
                )}
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-4">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <Bot className="h-5 w-5 text-violet-400" aria-hidden="true" />
          Recent AI Investigations
        </h2>
        {investigations.length === 0 ? (
          <div className="glass-card p-6 text-sm text-slate-400">
            Run an AI investigation on any lost item above to see real-time multi-agent collaboration.
          </div>
        ) : (
          <div className="space-y-3">
            {investigations.map((inv) => (
              <Link
                key={inv.id}
                to={`/investigations/${inv.id}`}
                className="glass-card p-4 flex flex-wrap items-center justify-between gap-4 hover:border-electric-500/40 transition block"
              >
                <div>
                  <h3 className="font-semibold text-white">{inv.lost_report.title}</h3>
                  <p className="text-xs text-slate-400">
                    ID: {inv.id} • Mode: {inv.ai_mode} • {inv.candidates.length} candidate(s) evaluated
                  </p>
                </div>
                <span className="text-xs font-semibold text-electric-400">Open Investigation Room →</span>
              </Link>
            ))}
          </div>
        )}
      </section>
    </main>
  );
};
