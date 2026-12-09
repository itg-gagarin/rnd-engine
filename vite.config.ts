// Screens: React + TypeScript built by Vite from web/ into dist/ (Vercel serves dist/).
// Tailwind CSS v4 for the shadcn/ui components (D-22); `@/` is web/src.
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  root: 'web',
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./web/src', import.meta.url)) } },
  build: { outDir: '../dist', emptyOutDir: true },
});
