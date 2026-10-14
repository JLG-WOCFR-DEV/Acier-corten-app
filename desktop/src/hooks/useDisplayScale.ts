import { useEffect, useState } from 'react';
import { DISPLAY_SCALE_KEY, readDisplayScale } from '../displayScale';
import { readOptionalPreference, writeOptionalPreference } from '../services/preferencesStore';

/** Display only. Data coordinates, worker requests and export units never use this scale. */
export function useDisplayScale() {
  const [scale, setScale] = useState(() => readDisplayScale(readOptionalPreference(DISPLAY_SCALE_KEY)));
  const [issue, setIssue] = useState('');
  useEffect(() => {
    const root = document.documentElement;
    const previousFont = root.style.fontSize;
    const previousScale = root.style.getPropertyValue('--ui-scale');
    const previousAttribute = root.dataset.displayScale;
    root.style.fontSize = `${81.25 * scale}%`;
    root.style.setProperty('--ui-scale', String(scale));
    root.dataset.displayScale = String(scale);
    return () => {
      root.style.fontSize = previousFont;
      if (previousScale) root.style.setProperty('--ui-scale', previousScale);
      else root.style.removeProperty('--ui-scale');
      if (previousAttribute === undefined) delete root.dataset.displayScale;
      else root.dataset.displayScale = previousAttribute;
    };
  }, [scale]);
  function chooseScale(value: string) {
    const next = readDisplayScale(value);
    if (String(next) !== value) return;
    setScale(next);
    setIssue(
      writeOptionalPreference(DISPLAY_SCALE_KEY, String(next))
        ? ''
        : 'Taille appliquée pour cette session. Le réglage n’a pas pu être enregistré.',
    );
  }
  return { scale, chooseScale, issue };
}
