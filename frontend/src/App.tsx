import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Navbar } from './components/Navbar';
import { AuthProvider, useAuth } from './context/AuthContext';
import { NotificationProvider } from './context/NotificationContext';
import { AdminDashboardPage } from './pages/AdminDashboardPage';
import { AdminInvestigationDetailPage } from './pages/AdminInvestigationDetailPage';
import { AuthPage } from './pages/AuthPage';
import { DashboardPage } from './pages/DashboardPage';
import { InvestigationRoomPage } from './pages/InvestigationRoomPage';
import { LandingPage } from './pages/LandingPage';
import { MatchDiscoveryPage } from './pages/MatchDiscoveryPage';
import { NotificationsPage } from './pages/NotificationsPage';
import { RecoveryCenterPage } from './pages/RecoveryCenterPage';
import { ReportItemPage } from './pages/ReportItemPage';
import { VerificationPage } from './pages/VerificationPage';
import { VisualComparisonPage } from './pages/VisualComparisonPage';

const Protected: React.FC<{ children: React.ReactNode; adminOnly?: boolean }> = ({
  children,
  adminOnly = false,
}) => {
  const { user, loading } = useAuth();
  if (loading) {
    return <div className="p-10 text-center text-sm text-slate-400">Loading session...</div>;
  }
  if (!user) return <Navigate to="/auth" replace />;
  if (adminOnly && user.role !== 'admin') return <Navigate to="/dashboard" replace />;
  return <>{children}</>;
};

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <NotificationProvider>
        <BrowserRouter>
          <div className="min-h-screen bg-navy-950 text-slate-100">
            <a
              href="#main-content"
              className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-electric-600 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white"
            >
              Skip to main content
            </a>
            <Navbar />
            <div id="main-content">
              <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/auth" element={<AuthPage />} />
              <Route path="/dashboard" element={<Protected><DashboardPage /></Protected>} />
              <Route path="/report/lost" element={<Protected><ReportItemPage mode="lost" /></Protected>} />
              <Route path="/report/found" element={<Protected><ReportItemPage mode="found" /></Protected>} />
              <Route path="/matches" element={<Protected><MatchDiscoveryPage /></Protected>} />
              <Route path="/compare/:investigationId/:candidateId" element={<Protected><VisualComparisonPage /></Protected>} />
              <Route path="/investigations/:id" element={<Protected><InvestigationRoomPage /></Protected>} />
              <Route path="/verify/:investigationId/:candidateId" element={<Protected><VerificationPage /></Protected>} />
              <Route path="/notifications" element={<Protected><NotificationsPage /></Protected>} />
              <Route path="/recovery" element={<Protected><RecoveryCenterPage /></Protected>} />
              <Route path="/admin" element={<Protected adminOnly><AdminDashboardPage /></Protected>} />
              <Route path="/admin/investigations/:id" element={<Protected adminOnly><AdminInvestigationDetailPage /></Protected>} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
            </div>
          </div>
        </BrowserRouter>
      </NotificationProvider>
    </AuthProvider>
  );
};

export default App;
