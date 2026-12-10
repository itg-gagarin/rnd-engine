-- Owner's request of 10 Dec 2026: pause a costing while it runs, and resume it later. A running run stops after its current step
-- (stop_requested = 'pause'); resuming queues it again, and the steps already done are answered from the AI answer cache at no cost.
-- Cancel uses the same signal, so the worker stops spending as soon as the current step ends.
ALTER TABLE run DROP CONSTRAINT run_status_check;
ALTER TABLE run ADD CONSTRAINT run_status_check CHECK (status IN ('queued', 'running', 'paused', 'blocked', 'done', 'failed'));
ALTER TABLE run ADD COLUMN stop_requested text CHECK (stop_requested IN ('pause', 'cancel'));
