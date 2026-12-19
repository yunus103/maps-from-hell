import { defineConfig } from 'vite';

export default defineConfig({
  // The game and ?viewer use the same entry. Nested worktrees and offline
  // review pages also contain HTML, but aren't entries for this server.
  optimizeDeps: { entries: ['index.html'] },
  server: {
    watch: { ignored: ['**/.claude/worktrees/**', '**/assets/raw/**'] },
    warmup: { clientFiles: ['./src/main.ts'] },
  },
});
