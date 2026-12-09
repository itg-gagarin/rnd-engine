// Every API address and the handler module that serves it. On Vercel all of them run inside ONE function
// (api/main.ts), because the Hobby plan allows at most 12 functions per deployment; locally and in tests the same
// table is used. A test (tests/api/routes.test.ts) fails when a file in server/routes is missing here.
// Rule: the path follows the file, e.g. routes/products/[id]/files.ts -> /api/products/:id/files.
import * as r_admin_overview from './routes/admin/overview.js';
import * as r_audit from './routes/audit.js';
import * as r_auth_login from './routes/auth/login.js';
import * as r_auth_logout from './routes/auth/logout.js';
import * as r_files__id__complete from './routes/files/[id]/complete.js';
import * as r_files__id__index from './routes/files/[id]/index.js';
import * as r_files__id__parts__idx_ from './routes/files/[id]/parts/[idx].js';
import * as r_gate_runs from './routes/gate-runs.js';
import * as r_health from './routes/health.js';
import * as r_me from './routes/me.js';
import * as r_products__id__acknowledge from './routes/products/[id]/acknowledge.js';
import * as r_products__id__files from './routes/products/[id]/files.js';
import * as r_products__id__holdout from './routes/products/[id]/holdout.js';
import * as r_products__id__index from './routes/products/[id]/index.js';
import * as r_products__id__key_numbers from './routes/products/[id]/key-numbers.js';
import * as r_products__id__prediction from './routes/products/[id]/prediction.js';
import * as r_products__id__resolutions from './routes/products/[id]/resolutions.js';
import * as r_products__id__runs from './routes/products/[id]/runs.js';
import * as r_products_index from './routes/products/index.js';
import * as r_runs__id__cancel from './routes/runs/[id]/cancel.js';
import * as r_runs__id__index from './routes/runs/[id]/index.js';
import * as r_tests from './routes/tests.js';
import * as r_tuning_index from './routes/tuning/index.js';
import * as r_tuning_proposals__id_ from './routes/tuning/proposals/[id].js';
import * as r_tuning_proposals_index from './routes/tuning/proposals/index.js';
import * as r_users__id_ from './routes/users/[id].js';
import * as r_users_index from './routes/users/index.js';

export type Handler = (request: Request) => Promise<Response>;
export type RouteModule = Partial<Record<string, Handler>>;

export const ROUTES: [string, RouteModule, string][] = [
  ['/api/admin/overview', r_admin_overview, 'admin/overview.ts'],
  ['/api/audit', r_audit, 'audit.ts'],
  ['/api/auth/login', r_auth_login, 'auth/login.ts'],
  ['/api/auth/logout', r_auth_logout, 'auth/logout.ts'],
  ['/api/files/:id/complete', r_files__id__complete, 'files/[id]/complete.ts'],
  ['/api/files/:id', r_files__id__index, 'files/[id]/index.ts'],
  ['/api/files/:id/parts/:idx', r_files__id__parts__idx_, 'files/[id]/parts/[idx].ts'],
  ['/api/gate-runs', r_gate_runs, 'gate-runs.ts'],
  ['/api/health', r_health, 'health.ts'],
  ['/api/me', r_me, 'me.ts'],
  ['/api/products/:id/acknowledge', r_products__id__acknowledge, 'products/[id]/acknowledge.ts'],
  ['/api/products/:id/files', r_products__id__files, 'products/[id]/files.ts'],
  ['/api/products/:id/holdout', r_products__id__holdout, 'products/[id]/holdout.ts'],
  ['/api/products/:id', r_products__id__index, 'products/[id]/index.ts'],
  ['/api/products/:id/key-numbers', r_products__id__key_numbers, 'products/[id]/key-numbers.ts'],
  ['/api/products/:id/prediction', r_products__id__prediction, 'products/[id]/prediction.ts'],
  ['/api/products/:id/resolutions', r_products__id__resolutions, 'products/[id]/resolutions.ts'],
  ['/api/products/:id/runs', r_products__id__runs, 'products/[id]/runs.ts'],
  ['/api/products', r_products_index, 'products/index.ts'],
  ['/api/runs/:id/cancel', r_runs__id__cancel, 'runs/[id]/cancel.ts'],
  ['/api/runs/:id', r_runs__id__index, 'runs/[id]/index.ts'],
  ['/api/tests', r_tests, 'tests.ts'],
  ['/api/tuning', r_tuning_index, 'tuning/index.ts'],
  ['/api/tuning/proposals/:id', r_tuning_proposals__id_, 'tuning/proposals/[id].ts'],
  ['/api/tuning/proposals', r_tuning_proposals_index, 'tuning/proposals/index.ts'],
  ['/api/users/:id', r_users__id_, 'users/[id].ts'],
  ['/api/users', r_users_index, 'users/index.ts'],
];
