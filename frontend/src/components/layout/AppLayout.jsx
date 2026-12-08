import { Outlet } from 'react-router-dom';
import { TopBar, BottomTabBar } from './Navigation';
import { OfflineBanner } from '../shared/OfflineBanner';
import { ErrorBoundary } from '../shared/ErrorBoundary';

/**
 * Main app layout: skip link, top bar, page outlet, bottom tabs.
 */
export function AppLayout() {
  return (
    <div className="min-h-screen bg-bg">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-[60] focus:rounded-btn focus:bg-surface focus:px-4 focus:py-2 focus:text-body focus:font-semibold focus:shadow-elevated"
      >
        মূল কন্টেন্টে যান
      </a>
      <OfflineBanner />
      <TopBar />
      <main id="main-content" className="page-container">
        <ErrorBoundary>
          <Outlet />
        </ErrorBoundary>
      </main>
      <BottomTabBar />
    </div>
  );
}
