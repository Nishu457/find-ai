import React, { useState } from 'react';
import { Check, KeyRound, X } from 'lucide-react';
import { StatusBadge } from './StatusBadge';
import type { RecoveryRecord } from '../types';

interface RecoveryQueuePanelProps {
  recoveries: RecoveryRecord[];
  onDecision: (recoveryId: string, decision: 'approve' | 'reject') => Promise<void>;
  onConfirmHandover: (recoveryId: string, handoverCode?: string) => Promise<void>;
}

export const RecoveryQueuePanel: React.FC<RecoveryQueuePanelProps> = ({
  recoveries,
  onDecision,
  onConfirmHandover,
}) => {
  const [codes, setCodes] = useState<Record<string, string>>({});

  return (
    <section className="glass-card p-5 lg:col-span-7 space-y-4">
      <h2 className="text-base font-bold text-white">Recovery Approvals &amp; Handover Queue</h2>
      {recoveries.length === 0 ? (
        <p className="text-xs text-slate-400">No recovery requests in queue.</p>
      ) : (
        <div className="space-y-3">
          {recoveries.map((rec) => (
            <div key={rec.id} className="rounded-xl border border-slate-800 bg-navy-950/70 p-4 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold text-white">
                  Case {rec.investigation_id} • {rec.handover_location}
                </span>
                <StatusBadge status={rec.status} />
              </div>

              {rec.handover_code && (
                <p className="text-xs text-slate-300 flex items-center gap-1.5">
                  <KeyRound className="h-3.5 w-3.5 text-[#D4F53C]" aria-hidden="true" />
                  Expected Pickup Code: <strong className="font-mono text-[#D4F53C]">{rec.handover_code}</strong>
                </p>
              )}

              <div className="flex flex-wrap items-center gap-2">
                {(rec.status === 'VERIFIED' || rec.status === 'ESCALATED_TO_ADMIN') && (
                  <>
                    <button
                      type="button"
                      onClick={() => onDecision(rec.id, 'approve')}
                      className="btn-primary text-xs py-1.5"
                    >
                      <Check className="h-3.5 w-3.5" aria-hidden="true" />
                      Approve Handover
                    </button>
                    <button
                      type="button"
                      onClick={() => onDecision(rec.id, 'reject')}
                      className="btn-secondary text-xs py-1.5 text-rose-300"
                    >
                      <X className="h-3.5 w-3.5" aria-hidden="true" />
                      Reject
                    </button>
                  </>
                )}
                {(rec.status === 'ADMIN_APPROVED' || rec.status === 'HANDOVER_SCHEDULED') && (
                  <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
                    <input
                      type="text"
                      aria-label={`Pickup code for ${rec.id}`}
                      placeholder="Enter 6-char pickup code"
                      value={codes[rec.id] || ''}
                      onChange={(e) => setCodes({ ...codes, [rec.id]: e.target.value })}
                      className="input-field py-1.5 text-xs w-44"
                    />
                    <button
                      type="button"
                      onClick={() => onConfirmHandover(rec.id, codes[rec.id])}
                      className="btn-primary text-xs py-1.5"
                    >
                      Confirm Handover (Mark RECOVERED)
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
};
