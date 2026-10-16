import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import {fileURLToPath} from 'node:url';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {alias: {'@': fileURLToPath(new URL('./src', import.meta.url))}},
  build: {
    rollupOptions: {
      input: {
        main: fileURLToPath(new URL('./index.html', import.meta.url)),
        probe: fileURLToPath(new URL('./probe.html', import.meta.url)),
      },
      output: {
        // three is shared by several lazy views; a named chunk keeps its budget stable.
        codeSplitting: {groups: [{name: (id: string) => (/[\\/]node_modules[\\/]three[\\/]/.test(id) ? 'three' : null)}]},
      },
    },
  },
  server: {port: 5173, strictPort: true, host: '127.0.0.1'},
  clearScreen: false,
});
