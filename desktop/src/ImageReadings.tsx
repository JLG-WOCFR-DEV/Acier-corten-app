import { useEffect, useRef, useState } from 'react';
import { createNativeWorkerTransport } from './services/nativeWorker';
import type { WorkerTransport } from './workerSession';
import { isCurrentReading, readingChoices, readingLabel, type ImageReading } from './imageReading';

/** Ways to read a photograph, shown as thumbnails: nothing changes until one is chosen. */
export default function ImageReadings({
  path,
  sourceSha256,
  settings,
  raster,
  identity,
  transport,
  choose,
}: {
  path: string;
  sourceSha256: string;
  settings: Record<string, any>;
  raster: Record<string, any>;
  /** Changes when the image, its framing or the project does: the thumbnails are then read again. */
  identity: string;
  transport?: WorkerTransport;
  choose: (reading: ImageReading) => void;
}) {
  const [state, setState] = useState<{ identity: string; readings: ImageReading[] | null } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const request = useRef({ path, sourceSha256, settings });
  request.current = { path, sourceSha256, settings };
  useEffect(() => {
    let alive = true,
      done = false;
    const session = transport ?? createNativeWorkerTransport();
    session.mount?.();
    const { path, sourceSha256, settings } = request.current;
    void session
      .request({ operation: 'suggest_readings', path, expected_source_sha256: sourceSha256, settings })
      .then((value) => {
        if (value.source_sha256 !== sourceSha256) throw new Error('Image remplacée pendant la lecture.');
        if (alive) setState({ identity, readings: readingChoices(value.readings) });
      })
      .catch(() => {
        if (alive) setState({ identity, readings: null });
      })
      .finally(() => {
        done = true;
      });
    return () => {
      alive = false;
      if (!done) void session.cancel().catch((error) => session.reportCleanup?.(error));
      session.dispose?.();
    };
  }, [identity, attempt, transport]);
  const current = state?.identity === identity ? state : null;
  return (
    <section className="image-readings" aria-label="Lectures proposées">
      <h3>Lectures proposées</h3>
      {!current ? (
        <p className="helper" role="status">
          Lecture de l’image…
        </p>
      ) : !current.readings ? (
        <>
          <p className="helper" role="status">
            Propositions indisponibles. Vos réglages restent utilisables.
          </p>
          <button
            type="button"
            onClick={() => {
              setState(null);
              setAttempt((n) => n + 1);
            }}
          >
            Réessayer
          </button>
        </>
      ) : !current.readings.length ? (
        <p className="helper">Image unie : aucun motif à lire.</p>
      ) : (
        <>
          <p className="helper">Le métal est en noir. Choisissez l’image qui ressemble au panneau.</p>
          <div role="group" aria-label="Lecture de l’image">
            {current.readings.map((reading) => {
              const name = `${readingLabel(reading.reading)}${reading.invert ? ', inversée' : ''}`;
              return (
                <button
                  key={`${reading.reading}-${reading.invert}`}
                  type="button"
                  aria-pressed={isCurrentReading(raster, reading)}
                  onClick={() => choose(reading)}
                >
                  <img src={reading.thumbnail} alt="" />
                  <span>{name}</span>
                </button>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
}
