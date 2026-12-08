// npm run db:migrate - bring the database in DATABASE_URL up to date. Use a Neon branch for every test copy.
import './env.js';
import { closeDb, db } from '../server/db.js';
import { migrate } from '../server/migrate.js';

try {
  await migrate(db());
} catch (e) {
  console.error((e as Error).message);
  process.exitCode = 1;
} finally {
  await closeDb();
}
