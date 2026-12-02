import { defineConfig } from 'vite'

export default defineConfig({
  server: {
    watch: { ignored: ['**/Nuova cartella/**', '**/Nuova cartella (2)/**', '**/.tools/**', '**/screenshots/**'] },
  },
})
