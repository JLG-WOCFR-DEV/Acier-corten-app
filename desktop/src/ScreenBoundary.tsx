import { Component, type ReactNode } from 'react';
import { recordDebug } from './debugLog';

type Props = {
  children: ReactNode;
  /** The whole window, as opposed to one part of it beside working commands. */
  whole?: boolean;
  /** A change of what is shown, such as another step or project, tries the display again. */
  shows?: string;
};

/** An unexpected display error leaves a message and a way out, never an empty window. */
export default class ScreenBoundary extends Component<Props, { detail: string | null }> {
  state = { detail: null };
  static getDerivedStateFromError(error: unknown) {
    return { detail: error instanceof Error ? `${error.name} : ${error.message}` : String(error) };
  }
  componentDidCatch(error: unknown) {
    recordDebug('error', `Affichage interrompu : ${error instanceof Error ? error.message : String(error)}`);
  }
  componentDidUpdate(previous: Props) {
    if (this.state.detail !== null && previous.shows !== this.props.shows) this.setState({ detail: null });
  }
  render() {
    const { whole, children } = this.props;
    if (this.state.detail === null) return children;
    return (
      <section className={'issue-notice' + (whole ? ' screen-stopped' : '')} role="alert">
        <strong>{whole ? 'L’affichage s’est interrompu.' : 'Cette partie n’a pas pu être affichée.'}</strong>
        <p>
          Vos projets enregistrés ne sont pas touchés. Une saisie non enregistrée peut être à refaire.
          {!whole && ' Les autres étapes restent accessibles.'}
        </p>
        <button type="button" onClick={() => this.setState({ detail: null })}>
          Réessayer
        </button>{' '}
        <button type="button" onClick={() => window.location.reload()}>
          Recharger l’application
        </button>
        <details>
          <summary>Détail de l’erreur</summary>
          <pre>{this.state.detail}</pre>
        </details>
      </section>
    );
  }
}
