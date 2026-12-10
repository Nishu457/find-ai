import React from 'react';
import { AlertCircle, CheckCircle2, Clock, Cpu } from 'lucide-react';
import type { AgentExecutionLog } from '../types';

export const AgentTimeline: React.FC<{ logs: AgentExecutionLog[] }> = ({ logs }) => {
  if (!logs.length) {
    return (
      <div className="rounded-xl border border-slate-800 bg-navy-950/60 p-6 text-center text-sm text-slate-400">
        No agent execution events recorded yet.
      </div>
    );
  }

  return (
    <ol className="space-y-3" aria-label="Agent execution timeline">
      {logs.map((log, idx) => {
        const icon =
          log.status === 'completed' ? (
            <CheckCircle2 className="h-4 w-4 text-emerald-400" aria-hidden="true" />
          ) : log.status === 'failed' ? (
            <AlertCircle className="h-4 w-4 text-rose-400" aria-hidden="true" />
          ) : (
            <Clock className="h-4 w-4 text-electric-400" aria-hidden="true" />
          );

        const timeLabel = new Date(log.timestamp).toLocaleTimeString([], {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        });

        return (
          <li
            key={`${log.agent_id}-${idx}-${log.timestamp}`}
            className="flex items-start gap-3 rounded-xl border border-slate-800/90 bg-navy-950/70 p-3.5"
          >
            <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-navy-800">
              {icon}
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Cpu className="h-3.5 w-3.5 text-violet-400" aria-hidden="true" />
                  <span className="text-sm font-semibold text-white">{log.agent_name}</span>
                  <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] uppercase tracking-wider text-slate-300">
                    {log.status}
                  </span>
                </div>
                <span className="text-xs text-slate-400">
                  {timeLabel} {log.duration_ms > 0 ? `(${log.duration_ms}ms)` : ''}
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-300">{log.responsibility}</p>
              {log.error_message && (
                <p className="mt-1 text-xs text-rose-300">Error: {log.error_message}</p>
              )}
              {Object.keys(log.output_summary || {}).length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {Object.entries(log.output_summary).map(([k, v]) => (
                    <span
                      key={k}
                      className="rounded-md border border-slate-800 bg-navy-900 px-2 py-0.5 text-[11px] text-slate-300"
                    >
                      <strong className="text-slate-400">{k}:</strong> {String(v)}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
};
