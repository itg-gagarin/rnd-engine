// npm run db:add-admin -- someone@company.com "Their Name"
// Creates the first admin (or another one) directly in the database. Use it once after the first migration.
import './env.js';
import { closeDb } from '../server/db.js';
import { createUser } from '../server/users.js';

const [email, ...name] = process.argv.slice(2);
if (!email || !name.length) {
  console.error('Usage: npm run db:add-admin -- someone@company.com "Their Name"');
  process.exitCode = 2;
} else {
  try {
    const u = await createUser(null, { email, name: name.join(' '), role: 'admin' });
    console.log(`Admin added: ${u.name} <${u.email}> (id ${u.id})`);
  } catch (e) {
    console.error(`Not added: ${(e as Error).message}`);
    process.exitCode = 1;
  } finally {
    await closeDb();
  }
}
