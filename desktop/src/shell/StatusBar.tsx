import { useState, useEffect } from 'react';
import { cancellationMessage } from '../cancellationDisplay';
import type { Setter } from '../workbench/types';

type StatusBarProps = {
  status: { tone: string; text: string };
  calculationProgress?: { started: number; label: string };
  busy: boolean;
  cancelCalculation?: () => Promise<unknown>;
  cancel: () => Promise<unknown>;
  messages: string[];
  setMessages: Setter<string[]>;
  setError: Setter<string>;
  onDebug: () => void;
};

function Elapsed({ started }: { started: number }) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [started]);
  return (
    <span role="timer" aria-label="Durée écoulée">
      {Math.max(0, Math.floor((now - started) / 1000))} s
    </span>
  );
}

/** Journey status, cancellation of the running operation and the latest messages. */
export function StatusBar({
  status,
  calculationProgress,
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
      {calculationProgress && (
        <>
          <span role="status">{calculationProgress.label}</span>
          <Elapsed started={calculationProgress.started} />
        </>
      )}
      {cancelCalculation && (
        <button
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
        </button>
      )}
      {busy && (
        <button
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
        </button>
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
        <button onClick={onDebug}>Ouvrir le journal</button>
      </details>
    </footer>
  );
}
