import { useState, useEffect } from 'react';
import { Button } from '../components/ui/button';
import { type CalculationProgress, calculationLabel, elapsedTime } from '../calculationProgress';
import { cancellationMessage } from '../cancellationDisplay';
import type { Setter } from '../workbench/types';

type StatusBarProps = {
  progress?: CalculationProgress | null;
  status: { tone: string; text: string };
  busy: boolean;
  cancelCalculation?: () => Promise<unknown>;
  cancel: () => Promise<unknown>;
  messages: string[];
  setMessages: Setter<string[]>;
  setError: Setter<string>;
  onDebug: () => void;
};

/** Journey status, cancellation of the running operation and the latest messages. */
export function StatusBar({
  status,
  progress,
  busy,
  cancel,
  cancelCalculation,
  messages,
  setMessages,
  setError,
  onDebug,
}: StatusBarProps) {
  return (
    <footer className="statusbar">
      <div role="status" aria-live="polite" data-journey-status={status.tone}>
        <span className={busy ? 'pulse' : ''}>●</span>
        {status.text}
      </div>
      {progress && <CalculationTimer progress={progress} />}
      {cancelCalculation && (
        <Button
          variant="outline"
          size="sm"
          onClick={() =>
            void cancelCalculation()
              .then((ack) => {
                const message = cancellationMessage(ack);
                if (message) setMessages((m) => [...m, message]);
              })
              .catch((e) => setError(String(e)))
          }
        >
          Annuler le calcul
        </Button>
      )}
      {busy && (
        <Button
          variant="outline"
          size="sm"
          onClick={() =>
            cancel()
              .then((ack) => {
                const message = cancellationMessage(ack);
                if (message) setMessages((m) => [...m, message]);
              })
              .catch((e) => setError(String(e)))
          }
        >
          Annuler
        </Button>
      )}
      <span>Pour revue et devis</span>
      <details className="status-details">
        <summary>Détails</summary>
        {messages.length > 0 && (
          <ul>
            {messages.map((message, index) => (
              <li key={index}>{message}</li>
            ))}
          </ul>
        )}
        <p>Application expérimentale. Qualification physique non évaluée.</p>
        <Button variant="outline" size="sm" onClick={onDebug}>
          Ouvrir le journal
        </Button>
      </details>
    </footer>
  );
}

function CalculationTimer({ progress }: { progress: CalculationProgress }) {
  const [now, setNow] = useState(() => performance.now());
  useEffect(() => {
    const interval = window.setInterval(() => setNow(performance.now()), 1000);
    return () => window.clearInterval(interval);
  }, []);
  return (
    <div className="calculation-progress">
      <strong role="status">{calculationLabel(progress)}</strong>{' '}
      <span role="timer">
        {elapsedTime(now - progress.stageStarted)} · total {elapsedTime(now - progress.started)}
      </span>
    </div>
  );
}
