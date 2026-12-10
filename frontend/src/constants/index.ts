export const DEFAULT_HANDOVER_LOCATION = 'Central Campus Security Desk';

export const ITEM_CATEGORIES = [
  { value: 'backpack', label: 'Backpack / Bag' },
  { value: 'laptop', label: 'Laptop / Tablet' },
  { value: 'wallet', label: 'Wallet / Purse' },
  { value: 'phone', label: 'Phone / Electronics' },
  { value: 'keys', label: 'Keys / ID Card' },
  { value: 'other', label: 'Other' },
] as const;

export const DEFAULT_CAMPUS_COORDS = {
  latitude: 12.9716,
  longitude: 77.5946,
} as const;
