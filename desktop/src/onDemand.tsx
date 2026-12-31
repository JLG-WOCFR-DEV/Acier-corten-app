import { type ComponentType, lazy, type LazyExoticComponent, useState } from 'react';

/**
 * A screen kept out of the startup code, with `preload` to fetch it before it is asked for.
 * Once fetched it is drawn at once: `lazy` alone always shows its waiting text for a moment.
 */
export function onDemand<Props extends object>(load: () => Promise<{ default: ComponentType<Props> }>) {
  let loaded: ComponentType<Props> | null = null;
  const fetch = () =>
    load().then((module) => {
      loaded = module.default;
      return module;
    });
  const Waiting = lazy(fetch) as unknown as ComponentType<Props> & LazyExoticComponent<ComponentType<Props>>;
  function OnDemand(props: Props) {
    // Kept for the life of the screen: changing component would lose what is typed in it.
    const [Screen] = useState<ComponentType<Props>>(() => loaded ?? Waiting);
    return <Screen {...props} />;
  }
  return Object.assign(OnDemand, {
    /** A failed fetch is not reported here: opening the screen tries again and says so. */
    preload: () => {
      if (!loaded) void fetch().catch(() => {});
    },
  });
}
