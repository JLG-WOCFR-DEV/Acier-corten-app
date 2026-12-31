/** Export the existing browser preview into its own Sites checkout. No native runtime or project data. */
import { createHash } from 'node:crypto';
import { cp, mkdir, readFile, readdir, rm, writeFile } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const source = resolve(root, 'desktop');
const destination = resolve(root, 'output/sites/acier-corten-preview');
const hosting = JSON.parse(await readFile(resolve(destination, '.openai/hosting.json'), 'utf8'));
if (!hosting.project_id || hosting.static?.directory !== 'dist') {
  throw Error('Register the Site in output/sites/acier-corten-preview before preparing its source.');
}

// Never publish an intermediate catalogue while its offline calculations are running.
const catalogue = JSON.parse(await readFile(resolve(root, 'src/oxypanel/data/motifs/catalog.json'), 'utf8'));
for (const motif of catalogue.entries) {
  const raw = await readFile(resolve(source, 'public/browser-mechanics', motif.id + '.json'));
  const data = JSON.parse(raw);
  if (data.source_sha256 !== motif.sourceSha256 || data.panels.length !== motif.panels ||
      data.support_model !== 'simple_perimeter_with_continuous_bottom_in_plane_bearing_v1' ||
      data.panels.some(p => p.status !== 'available' && !(p.status === 'unsupported' && p.geometry.polygons.length > 1))) {
    throw Error(`Le modèle de ${motif.id} n’est pas prêt pour la publication.`);
  }
  const linearHash = createHash('sha256').update(raw).digest('hex');
  for (const panel of data.panels) if (panel.status === 'available') {
    for (const support of Object.keys(panel.responses)) {
      const basis = JSON.parse(await readFile(resolve(source, 'public/browser-nonlinear', `${motif.id}-${panel.panel}-${support}.json`), 'utf8'));
      if (basis.kind !== 'BrowserRitzBasis' || basis.linear_model_sha256 !== linearHash ||
          basis.source_sha256 !== motif.sourceSha256 || basis.panel !== panel.panel || basis.support !== support ||
          !(basis.basis.relaxation_amplitude_per_mm2 > 0) ||
          basis.basis.bending_work_error > 0.005 || basis.basis.membrane_work_error > 0.005 ||
          basis.basis.relaxation_mm.length !== panel.positions_mm.length ||
          basis.basis.curvature_per_mm.length !== panel.triangles.length) {
        throw Error(`Base non linéaire incompatible : ${motif.id}, panneau ${panel.panel}, ${support}.`);
      }
    }
  }
}

await mkdir(destination, { recursive: true });
for (const directory of ['src', 'public']) {
  await rm(resolve(destination, directory), { recursive: true, force: true });
  await cp(resolve(source, directory), resolve(destination, directory), { recursive: true });
}
// These two frontend modules share source assets with Python in the native repository.
// Keep the assets inside this independent checkout and relocate only their import paths.
await mkdir(resolve(destination, 'src/data'), { recursive: true });
await cp(resolve(root, 'src/oxypanel/data/motifs'), resolve(destination, 'src/data/motifs'), { recursive: true });
await cp(resolve(root, 'examples/laser-tree-brief.svg'), resolve(destination, 'src/data/laser-tree-brief.svg'));
for (const [filename, original, relocated] of [
  ['motifLibrary.ts', '../../src/oxypanel/data/motifs/', './data/motifs/'],
  ['CuttingPromptWorkflow.tsx', '../../examples/laser-tree-brief.svg', './data/laser-tree-brief.svg'],
]) {
  const file = resolve(destination, 'src', filename);
  await writeFile(file, (await readFile(file, 'utf8')).replaceAll(original, relocated));
}
for (const filename of ['index.html', 'tsconfig.json', 'vite.config.ts', 'bundlePlugins.ts', 'package-lock.json']) {
  await cp(resolve(source, filename), resolve(destination, filename));
}
const manifest = JSON.parse(await readFile(resolve(source, 'package.json'), 'utf8'));
manifest.scripts = {
  dev: 'vite --host 127.0.0.1',
  build: 'tsc && vite build && node scripts/compress-browser-assets.mjs dist',
  preview: 'vite preview --host 127.0.0.1',
};
await mkdir(resolve(destination, 'scripts'), { recursive: true });
await cp(resolve(source, 'scripts/compress-browser-assets.mjs'), resolve(destination, 'scripts/compress-browser-assets.mjs'));
await writeFile(resolve(destination, 'package.json'), JSON.stringify(manifest, null, 2) + '\n');
await writeFile(resolve(destination, '.gitignore'), 'node_modules\ndist/\n.env\n.env.*\n*.log\n');

const digest = createHash('sha256');
async function hashTree(directory, relative = '') {
  for (const entry of (await readdir(directory, { withFileTypes: true })).sort((a, b) => a.name.localeCompare(b.name))) {
    if (['.git', '.openai', 'node_modules', 'dist', 'preview-source.json', 'README.md'].includes(entry.name)) continue;
    const name = relative + entry.name;
    if (entry.isDirectory()) await hashTree(resolve(directory, entry.name), name + '/');
    else {
      digest.update(name + '\0');
      digest.update(await readFile(resolve(directory, entry.name)));
      digest.update('\0');
    }
  }
}
await hashTree(destination);
const provenance = {
  kind: 'AcierCortenBrowserPreview',
  source_commit: execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8' }).trim(),
  includes_working_tree: true,
  exported_source_sha256: digest.digest('hex'),
  scope: 'Catalogue 3D; linear DKT comparison and browser-local reduced von Karman/J2 load-unload simulation, global one-mode buckling upper-bound, material parameters and residual deformation. Local buckling and finite rotations remain outside the reduced model. Custom imports and native project exports require the desktop application.',
};
await writeFile(resolve(destination, 'preview-source.json'), JSON.stringify(provenance, null, 2) + '\n');
await writeFile(resolve(destination, 'README.md'), `# Acier Corten — aperçu navigateur\n\nSource exportée depuis le projet Acier Corten par \`scripts/prepare-gpt-site.mjs\`.\n\nCette publication ouvre tous les motifs du catalogue en 3D. Le mode non linéaire réalise un cycle de poids propre puis de décharge dans un Worker du navigateur : un mode de flexion DKT, deux champs membranaires, cinématique de von Kármán et plasticité J2 en contraintes planes. Le seuil de flambement global est une borne supérieure à un mode, sans garantie contre un flambement local. La forme permanente est mesurée après retrait du poids, relativement à la géométrie initiale imparfaite. La stabilité et la convergence sont contrôlées ; les grandes rotations ou pertes de stabilité interrompent le calcul. Le calcul réduit reste expérimental. Le mode élastique linéaire précédent reste disponible pour comparaison. Les paramètres matière, l’épaisseur, l’inclinaison et trois conditions d’appui sont modifiables. Les morceaux détachés sans appui sont signalés sans résultat statique inventé. Les imports de fichiers et les exports de projets restent disponibles dans l’application locale.\n\nInstallation : \`npm ci\`. Construction : \`npm run build\`. Le dossier \`dist/\` est publié sur GPT Site avec le manifeste \`.openai/hosting.json\`.\n\nVoir \`preview-source.json\` pour la provenance exacte de l’export, qui inclut les corrections de l’arbre de travail.\n`);
console.log(JSON.stringify({ checkout: destination, project_id: hosting.project_id, ...provenance }, null, 2));
