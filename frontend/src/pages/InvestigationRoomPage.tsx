import React, { useEffect, useState } from 'react';
import { Bot, Eye, KeyRound, RefreshCw } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api/client';
import { AgentTimeline } from '../components/AgentTimeline';
import type { AgentExecutionLog, Investigation } from '../types';

export const InvestigationRoomPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [inv, setInv] = useState<Investigation | null>(null);
  const [liveLogs, setLiveLogs] = useState<AgentExecutionLog[]>([]);
  const [retrying, setRetrying] = useState(false);
  const [error, setError] = useState('');

  const loadInvestigation = async () => {
    if (!id) return;
    try {
      const data = await api.get<Investigation>(`/api/investigations/${id}`);
      setInv(data);
      setLiveLogs(data.agent_logs);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load investigation');
    }
  };

  useEffect(() => {
    loadInvestigation();
  }, [id]);

  // Subscribe to SSE for real-time backend agent events using a short-lived ticket
  useEffect(() => {
    if (!id) return;
    let source: EventSource | null = null;
    let cancelled = false;

    api
      .post<{ ticket: string }>('/api/auth/sse-ticket')
      .then(({ ticket }) => {
        if (cancelled) return;
        source = new EventSource(`/api/investigations/${id}/stream?token=${encodeURIComponent(ticket)}`);
        source.onmessage = (evt) => {
          try {
            const parsed = JSON.parse(evt.data) as AgentExecutionLog;
            setLiveLogs((prev) => {
              const exists = prev.some(
                (p) => p.agent_id === parsed.agent_id && p.status === parsed.status && p.timestamp === parsed.timestamp
              );
              return exists ? prev : [...prev, parsed];
            });
          } catch {
            // ignore keepalive
          }
        };
      })
      .catch(() => {
        // fallback silently if SSE ticket fails
      });

    return () => {
      cancelled = true;
      source?.close();
    };
  }, [id]);

  const handleRetry = async () => {
    if (!inv) return;
    setRetrying(true);
    try {
      const updated = await api.post<Investigation>(`/api/investigations/run/${inv.lost_report_id}`);
      setInv(updated);
      setLiveLogs(updated.agent_logs);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Retry failed');
    } finally {
      setRetrying(false);
    }
  };

  return (
    <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Bot className="h-6 w-6 text-violet-400" aria-hidden="true" />
            AI Investigation Room
          </h1>
          <p className="text-sm text-slate-400">
            Real-time multi-agent orchestration timeline and hybrid scoring breakdown.
          </p>
        </div>
        {inv && (
          <button type="button" onClick={handleRetry} disabled={retrying} className="btn-secondary">
            <RefreshCw className={`h-4 w-4 ${retrying ? 'animate-spin' : ''}`} aria-hidden="true" />
            Re-run Investigation
          </button>
        )}
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      {inv && (
        <>
          <section className="glass-card p-5 flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-white">{inv.lost_report.title}</h2>
                <span className="rounded-full bg-navy-800 border border-slate-700 px-2.5 py-0.5 text-xs text-electric-400">
                  AI Mode: {inv.ai_mode}
                </span>
              </div>
              <p className="text-xs text-slate-300">{inv.summary}</p>
            </div>
            <div className="text-xs text-slate-400">Investigation ID: {inv.id}</div>
          </section>

          {inv.ai_error && (
            <div role="status" className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-xs text-amber-200">
              {inv.ai_error} Deterministic matching and agent orchestration remain fully operational.
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-12">
            <section className="lg:col-span-7 space-y-4">
              <h2 className="text-lg font-bold text-white">
                Candidate Matches ({inv.candidates.length})
              </h2>
              {inv.candidates.length === 0 ? (
                <div className="glass-card p-6 text-sm text-slate-400">
                  No found items matched yet. You will be notified automatically when a new found report matches.
                </div>
              ) : (
                inv.candidates.map((cand, idx) => (
                  <article key={cand.found_report_id} className="glass-card p-5 space-y-4">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <span className="text-[11px] font-semibold uppercase tracking-wider text-violet-400">
                          Rank #{idx + 1}
                        </span>
                        <h3 className="text-base font-bold text-white">{cand.found_report.title}</h3>
                        <p className="text-xs text-slate-400">
                          {cand.found_report.location_name} • {new Date(cand.found_report.occurred_at).toLocaleString()}
                        </p>
                      </div>
                      <div className="text-right">
                        <div className="text-2xl font-extrabold text-electric-400">
                          {cand.score_breakdown.final_score}%
                        </div>
                        <div className="text-xs font-medium text-slate-200">
                          {cand.score_breakdown.classification}
                        </div>
                      </div>
                    </div>

                    <div className="space-y-1.5 text-xs">
                      {Object.entries(cand.score_breakdown.explanations).map(([k, v]) => (
                        <div key={k} className="flex gap-2 text-slate-300">
                          <span className="w-20 shrink-0 font-semibold uppercase text-slate-400">{k}:</span>
                          <span>{v}</span>
                        </div>
                      ))}
                    </div>

                    {cand.conflicting_evidence.length > 0 && (
                      <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
                        <strong>Conflicting Evidence:</strong> {cand.conflicting_evidence.join(' • ')}
                      </div>
                    )}

                    {cand.requires_additional_info && (
                      <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
                        Multiple or ambiguous candidates detected. Complete visual comparison and ownership verification to confirm.
                      </div>
                    )}

                    <div className="flex flex-wrap gap-2.5 pt-1">
                      <Link to={`/compare/${inv.id}/${cand.found_report_id}`} className="btn-secondary text-xs">
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        Visual Comparison Room
                      </Link>
                      <Link to={`/verify/${inv.id}/${cand.found_report_id}`} className="btn-primary text-xs">
                        <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
                        Start Ownership Verification
                      </Link>
                    </div>
                  </article>
                ))
              )}
            </section>

            <section className="lg:col-span-5 space-y-4">
              <h2 className="text-lg font-bold text-white">Live Multi-Agent Timeline</h2>
              <AgentTimeline logs={liveLogs} />
            </section>
          </div>
        </>
      )}
    </main>
  );
};
