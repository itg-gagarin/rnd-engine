// The route table (server/routes.ts) must list every handler file, and the single Vercel function must route like the
// dev server: /api/main?__path=... is put back to the original address.
import { readdirSync, statSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';
import { afterAll, describe, expect, it } from 'vitest';
import { GET, POST } from '../../api/main.js';
import { ROUTES } from '../../server/routes.js';
import { closeDb } from '../helpers.js';

afterAll(closeDb);
const DIR = resolve(import.meta.dirname, '..', '..', 'server', 'routes');
const scan = (d: string): string[] => readdirSync(d).flatMap((f) => (statSync(join(d, f)).isDirectory() ? scan(join(d, f)) : f.endsWith('.ts') ? [relative(DIR, join(d, f))] : []));

describe('routes', () => {
  it('every handler file is in the route table, and only once', () => {
    expect(ROUTES.map((r) => r[2]).sort()).toEqual(scan(DIR).sort());
    expect(new Set(ROUTES.map((r) => r[0])).size).toBe(ROUTES.length);
  });

  it('there is exactly one Vercel function (Hobby plan: at most 12)', () => {
    expect(readdirSync(resolve(import.meta.dirname, '..', '..', 'api'))).toEqual(['main.ts']);
  });

  it('the single function restores the address from the rewrite', async () => {
    const r = await GET(new Request('https://x.test/api/main?__path=health'));
    expect(r.status).toBe(200);
    expect((await r.json()).service).toBe('integra-mbf-platform');
    const nf = await GET(new Request('https://x.test/api/main?__path=nope/here'));
    expect(nf.status).toBe(404);
    const login = await POST(new Request('https://x.test/api/main?__path=auth/login', { method: 'POST', body: '{"email":"a@b.co","password":"x"}', headers: { 'content-type': 'application/json' } }));
    expect(login.status).toBe(401);                         // body passed through: unknown user, not "bad JSON"
  });
});
