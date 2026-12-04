/**
 * Runs `vitest run --coverage` from this folder with an upper-case Windows drive letter.
 *
 * A shell started at "c:\..." (lower-case drive, e.g. Git Bash or some VS Code terminals) makes
 * the coverage report list every tested file twice (c:\ and C:\, the second copy at 0 %), so
 * all totals come out too low. Extra arguments are passed on to Vitest.
 */
import { spawnSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const frontendDir = path
  .resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
  .replace(/^[a-z]:/, (drive) => drive.toUpperCase())

const result = spawnSync('npx', ['vitest', 'run', '--coverage', ...process.argv.slice(2)], {
  cwd: frontendDir,
  stdio: 'inherit',
  shell: process.platform === 'win32',
})
process.exit(result.status ?? 1)
