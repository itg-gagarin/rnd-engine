// The admin overview (slice P5): database space against the plan's limit, and runs that need attention.
import { db } from './db.js';

export const WARN_SHARE = 0.7;          // D-12: warn at 70% of the database limit
export const STUCK_MINUTES = 15;        // a run waiting or running longer than this probably has no worker

/** The database limit in bytes: DB_STORAGE_LIMIT_MB, default 1024 (Neon free plan per CLAUDE.md; check the Neon dashboard). */
export function limitBytes(): number {
  const mb = Number(process.env.DB_STORAGE_LIMIT_MB || 1024);
  return (Number.isFinite(mb) && mb > 0 ? mb : 1024) * 1024 * 1024;
}

export async function overview() {
  const q = (sql: string, p: unknown[] = []) => db().query(sql, p).then((r) => r.rows);
  const [size] = await q('SELECT pg_database_size(current_database())::bigint AS bytes');
  const files = await q(
    `SELECT kind, count(*)::int AS files, coalesce(sum(size_bytes), 0)::bigint AS bytes FROM product_file
      WHERE deleted_at IS NULL AND status = 'ready' GROUP BY kind ORDER BY bytes DESC`);
  const runs = await q(`SELECT status, count(*)::int AS n FROM run WHERE deleted_at IS NULL GROUP BY status`);
  const stuck = await q(
    `SELECT r.id::int, r.status, r.created_at, r.started_at, r.dispatch_note, p.code
       FROM run r JOIN product p ON p.id = r.product_id
      WHERE r.deleted_at IS NULL AND r.status IN ('queued', 'running')
        AND coalesce(r.started_at, r.created_at) < now() - make_interval(mins => $1) ORDER BY r.id`, [STUCK_MINUTES]);
  const failed = await q(
    `SELECT r.id::int, r.error, r.finished_at, p.code FROM run r JOIN product p ON p.id = r.product_id
      WHERE r.deleted_at IS NULL AND r.status = 'failed' AND r.finished_at > now() - interval '7 days' ORDER BY r.id DESC LIMIT 20`);
  const [counts] = await q(
    `SELECT (SELECT count(*) FROM product WHERE deleted_at IS NULL)::int AS products,
            (SELECT count(*) FROM app_user WHERE deleted_at IS NULL)::int AS users`);
  const [claude] = await q(
    `SELECT count(*)::int AS calls, count(*) FILTER (WHERE cache_hit)::int AS cache_hits,
            coalesce(sum(cost_usd), 0)::float AS cost_usd, count(DISTINCT run_id)::int AS runs,
            coalesce(sum(input_tokens + cache_read_tokens + cache_write_tokens + output_tokens), 0)::bigint AS tokens,
            count(*) FILTER (WHERE status IN ('refused', 'invalid', 'error'))::int AS problems
       FROM llm_call WHERE deleted_at IS NULL AND created_at > now() - interval '30 days'`);
  const [perRun] = await q(
    `SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY c)::float AS median_cost_usd FROM
       (SELECT sum(cost_usd) AS c FROM llm_call WHERE run_id IS NOT NULL AND deleted_at IS NULL AND created_at > now() - interval '30 days' GROUP BY run_id) t`);
  const [allTime] = await q(        // every call ever made (soft-deleted rows included: the money was spent)
    `SELECT count(*)::int AS calls, coalesce(sum(cost_usd), 0)::float AS cost_usd,
            coalesce(sum(input_tokens + cache_read_tokens + cache_write_tokens + output_tokens), 0)::bigint AS tokens FROM llm_call`);
  const byStage = await q(
    `SELECT split_part(coalesce(stage, '-'), ' round', 1) AS stage, count(*)::int AS calls, coalesce(sum(cost_usd), 0)::float AS cost_usd,
            coalesce(sum(input_tokens + cache_read_tokens + cache_write_tokens + output_tokens), 0)::bigint AS tokens
       FROM llm_call WHERE deleted_at IS NULL AND created_at > now() - interval '30 days' GROUP BY 1 ORDER BY 1`);
  const used = Number(size.bytes), limit = limitBytes();
  return {
    storage: { used_bytes: used, limit_bytes: limit, share: used / limit, warn: used / limit >= WARN_SHARE, warn_share: WARN_SHARE,
               files: files.map((f) => ({ ...f, bytes: Number(f.bytes) })) },
    runs: Object.fromEntries(runs.map((r) => [r.status, r.n])), stuck, failed, counts, stuck_minutes: STUCK_MINUTES,
    claude: { ...claude, tokens: Number(claude.tokens), median_cost_usd_per_run: perRun.median_cost_usd,
              all_time: { ...allTime, tokens: Number(allTime.tokens) }, by_stage: byStage.map((x) => ({ ...x, tokens: Number(x.tokens) })) },
  };
}
