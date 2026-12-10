import React, { useEffect, useState } from 'react';
import { Bot, RefreshCw } from 'lucide-react';
import { useParams } from 'react-router-dom';
import { api, getErrorMessage } from '../api/client';
import { AgentTimeline } from '../components/AgentTimeline';
import { AlertBanner } from '../components/AlertBanner';
import { CandidateMatchCard } from '../components/CandidateMatchCard';
import type { AgentExecutionLog, Investigation } from '../types';

export const InvestigationRoomPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [inv, setInv] = useState<Investigation | null>(null);
  const [liveLogs, setLiveLogs] = useState<AgentExecutionLog[]>([]);
  const [retrying, setRetrying] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!id) return;
    api
      .get<Investigation>(`/api/investigations/${id}`)
      .then((data) => {
        setInv(data);
        setLiveLogs(data.agent_logs);
      })
      .catch((err) => setError(getErrorMessage(err, 'Failed to load investigation')));
  }, [id]);

  // Subscribe to SSE using a short-lived ticket so long-lived JWTs never appear in URLs.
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
            // Ignore SSE keepalive frames.
          }
        };
      })
      .catch(() => {
        // Initial GET already populates historical agent logs.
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
      setError(getErrorMessage(err, 'Retry failed'));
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
          <button type="button" onClick={handleRetry} disabled={retrying} aria-busy={retrying} className="btn-secondary">
            <RefreshCw className={`h-4 w-4 ${retrying ? 'animate-spin' : ''}`} aria-hidden="true" />
            Re-run Investigation
          </button>
        )}
      </div>

      <AlertBanner variant="error" message={error} />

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
            <AlertBanner
              variant="warning"
              message={`${inv.ai_error} Deterministic matching and agent orchestration remain fully operational.`}
            />
          )}

          <div className="grid gap-6 lg:grid-cols-12">
            <section className="lg:col-span-7 space-y-4">
              <h2 className="text-lg font-bold text-white">Candidate Matches ({inv.candidates.length})</h2>
              {inv.candidates.length === 0 ? (
                <div className="glass-card p-6 text-sm text-slate-400">
                  No found items matched yet. You will be notified automatically when a new found report matches.
                </div>
              ) : (
                inv.candidates.map((cand, idx) => (
                  <CandidateMatchCard
                    key={cand.found_report_id}
                    investigationId={inv.id}
                    candidate={cand}
                    rank={idx + 1}
                  />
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
