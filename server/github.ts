// The GitHub calls the Tuning screen needs (D-13): read engine_settings.json, and open a pull request with a new one.
// Token: GITHUB_TUNING_TOKEN, a fine-grained token for this repository only with "Contents: read and write" and
// "Pull requests: read and write". It is separate from GITHUB_DISPATCH_TOKEN so each token can do as little as possible.
export const SETTINGS_PATH = 'engine/standards/engine_settings.json';

export interface GitHubConfig { token: string; repo: string; base: string }

export function tuningConfig(): GitHubConfig | null {
  const token = (process.env.GITHUB_TUNING_TOKEN || '').trim(), repo = (process.env.GITHUB_REPOSITORY || '').trim();
  if (!token || !repo) return null;
  return { token, repo, base: (process.env.ENGINE_WORKFLOW_REF || 'main').trim() };
}

async function gh(cfg: GitHubConfig, f: typeof fetch, method: string, path: string, body?: unknown) {
  const res = await f(`https://api.github.com/repos/${cfg.repo}${path}`, {
    method, headers: { authorization: `Bearer ${cfg.token}`, accept: 'application/vnd.github+json', 'x-github-api-version': '2022-11-28',
                       ...(body ? { 'content-type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(`GitHub ${method} ${path.split('?')[0]} answered ${res.status}: ${(data as any).message || ''}`.trim());
  return data as any;
}

/** The settings file as it is on the base branch: its text and its blob sha. */
export async function readSettings(cfg: GitHubConfig, f: typeof fetch = fetch): Promise<{ text: string; sha: string }> {
  const d = await gh(cfg, f, 'GET', `/contents/${SETTINGS_PATH}?ref=${encodeURIComponent(cfg.base)}`);
  return { text: Buffer.from(d.content, 'base64').toString('utf8'), sha: d.sha };
}

/** New branch from the base, commit the new settings file on it, open a pull request. Returns the pull request link. */
export async function openSettingsPR(cfg: GitHubConfig, branch: string, text: string, title: string, body: string, f: typeof fetch = fetch): Promise<string> {
  const ref = await gh(cfg, f, 'GET', `/git/ref/heads/${encodeURIComponent(cfg.base)}`);
  await gh(cfg, f, 'POST', '/git/refs', { ref: `refs/heads/${branch}`, sha: ref.object.sha });
  const cur = await readSettings(cfg, f);
  await gh(cfg, f, 'PUT', `/contents/${SETTINGS_PATH}`, { message: title, content: Buffer.from(text).toString('base64'), sha: cur.sha, branch });
  const pr = await gh(cfg, f, 'POST', '/pulls', { title, head: branch, base: cfg.base, body });
  return pr.html_url;
}
