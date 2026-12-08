import { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { ToastProvider } from './contexts/ToastContext';
import { AppLayout } from './components/layout/AppLayout';
import { StudioLayout } from './components/layout/StudioLayout';
import { LoadingScreen } from './components/shared/LoadingStates';
import { ErrorBoundary } from './components/shared/ErrorBoundary';

// Lazy-loaded pages for code splitting
const LandingPage = lazy(() => import('./pages/LandingPage'));
const OnboardingPage = lazy(() => import('./pages/OnboardingPage'));
const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const ChatPage = lazy(() => import('./pages/ChatPage'));
const MarketPage = lazy(() => import('./pages/MarketPage'));
const DiaryPage = lazy(() => import('./pages/DiaryPage'));
const TipsPage = lazy(() => import('./pages/TipsPage'));
const EmergencyPage = lazy(() => import('./pages/EmergencyPage'));
const SoilPage = lazy(() => import('./pages/SoilPage'));
const WaterPage = lazy(() => import('./pages/WaterPage'));
const PlannerPage = lazy(() => import('./pages/PlannerPage'));
const FieldHubPage = lazy(() => import('./pages/FieldHubPage'));
const ProfileHubPage = lazy(() => import('./pages/ProfileHubPage'));
const ProfileEditPage = lazy(() => import('./pages/ProfileEditPage'));
const IntentForkPage = lazy(() => import('./pages/IntentForkPage'));
// Studio (multi-provider AI/RAG platform) — additive routes under /studio
const StudioOverviewPage = lazy(() => import('./pages/studio/OverviewPage'));
const ProvidersPage = lazy(() => import('./pages/studio/ProvidersPage'));
const ModelsPage = lazy(() => import('./pages/studio/ModelsPage'));
const KnowledgeBasesPage = lazy(() => import('./pages/studio/KnowledgeBasesPage'));
const KnowledgeBaseDetailPage = lazy(() => import('./pages/studio/KnowledgeBaseDetailPage'));
const DocumentsJobsPage = lazy(() => import('./pages/studio/DocumentsJobsPage'));
const RagStudioPage = lazy(() => import('./pages/studio/RagStudioPage'));
const RetrievalExplorerPage = lazy(() => import('./pages/studio/RetrievalExplorerPage'));
const PlaygroundPage = lazy(() => import('./pages/studio/PlaygroundPage'));
const ConversationsPage = lazy(() => import('./pages/studio/ConversationsPage'));
const AgentsPage = lazy(() => import('./pages/studio/AgentsPage'));
const WorkflowsPage = lazy(() => import('./pages/studio/WorkflowsPage'));
const EvaluationsPage = lazy(() => import('./pages/studio/EvaluationsPage'));
const FeedbackPage = lazy(() => import('./pages/studio/FeedbackPage'));
const KnowledgeIntelligencePage = lazy(() => import('./pages/studio/KnowledgeIntelligencePage'));
const TracesPage = lazy(() => import('./pages/studio/TracesPage'));
const AnalyticsPage = lazy(() => import('./pages/studio/AnalyticsPage'));
const StudioSettingsPage = lazy(() => import('./pages/studio/SettingsPage'));

/**
 * Protected route wrapper — redirects to onboarding if not authenticated.
 */
function ProtectedRoute({ children }) {
  const { token, loading, user } = useAuth();
  const location = useLocation();
  if (loading) return <LoadingScreen />;
  if (!token) return <Navigate to="/onboarding" replace />;
  // Intent fork: signed-in users without an intent choose once (farmer/builder/org).
  if (user && !user.intent && !location.pathname.startsWith('/onboarding/intent')) {
    return <Navigate to="/onboarding/intent" replace />;
  }
  return children;
}

/**
 * Public route wrapper — redirects to app if already authenticated.
 */
function PublicRoute({ children }) {
  const { token, loading, user } = useAuth();
  if (loading) return <LoadingScreen />;
  if (token) return <Navigate to={user?.intent === 'builder' ? '/studio' : '/app/dashboard'} replace />;
  return children;
}

export default function App() {
  return (
    <ErrorBoundary>
      <BrowserRouter>
        <AuthProvider>
          <ToastProvider>
            <Suspense fallback={<LoadingScreen />}>
              <Routes>
              {/* Public routes */}
              <Route path="/" element={<PublicRoute><LandingPage /></PublicRoute>} />
              <Route path="/onboarding" element={<PublicRoute><OnboardingPage /></PublicRoute>} />
              <Route path="/onboarding/intent" element={<ProtectedRoute><IntentForkPage /></ProtectedRoute>} />

              {/* Protected app routes */}
              <Route path="/app" element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
                <Route index element={<Navigate to="dashboard" replace />} />
                <Route path="dashboard" element={<DashboardPage />} />
                <Route path="chat" element={<ChatPage />} />
                <Route path="market" element={<MarketPage />} />
                <Route path="diary" element={<DiaryPage />} />
                <Route path="tips" element={<TipsPage />} />
                <Route path="emergency" element={<EmergencyPage />} />
                <Route path="soil" element={<SoilPage />} />
                <Route path="water" element={<WaterPage />} />
                <Route path="planner" element={<PlannerPage />} />
                <Route path="field" element={<FieldHubPage />} />
                {/* Deferred pages: keep old bookmarks working instead of
                    silently dumping users on the landing page. */}
                <Route path="community" element={<Navigate to="/app/field" replace />} />
                <Route path="marketplace" element={<Navigate to="/app/market" replace />} />
                <Route path="traceability" element={<Navigate to="/app/field" replace />} />
                <Route path="sustainability" element={<Navigate to="/app/field" replace />} />
                <Route path="finance" element={<Navigate to="/app/diary" replace />} />
                <Route path="profile" element={<ProfileHubPage />} />
                <Route path="profile/edit" element={<ProfileEditPage />} />
              </Route>

              {/* Studio (platform) routes — separate layout, shared auth */}
              <Route path="/studio" element={<ProtectedRoute><StudioLayout /></ProtectedRoute>}>
                <Route index element={<StudioOverviewPage />} />
                <Route path="overview" element={<StudioOverviewPage />} />
                <Route path="playground" element={<PlaygroundPage />} />
                <Route path="conversations" element={<ConversationsPage />} />
                <Route path="providers" element={<ProvidersPage />} />
                <Route path="models" element={<ModelsPage />} />
                <Route path="knowledge" element={<KnowledgeBasesPage />} />
                <Route path="knowledge/:kbId" element={<KnowledgeBaseDetailPage />} />
                <Route path="knowledge-documents" element={<DocumentsJobsPage />} />
                <Route path="rag" element={<RagStudioPage />} />
                <Route path="retrieval" element={<RetrievalExplorerPage />} />
                <Route path="evaluation" element={<EvaluationsPage />} />
                <Route path="feedback" element={<FeedbackPage />} />
                <Route path="knowledge-intelligence" element={<KnowledgeIntelligencePage />} />
                <Route path="agents" element={<AgentsPage />} />
                <Route path="workflows" element={<WorkflowsPage />} />
                <Route path="traces" element={<TracesPage />} />
                <Route path="analytics" element={<AnalyticsPage />} />
                <Route path="settings" element={<StudioSettingsPage />} />
              </Route>

              {/* Catch-all */}
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
            </Suspense>
          </ToastProvider>
        </AuthProvider>
      </BrowserRouter>
    </ErrorBoundary>
  );
}
