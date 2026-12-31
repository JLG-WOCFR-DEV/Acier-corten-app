/** The system asks for less motion: what plays by itself goes to its end instead. */
export const reducedMotion = () => globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
