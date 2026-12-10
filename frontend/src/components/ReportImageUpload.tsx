import React from 'react';
import { ImagePlus } from 'lucide-react';

interface ReportImageUploadProps {
  uploading: boolean;
  imageUrl: string | null;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
}

export const ReportImageUpload: React.FC<ReportImageUploadProps> = ({
  uploading,
  imageUrl,
  onChange,
}) => (
  <div>
    <label htmlFor="item-image" className="block text-xs font-medium text-slate-300 mb-1">
      Item Photo (JPEG, PNG, WebP up to 5MB)
    </label>
    <div className="flex items-center gap-4">
      <label htmlFor="item-image" className="btn-secondary cursor-pointer">
        <ImagePlus className="h-4 w-4" aria-hidden="true" />
        {uploading ? 'Uploading & Analyzing...' : 'Upload Image'}
      </label>
      <input
        id="item-image"
        type="file"
        accept="image/jpeg,image/png,image/webp"
        onChange={onChange}
        className="sr-only"
      />
      {imageUrl && (
        <img
          src={imageUrl}
          alt="Uploaded item preview"
          className="h-14 w-14 rounded-lg object-cover border border-slate-700"
        />
      )}
    </div>
  </div>
);
