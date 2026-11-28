import { americanPanelSizes, europeanPanelSizes, inchesToMillimetres, type PanelDimensions } from '../panelFormats';

type Source = { label: string; url: string };
type Reference = {
  name: string;
  millimetres: PanelDimensions;
  inches?: readonly [width: number, height: number];
  details: string;
  sources: readonly Source[];
};

const core = {
  label: 'Catalogue CORE',
  url: 'https://www.corelp.co.uk/wp-content/uploads/2022/11/2022-Product-Brochure-1.pdf',
};
const oxyShield = {
  label: 'OUTDECO USA · OXY-Shield',
  url: 'https://outdecousa.com/steel-panels/oxy-shield-panels/',
};

function american(
  reference: Omit<Reference, 'millimetres' | 'inches'>,
  inches: NonNullable<Reference['inches']>,
): Reference {
  return { ...reference, inches, millimetres: inchesToMillimetres(inches) };
}

export const usReferences: readonly Reference[] = [
  american(
    {
      name: 'Ejoy TreeLeaves',
      details: 'Module individuel à motif feuillage, annoncé en métal découpé au laser.',
      sources: [{ label: 'Fiche Home Depot', url: 'https://www.homedepot.com/p/313387224' }],
    },
    americanPanelSizes.compact,
  ),
  american(
    {
      name: 'OUTDECO Rainforest / Leafspray',
      details: 'Panneaux intermédiaires en acier galvanisé thermolaqué de 1 mm, avec retours sur quatre côtés.',
      sources: [{ label: 'OUTDECO USA · Black Steel', url: 'https://outdecousa.com/steel-panels/black-steel-panels/' }],
    },
    americanPanelSizes.intermediate,
  ),
  american(
    {
      name: 'OUTDECO OXY-Shield Bamboo / Rainforest / Leaf',
      details: 'Panneau pleine hauteur. Le fabricant annonce 80 % d’intimité pour Bamboo et 75 % pour Rainforest.',
      sources: [
        oxyShield,
        {
          label: 'Home Depot · tri « Top Sellers »',
          url: 'https://www.homedepot.com/b/Lumber-Composites-Fencing-Gates-Outdoor-Privacy-Screens/OUTDECO/6-ft/Metal/N-5yc1vZ2fkp6anZgivZ1z0vb5jZ1z1urg5',
        },
      ],
    },
    americanPanelSizes.tall,
  ),
  american(
    {
      name: 'SpassWay AHD-202501006',
      details: 'Écran assemblé en trois éléments, annoncé « 6 × 4 ft ». La fiche cote l’ensemble à 47 × 72 po.',
      sources: [{ label: 'Fiche Home Depot', url: 'https://www.homedepot.com/p/334779294' }],
    },
    americanPanelSizes.assembled,
  ),
  american(
    {
      name: 'Dovelina HD-202472204',
      details: 'Écran à lames en métal galvanisé, marqué « Best Seller » par Home Depot lors du relevé.',
      sources: [
        {
          label: 'Sélection Dovelina chez Home Depot',
          url: 'https://www.homedepot.com/b/Lumber-Composites-Fencing-Gates-Outdoor-Privacy-Screens/Dovelina/Black/N-5yc1vZ2fkp6anZzqtZ1z0vm5i',
        },
      ],
    },
    americanPanelSizes.assembled,
  ),
];

export const europeanReferences: readonly Reference[] = [
  {
    name: 'CORE-TEN Bamboo / Hive · Royaume-Uni',
    millimetres: europeanPanelSizes.compact,
    details: 'Module compact proposé sur plusieurs motifs de la gamme acier.',
    sources: [core],
  },
  {
    name: 'Jardins Animés · Scène végétale · France',
    millimetres: europeanPanelSizes.tall800,
    details:
      'Tôle de 1 mm et retour de 40 mm sur la fiche individuelle. Le lot annonce 2 400 mm de largeur pour trois panneaux.',
    sources: [
      {
        label: 'Fougère et graminées',
        url: 'https://fr.jardins-animes.com/panneau-decoratif-acier-corten-180cm-fougere-graminees-p-5214.html',
      },
      {
        label: 'Lot corten',
        url: 'https://fr.jardins-animes.com/panneaux-decoratifs-acier-corten-240-180cm-scene-vegetale-lot-p-5213.html',
      },
    ],
  },
  {
    name: 'BOBI Métal · Totem corten plein · France',
    millimetres: europeanPanelSizes.tall800,
    details:
      'Panneau plein marqué « Meilleure vente » sur la fiche du fabricant. Largeurs de 500, 800 et 1 080 mm, avec retours de 40 mm.',
    sources: [{ label: 'Fiche BOBI Métal', url: 'https://bobimetal.fr/produits/totem-corten-plein' }],
  },
  {
    name: 'madecoupesurmesure · Coton / Pissenlit · France',
    millimetres: europeanPanelSizes.tall850,
    details: 'Tôle de corten de 3 mm, profondeur hors tout de 50 mm avec retours pliés.',
    sources: [
      { label: 'Gamme du fabricant', url: 'https://madecoupesurmesure.fr/fr/113-panneau-brise-vue-acier-corten' },
    ],
  },
  {
    name: 'CORE-TEN Bamboo / floraworld Querstreifen · Royaume-Uni / Allemagne',
    millimetres: europeanPanelSizes.tall900,
    details: 'Même format pleine hauteur sur un motif bambou et sur un panneau à fentes horizontales.',
    sources: [
      core,
      {
        label: 'floraworld chez HORNBACH',
        url: 'https://www.hornbach.de/p/sichtschutzwand-floraworld-querstreifen-corten-90-x-180-cm-rost/12609362/',
      },
    ],
  },
  {
    name: 'Wellker Geras Corten · Allemagne',
    millimetres: europeanPanelSizes.tall900,
    details:
      'Panneau plein de 2 mm marqué « Topseller » chez BENZ24. Une version à motif vertical existe au même format.',
    sources: [{ label: 'Gamme Corten BENZ24', url: 'https://benz24.de/sichtschutzzaun/cortenstahl/' }],
  },
  {
    name: 'Eurokorten · Brise-vue · France',
    millimetres: europeanPanelSizes.tall1050,
    details: 'Format standard du fabricant, en corten de 3 mm avec plis latéraux et piquets en U.',
    sources: [
      { label: 'Fiche Eurokorten', url: 'https://www.eurokorten.com/le-corten/utilisations/jardin/brises-vues/' },
    ],
  },
  {
    name: 'ADEZZ · Abstract · Pays-Bas',
    millimetres: europeanPanelSizes.tall1100,
    details: 'Panneau en corten de 2 mm, de 50 mm de profondeur hors tout.',
    sources: [
      {
        label: 'Fiche ADEZZ Abstract',
        url: 'https://www.adezz.com/nl-nl/p/tuinproducten/488/panelen/paneel-abstract/cortenstaal/2855/1100x50x1800?productId=2855',
      },
    ],
  },
];
