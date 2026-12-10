export type UserRole = 'student' | 'admin';

export interface User {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  campus_id?: string | null;
  created_at: string;
}

export interface VisualAttributes {
  category: string;
  primary_color: string;
  secondary_color: string;
  brand: string;
  visible_features: string[];
  distinctive_marks: string[];
  uncertain_attributes: string[];
  image_quality: 'good' | 'fair' | 'poor' | 'none';
  quality_note?: string | null;
  analysis_source: 'gemini' | 'deterministic_fallback' | 'none';
  image_hash?: string | null;
}

export interface Report {
  id: string;
  report_type: 'lost' | 'found';
  reporter_id: string;
  reporter_name: string;
  title: string;
  category: string;
  description: string;
  location_name: string;
  campus_zone?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  occurred_at: string;
  image_id?: string | null;
  image_url?: string | null;
  visual_attributes?: VisualAttributes | null;
  status: string;
  has_private_evidence: boolean;
  created_at: string;
}

export interface VisualComparisonResult {
  visual_score: number;
  matching_attributes: string[];
  conflicting_attributes: string[];
  uncertain_attributes: string[];
  summary: string;
  comparison_source: 'gemini' | 'deterministic_fallback' | 'no_images';
  needs_better_image: boolean;
}

export interface ScoreBreakdown {
  visual_score: number;
  description_score: number;
  category_score: number;
  location_score: number;
  time_score: number;
  final_score: number;
  classification: string;
  explanations: Record<string, string>;
}

export interface CandidateMatch {
  found_report_id: string;
  found_report: Report;
  score_breakdown: ScoreBreakdown;
  visual_comparison: VisualComparisonResult;
  matching_evidence: string[];
  conflicting_evidence: string[];
  uncertain_evidence: string[];
  requires_additional_info: boolean;
}

export interface AgentExecutionLog {
  agent_id: string;
  agent_name: string;
  responsibility: string;
  status: 'started' | 'completed' | 'failed' | 'skipped';
  timestamp: string;
  duration_ms: number;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  error_message?: string | null;
}

export interface Investigation {
  id: string;
  lost_report_id: string;
  lost_report: Report;
  status: string;
  ai_mode: 'gemini' | 'deterministic_fallback';
  ai_error?: string | null;
  candidates: CandidateMatch[];
  agent_logs: AgentExecutionLog[];
  summary: string;
  created_at: string;
  updated_at: string;
}

export interface VerificationSession {
  session_id: string;
  investigation_id: string;
  found_report_id: string;
  claimant_id: string;
  questions: { question_id: string; question_text: string }[];
  attempts_used: number;
  max_attempts: number;
  status: 'pending' | 'verified' | 'failed' | 'escalated' | 'expired';
  expires_at: string;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  user_id: string;
  title: string;
  message: string;
  kind: string;
  investigation_id?: string | null;
  is_read: boolean;
  created_at: string;
}

export interface RecoveryRecord {
  id: string;
  investigation_id: string;
  lost_report_id: string;
  found_report_id: string;
  claimant_id: string;
  status: string;
  handover_location: string;
  handover_code?: string | null;
  admin_id?: string | null;
  admin_notes?: string | null;
  verification_status: string;
  created_at: string;
  updated_at: string;
  recovered_at?: string | null;
}
