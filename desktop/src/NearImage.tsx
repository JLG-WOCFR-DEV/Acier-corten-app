import { useEffect, useRef, useState, type RefObject } from 'react';

/** True once the element is about to show, and from then on. */
export function useNear(element: RefObject<Element | null>) {
  const [near, setNear] = useState(() => typeof IntersectionObserver === 'undefined');
  useEffect(() => {
    if (near || !element.current) return;
    const observer = new IntersectionObserver(
      (entries) => entries.some((entry) => entry.isIntersecting) && setNear(true),
      { rootMargin: '300px' },
    );
    observer.observe(element.current);
    return () => observer.disconnect();
  }, [near, element]);
  return near;
}

/**
 * Reads a drawing when it is about to show. `loading="lazy"` alone reads more than 1 000 px ahead: on the first screen,
 * the whole collection.
 */
export default function NearImage({ src, alt }: { src: string; alt: string }) {
  const image = useRef<HTMLImageElement>(null);
  const near = useNear(image);
  return <img ref={image} src={near ? src : undefined} alt={alt} loading="lazy" />;
}
