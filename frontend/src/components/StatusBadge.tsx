import React from 'react';

const STYLES: Record<string, string> = {
  REPORTED: 'bg-slate-800 text-slate-200 border-slate-700',
  INVESTIGATING: 'bg-electric-500/15 text-electric-400 border-electric-500/30',
  CANDIDATE_FOUND: 'bg-violet-500/15 text-violet-400 border-violet-500/30',
  VERIFICATION_PENDING: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  VERIFIED: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  ESCALATED_TO_ADMIN: 'bg-orange-500/15 text-orange-300 border-orange-500/30',
  ADMIN_APPROVED: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30',
  HANDOVER_SCHEDULED: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  RECOVERED: 'bg-emerald-600/25 text-emerald-200 border-emerald-400/50',
  REJECTED: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
};

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const cls = STYLES[status] || STYLES.REPORTED;
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${cls}`}>
      {status.replace(/_/g, ' ')}
    </span>
  );
};
