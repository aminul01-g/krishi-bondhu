import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { getFarmerProfile } from '../services/api';
import { Card } from '../components/ui';
import { ChevronRight, LogOut, MapPin, Pencil, Sparkles, Sprout } from '../components/ui/Icons.jsx';

const APP_VERSION = '1.0.0';

const PROFILE_LINKS = [
  { icon: Sparkles, labelBn: 'পরামর্শ ও টিপস', path: '/app/tips' },
];

/**
 * Profile hub: who you are, your farm, and secondary links.
 */
export default function ProfileHubPage() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [profile, setProfile] = useState(null);

  useEffect(() => {
    const ctrl = new AbortController();
    getFarmerProfile(ctrl.signal)
      .then((data) => { if (data && Object.keys(data).length > 0) setProfile(data); })
      .catch(() => { /* profile optional — leave as defaults */ });
    return () => ctrl.abort();
  }, []);

  const district = profile?.district || '—';
  const cropsLabel = profile?.crops?.length ? profile.crops.join(', ') : 'ধান, পাট, সবজি';
  const initials = user?.username?.charAt(0).toUpperCase() || '?';

  return (
    <div className="flex min-h-[calc(100vh-8rem)] flex-col gap-4">
      <Card className="p-5">
        <div className="flex items-center gap-4">
          <div
            className="flex h-16 w-16 flex-shrink-0 items-center justify-center rounded-full bg-primary text-h2 font-bold text-white shadow-card"
            aria-hidden="true"
          >
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <h2 className="truncate text-body-lg font-bold text-text-primary">{user?.username || 'কৃষক'}</h2>
            <p className="mt-0.5 flex items-center gap-1 text-caption text-text-secondary">
              <MapPin size={14} aria-hidden="true" /> {district}
            </p>
            <p className="mt-0.5 flex items-center gap-1 text-caption text-text-secondary">
              <Sprout size={14} aria-hidden="true" /> {cropsLabel}
            </p>
          </div>
          <button
            id="profile-edit-btn"
            type="button"
            onClick={() => navigate('/app/profile/edit')}
            className="flex h-10 w-10 flex-shrink-0 items-center justify-center rounded-full bg-primary-50 text-primary hover:bg-primary-100"
            aria-label="প্রোফাইল সম্পাদনা"
          >
            <Pencil size={16} />
          </button>
        </div>
      </Card>

      <Card className="divide-y divide-border overflow-hidden p-0">
        {PROFILE_LINKS.map((link) => {
          const Icon = link.icon;
          return (
            <button
              key={link.path}
              id={`profile-link-${link.path.split('/').pop()}`}
              type="button"
              onClick={() => navigate(link.path)}
              className="flex w-full items-center gap-3 px-5 py-4 text-left hover:bg-primary-50 active:bg-primary-100"
            >
              <span className="text-text-secondary" aria-hidden="true"><Icon size={18} /></span>
              <span className="text-body font-medium text-text-primary">{link.labelBn}</span>
              <ChevronRight size={16} className="ml-auto text-text-tertiary" aria-hidden="true" />
            </button>
          );
        })}
      </Card>

      <Card className="divide-y divide-border overflow-hidden p-0">
        <div className="flex items-center justify-between px-5 py-4">
          <span className="text-caption text-text-secondary">অ্যাপ সংস্করণ</span>
          <span className="text-caption font-semibold text-text-primary">v{APP_VERSION}</span>
        </div>
        <button
          id="profile-logout-btn"
          type="button"
          onClick={logout}
          className="flex w-full items-center gap-3 px-5 py-4 text-left hover:bg-danger-light/60 active:bg-danger-light"
        >
          <LogOut size={18} className="text-danger" aria-hidden="true" />
          <span className="text-body font-semibold text-danger">লগআউট</span>
        </button>
      </Card>
    </div>
  );
}
