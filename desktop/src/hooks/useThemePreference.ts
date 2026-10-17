import { useEffect, useState } from 'react';
import { preferencesStorage } from '../services/preferencesStore';
import {
  loadThemePreference,
  readThemePreference,
  resolveTheme,
  saveThemePreference,
  themeTracksSystem,
  type ThemePreference,
} from '../shellContract';

/** Light, dark or system theme, applied to the document root and kept across sessions. */
export function useThemePreference() {
  const [themePreference, setThemePreference] = useState<ThemePreference>(() =>
    loadThemePreference(preferencesStorage),
  );
  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    const apply = () => {
      const resolved = resolveTheme(themePreference, media.matches);
      const root = document.documentElement;
      root.classList.remove('light', 'dark');
      root.classList.add(resolved);
      root.dataset.theme = themePreference;
      root.style.colorScheme = resolved;
    };
    apply();
    if (!themeTracksSystem(themePreference)) return;
    media.addEventListener('change', apply);
    return () => media.removeEventListener('change', apply);
  }, [themePreference]);
  function chooseTheme(value: string) {
    const next = readThemePreference(value);
    if (next !== value) return;
    setThemePreference(next);
    saveThemePreference(preferencesStorage, next);
  }
  return { themePreference, chooseTheme };
}
