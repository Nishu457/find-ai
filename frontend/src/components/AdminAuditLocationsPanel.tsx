import React, { useState } from 'react';
import { MapPin } from 'lucide-react';
import { StatusBadge } from './StatusBadge';
import type { Report } from '../types';

interface AuditEntry {
  id: string;
  actor_id: string;
  actor_role: string;
  action: string;
  target_id: string;
  created_at: string;
}

interface CampusLocation {
  id: string;
  name: string;
  zone: string;
  handover_desk: boolean;
}

interface AdminAuditLocationsPanelProps {
  lostReports: Report[];
  foundReports: Report[];
  locations: CampusLocation[];
  auditLogs: AuditEntry[];
  onAddLocation: (name: string, zone: string) => Promise<void>;
}

export const AdminAuditLocationsPanel: React.FC<AdminAuditLocationsPanelProps> = ({
  lostReports,
  foundReports,
  locations,
  auditLogs,
  onAddLocation,
}) => {
  const [locName, setLocName] = useState('');
  const [locZone, setLocZone] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!locName.trim() || !locZone.trim()) return;
    await onAddLocation(locName, locZone);
    setLocName('');
    setLocZone('');
  };

  return (
    <>
      <div className="grid gap-6 md:grid-cols-2">
        <section className="glass-card p-5 space-y-3">
          <h2 className="text-base font-bold text-white">Lost &amp; Found Inventory</h2>
          <p className="text-xs text-slate-400">
            Lost: {lostReports.length} | Found: {foundReports.length}
          </p>
          <div className="max-h-56 overflow-y-auto space-y-2 text-xs">
            {[...lostReports, ...foundReports].map((r) => (
              <div key={r.id} className="flex items-center justify-between border-b border-slate-800/70 pb-1.5">
                <span className="text-slate-200">
                  [{r.report_type.toUpperCase()}] {r.title}
                </span>
                <StatusBadge status={r.status} />
              </div>
            ))}
          </div>
        </section>

        <section className="glass-card p-5 space-y-3">
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <MapPin className="h-4 w-4 text-electric-400" aria-hidden="true" />
            Campus Locations &amp; Handover Desks
          </h2>
          <form onSubmit={handleSubmit} className="flex gap-2">
            <label htmlFor="admin-loc-name" className="sr-only">
              Location name
            </label>
            <input
              id="admin-loc-name"
              type="text"
              placeholder="Location name"
              value={locName}
              onChange={(e) => setLocName(e.target.value)}
              className="input-field text-xs"
            />
            <label htmlFor="admin-loc-zone" className="sr-only">
              Campus zone
            </label>
            <input
              id="admin-loc-zone"
              type="text"
              placeholder="Zone"
              value={locZone}
              onChange={(e) => setLocZone(e.target.value)}
              className="input-field text-xs"
            />
            <button type="submit" className="btn-secondary text-xs shrink-0">
              Add
            </button>
          </form>
          <ul className="space-y-1.5 text-xs text-slate-300">
            {locations.map((l) => (
              <li key={l.id} className="flex justify-between border-b border-slate-800/60 pb-1">
                <span>
                  {l.name} ({l.zone})
                </span>
                {l.handover_desk && <span className="text-emerald-400">Handover Desk</span>}
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="glass-card p-5 space-y-3">
        <h2 className="text-base font-bold text-white">Security Audit Trail</h2>
        <div className="max-h-60 overflow-y-auto space-y-1.5 text-xs">
          {auditLogs.map((a) => (
            <div key={a.id} className="flex flex-wrap justify-between gap-2 border-b border-slate-800/60 pb-1.5 text-slate-300">
              <span>
                <strong className="text-electric-400">{a.action}</strong> by {a.actor_id} ({a.actor_role}) → {a.target_id}
              </span>
              <span className="text-slate-400">{new Date(a.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </section>
    </>
  );
};
