// Test settings. The tests wipe their database, so they only run against a database whose name ends in "_test".
process.env.DATABASE_URL = process.env.TEST_DATABASE_URL || 'postgres://mbf:mbf_local_only@localhost:5432/mbf_test';
if (!/_test(\?|$)/.test(new URL(process.env.DATABASE_URL).pathname + (new URL(process.env.DATABASE_URL).search || ''))) {
  throw new Error('Refusing to run: the test database name must end in "_test" (set TEST_DATABASE_URL).');
}
process.env.SESSION_SECRET = 'test-secret-that-is-at-least-32-characters-long';
process.env.DEV_LOGIN_PASSWORD = 'test-password-123';
process.env.AUTH_MODE = 'dummy';
delete process.env.VERCEL_ENV;
