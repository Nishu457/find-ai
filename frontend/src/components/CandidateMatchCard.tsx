import React from 'react';
import { Eye, KeyRound } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { CandidateMatch } from '../types';

interface CandidateMatchCardProps {
  investigationId: string;
  candidate: CandidateMatch;
  rank: number;
}

export const CandidateMatchCard: React.FC<CandidateMatchCardProps> = ({
  investigationId,
  candidate,
  rank,
}) => (
  <article className="glass-card p-5 space-y-4">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <span className="text-[11px] font-semibold uppercase tracking-wider text-violet-400">
          Rank #{rank}
        </span>
        <h3 className="text-base font-bold text-white">{candidate.found_report.title}</h3>
        <p className="text-xs text-slate-400">
          {candidate.found_report.location_name} • {new Date(candidate.found_report.occurred_at).toLocaleString()}
        </p>
      </div>
      <div className="text-right">
        <div className="text-2xl font-extrabold text-electric-400">
          {candidate.score_breakdown.final_score}%
        </div>
        <div className="text-xs font-medium text-slate-200">
          {candidate.score_breakdown.classification}
        </div>
      </div>
    </div>

    <div className="space-y-1.5 text-xs">
      {Object.entries(candidate.score_breakdown.explanations).map(([k, v]) => (
        <div key={k} className="flex gap-2 text-slate-300">
          <span className="w-20 shrink-0 font-semibold uppercase text-slate-400">{k}:</span>
          <span>{v}</span>
        </div>
      ))}
    </div>

    {candidate.conflicting_evidence.length > 0 && (
      <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
        <strong>Conflicting Evidence:</strong> {candidate.conflicting_evidence.join(' • ')}
      </div>
    )}

    {candidate.requires_additional_info && (
      <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
        Multiple or ambiguous candidates detected. Complete visual comparison and ownership verification to confirm.
      </div>
    )}

    <div className="flex flex-wrap gap-2.5 pt-1">
      <Link to={`/compare/${investigationId}/${candidate.found_report_id}`} className="btn-secondary text-xs">
        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
        Visual Comparison Room
      </Link>
      <Link to={`/verify/${investigationId}/${candidate.found_report_id}`} className="btn-primary text-xs">
        <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
        Start Ownership Verification
      </Link>
    </div>
  </article>
);
