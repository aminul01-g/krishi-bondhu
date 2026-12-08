import { useTranslation } from 'react-i18next';
import { NavLink, useLocation } from 'react-router-dom';
import { LanguageSwitcher } from '../shared/LanguageSwitcher';
import { useAuth } from '../../contexts/AuthContext';
import { Chat, Home, LogOut, Sprout, TrendUp, User } from '../ui/Icons.jsx';

/**
 * Primary farmer navigation: exactly five loops of the product.
 * Ask · Today · My Farm · Market · Me
 */
const PRIMARY_TABS = [
  { path: '/app/dashboard', icon: Home, labelBn: 'আজ' },
  { path: '/app/chat', icon: Chat, labelBn: 'জিজ্ঞাসা' },
  { path: '/app/field', icon: Sprout, labelBn: 'আমার খামার' },
  { path: '/app/market', icon: TrendUp, labelBn: 'বাজার' },
  { path: '/app/profile', icon: User, labelBn: 'আমি' },
];

/**
 * Top header bar: current section, language, studio entry and account.
 */
export function TopBar() {
  const { t } = useTranslation();
  const { user, logout } = useAuth();
  const location = useLocation();

  const getCurrentTitle = () => {
    const path = location.pathname.split('/').pop();
    const titleMap = {
      dashboard: 'nav.dashboard', chat: 'chat.title', market: 'market.title', diary: 'diary.title',
      tips: 'tips.title', emergency: 'emergency.title', soil: 'nav.soil',
      water: 'nav.water', field: 'nav.field', profile: 'nav.profile',
    };
    return t(titleMap[path] || 'app.name');
  };

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-surface/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-content items-center justify-between px-4 py-2.5">
        <div className="flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-primary-100 text-primary-dark" aria-hidden="true">
            <Sprout size={18} />
          </span>
          <h1 className="truncate text-body-lg font-bold text-primary-dark">
            {getCurrentTitle()}
          </h1>
        </div>
        <div className="flex items-center gap-1.5">
          <NavLink
            to="/studio"
            className="rounded-pill bg-primary-50 px-2.5 py-1 text-micro font-semibold text-primary-dark hover:bg-primary-100"
          >
            AI Studio
          </NavLink>
          <LanguageSwitcher compact />
          {user && (
            <button
              type="button"
              onClick={logout}
              className="flex h-9 w-9 items-center justify-center rounded-full bg-primary-50 text-primary-dark hover:bg-primary-100"
              title={user.username}
              aria-label={`Log out ${user.username || ''}`.trim()}
            >
              <LogOut size={16} />
            </button>
          )}
        </div>
      </div>
    </header>
  );
}

/**
 * Mobile bottom tab navigation: the five product loops.
 */
export function BottomTabBar() {
  return (
    <nav
      className="fixed bottom-0 left-0 right-0 z-50 border-t border-border bg-surface/95 backdrop-blur-sm"
      aria-label="Main navigation"
      style={{ paddingBottom: 'env(safe-area-inset-bottom, 0px)' }}
    >
      <div className="mx-auto flex max-w-content items-center justify-around py-1">
        {PRIMARY_TABS.map((tab) => {
          const Icon = tab.icon;
          return (
            <NavLink
              key={tab.path}
              to={tab.path}
              className={({ isActive }) =>
                `flex min-w-[52px] flex-col items-center gap-0.5 rounded-lg px-3 py-2 transition-colors duration-fast
                 ${isActive ? 'text-primary' : 'text-text-tertiary hover:text-primary'}`
              }
            >
              {({ isActive }) => (
                <>
                  <span className={isActive ? 'rounded-pill bg-primary-100 px-2.5 py-0.5' : 'px-2.5 py-0.5'}>
                    <Icon size={20} strokeWidth={isActive ? 2.1 : 1.8} />
                  </span>
                  <span className="text-[10px] font-semibold leading-tight">{tab.labelBn}</span>
                </>
              )}
            </NavLink>
          );
        })}
      </div>
    </nav>
  );
}
