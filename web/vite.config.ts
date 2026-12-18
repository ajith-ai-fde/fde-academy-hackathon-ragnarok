import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';

// Built into app/static and served by FastAPI from the same origin as /session and /ui/ask.
export default defineConfig({
  plugins: [react()],
  base: '/',
  build: {outDir: '../app/static', emptyOutDir: true, sourcemap: false, chunkSizeWarningLimit: 1500},
  server: {
    proxy: {'/session': 'http://127.0.0.1:8000', '/ui': 'http://127.0.0.1:8000', '/readyz': 'http://127.0.0.1:8000'},
  },
});
