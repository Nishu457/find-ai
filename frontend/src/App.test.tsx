import { render, screen, fireEvent } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import { LandingPage } from './pages/LandingPage';
import { AgentTimeline } from './components/AgentTimeline';
import { VisualComparisonCard } from './components/VisualComparisonCard';
import { StatusBadge } from './components/StatusBadge';
import { AlertBanner } from './components/AlertBanner';
import { RecoveryQueuePanel } from './components/RecoveryQueuePanel';
import type { AgentExecutionLog, CandidateMatch, RecoveryRecord, Report } from './types';

describe('FINDR AI Frontend Components', () => {
  it('renders LandingPage hero and capabilities', () => {
    render(
      <MemoryRouter>
        <LandingPage />
      </MemoryRouter>
    );
    expect(screen.getByText(/Lost Something\?/i)).toBeInTheDocument();
    expect(screen.getByText(/Visual Intelligence/i)).toBeInTheDocument();
    expect(screen.getByText(/8-Agent Orchestration/i)).toBeInTheDocument();
  });

  it('renders real AgentExecutionLog timeline entries', () => {
    const logs: AgentExecutionLog[] = [
      {
        agent_id: 'agent_investigator',
        agent_name: 'Investigator Agent',
        responsibility: 'Normalize lost item report.',
        status: 'completed',
        timestamp: '2026-12-10T10:32:02Z',
        duration_ms: 12,
        input_summary: {},
        output_summary: { completeness_score: 100 },
      },
    ];
    render(<AgentTimeline logs={logs} />);
    expect(screen.getByText('Investigator Agent')).toBeInTheDocument();
    expect(screen.getByText(/12ms/)).toBeInTheDocument();
  });

  it('renders VisualComparisonCard separating matching, conflicting, and uncertain cues', () => {
    const lost: Report = {
      id: 'l1',
      report_type: 'lost',
      reporter_id: 'u1',
      reporter_name: 'Aarav',
      title: 'Black Wallet with Silver Chain',
      category: 'wallet',
      description: 'Black leather wallet with silver chain.',
      location_name: 'Cafeteria',
      occurred_at: '2026-12-10T10:00:00Z',
      status: 'REPORTED',
      has_private_evidence: false,
      created_at: '2026-12-10T10:00:00Z',
    };
    const cand: CandidateMatch = {
      found_report_id: 'f1',
      found_report: {
        ...lost,
        id: 'f1',
        report_type: 'found',
        title: 'Plain Black Wallet',
        description: 'Plain black wallet without chain.',
      },
      score_breakdown: {
        visual_score: 50,
        description_score: 60,
        category_score: 100,
        location_score: 70,
        time_score: 90,
        final_score: 69,
        classification: 'Possible candidate',
        explanations: {},
      },
      visual_comparison: {
        visual_score: 50,
        matching_attributes: ['Matching primary colour: black'],
        conflicting_attributes: ["Lost item specifies 'silver chain', not observed in found item"],
        uncertain_attributes: ['Brand logo cannot be confirmed'],
        summary: 'Found 1 matching cue, 1 conflict.',
        comparison_source: 'deterministic_fallback',
        needs_better_image: false,
      },
      matching_evidence: [],
      conflicting_evidence: [],
      uncertain_evidence: [],
      requires_additional_info: true,
    };

    render(<VisualComparisonCard lostReport={lost} candidate={cand} />);
    expect(screen.getByText(/Matching primary colour: black/i)).toBeInTheDocument();
    expect(screen.getByText(/Lost item specifies 'silver chain'/i)).toBeInTheDocument();
    expect(screen.getByText(/Brand logo cannot be confirmed/i)).toBeInTheDocument();
  });

  it('switches between Sign In and Create Account tabs on AuthPage', async () => {
    const { AuthProvider } = await import('./context/AuthContext');
    const { AuthPage } = await import('./pages/AuthPage');
    render(
      <MemoryRouter>
        <AuthProvider>
          <AuthPage />
        </AuthProvider>
      </MemoryRouter>
    );
    const registerTab = screen.getByRole('tab', { name: /Create Account/i });
    fireEvent.click(registerTab);
    expect(screen.getByLabelText(/Full Name/i)).toBeInTheDocument();
  });

  it('renders StatusBadge cleanly', () => {
    render(<StatusBadge status="RECOVERED" />);
    expect(screen.getByText('RECOVERED')).toBeInTheDocument();
    expect(fireEvent).toBeDefined();
  });

  it('renders AlertBanner and RecoveryQueuePanel with pickup code verification', () => {
    render(<AlertBanner variant="error" message="Invalid credentials" />);
    expect(screen.getByRole('alert')).toHaveTextContent('Invalid credentials');

    const recs: RecoveryRecord[] = [
      {
        id: 'rec_1',
        investigation_id: 'inv_1',
        lost_report_id: 'l_1',
        found_report_id: 'f_1',
        claimant_id: 'u_1',
        status: 'ADMIN_APPROVED',
        handover_location: 'Central Campus Security Desk',
        handover_code: 'A1B2C3',
        verification_status: 'verified',
        created_at: '2026-12-10T10:00:00Z',
        updated_at: '2026-12-10T10:05:00Z',
      },
    ];
    render(
      <RecoveryQueuePanel
        recoveries={recs}
        onDecision={async () => {}}
        onConfirmHandover={async () => {}}
      />
    );
    expect(screen.getByText('A1B2C3')).toBeInTheDocument();
    expect(screen.getByLabelText(/Pickup code for rec_1/i)).toBeInTheDocument();
  });
});
