// Ask GitHub Actions to run the engine for one run (D-09). Only the run id is sent: GitHub logs are not a place for
// drawings, prices or product names. Without GITHUB_DISPATCH_TOKEN and GITHUB_REPOSITORY the run stays queued for a
// poller (`python -m ladder.platform_worker --poll`), which is how local development works.

export interface DispatchResult { started: boolean; note: string }

export async function dispatchRun(runId: number, fetchImpl: typeof fetch = fetch): Promise<DispatchResult> {
  const token = (process.env.GITHUB_DISPATCH_TOKEN || '').trim();
  const repo = (process.env.GITHUB_REPOSITORY || '').trim();
  const ref = (process.env.ENGINE_WORKFLOW_REF || 'main').trim();
  if (!token || !repo) return { started: false, note: 'Queued. The engine worker picks it up within a few seconds while it is on (weekdays 08:00-19:45 WIB, or started by hand: GitHub > Actions > engine-poller > Run workflow).' };
  try {
    const res = await fetchImpl(`https://api.github.com/repos/${repo}/actions/workflows/engine-run.yml/dispatches`, {
      method: 'POST',
      headers: { authorization: `Bearer ${token}`, accept: 'application/vnd.github+json', 'x-github-api-version': '2022-11-28', 'content-type': 'application/json' },
      body: JSON.stringify({ ref, inputs: { run_id: String(runId) } }),
    });
    if (res.status === 204 || res.ok) return { started: true, note: `GitHub Actions asked to start (workflow engine-run.yml on ${ref}).` };
    const text = (await res.text()).slice(0, 200);
    return { started: false, note: `GitHub refused to start the engine (${res.status}): ${text}. The run stays queued.` };
  } catch (e) {
    return { started: false, note: `GitHub could not be reached (${(e as Error).message}). The run stays queued.` };
  }
}
