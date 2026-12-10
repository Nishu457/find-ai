import React, { useState } from 'react';
import { AlertTriangle, Check, HelpCircle, ImageOff } from 'lucide-react';
import type { CandidateMatch, Report } from '../types';

export const VisualComparisonCard: React.FC<{
  lostReport: Report;
  candidate: CandidateMatch;
}> = ({ lostReport, candidate }) => {
  const { found_report: found, visual_comparison: cmp } = candidate;
  const [brokenImages, setBrokenImages] = useState<Record<string, boolean>>({});

  return (
    <div className="space-y-6">
      <div className="grid gap-6 md:grid-cols-2">
        {[
          { label: 'Lost Item Report', item: lostReport, accent: 'border-electric-500/40' },
          { label: 'Found Candidate', item: found, accent: 'border-violet-500/40' },
        ].map(({ label, item, accent }) => (
          <div key={item.id} className={`glass-card overflow-hidden border ${accent}`}>
            <div className="border-b border-slate-800 px-4 py-3 flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-300">{label}</span>
              <span className="text-xs text-slate-400">{item.location_name}</span>
            </div>
            <div className="aspect-video w-full bg-navy-950 flex items-center justify-center overflow-hidden">
              {item.image_url && !brokenImages[item.id] ? (
                <img
                  src={item.image_url}
                  alt={`${label}: ${item.title}`}
                  onError={() => setBrokenImages((prev) => ({ ...prev, [item.id]: true }))}
                  className="h-full w-full object-contain transition-transform duration-300 hover:scale-[1.03]"
                />
              ) : (
                <div className="flex flex-col items-center gap-2 text-slate-500 p-6 text-center">
                  <ImageOff className="h-8 w-8" aria-hidden="true" />
                  <span className="text-xs">
                    {item.image_url ? 'Image unavailable — compared via extracted AI attributes' : 'No image uploaded — compared via extracted attributes'}
                  </span>
                </div>
              )}
            </div>
            <div className="p-4 space-y-2">
              <h3 className="font-semibold text-white">{item.title}</h3>
              <p className="text-xs text-slate-300">{item.description}</p>
              {item.visual_attributes && (
                <div className="pt-2 flex flex-wrap gap-1.5 text-[11px]">
                  <span className="rounded bg-navy-800 px-2 py-0.5 text-slate-200">
                    Colour: {item.visual_attributes.primary_color}
                  </span>
                  <span className="rounded bg-navy-800 px-2 py-0.5 text-slate-200">
                    Brand: {item.visual_attributes.brand}
                  </span>
                  <span className="rounded bg-navy-800 px-2 py-0.5 text-slate-200">
                    Source: {item.visual_attributes.analysis_source}
                  </span>
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      {cmp.needs_better_image && (
        <div role="alert" className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-amber-200">
          Image quality is low on one or more items. Uploading a clearer photo is recommended for higher visual confidence.
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-3">
        <div className="glass-card p-4 border-emerald-500/30">
          <div className="flex items-center gap-2 text-sm font-semibold text-emerald-300 mb-2">
            <Check className="h-4 w-4" aria-hidden="true" />
            Matching Attributes ({cmp.matching_attributes.length})
          </div>
          <ul className="space-y-1.5 text-xs text-slate-200">
            {cmp.matching_attributes.length ? (
              cmp.matching_attributes.map((m, i) => <li key={i}>• {m}</li>)
            ) : (
              <li className="text-slate-400">No confirmed matching visual attributes.</li>
            )}
          </ul>
        </div>

        <div className="glass-card p-4 border-rose-500/30">
          <div className="flex items-center gap-2 text-sm font-semibold text-rose-300 mb-2">
            <AlertTriangle className="h-4 w-4" aria-hidden="true" />
            Conflicting Differences ({cmp.conflicting_attributes.length})
          </div>
          <ul className="space-y-1.5 text-xs text-slate-200">
            {cmp.conflicting_attributes.length ? (
              cmp.conflicting_attributes.map((c, i) => <li key={i}>• {c}</li>)
            ) : (
              <li className="text-slate-400">No conflicting attributes detected.</li>
            )}
          </ul>
        </div>

        <div className="glass-card p-4 border-amber-500/30">
          <div className="flex items-center gap-2 text-sm font-semibold text-amber-300 mb-2">
            <HelpCircle className="h-4 w-4" aria-hidden="true" />
            Uncertain Attributes ({cmp.uncertain_attributes.length})
          </div>
          <ul className="space-y-1.5 text-xs text-slate-200">
            {cmp.uncertain_attributes.length ? (
              cmp.uncertain_attributes.map((u, i) => <li key={i}>• {u}</li>)
            ) : (
              <li className="text-slate-400">All inspected attributes were clear.</li>
            )}
          </ul>
        </div>
      </div>
    </div>
  );
};
