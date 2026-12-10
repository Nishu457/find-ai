import React, { useEffect, useState } from 'react';
import { KeyRound, MapPin, PackageCheck } from 'lucide-react';
import { api } from '../api/client';
import { StatusBadge } from '../components/StatusBadge';
import type { RecoveryRecord } from '../types';

export const RecoveryCenterPage: React.FC = () => {
  const [records, setRecords] = useState<RecoveryRecord[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<{ items: RecoveryRecord[] }>('/api/recovery')
      .then((res) => setRecords(res.items))
      .finally(() => setLoading(false));
  }, []);

  return (
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2">
          <PackageCheck className="h-6 w-6 text-emerald-400" aria-hidden="true" />
          Recovery Center
        </h1>
        <p className="text-sm text-slate-400">
          Track verified ownership claims, administrator approvals, and campus security handover desks.
        </p>
      </div>

      {loading ? (
        <div className="glass-card p-8 text-center text-sm text-slate-400">Loading recovery records...</div>
      ) : records.length === 0 ? (
        <div className="glass-card p-8 text-center text-sm text-slate-400">
          No recovery requests yet. Complete ownership verification on a candidate match to start recovery.
        </div>
      ) : (
        <div className="space-y-4">
          {records.map((rec) => (
            <article key={rec.id} className="glass-card p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="text-xs text-slate-400">Recovery ID: {rec.id}</span>
                  <h2 className="text-base font-bold text-white">Investigation {rec.investigation_id}</h2>
                </div>
                <StatusBadge status={rec.status} />
              </div>
              <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
                <span className="inline-flex items-center gap-1.5">
                  <MapPin className="h-3.5 w-3.5 text-electric-400" aria-hidden="true" />
                  Handover Desk: <strong>{rec.handover_location}</strong>
                </span>
                <span>Verification: {rec.verification_status}</span>
                {rec.handover_code && (
                  <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#D4F53C]/40 bg-[#D4F53C]/10 px-2.5 py-1 text-[#D4F53C]">
                    <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
                    Pickup Code: <strong className="font-mono tracking-wider">{rec.handover_code}</strong>
                  </span>
                )}
                {rec.recovered_at && (
                  <span className="text-emerald-300">
                    Recovered: {new Date(rec.recovered_at).toLocaleString()}
                  </span>
                )}
              </div>
              {rec.admin_notes && (
                <p className="text-xs text-slate-400 border-t border-slate-800 pt-2">
                  Admin Notes: {rec.admin_notes}
                </p>
              )}
            </article>
          ))}
        </div>
      )}
    </main>
  );
};
