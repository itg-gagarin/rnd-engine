// The build Vercel runs (vercel.json buildCommand). Always: typecheck + build the screens.
// On PREVIEW deployments only (VERCEL_ENV=preview) with DATABASE_URL set:
//   1. apply the database migrations (db/migrations) to the preview database (a Neon branch, never production)
//   2. if BOOTSTRAP_ADMIN_EMAIL is set and the database has no active admin yet, create that admin
//      (BOOTSTRAP_ADMIN_NAME optional). Nothing happens when an admin already exists.
// Production builds never touch the database: production migrations stay a deliberate step by the account owner.
// Never prints connection strings or passwords.
import { execSync } from 'node:child_process';

const run = (cmd: string) => execSync(cmd, { stdio: 'inherit' });

async function preparePreviewDatabase() {
  const env = process.env.VERCEL_ENV || 'local';
  const demo = env === 'production' && (process.env.DEMO_PRODUCTION || '').toLowerCase() === 'yes';   // D-23: demo production
  if (env !== 'preview' && !demo) { console.log(`database step skipped (VERCEL_ENV=${env}: only preview builds and the demo production migrate)`); return; }
  if (!process.env.DATABASE_URL && !process.env.NEON_DATABASE_URL) { console.log('database step skipped: neither DATABASE_URL nor NEON_DATABASE_URL is set in Vercel'); return; }
  const { db, closeDb } = await import('../server/db.js');
  const { migrate } = await import('../server/migrate.js');
  try {
    await migrate(db());
    const email = (process.env.BOOTSTRAP_ADMIN_EMAIL || '').trim().toLowerCase();
    if (email) {
      const admins = await db().query("SELECT count(*)::int AS n FROM app_user WHERE role = 'admin' AND deleted_at IS NULL");
      if (admins.rows[0].n === 0) {
        const { createUser } = await import('../server/users.js');
        await createUser(null, { email, name: (process.env.BOOTSTRAP_ADMIN_NAME || email.split('@')[0]).trim(), role: 'admin' });
        console.log('first admin created from BOOTSTRAP_ADMIN_EMAIL');
      } else {
        console.log('an admin already exists: BOOTSTRAP_ADMIN_EMAIL ignored');
      }
    }
  } finally {
    await closeDb();
  }
}

run('npm run typecheck');
await preparePreviewDatabase();
run('npx vite build');
