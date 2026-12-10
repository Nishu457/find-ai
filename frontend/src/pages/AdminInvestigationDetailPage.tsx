import React, { useEffect, useState } from 'react';
import { ArrowLeft } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api/client';
import { AgentTimeline } from '../components/AgentTimeline';
import { StatusBadge } from '../components/StatusBadge';
import { VisualComparisonCard } from '../components/VisualComparisonCard';
import type { Investigation } from '../types';

export const AdminInvestigationDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [inv, setInv] = useState<Investigation | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!id) return;
    api
      .get<Investigation>(`/api/investigations/${id}`)
      .then(setInv)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load detail'));
  }, [id]);

  return (
    <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 space-y-6">
      <Link to="/admin" className="text-xs text-electric-400 hover:underline inline-flex items-center gap-1">
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" /> Back to Admin Dashboard
      </Link>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      {inv && (
        <>
          <section className="glass-card p-6 flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="text-xs text-slate-400">Investigation ID: {inv.id}</span>
              <h1 className="text-2xl font-bold text-white">{inv.lost_report.title}</h1>
              <p className="text-xs text-slate-300 mt-1">{inv.summary}</p>
            </div>
            <StatusBadge status={inv.lost_report.status} />
          </section>

          {inv.candidates[0] && (
            <section className="space-y-4">
              <h2 className="text-lg font-bold text-white">Top Candidate Visual &amp; Evidence Comparison</h2>
              <VisualComparisonCard lostReport={inv.lost_report} candidate={inv.candidates[0]} />
            </section>
          )}

          <section className="space-y-4">
            <h2 className="text-lg font-bold text-white">Agent Execution Audit Timeline</h2>
            <AgentTimeline logs={inv.agent_logs} />
          </section>
        </>
      )}
    </main>
  );
};
