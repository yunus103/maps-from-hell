import { execSync } from 'node:child_process';
import { defineConfig } from 'vite';

// Short commit id of the build, sent with feedback and analytics. CI clones may lack .git (Vercel), so the hosts'
// commit variables come first.
function buildId(): string {
  const sha = process.env.WORKERS_CI_COMMIT_SHA ?? process.env.VERCEL_GIT_COMMIT_SHA;
  if (sha) return sha.slice(0, 7);
  try {
    return execSync('git rev-parse --short HEAD', { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim();
  } catch {
    return 'unknown';
  }
}

export default defineConfig({
  define: { __BUILD__: JSON.stringify(buildId()) },
  // The game and ?viewer use the same entry. Nested worktrees and offline
  // review pages also contain HTML, but aren't entries for this server.
  optimizeDeps: { entries: ['index.html'] },
  server: {
    watch: { ignored: ['**/.claude/worktrees/**', '**/assets/raw/**'] },
    warmup: { clientFiles: ['./src/main.ts'] },
  },
});
