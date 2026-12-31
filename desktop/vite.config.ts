import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import {fileURLToPath} from 'node:url';
import {motifCatalogPlugin, threePlugin} from './bundlePlugins.ts';

// Libraries the shell needs at startup. Without a named group they would merge into `main`.
const startupLibraries = /[\\/]node_modules[\\/](?:react|react-dom|scheduler|use-sync-external-store|@base-ui|@floating-ui|effect|cn|class-variance-authority|clsx|tailwind-merge)[\\/]/;

function chunkName(id: string) {
  // The HDR loader only serves the photographed environments, which load on demand with it.
  if (/[\\/]node_modules[\\/]three[\\/]examples[\\/]jsm[\\/]loaders[\\/]HDRLoader/.test(id)) return null;
  // three is shared by several lazy views; a named chunk keeps its budget stable.
  if (/[\\/]node_modules[\\/]three[\\/]/.test(id)) return 'three';
  // The comparison picker is lazy. Keep its select implementation out of the startup libraries.
  if (/[\\/]node_modules[\\/]@base-ui[\\/]react[\\/]select[\\/]/.test(id)) return null;
  if (startupLibraries.test(id)) return 'vendor';
  // What every Lucide icon runs through; unnamed, it moves in and out of `main` when a dialog changes. The icons follow their users.
  if (/[\\/]node_modules[\\/]lucide-react[\\/]dist[\\/]esm[\\/](?!icons[\\/])/.test(id)) return 'vendor';
  // Shared by the shell and most dialogs; unnamed, it moves in and out of `main` when an import changes.
  if (/[\\/]src[\\/]journeyMessages\.ts$/.test(id)) return 'journeyMessages';
  return null;
}

export default defineConfig({
  plugins: [motifCatalogPlugin(), threePlugin(), react(), tailwindcss()],
  json: {stringify: false},
  resolve: {alias: {'@': fileURLToPath(new URL('./src', import.meta.url))}},
  build: {
    rollupOptions: {
      // The shadcn probe page (probe.html) is a development fixture: `npm run dev` still serves it,
      // the production build leaves it out.
      input: {main: fileURLToPath(new URL('./index.html', import.meta.url))},
      output: {codeSplitting: {groups: [
        {name: chunkName},
        // Also shared by the shell and the dialogs. Alone: it would otherwise take half of `vendor` with it.
        {name: 'browserFiles', test: /[\\/]src[\\/]services[\\/]browserFiles\.ts$/, includeDependenciesRecursively: false},
      ]}},
    },
  },
  server: {port: 5173, strictPort: true, host: '127.0.0.1'},
  clearScreen: false,
});
