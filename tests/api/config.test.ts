// The database setting (D-75): DATABASE_URL, or NEON_DATABASE_URL from a Vercel Neon connection made with that prefix.
import { afterEach, describe, expect, it } from 'vitest';
import { databaseUrl } from '../../server/config.js';

const keep = { a: process.env.DATABASE_URL, b: process.env.NEON_DATABASE_URL };
afterEach(() => { process.env.DATABASE_URL = keep.a; process.env.NEON_DATABASE_URL = keep.b; if (keep.a === undefined) delete process.env.DATABASE_URL; if (keep.b === undefined) delete process.env.NEON_DATABASE_URL; });

describe('database setting', () => {
  it('uses DATABASE_URL first, then NEON_DATABASE_URL, and says what is missing', () => {
    process.env.DATABASE_URL = 'postgres://a/x'; process.env.NEON_DATABASE_URL = 'postgres://b/y';
    expect(databaseUrl()).toBe('postgres://a/x');
    delete process.env.DATABASE_URL;
    expect(databaseUrl()).toBe('postgres://b/y');
    delete process.env.NEON_DATABASE_URL;
    expect(() => databaseUrl()).toThrow(/DATABASE_URL \(or NEON_DATABASE_URL\)/);
  });
});
