import { useEffect, useRef } from 'react';
import { ActionIcon } from '../ActionIcon';
import { oxymaxPublic, publishedCapacityLines, publishedDate } from '../oxymaxPublic';
import { isNativeDesktop, openExternalUrl } from '../services/desktopService';
import { europeanReferences, usReferences } from './privacyFormats';
import './technicalGuide.css';

const sections = [
  ['conception', 'Conception et IA'],
  ['decoupe', 'Contrôles de découpe'],
  ['mecanique', 'Mécanique et vue 3D'],
  ['atelier', 'Oxymax et dossier atelier'],
  ['formats', 'Formats USA et Europe'],
  ['architecture', 'Architecture et commandes'],
] as const;

const millimetres = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 1 });

function Sources({ sources }: { sources: readonly { label: string; url: string }[] }) {
  return (
    <ul className="guide-sources">
      {sources.map((source) => (
        <li key={source.url}>
          <a
            href={source.url}
            target="_blank"
            rel="noreferrer noopener"
            onClick={(event) => {
              if (!isNativeDesktop()) return;
              event.preventDefault();
              void openExternalUrl(source.url).catch(() => {});
            }}
          >
            {source.label}
          </a>
        </li>
      ))}
    </ul>
  );
}

function FormatTable({ market, references }: { market: string; references: typeof usReferences }) {
  return (
    <div className="guide-table-scroll" tabIndex={0} role="region" aria-label={`Formats — ${market}`}>
      <table>
        <caption>{market}</caption>
        <thead>
          <tr>
            <th scope="col">Référence</th>
            <th scope="col">Largeur × hauteur</th>
            <th scope="col">Panneau, montage et source</th>
          </tr>
        </thead>
        <tbody>
          {references.map(({ name, millimetres: size, inches, details, sources }) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              <td className="guide-dimension">
                {inches && <small>{inches.join(' × ')} po</small>}
                {size.map((dimension) => millimetres.format(dimension)).join(' × ')} mm
              </td>
              <td>
                {details}
                <Sources sources={sources} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function TechnicalGuide({ onClose }: { onClose: () => void }) {
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => title.current?.focus(), []);

  return (
    <main className="technical-guide" aria-labelledby="guide-title">
      <header className="guide-topbar">
        <button type="button" onClick={onClose}>
          <ActionIcon name="back" />
          Retour à l’atelier
        </button>
        <span>Acier Corten</span>
      </header>
      <div className="guide-layout">
        <nav aria-label="Sommaire du guide" className="guide-nav">
          <h2>Sur cette page</h2>
          <ul>
            {sections.map(([id, label]) => (
              <li key={id}>
                <a href={`#guide-${id}`}>{label}</a>
              </li>
            ))}
          </ul>
        </nav>
        <article className="guide-article">
          <header className="guide-intro">
            <h1 id="guide-title" tabIndex={-1} ref={title}>
              Du motif au dossier atelier
            </h1>
            <p>
              Acier Corten transforme un dessin en géométrie de découpe, localise les détails fragiles et permet de
              comparer le comportement de panneaux ajourés. Le projet conserve le dessin d’origine, les réglages, les
              révisions et les preuves associées au dossier atelier.
            </p>
          </header>

          <section id="guide-conception">
            <h2>Conception et IA</h2>
            <ol className="guide-steps">
              <li>
                <strong>Motif</strong> · choisir un modèle de la bibliothèque, importer un fichier ou préparer un brief
                IA.
              </li>
              <li>
                <strong>Découpe</strong> · caler le dessin à l’échelle, analyser les contours et examiner les constats
                localisés.
              </li>
              <li>
                <strong>Dossier atelier</strong> · revoir les pièces, régler les quantités et préparer les fichiers de
                fabrication.
              </li>
            </ol>
            <h3>Dimensions, formats et échelle</h3>
            <p>
              Saisir la largeur unitaire, la hauteur, l’épaisseur et, pour une composition de deux ou trois panneaux,
              l’écart entre eux. La largeur du dessin maître vaut <code>n × largeur + (n − 1) × écart</code>. Avec trois
              panneaux de 800 mm et deux intervalles de 30 mm, le dessin maître mesure 2 460 mm. L’application retire
              les intervalles du métal découpé et contrôle chaque panneau séparément.
            </p>
            <dl className="guide-definitions">
              <div>
                <dt>SVG</dt>
                <dd>
                  Surfaces remplies, contours fermés et transformations prises en charge. Les traits ouverts, scripts et
                  effets complexes sont refusés. Dans le parcours IA, le format et le viewBox du SVG correspondent au
                  brief, avec une unité égale à un millimètre.
                </dd>
              </div>
              <div>
                <dt>DXF</dt>
                <dd>
                  Polylignes légères fermées et cercles plans, en millimètres explicites. Le lecteur contrôle les unités
                  et la cohérence des contours avant l’analyse.
                </dd>
              </div>
              <div>
                <dt>PNG, JPEG et WebP</dt>
                <dd>
                  Une photo de biais se redresse d’abord : quatre coins et la taille réelle du panneau fixent la
                  perspective. Le cadrage donne l’échelle en mm/pixel. La lecture (luminosité ou couleur), le seuil et
                  la polarité transforment l’image en masque de métal et de vide, puis la vectorisation produit des
                  contours. L’aperçu met en regard la source, le masque et le tracé. Si le tracé échoue, l’application
                  nettoie le masque et indique la taille des détails qui ont pu être perdus.
                </dd>
              </div>
            </dl>
            <h3>Générer un dessin</h3>
            <p>
              <strong>Décrire une idée</strong> prépare un prompt SVG ou un prompt de masque PNG. Le brief porte les
              dimensions, les ponts, les ouvertures et la bordure. Il peut réserver des zones pleines pour les
              fixations. Le prompt image précise la polarité noir = métal, la cible d’occultation et la tolérance.
              Copier le prompt dans ChatGPT, puis coller le SVG ou importer le PNG recadré au format du panneau. Le
              tracé issu de l’image passe par les mêmes contrôles que le dessin importé.
            </p>
            <p>
              Un essai SVG peut aussi utiliser un serveur compatible llama.cpp sur <code>127.0.0.1</code>. L’app limite
              le temps et les appels, contrôle les propositions et conserve les informations de génération du motif
              retenu. L’import et la préparation du projet se font dans l’application installée.
            </p>
          </section>

          <section id="guide-decoupe">
            <h2>Contrôles de découpe</h2>
            <dl className="guide-definitions">
              <div>
                <dt>Continuité du métal</dt>
                <dd>
                  Chaque composante séparée est localisée. L’érosion retire virtuellement une bande de métal de la
                  moitié du seuil de pont. La séparation des zones restantes signale une liaison étroite à examiner.
                </dd>
              </div>
              <div>
                <dt>Col, pont et ouverture</dt>
                <dd>
                  Entre deux découpes, l’app mesure la distance minimale. Dans un même contour, elle cherche une section
                  locale du col et situe son centre quand la mesure est exploitable. Les pointes, les ouvertures trop
                  petites et les ponts longs ont leurs propres constats.
                </dd>
              </div>
              <div>
                <dt>Seuil appliqué</dt>
                <dd>
                  Pour les ponts, trous et bords, le moteur prend le maximum entre la cote minimale et le facteur de
                  procédé multiplié par l’épaisseur. La source apparaît dans le constat. En démonstration, le pont est
                  réglé à 8 mm et l’ouverture à 3 mm avant application des facteurs.
                </dd>
              </div>
              <div>
                <dt>Densité de coupe</dt>
                <dd>
                  Longueur de contour par surface dans une fenêtre locale, exprimée en m/m². Par défaut, la fenêtre vise
                  environ 150 mm et le repère vaut 20 m/m² par millimètre d’épaisseur, soit 60 à 3 mm. Une règle atelier
                  peut préciser sa fenêtre et son domaine de calibration. Un dépassement provisoire seul conserve le
                  tracé.
                </dd>
              </div>
              <div>
                <dt>Lecture d’une photo</dt>
                <dd>
                  En dessous du repère de quatre pixels, un raccord peut dépendre du seuillage. L’app montre la cote lue
                  sur le tracé en mm et en pixels, ou le seuil de pont en pixels lorsqu’elle n’a pas de section fiable.
                  Une correction automatique est suspendue dans ce cas. Vérifier le raccord sur l’original ou le DXF.
                </dd>
              </div>
            </dl>
            <h3>Masses, ajour et occultation</h3>
            <p>
              Ajour frontal = <code>1 − aire de métal / aire du panneau</code>. Masse de la face =
              <code> ρ × aire de métal × épaisseur</code>, avec les conversions d’unités. Pour une vue oblique, une
              épaisseur <var>t</var> décale la ligne de visée de <code>t × tan(θ)</code>. L’app estime l’occultation à
              0°, 30°, 45° et 60°. La masse affichée couvre la face dessinée, hors retours, cadre, poteaux et fixations.
            </p>
            <p>
              Le banc sur les produits Jardins Animés comporte huit traces de photos. Il donne 81 à 122 m/m² de densité
              locale maximale pour un repère provisoire de 20 m/m² à 1 mm. La topologie varie selon la vue utilisée. Ce
              banc documente la fidélité du tracé et les alertes du moteur. Le contrôle du DXF d’origine et les mesures
              sur pièce restent à obtenir.
            </p>
          </section>

          <section id="guide-mecanique">
            <h2>Mécanique et vue 3D</h2>
            <h3>Les entrées du modèle</h3>
            <p>
              L’étude utilise le contour analysé, l’épaisseur, le module d’Young, le coefficient de Poisson et la masse
              volumique. Dans le repère mécanique, Y monte et Z est normal à la plaque. Une pression en MPa agit sur le
              métal restant dans la direction Z. Le poids propre suit le vecteur de gravité et se calcule à partir de la
              masse surfacique de la tôle.
            </p>
            <p>
              Choisir entre un encastrement bas, un encastrement périphérique et un appui simple périphérique. Une
              plaque couchée sur son pourtour fléchit sous une gravité normale. Une plaque dressée encastrée en bas
              reçoit la gravité dans son plan. La stabilité hors plan demande alors une analyse distincte. Les supports
              idéaux représentent des conditions de calcul. Les retours pliés, soudures, jeux et poteaux d’un produit
              doivent être décrits pour en évaluer le montage réel.
            </p>
            <h3>Résoudre et vérifier</h3>
            <p>
              Gmsh maille la surface en triangles avec raffinement local possible. Le moteur contrôle les triangles
              dégénérés, les surfaces couvertes et la cohérence avec le contour. Code_Aster ou CalculiX résout le cas
              élastique linéaire dans un conteneur Docker local. Le moteur compare les forces et les moments des
              réactions aux charges appliquées avec un seuil relatif de 1 %.
            </p>
            <p>
              En étude de convergence, le pas de maille est divisé par deux à chaque niveau. La comparaison porte sur le
              déplacement maximal et sur le champ interpolé aux mêmes positions, avec un seuil de 1 % entre niveaux. Une
              flèche convergée peut coexister avec un pic de contrainte encore dépendant du maillage. L’app distingue
              fin d’exécution, qualité numérique et qualification physique.
            </p>
            <h3>Lire la déformée</h3>
            <p>
              La sonde lit les composantes du déplacement en mm et la contrainte équivalente de von Mises en MPa. Avec
              les triangles DKT de Code_Aster, les contraintes planes sont reconstruites par face à partir des efforts
              de membrane et de flexion. Avec les coques S6 de CalculiX, la carte montre le maximum aux points de Gauss
              de chaque élément. Les deux méthodes décrivent des champs différents.
            </p>
            <p>
              Dans <strong>Avancé → Résultats</strong>, comparer la vue texturée, le champ coloré et, selon la scène,
              les appuis, forces et contraintes. Le facteur d’amplification agit sur la géométrie dessinée. La légende,
              la flèche normale signée et sa position indiquent les valeurs du calcul. Pour comparer deux épaisseurs,
              partir du même motif et conserver la matière, la charge, les appuis et le protocole de maillage.
            </p>
            <p>
              <strong>Site et pose</strong> fournit des indicateurs rapides de vent et de porte-à-faux avec un modèle de
              poutre simplifié. Pour les grands déplacements, le flambement ou un pli permanent, la portée du calcul
              linéaire est insuffisante. Les essais de flambement et de charge-décharge élastique sont expérimentaux. Un
              retour à zéro dans un modèle élastique laisse le résidu permanent indéterminé.
            </p>
            <h3>Étudier un pli</h3>
            <p>
              <strong>Pliage atelier</strong> visualise un pli droit selon sa position, sa direction, son angle et son
              rayon intérieur. L’app signale les ajours traversés par le pli et permet de renseigner matière, outillage
              et limites de l’atelier. Le banc de section utilise une courbe matière pour explorer la flexion pure et la
              décharge d’un coupon plein. Les efforts de presse, la rupture et le comportement du panneau ajouré en
              pliage restent à qualifier.
            </p>
          </section>

          <section id="guide-atelier">
            <h2>Oxymax et dossier atelier</h2>
            <h3>Dimensions à vérifier avant commande</h3>
            <p>
              Comparer le format visible du panneau fini, le développé à plat avec retours et le format utile de tôle
              après les marges de prise et d’imbrication. Si un panneau a des retours, renseigner le développé pour la
              préparation de découpe et conserver la cote finie pour la pose.
            </p>
            <p>Le profil de l’app reprend les capacités publiques d’Oxymax relevées le {publishedDate}.</p>
            <ul>
              {publishedCapacityLines().map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
            <p>
              Confirmer pour la commande la nuance, l’épaisseur, le format, la disponibilité et les conditions de
              découpe avec l’atelier. Les cotes de table indiquent une capacité machine. La confirmation d’une ligne de
              stock dans un projet est liée à sa référence et à son dessin.
            </p>
            <Sources sources={Object.values(oxymaxPublic.sources)} />
            <h3>Relecture et traçabilité du DXF</h3>
            <p>
              Les DXF exportés sont nominaux et en millimètres. Les calques <code>DECOUPE_INTERIEURE</code> et
              <code> DECOUPE_EXTERIEURE</code> séparent les contours. La relecture compare topologie, surfaces et écarts
              dans la tolérance d’export. Définir avec l’atelier le trait de coupe, les amorçages, l’ordre de coupe et
              les tolérances.
            </p>
            <p>
              Le parcours atelier permet d’enregistrer une revue de découpe puis une revue du dossier, d’enregistrer une
              version des pièces approuvées et de préparer un ZIP contenant les documents associés. Les pièces,
              révisions et accords sont identifiés par empreinte. Le téléchargement et la déclaration locale de
              transmission sont deux actions distinctes. Une modification de contexte peut demander une nouvelle revue.
            </p>
          </section>

          <section id="guide-formats">
            <h2>Formats courants aux États-Unis et en Europe</h2>
            <p>
              Pour reprendre ces cotes, ouvrez le menu <strong>Format préréglé</strong> dans les dimensions du projet,
              le cadrage d’un motif ou le brief IA. Le format s’applique à la largeur et à la hauteur d’un panneau. La
              cote d’un écran assemblé sert de repère d’encombrement.
            </p>
            <p>
              Relevé du 26 novembre 2026, largeur × hauteur. Les fiches fabricants et distributeurs documentent des
              dimensions commerciales. Les mentions de vente sont celles des fabricants ou distributeurs cités. Les
              autres lignes sont des références de catalogue choisies pour leur format ou leur construction.
            </p>
            <div className="guide-format-pairs">
              <dl>
                <dt>Compact</dt>
                <dd>
                  Europe <strong>600 × 1 200 mm</strong>
                </dd>
                <dd>
                  États-Unis <strong>24 × 48 po</strong>
                </dd>
              </dl>
              <dl>
                <dt>Pleine hauteur</dt>
                <dd>
                  Europe <strong>900 × 1 800 mm</strong>
                </dd>
                <dd>
                  États-Unis <strong>36 × 72 po</strong>
                </dd>
              </dl>
            </div>
            <p>
              Ces deux paires gardent le rapport 1:2, avec une échelle américaine supérieure de 1,6 %. Elles permettent
              de réutiliser une composition visuelle puis de recalculer ses raccords, sa masse et sa tenue aux cotes
              exactes. En Europe, la hauteur de 1 800 mm revient avec des largeurs de 800 à 1 100 mm dans les gammes
              relevées.
            </p>
            <FormatTable market="États-Unis" references={usReferences} />
            <FormatTable market="Europe" references={europeanReferences} />
            <p>
              Un pouce vaut exactement 25,4 mm. Les cotes commerciales peuvent être nominales. Un écran assemblé, un
              panneau seul et une tôle brute demandent chacun leurs dimensions. Les taux d’intimité annoncés par un
              vendeur suivent sa propre méthode de mesure.
            </p>
          </section>

          <section id="guide-architecture">
            <h2>Architecture et commandes</h2>
            <dl className="guide-definitions">
              <div>
                <dt>Interface</dt>
                <dd>
                  React et TypeScript pour le parcours, Three.js pour les scènes 3D. Tauri transmet les opérations au
                  worker Python via un contrat de messages validé. L’aperçu navigateur donne accès aux motifs et aux
                  démonstrations embarquées.
                </dd>
              </div>
              <div>
                <dt>Moteur</dt>
                <dd>
                  Shapely traite les polygones, ezdxf lit et écrit les DXF, VTracer vectorise les images. Gmsh et les
                  solveurs sont isolés du rendu. Les opérations longues ont un suivi et une annulation selon
                  l’opération.
                </dd>
              </div>
              <div>
                <dt>Stockage</dt>
                <dd>
                  Dossier local avec projet JSON, originaux, géométries, rapports et historique. Les calculs lient leurs
                  entrées et artefacts à une révision. La réutilisation contrôle les empreintes de la géométrie, du cas,
                  du maillage et du moteur.
                </dd>
              </div>
              <div>
                <dt>Diagnostic</dt>
                <dd>
                  <strong>Outils → Capacités de la machine</strong> permet de vérifier les composants disponibles. Le{' '}
                  <strong>Journal de débogage</strong> présente les opérations et leurs erreurs. Les solveurs
                  nécessitent les images Docker prévues par l’application.
                </dd>
              </div>
            </dl>
            <details className="guide-cli">
              <summary>Équivalents en ligne de commande</summary>
              <p>Depuis le dépôt et l’environnement Python installé. Utiliser des dossiers de sortie neufs.</p>
              <pre>
                <code>{`acier-corten doctor
acier-corten analyze examples/02-round-holes.svg --width 900 --height 1800 --thickness 3 --out artifacts/analyse-neuve
acier-corten mechanical-study --case examples/mechanical/beam.json --solver calculix --out artifacts/etude-neuve
acier-corten mechanical-compare --study-a artifacts/etude-a --study-b artifacts/etude-b --out artifacts/comparaison-neuve`}</code>
              </pre>
              <p>
                <code>report.html</code> présente la synthèse. Les JSON de l’étude, le maillage, les champs et le
                manifeste permettent de retracer les résultats.
              </p>
            </details>
          </section>
        </article>
      </div>
    </main>
  );
}
