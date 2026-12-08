import { useTranslation } from 'react-i18next';
import { Globe } from '../ui/Icons.jsx';

/**
 * Bengali/English language toggle button.
 */
export function LanguageSwitcher({ compact = false }) {
  const { i18n } = useTranslation();
  const currentLang = i18n.language;

  const toggle = () => {
    const next = currentLang === 'bn' ? 'en' : 'bn';
    i18n.changeLanguage(next);
    localStorage.setItem('kb_lang', next);
  };

  if (compact) {
    return (
      <button
        type="button"
        onClick={toggle}
        // min-h-11: 44px touch target even though the pill stays visually small.
        className="flex min-h-11 items-center gap-1 rounded-pill bg-primary/10 px-2.5 text-xs font-semibold text-primary transition-colors hover:bg-primary/20"
        aria-label="Switch language"
      >
        <span className={currentLang === 'bn' ? 'opacity-50' : 'font-bold'}>EN</span>
        <span className="text-border">|</span>
        <span className={currentLang === 'en' ? 'opacity-50' : 'font-bold'}>বাং</span>
      </button>
    );
  }

  return (
    <button
      type="button"
      onClick={toggle}
      className="flex min-h-11 items-center gap-2 rounded-btn border border-border px-4 text-sm font-medium transition-colors hover:bg-primary/5"
      aria-label="Switch language"
    >
      <Globe size={16} aria-hidden="true" />
      <span>{currentLang === 'bn' ? 'English' : 'বাংলা'}</span>
    </button>
  );
}
