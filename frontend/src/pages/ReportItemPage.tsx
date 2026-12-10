import React, { useState } from 'react';
import { ImagePlus, Plus, Trash2 } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import type { Report } from '../types';

export const ReportItemPage: React.FC<{ mode: 'lost' | 'found' }> = ({ mode }) => {
  const navigate = useNavigate();
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('backpack');
  const [description, setDescription] = useState('');
  const [locationName, setLocationName] = useState('Central Library');
  const [campusZone, setCampusZone] = useState('Academic North');
  const [occurredAt, setOccurredAt] = useState(() => new Date().toISOString().slice(0, 16));
  const [imageId, setImageId] = useState<string | null>(null);
  const [imageUrl, setImageUrl] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [clues, setClues] = useState<{ prompt_hint: string; expected_answer: string }[]>([
    { prompt_hint: '', expected_answer: '' },
  ]);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleImageChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    setUploading(true);
    try {
      const form = new FormData();
      form.append('file', file);
      const res = await api.post<{ image_id: string; image_url: string }>('/api/reports/upload-image', form);
      setImageId(res.image_id);
      setImageUrl(res.image_url);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Image upload failed');
    } finally {
      setUploading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const validClues =
        mode === 'found'
          ? clues.filter((c) => c.prompt_hint.trim() && c.expected_answer.trim())
          : [];
      const created = await api.post<Report>('/api/reports', {
        report_type: mode,
        title,
        category,
        description,
        location_name: locationName,
        campus_zone: campusZone || null,
        occurred_at: new Date(occurredAt).toISOString(),
        image_id: imageId,
        private_evidence: validClues,
      });

      if (mode === 'lost') {
        const inv = await api.post<{ id: string }>(`/api/investigations/run/${created.id}`);
        navigate(`/investigations/${inv.id}`);
      } else {
        navigate('/dashboard');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit report');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
      <div className="glass-card p-6 sm:p-8 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-white">
            {mode === 'lost' ? 'Report a Lost Item' : 'Report a Found Item'}
          </h1>
          <p className="text-sm text-slate-400">
            {mode === 'lost'
              ? 'Submitting immediately triggers our 8-agent AI investigation pipeline.'
              : 'Add private identifying clues that only the true owner would know. They are never shown publicly.'}
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="item-title" className="block text-xs font-medium text-slate-300 mb-1">
                Item Title
              </label>
              <input
                id="item-title"
                required
                minLength={3}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="input-field"
                placeholder="e.g. Blue Backpack with Red Keychain"
              />
            </div>
            <div>
              <label htmlFor="item-category" className="block text-xs font-medium text-slate-300 mb-1">
                Category
              </label>
              <select
                id="item-category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="input-field"
              >
                <option value="backpack">Backpack / Bag</option>
                <option value="laptop">Laptop / Tablet</option>
                <option value="wallet">Wallet / Purse</option>
                <option value="phone">Phone / Electronics</option>
                <option value="keys">Keys / ID Card</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="item-desc" className="block text-xs font-medium text-slate-300 mb-1">
              Detailed Description
            </label>
            <textarea
              id="item-desc"
              required
              minLength={5}
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="input-field"
              placeholder="Describe colour, brand, pockets, stickers, scratches, or accessories..."
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label htmlFor="item-location" className="block text-xs font-medium text-slate-300 mb-1">
                Campus Location
              </label>
              <input
                id="item-location"
                required
                value={locationName}
                onChange={(e) => setLocationName(e.target.value)}
                className="input-field"
              />
            </div>
            <div>
              <label htmlFor="item-zone" className="block text-xs font-medium text-slate-300 mb-1">
                Campus Zone
              </label>
              <input
                id="item-zone"
                value={campusZone}
                onChange={(e) => setCampusZone(e.target.value)}
                className="input-field"
              />
            </div>
            <div>
              <label htmlFor="item-time" className="block text-xs font-medium text-slate-300 mb-1">
                Date &amp; Time
              </label>
              <input
                id="item-time"
                type="datetime-local"
                required
                value={occurredAt}
                onChange={(e) => setOccurredAt(e.target.value)}
                className="input-field"
              />
            </div>
          </div>

          <div>
            <label htmlFor="item-image" className="block text-xs font-medium text-slate-300 mb-1">
              Item Photo (JPEG, PNG, WebP up to 5MB)
            </label>
            <div className="flex items-center gap-4">
              <label
                htmlFor="item-image"
                className="btn-secondary cursor-pointer"
              >
                <ImagePlus className="h-4 w-4" aria-hidden="true" />
                {uploading ? 'Uploading & Analyzing...' : 'Upload Image'}
              </label>
              <input
                id="item-image"
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={handleImageChange}
                className="sr-only"
              />
              {imageUrl && (
                <img src={imageUrl} alt="Uploaded preview" className="h-14 w-14 rounded-lg object-cover border border-slate-700" />
              )}
            </div>
          </div>

          {mode === 'found' && (
            <div className="rounded-xl border border-violet-500/30 bg-violet-500/5 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-violet-300">
                  Private Ownership Clues (Hidden from Public)
                </h2>
                <button
                  type="button"
                  onClick={() => setClues([...clues, { prompt_hint: '', expected_answer: '' }])}
                  className="text-xs text-electric-400 hover:underline inline-flex items-center gap-1"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden="true" /> Add Clue
                </button>
              </div>
              {clues.map((c, idx) => (
                <div key={idx} className="grid gap-2 sm:grid-cols-[1fr_1fr_auto] items-center">
                  <input
                    type="text"
                    aria-label={`Clue topic ${idx + 1}`}
                    placeholder="Clue topic (e.g. Sticker on back)"
                    value={c.prompt_hint}
                    onChange={(e) => {
                      const next = [...clues];
                      next[idx].prompt_hint = e.target.value;
                      setClues(next);
                    }}
                    className="input-field"
                  />
                  <input
                    type="text"
                    aria-label={`Expected secret answer ${idx + 1}`}
                    placeholder="Secret expected answer"
                    value={c.expected_answer}
                    onChange={(e) => {
                      const next = [...clues];
                      next[idx].expected_answer = e.target.value;
                      setClues(next);
                    }}
                    className="input-field"
                  />
                  {clues.length > 1 && (
                    <button
                      type="button"
                      aria-label="Remove clue"
                      onClick={() => setClues(clues.filter((_, i) => i !== idx))}
                      className="p-2 text-slate-400 hover:text-rose-400"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}

          {error && (
            <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
              {error}
            </div>
          )}

          <button type="submit" disabled={submitting || uploading} className="btn-primary w-full">
            {submitting
              ? mode === 'lost'
                ? 'Submitting & Launching AI Investigation...'
                : 'Submitting Found Report...'
              : mode === 'lost'
              ? 'Submit Lost Report & Start AI Investigation'
              : 'Submit Found Report'}
          </button>
        </form>
      </div>
    </main>
  );
};
