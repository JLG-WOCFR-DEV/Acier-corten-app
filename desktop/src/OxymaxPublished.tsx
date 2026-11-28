import { oxymaxPublic, publishedCapacityLines, publishedDate } from './oxymaxPublic';
import { isNativeDesktop, openExternalUrl } from './services/desktopService';

/** Read-only recap of what Oxymax publishes; the profile below stays the place where the workshop confirms values. */
export default function OxymaxPublished() {
  const { sources, not_published } = oxymaxPublic;
  const openLink = (event: React.MouseEvent<HTMLAnchorElement>, url: string) => {
    if (!isNativeDesktop()) return;
    event.preventDefault();
    void openExternalUrl(url).catch(() => {});
  };
  return (
    <details className="oxymax-published">
      <summary>Capacités publiées par Oxymax</summary>
      <p>
        Relevé du {publishedDate} sur le site de l’atelier. Ces capacités bornent le possible : elles ne confirment ni
        la nuance, ni l’épaisseur, ni le format de tôle de votre commande.
      </p>
      <ul>
        {publishedCapacityLines().map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      <p>
        Sources :{' '}
        {Object.values(sources).map((source, i) => (
          <span key={source.url}>
            {i > 0 && ' · '}
            <a href={source.url} target="_blank" rel="noreferrer noopener" onClick={(e) => openLink(e, source.url)}>
              {source.label}
            </a>
          </span>
        ))}
        .
      </p>
      <p>Non publié, à demander à l’atelier et à saisir ci-dessous une fois confirmé : {not_published.join(' ; ')}.</p>
    </details>
  );
}
