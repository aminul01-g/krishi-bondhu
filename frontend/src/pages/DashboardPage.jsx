import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { getDashboardSummary, getFarmerProfile } from '../services/api';
import { getSeasonalAdvisory, SEASONAL_SOURCE_NOTE_BN } from '../utils/seasonalAdvisory';
import { Badge, Card, SectionHeader, Skeleton } from '../components/ui';
import {
  Alert,
  BookOpen,
  Camera,
  ChevronRight,
  CloudRain,
  Droplet,
  Sun,
  Thermometer,
  TrendUp,
  Wind,
} from '../components/ui/Icons.jsx';

// Fallback to Dhaka if GPS fails
const DEFAULT_LAT = 23.8103;
const DEFAULT_LON = 90.4125;

const IRRIGATION_TONES = {
  red: { badge: 'danger', label: 'পানি প্রয়োজন' },
  yellow: { badge: 'warning', label: 'মাঝারি প্রয়োজন' },
  green: { badge: 'success', label: 'পর্যাপ্ত পানি' },
};

export default function DashboardPage() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [hiddenAlerts, setHiddenAlerts] = useState(new Set());

  useEffect(() => {
    const ctrl = new AbortController();

    async function loadDashboard() {
      try {
        setLoading(true);
        let crops = 'ধান,পাট,আলু';
        try {
          const profileData = await getFarmerProfile(ctrl.signal);
          if (profileData && profileData.crops && profileData.crops.length > 0) {
            crops = profileData.crops.join(',');
          }
        } catch {
          // Profile is optional; keep the sensible defaults.
        }

        const position = await new Promise((resolve) => {
          if (!navigator.geolocation) {
            resolve({ coords: { latitude: DEFAULT_LAT, longitude: DEFAULT_LON } });
            return;
          }
          navigator.geolocation.getCurrentPosition(
            (pos) => resolve(pos),
            () => resolve({ coords: { latitude: DEFAULT_LAT, longitude: DEFAULT_LON } }),
            { timeout: 5000 },
          );
        });

        const summary = await getDashboardSummary(
          position.coords.latitude,
          position.coords.longitude,
          crops,
          ctrl.signal,
        );
        setData(summary);
      } catch (err) {
        if (err.name !== 'AbortError') {
          setError('ড্যাশবোর্ড লোড করতে সমস্যা হয়েছে। (Failed to load dashboard)');
        }
      } finally {
        setLoading(false);
      }
    }

    loadDashboard();
    return () => ctrl.abort();
  }, []);

  if (loading) {
    return (
      <div className="flex flex-col gap-5 pt-2" aria-busy="true" aria-label="Loading dashboard">
        <div className="flex flex-col gap-2 px-1">
          <Skeleton className="h-4 w-40" />
          <Skeleton className="h-8 w-64" />
        </div>
        <Skeleton className="h-28 w-full rounded-card" />
        <Skeleton className="h-36 w-full rounded-card" />
        <div className="flex gap-3 overflow-hidden">
          <Skeleton className="h-24 w-32 shrink-0 rounded-card" />
          <Skeleton className="h-24 w-32 shrink-0 rounded-card" />
          <Skeleton className="h-24 w-32 shrink-0 rounded-card" />
        </div>
        <div className="grid grid-cols-2 gap-3">
          <Skeleton className="h-20 rounded-card" />
          <Skeleton className="h-20 rounded-card" />
          <Skeleton className="h-20 rounded-card" />
          <Skeleton className="h-20 rounded-card" />
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center gap-4 px-4 py-16 text-center">
        <Alert tone="danger" title="ড্যাশবোর্ড লোড হয়নি">{error}</Alert>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="rounded-btn bg-primary px-5 py-3 text-body font-semibold text-white"
        >
          পুনরায় চেষ্টা করুন
        </button>
      </div>
    );
  }

  if (!data) return null;

  const { greeting, weather, irrigation, market_flash, alerts } = data;
  const visibleAlerts = alerts.filter((a) => !hiddenAlerts.has(a.id)).slice(0, 3);
  const irrigationTone = IRRIGATION_TONES[irrigation.badge] || IRRIGATION_TONES.green;
  const advisory = getSeasonalAdvisory();

  const dismissAlert = (id) => {
    setHiddenAlerts((prev) => new Set(prev).add(id));
  };

  const quickActions = [
    { icon: Camera, label: 'রোগ নির্ণয়', hint: 'ছবি তুলুন', path: '/app/chat?action=camera', tone: 'bg-primary-100 text-primary-dark' },
    { icon: Droplet, label: 'সেচ', hint: 'পানি পরামর্শ', path: '/app/water', tone: 'bg-info-light text-info' },
    { icon: BookOpen, label: 'খরচ লিখুন', hint: 'ডায়েরি', path: '/app/diary', tone: 'bg-warning-light text-warning-dark' },
    { icon: Alert, label: 'জরুরি', hint: 'দ্রুত সহায়তা', path: '/app/emergency', tone: 'bg-danger-light text-danger' },
  ];

  return (
    <div className="flex flex-col gap-5 pb-6">
      {/* Greeting */}
      <section className="px-1 pt-1">
        <p className="text-caption text-text-secondary">
          {greeting.date_bn} · {greeting.weekday_bn} · {greeting.district}
        </p>
        <h1 className="mt-0.5 text-h1 text-text-primary">
          শুভ সকাল, {greeting.username}
        </h1>
      </section>

      {/* Seasonal advisory */}
      <Card className="p-4">
        <div className="mb-1 flex items-center justify-between gap-2">
          <h2 className="text-h3 text-text-primary">{advisory.titleBn}</h2>
          <Badge tone="accent">{advisory.seasonBn}</Badge>
        </div>
        <p className="text-body text-text-secondary">{advisory.tipBn}</p>
        <p className="mt-2 text-micro text-text-tertiary">{SEASONAL_SOURCE_NOTE_BN}</p>
      </Card>

      {/* Weather + irrigation */}
      <Card className="p-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex items-baseline gap-2">
              <span className="text-display font-extrabold tabular-nums text-text-primary">{weather.temp_mean}°</span>
              <span className="text-caption text-text-secondary">গড় তাপমাত্রা</span>
            </div>
            <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-caption text-text-secondary">
              <span className="inline-flex items-center gap-1"><Thermometer size={14} /> {weather.humidity}% আর্দ্রতা</span>
              {weather.rainfall_mm != null && (
                <span className="inline-flex items-center gap-1"><CloudRain size={14} /> {weather.rainfall_mm} মিমি</span>
              )}
              {weather.wind_speed != null && (
                <span className="inline-flex items-center gap-1"><Wind size={14} /> {weather.wind_speed} কিমি/ঘণ্টা</span>
              )}
            </div>
          </div>
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-accent/15 text-accent-dark" aria-hidden="true">
            <Sun size={26} />
          </div>
        </div>

        <div className="mt-3 rounded-btn bg-bg p-3">
          <div className="mb-1 flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1 text-caption font-semibold text-text-primary">
              <Droplet size={15} /> সেচের পরামর্শ
            </span>
            <Badge tone={irrigationTone.badge}>{irrigation.badge_text_bn}</Badge>
          </div>
          <p className="text-body text-text-secondary">{irrigation.advice_bn}</p>
        </div>
      </Card>

      {/* Market flash */}
      {market_flash && market_flash.length > 0 && (
        <section aria-labelledby="market-flash-heading">
          <SectionHeader
            id="market-flash-heading"
            title="বাজারের খণ্ডচিত্র"
            action={(
              <button type="button" onClick={() => navigate('/app/market')} className="inline-flex items-center gap-0.5 text-caption font-semibold text-primary">
                বিস্তারিত <ChevronRight size={14} />
              </button>
            )}
          />
          <div className="scrollbar-hide flex snap-x gap-3 overflow-x-auto pb-1">
            {market_flash.map((item, idx) => (
              <Card key={idx} className="flex w-36 shrink-0 snap-start flex-col justify-between p-3">
                <p className="text-caption font-semibold text-text-secondary">{item.crop_bn}</p>
                <div className="mt-2 flex items-center gap-1.5">
                  <span className="text-body-lg font-bold tabular-nums text-text-primary">৳{item.price_bdt_per_kg}</span>
                  <span className={item.trend === 'up' ? 'text-success' : item.trend === 'down' ? 'text-danger' : 'text-text-tertiary'} aria-hidden="true">
                    <TrendUp size={15} className={item.trend === 'down' ? 'rotate-180' : item.trend === 'flat' ? 'rotate-45' : ''} />
                  </span>
                </div>
                {item.simulated && <span className="mt-1 text-micro text-warning">সিমুলেটেড দাম</span>}
              </Card>
            ))}
          </div>
        </section>
      )}

      {/* Alerts */}
      <section aria-labelledby="alerts-heading">
        <SectionHeader id="alerts-heading" title="আজকের সতর্কতা" />
        <div className="flex flex-col gap-2">
          {visibleAlerts.length === 0 ? (
            <div className="rounded-card border border-success/20 bg-success-light px-4 py-3 text-center text-caption font-medium text-success-dark">
              আজ কোনো সতর্কতা নেই
            </div>
          ) : (
            visibleAlerts.map((alert) => (
              <Card key={alert.id} className={`relative border-l-4 p-3.5 pr-10 ${alert.type === 'pest' ? 'border-l-danger' : 'border-l-warning'}`}>
                <p className="text-body leading-snug text-text-primary">{alert.text_bn}</p>
                <button
                  type="button"
                  onClick={() => dismissAlert(alert.id)}
                  className="absolute right-1.5 top-1.5 flex h-9 w-9 items-center justify-center rounded-full text-text-tertiary hover:bg-primary-50"
                  aria-label="সতর্কতা বন্ধ করুন"
                >
                  ×
                </button>
              </Card>
            ))
          )}
        </div>
      </section>

      {/* Quick actions */}
      <section aria-labelledby="actions-heading">
        <SectionHeader id="actions-heading" title="জরুরি কাজ" />
        <div className="grid grid-cols-2 gap-3">
          {quickActions.map((action) => {
            const Icon = action.icon;
            return (
              <button
                key={action.path}
                type="button"
                onClick={() => navigate(action.path)}
                className="flex min-h-[76px] items-center gap-3 rounded-card border border-border bg-surface p-3 text-left shadow-card transition-transform duration-fast active:scale-[0.98]"
              >
                <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full ${action.tone}`} aria-hidden="true">
                  <Icon size={22} />
                </span>
                <span className="min-w-0">
                  <span className="block truncate text-body font-semibold text-text-primary">{action.label}</span>
                  <span className="block truncate text-micro text-text-tertiary">{action.hint}</span>
                </span>
              </button>
            );
          })}
        </div>
      </section>
    </div>
  );
}
