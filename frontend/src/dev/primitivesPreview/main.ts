// Dev-only preview of the shadcn-vue primitives (ADR-0020). Served by `npm run dev`
// at /ui-preview.html; `vite build` only bundles index.html, so it never ships.
import { createApp } from 'vue';
import PrimitivesPreview from './PrimitivesPreview.vue';
import '@/shared/theme/ui.css';
import '@/shared/theme/tokens.css';

createApp(PrimitivesPreview).mount('#app');
