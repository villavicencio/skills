-- Synthetic fixture for tooling/test_opencode_usage_report.py (VIL-1366).
-- Every row here is made up. Nothing comes from a real OpenCode store.
--
-- Only the tables and columns the report or its redaction test need, shaped like
-- OpenCode's store: one session_v2 row per chat, one session_message row per
-- message, JSON in session_message.data. The credential and account tables and
-- every SENTINEL-* string exist so the redaction test can prove that none of
-- them reaches the report's output and that those tables are never queried.
--
-- Times are epoch milliseconds on 2030-01-15 (PST, UTC-8):
--   five-hour window  09:00-14:00 PST = [17:00Z, 22:00Z)  -> turns T1-T8
--   six-hour window   09:00-15:00 PST = [17:00Z, 23:00Z)  -> turns T1-T10
-- T1 completes exactly at the start (in), T9 exactly at the five-hour end (out
-- of five, in six), T11 exactly at the six-hour end (out), T12 1 ms before the
-- start (out). T2 was created before the start and completed inside it (in).
-- T10 is an errored turn with no token record. T13 has no completed time.
-- T14 is from another provider, inside both windows: left out of every table.

CREATE TABLE session_v2 (
  id text PRIMARY KEY,
  project_id text NOT NULL,
  parent_id text,
  directory text NOT NULL,
  title text,
  time_created integer NOT NULL
);

CREATE TABLE session_message (
  id text PRIMARY KEY,
  session_id text NOT NULL,
  type text NOT NULL,
  seq integer NOT NULL,
  time_created integer NOT NULL,
  time_updated integer NOT NULL,
  data text NOT NULL
);

CREATE TABLE credential (
  id text PRIMARY KEY,
  integration_id text NOT NULL,
  label text,
  value text NOT NULL,
  time_created integer NOT NULL
);

CREATE TABLE account (
  id text PRIMARY KEY,
  email text NOT NULL,
  url text NOT NULL,
  access_token text NOT NULL,
  refresh_token text NOT NULL,
  time_created integer NOT NULL
);

INSERT INTO credential VALUES
  ('cred-SENTINEL-ID-1', 'opencode-go', 'SENTINEL-CREDLABEL-3c3c', 'SENTINEL-CREDENTIAL-0b5e', 1894720000000);

INSERT INTO account VALUES
  ('acct-SENTINEL-ID-1', 'sentinel-author-4d4d@example.invalid', 'https://example.invalid/SENTINEL-URL-6f6f',
   'SENTINEL-TOKEN-ACCESS-11aa', 'SENTINEL-TOKEN-REFRESH-22bb', 1894720000000);

-- Chats. gamma and delta sit under tools/bakeoff; near's directory only starts
-- with "bakeoff" in one segment, so it is ordinary; eps has an empty directory
-- (unclassified). A seventh chat, orphan, has messages but no session_v2 row
-- (unclassified).
INSERT INTO session_v2 VALUES
  ('ses-SENTINEL-ID-alpha', 'prj-synthetic', NULL, '/synthetic/home/SENTINEL-AUTHOR-8e8e/alpha', 'SENTINEL-TITLE-7f3a alpha', 1894720000000),
  ('ses-SENTINEL-ID-beta',  'prj-synthetic', NULL, '/synthetic/SENTINEL-PATH-91c2/beta', 'SENTINEL-TITLE-7f3b beta', 1894720000000),
  ('ses-SENTINEL-ID-gamma', 'prj-synthetic', NULL, '/synthetic/work/tools/bakeoff/run-1', 'SENTINEL-TITLE-7f3c gamma', 1894720000000),
  ('ses-SENTINEL-ID-delta', 'prj-synthetic', 'ses-SENTINEL-ID-gamma', '/synthetic/work/tools/bakeoff', 'SENTINEL-TITLE-7f3d delta', 1894720000000),
  ('ses-SENTINEL-ID-eps',   'prj-synthetic', NULL, '', 'SENTINEL-TITLE-7f3e eps', 1894720000000),
  ('ses-SENTINEL-ID-near',  'prj-synthetic', NULL, '/synthetic/work/tools/bakeoff-notes', 'SENTINEL-TITLE-7f3f near', 1894720000000);

INSERT INTO session_message VALUES
  -- T12: 1 ms before the start (16:59:59.999Z): out of both windows.
  ('msg-SENTINEL-ID-12', 'ses-SENTINEL-ID-beta', 'assistant', 1, 1894726700000, 1894726799999,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-a","variant":"default"},"time":{"created":1894726700000,"completed":1894726799999},"tokens":{"input":2,"output":2,"reasoning":0,"cache":{"read":2,"write":0}},"content":[],"finish":"stop","cost":0}'),
  -- T1: exactly at the start (17:00Z): in both windows.
  ('msg-SENTINEL-ID-01', 'ses-SENTINEL-ID-alpha', 'assistant', 2, 1894726700000, 1894726800000,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-a","variant":"default"},"time":{"created":1894726700000,"completed":1894726800000},"tokens":{"input":100,"output":10,"reasoning":0,"cache":{"read":1000,"write":0}},"content":[{"type":"text","text":"SENTINEL-RESPONSE-5e1d synthetic reply"}],"finish":"stop","cost":0}'),
  -- A user message inside both windows that carries token-like fields: never counted.
  ('msg-SENTINEL-ID-u1', 'ses-SENTINEL-ID-alpha', 'user', 3, 1894730000000, 1894730000000,
   '{"text":"SENTINEL-PROMPT-c4d8 please do the synthetic thing","time":{"created":1894730000000,"completed":1894730000000},"tokens":{"input":999999,"output":999999,"cache":{"read":999999,"write":0}}}'),
  -- T2: created 16:50Z, completed 18:00Z: in both windows (the rule is on completed time).
  ('msg-SENTINEL-ID-02', 'ses-SENTINEL-ID-alpha', 'assistant', 4, 1894726200000, 1894730400000,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-b","variant":"high"},"time":{"created":1894726200000,"completed":1894730400000},"tokens":{"input":200,"output":20,"reasoning":5,"cache":{"read":5000,"write":0}},"content":[{"type":"tool","name":"bash","state":{"status":"completed","input":{"command":"cat /synthetic/SENTINEL-PATH-91c2/notes"},"content":[{"type":"text","text":"SENTINEL-TOOLOUT-a2b9"}]}}],"finish":"stop","cost":0}'),
  -- T14: another provider (19:00Z), inside both windows: never counted for opencode-go.
  ('msg-SENTINEL-ID-14', 'ses-SENTINEL-ID-alpha', 'assistant', 16, 1894733900000, 1894734000000,
   '{"agent":"build","model":{"providerID":"synthetic-other","id":"model-z","variant":"default"},"time":{"created":1894733900000,"completed":1894734000000},"tokens":{"input":7777,"output":777,"reasoning":0,"cache":{"read":77777,"write":0}},"content":[],"finish":"stop","cost":0}'),
  -- T3
  ('msg-SENTINEL-ID-03', 'ses-SENTINEL-ID-beta', 'assistant', 5, 1894735700000, 1894735800000,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-a","variant":"default"},"time":{"created":1894735700000,"completed":1894735800000},"tokens":{"input":300,"output":30,"reasoning":0,"cache":{"read":3000,"write":0}},"content":[],"finish":"stop","cost":0}'),
  -- T4 (bake-off)
  ('msg-SENTINEL-ID-04', 'ses-SENTINEL-ID-gamma', 'assistant', 6, 1894737500000, 1894737600000,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-a","variant":"default"},"time":{"created":1894737500000,"completed":1894737600000},"tokens":{"input":400,"output":40,"reasoning":0,"cache":{"read":8000,"write":0}},"content":[],"finish":"stop","cost":0}'),
  -- T5 (bake-off, directory exactly .../tools/bakeoff)
  ('msg-SENTINEL-ID-05', 'ses-SENTINEL-ID-delta', 'assistant', 7, 1894741100000, 1894741200000,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-b","variant":"high"},"time":{"created":1894741100000,"completed":1894741200000},"tokens":{"input":50,"output":5,"reasoning":0,"cache":{"read":500,"write":0}},"content":[],"finish":"stop","cost":0}'),
  -- T6 (unclassified: empty directory)
  ('msg-SENTINEL-ID-06', 'ses-SENTINEL-ID-eps', 'assistant', 8, 1894742900000, 1894743000000,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-a","variant":"default"},"time":{"created":1894742900000,"completed":1894743000000},"tokens":{"input":60,"output":6,"reasoning":0,"cache":{"read":600,"write":0}},"content":[],"finish":"stop","cost":0}'),
  -- T7 (unclassified: no session_v2 row)
  ('msg-SENTINEL-ID-07', 'ses-SENTINEL-ID-orphan', 'assistant', 9, 1894743800000, 1894743900000,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-b","variant":"high"},"time":{"created":1894743800000,"completed":1894743900000},"tokens":{"input":70,"output":7,"reasoning":0,"cache":{"read":700,"write":0}},"content":[],"finish":"stop","cost":0}'),
  -- T8: 1 ms before the five-hour end (21:59:59.999Z).
  ('msg-SENTINEL-ID-08', 'ses-SENTINEL-ID-near', 'assistant', 10, 1894744700000, 1894744799999,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-a","variant":"default"},"time":{"created":1894744700000,"completed":1894744799999},"tokens":{"input":80,"output":8,"reasoning":0,"cache":{"read":800,"write":0}},"content":[],"finish":"stop","cost":0}'),
  -- T13: no completed time (still running): in no window.
  ('msg-SENTINEL-ID-13', 'ses-SENTINEL-ID-alpha', 'assistant', 11, 1894740000000, 1894740000000,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-a","variant":"default"},"time":{"created":1894740000000},"tokens":{"input":5,"output":5,"reasoning":0,"cache":{"read":5,"write":0}},"content":[],"finish":"unknown","cost":0}'),
  -- T9: exactly at the five-hour end (22:00Z): out of five, in six.
  ('msg-SENTINEL-ID-09', 'ses-SENTINEL-ID-alpha', 'assistant', 12, 1894744700000, 1894744800000,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-a","variant":"default"},"time":{"created":1894744700000,"completed":1894744800000},"tokens":{"input":90,"output":9,"reasoning":0,"cache":{"read":9000,"write":0}},"content":[],"finish":"stop","cost":0}'),
  -- T10: errored turn with no token record (22:30Z): in six only.
  ('msg-SENTINEL-ID-10', 'ses-SENTINEL-ID-beta', 'assistant', 13, 1894746500000, 1894746600000,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-b","variant":"high"},"time":{"created":1894746500000,"completed":1894746600000},"error":{"type":"APIError","message":"synthetic provider error"},"content":[],"finish":"error"}'),
  -- An idle event inside both windows: never counted.
  ('msg-SENTINEL-ID-i1', 'ses-SENTINEL-ID-beta', 'idle', 14, 1894746700000, 1894746700000,
   '{"outcome":"idle","time":{"created":1894746700000}}'),
  -- T11: exactly at the six-hour end (23:00Z): out of both windows.
  ('msg-SENTINEL-ID-11', 'ses-SENTINEL-ID-alpha', 'assistant', 15, 1894748300000, 1894748400000,
   '{"agent":"build","model":{"providerID":"opencode-go","id":"model-a","variant":"default"},"time":{"created":1894748300000,"completed":1894748400000},"tokens":{"input":1,"output":1,"reasoning":0,"cache":{"read":1,"write":0}},"content":[],"finish":"stop","cost":0}');
