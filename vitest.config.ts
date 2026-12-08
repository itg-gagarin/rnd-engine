// Tests run against a real PostgreSQL test database (TEST_DATABASE_URL), never Neon production.
import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['tests/**/*.test.ts'],
    fileParallelism: false,
    setupFiles: ['tests/setup.ts'],
  },
});
