import React, { useEffect, useState } from 'react';
import { ArrowLeft, KeyRound } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api/client';
import { VisualComparisonCard } from '../components/VisualComparisonCard';
import type { Investigation } from '../types';

export const VisualComparisonPage: React.FC = () => {
  const { investigationId, candidateId } = useParams<{ investigationId: string; candidateId: string }>();
  const [inv, setInv] = useState<Investigation | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!investigationId) return;
    api
      .get<Investigation>(`/api/investigations/${investigationId}`)
      .then(setInv)
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load visual comparison'));
  }, [investigationId]);

  const candidate = inv?.candidates.find((c) => c.found_report_id === candidateId);

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to={`/investigations/${investigationId}`} className="text-xs text-electric-400 hover:underline inline-flex items-center gap-1 mb-1">
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" /> Back to Investigation Room
          </Link>
          <h1 className="text-2xl font-bold text-white">Visual Comparison Room</h1>
          <p className="text-sm text-slate-400">
            Side-by-side forensic inspection separating matching cues, conflicts, and uncertain attributes.
          </p>
        </div>
        {inv && candidate && (
          <Link to={`/verify/${inv.id}/${candidate.found_report_id}`} className="btn-primary">
            <KeyRound className="h-4 w-4" aria-hidden="true" />
            Proceed to Ownership Verification
          </Link>
        )}
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
          {error}
        </div>
      )}

      {inv && candidate ? (
        <>
          <div className="glass-card p-5 flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="text-xs uppercase tracking-wider text-slate-400">Overall Match Confidence</span>
              <div className="flex items-baseline gap-2">
                <span className="text-3xl font-extrabold text-electric-400">
                  {candidate.score_breakdown.final_score}%
                </span>
                <span className="text-sm font-semibold text-white">
                  ({candidate.score_breakdown.classification})
                </span>
              </div>
            </div>
            <p className="text-xs text-slate-300 max-w-xl">{candidate.visual_comparison.summary}</p>
          </div>
          <VisualComparisonCard lostReport={inv.lost_report} candidate={candidate} />
        </>
      ) : !error ? (
        <div className="glass-card p-8 text-center text-sm text-slate-400">Loading comparison...</div>
      ) : null}
    </main>
  );
};
