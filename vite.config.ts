import { defineConfig } from 'vite';

export default defineConfig({
  base: './',
  server: { host: true, port: 5173 },
  build: {
    target: 'es2022',
    // Rapier ships its WASM inlined as base64, so its chunk is large by design.
    chunkSizeWarningLimit: 2600,
    rollupOptions: {
      output: {
        manualChunks: {
          three: ['three'],
          rapier: ['@dimforge/rapier3d-compat'],
          // Building blocks every map uses, Manila included.
          world: ['src/world/ManilaDistrictBuilder.ts', 'src/world/CommonProps.ts', 'src/world/Parking.ts', 'src/world/MaterialLibrary.ts'],
        },
      },
    },
  },
});
