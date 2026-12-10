import React from 'react';
import { Plus, Trash2 } from 'lucide-react';

export interface ClueDraft {
  prompt_hint: string;
  expected_answer: string;
}

interface PrivateCluesEditorProps {
  clues: ClueDraft[];
  onChange: (clues: ClueDraft[]) => void;
}

export const PrivateCluesEditor: React.FC<PrivateCluesEditorProps> = ({ clues, onChange }) => {
  const updateClue = (idx: number, field: keyof ClueDraft, value: string) => {
    const next = clues.map((item, i) => (i === idx ? { ...item, [field]: value } : item));
    onChange(next);
  };

  return (
    <div className="rounded-xl border border-violet-500/30 bg-violet-500/5 p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-violet-300">
          Private Ownership Clues (Hidden from Public)
        </h2>
        <button
          type="button"
          onClick={() => onChange([...clues, { prompt_hint: '', expected_answer: '' }])}
          className="text-xs text-electric-400 hover:underline inline-flex items-center gap-1"
        >
          <Plus className="h-3.5 w-3.5" aria-hidden="true" /> Add Clue
        </button>
      </div>
      {clues.map((c, idx) => (
        <div key={idx} className="grid gap-2 sm:grid-cols-[1fr_1fr_auto] items-center">
          <label htmlFor={`clue-hint-${idx}`} className="sr-only">
            Clue topic {idx + 1}
          </label>
          <input
            id={`clue-hint-${idx}`}
            type="text"
            placeholder="Clue topic (e.g. Sticker on back)"
            value={c.prompt_hint}
            onChange={(e) => updateClue(idx, 'prompt_hint', e.target.value)}
            className="input-field"
          />
          <label htmlFor={`clue-answer-${idx}`} className="sr-only">
            Expected secret answer {idx + 1}
          </label>
          <input
            id={`clue-answer-${idx}`}
            type="text"
            placeholder="Secret expected answer"
            value={c.expected_answer}
            onChange={(e) => updateClue(idx, 'expected_answer', e.target.value)}
            className="input-field"
          />
          {clues.length > 1 && (
            <button
              type="button"
              aria-label={`Remove clue ${idx + 1}`}
              onClick={() => onChange(clues.filter((_, i) => i !== idx))}
              className="p-2 text-slate-400 hover:text-rose-400"
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
            </button>
          )}
        </div>
      ))}
    </div>
  );
};
