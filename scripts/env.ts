// Load the local .env (repository root) for command-line scripts. Vercel and GitHub provide their own environment.
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';

const file = resolve(import.meta.dirname, '..', '.env');
if (existsSync(file)) process.loadEnvFile(file);
