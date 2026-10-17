import { Component, type ReactNode } from 'react';
import { recordDebug } from './debugLog';

// A rejected lazy import escapes Suspense. Keep the failure local to the view
// so that the project, result tables and navigation remain mounted.
export default class View3DBoundary extends Component<
  {
    children: ReactNode;
    onExit?: () => void;
    exitLabel?: string;
  },
  { failed: boolean }
> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch(error: unknown) {
    recordDebug('graphics', `Vue 3D indisponible : ${error instanceof Error ? error.message : String(error)}`);
  }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <section className="issue-notice" role="alert" aria-label="Vue 3D indisponible">
        <strong>La vue 3D n’a pas pu être affichée.</strong>
        <p>
          Les réglages et les résultats restent accessibles. Le détail de l’erreur est disponible dans le journal de
          débogage.
        </p>
        {this.props.onExit && (
          <button type="button" onClick={this.props.onExit}>
            {this.props.exitLabel ?? 'Revenir au dessin 2D'}
          </button>
        )}
      </section>
    );
  }
}
