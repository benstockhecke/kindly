-- Privileges in the data database (ADR-0006, ADR-0008): health data under a
-- pseudonym (subject_id), nothing that identifies a person.
--
-- Applied after every "migrate" (core/apps.py), also for each new test
-- database. Idempotent: everything is revoked first and granted again, so this
-- file is the single source of truth. Row-Level Security policies (which rows)
-- are in the migrations; this file decides which tables and columns.
--
-- UPDATE is granted per column where possible, so the ORM must save with
-- update_fields=[...] on those tables.

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM kindly_web, kindly_worker;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM kindly_web, kindly_worker;

-- Web process ---------------------------------------------------------------

-- Pseudonyms: created with the account, deleted with it (the database then
-- deletes all data of the subject).
GRANT SELECT, INSERT, DELETE ON subject TO kindly_web;

-- Source tables: only what the pages need.
GRANT USAGE, SELECT ON SEQUENCE source_connection_id_seq, source_credential_id_seq TO kindly_web;

GRANT SELECT, INSERT, DELETE ON source_connection TO kindly_web;
GRANT UPDATE (status, status_detail, updated_at, switched_off, options) ON source_connection TO kindly_web;
-- Devices of file sources (ADR-0011): the user adds and removes them.
GRANT USAGE, SELECT ON SEQUENCE source_device_id_seq TO kindly_web;
GRANT SELECT, INSERT, DELETE ON source_device TO kindly_web;

-- Store and remove credentials, but never read them back: no SELECT on
-- ciphertext (acceptance criterion 4, second layer behind the encryption).
GRANT INSERT, DELETE ON source_credential TO kindly_web;
GRANT SELECT (id, subject_id, connection_id, key_id, created_at) ON source_credential TO kindly_web;

-- Status pages read; "sync now" only moves the schedule.
GRANT SELECT ON sync_state, import_run TO kindly_web;
GRANT UPDATE (next_run_at) ON sync_state TO kindly_web;
-- the data of a switched-off data type deleted (ADR-0030): its progress starts anew
GRANT UPDATE (cursor, complete_until, backfill_until, last_success_at, failures, last_error, last_error_kind,
              last_error_detail) ON sync_state TO kindly_web;

-- Pwned Passwords ranges (accounts.pwned): read, and request a range by its
-- 5-character prefix. No personal data in this table.
GRANT SELECT, INSERT ON pwned_range TO kindly_web;
GRANT UPDATE (requested_at) ON pwned_range TO kindly_web;

-- Read raw data (export) and delete it (disconnect "delete data").
GRANT SELECT, DELETE ON raw_record TO kindly_web;

-- Files (ADR-0011): the web process writes uploads encrypted while they
-- arrive, but can never read file contents back: no SELECT on the chunks,
-- none on the wrapped data keys.
GRANT USAGE, SELECT ON SEQUENCE blob_id_seq, blob_chunk_id_seq, file_upload_id_seq TO kindly_web;
GRANT INSERT, DELETE ON blob TO kindly_web;
GRANT SELECT (id, subject_id, key_id, size, chunks, complete, created_at, upload_id, piece) ON blob TO kindly_web;
GRANT UPDATE (upload_id, piece) ON blob TO kindly_web;  -- a piece of an upload (ADR-0160)
GRANT UPDATE (key_id, wrapped_key, size, chunks, complete) ON blob TO kindly_web;
GRANT INSERT ON blob_chunk TO kindly_web;
GRANT SELECT (id, subject_id, blob_id, seq) ON blob_chunk TO kindly_web;  -- for INSERT ... RETURNING id
GRANT SELECT, INSERT, DELETE ON file_upload TO kindly_web;
GRANT UPDATE (status, device_tz, device_hint, size, blob_id, error, finished_at, last_piece_at) ON file_upload TO kindly_web;
GRANT SELECT (id, subject_id, source, external_account_id, path, blob_id, sha256, size, first_seen_at, last_seen_at)
    ON raw_file TO kindly_web;
GRANT DELETE ON raw_file TO kindly_web;

-- Worker process ------------------------------------------------------------
-- Only the source tables. No access to the pseudonyms table, and no access
-- to the accounts database at all.

GRANT SELECT ON source_connection TO kindly_worker;
GRANT UPDATE (external_account_id, status, status_detail, updated_at, options) ON source_connection TO kindly_worker;  -- options: what was written into a calendar (ADR-0140)

GRANT SELECT ON source_credential TO kindly_worker;
GRANT UPDATE (key_id, ciphertext) ON source_credential TO kindly_worker;  -- refreshed OAuth tokens

GRANT SELECT, INSERT, UPDATE ON sync_state, import_run, raw_record TO kindly_worker;  -- incl. mapped_* (ADR-0015)
GRANT USAGE ON SEQUENCE sync_state_id_seq, import_run_id_seq, raw_record_id_seq TO kindly_worker;

-- Files: read uploads, keep the original files, remove processed uploads.
GRANT SELECT, INSERT, DELETE ON blob, blob_chunk TO kindly_worker;
GRANT UPDATE (key_id, wrapped_key, size, chunks, complete) ON blob TO kindly_worker;
GRANT SELECT ON file_upload TO kindly_worker;
GRANT UPDATE (status, claimed_at, finished_at, error, files_new, files_changed, files_unchanged, files_ignored)
    ON file_upload TO kindly_worker;
GRANT SELECT, INSERT ON raw_file TO kindly_worker;
GRANT UPDATE (last_seen_at) ON raw_file TO kindly_worker;
GRANT USAGE ON SEQUENCE blob_id_seq, blob_chunk_id_seq, raw_file_id_seq TO kindly_worker;

-- Devices: register the device of a first upload or fill a free slot.
GRANT SELECT, INSERT ON source_device TO kindly_worker;
GRANT UPDATE (external_id, label, last_upload_at) ON source_device TO kindly_worker;
GRANT USAGE ON SEQUENCE source_device_id_seq TO kindly_worker;

-- Pwned Passwords: fetch requested ranges, store them, remove old ones.
GRANT SELECT, DELETE ON pwned_range TO kindly_worker;
GRANT UPDATE (suffixes, requested_at, fetched_at, failed_at) ON pwned_range TO kindly_worker;

-- Jobs (ADR-0099): only the worker plans and does them; pseudonym, kind and
-- the id of an item, no health data. The web process has no access.
GRANT SELECT, INSERT, UPDATE, DELETE ON worker_job TO kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE worker_job_id_seq TO kindly_worker;

-- Sums of use per week (Zielgruppen Z0.2, ADR-0122): no person in it. The web process adds a function's first
-- use in a session and reads the sums for the administration; the worker adds the weekly figures.
GRANT SELECT, INSERT, UPDATE ON usage_count TO kindly_web, kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE usage_count_id_seq TO kindly_web, kindly_worker;

-- Housekeeping and status (ADR-0013): old import runs and finished uploads
-- are deleted by the worker (per pseudonym, RLS); worker status for the
-- administration, without any subject or health data.
GRANT DELETE ON import_run, file_upload TO kindly_worker;
GRANT SELECT, INSERT, UPDATE ON worker_status, worker_day TO kindly_worker;
GRANT SELECT ON worker_status, worker_day TO kindly_web;

-- Sharing (ADR-0014): the web process creates and ends shares and records
-- views; which rows anyone sees is decided by the policies (sharing 0002).
-- No access for the worker.
GRANT USAGE, SELECT ON SEQUENCE share_id_seq, share_access_id_seq TO kindly_web;
GRANT SELECT, INSERT ON share TO kindly_web;
GRANT UPDATE (grantee_id, revoked_at) ON share TO kindly_web;
-- ADR-0033: the owner changes what a share shows; a guest's wrong codes are counted
GRANT UPDATE (label, role, domains, items, failed_attempts) ON share TO kindly_web;
GRANT SELECT, INSERT ON share_access TO kindly_web;
-- ADR-0036: a professional asks for a focus, the sharing person approves it
GRANT UPDATE (focus) ON share TO kindly_web;
-- ADR-0037: an area whole or only chosen values
GRANT UPDATE (limited_domains, only_values) ON share TO kindly_web;
GRANT UPDATE (document_categories, documents) ON share TO kindly_web;  -- documents (ADR-0044), guarded like the areas
GRANT UPDATE (paused_domains) ON share TO kindly_web;  -- areas paused by modules (ADR-0058), guarded
GRANT UPDATE (messages_off) ON share TO kindly_web;  -- the person closes a conversation (ADR-0149)
GRANT USAGE, SELECT ON SEQUENCE share_request_id_seq TO kindly_web;
GRANT SELECT, INSERT, UPDATE, DELETE ON share_request TO kindly_web;
GRANT SELECT ON data_type_domain TO kindly_web;

-- Common model (ADR-0015). The catalogue is reference data without any
-- personal data; the administration maintains its own entries. The web
-- process writes model and raw data only for kindly's own entries (source
-- "kindly", enforced by restrictive policies, health 0002); the worker
-- writes the model for imported data.
GRANT SELECT, INSERT, UPDATE, DELETE ON concept TO kindly_web;
GRANT SELECT ON concept TO kindly_worker;

-- The catalogue of the administration (ADR-0143): no person in it. The web process changes it; the worker reads
-- it (e.g. no reminder of a building block switched off).
GRANT SELECT, INSERT, UPDATE, DELETE ON block_state TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE block_state_id_seq TO kindly_web;
GRANT SELECT ON block_state TO kindly_worker;

-- Medical parts (ADR-0145): the administration's decisions, no person in them; the worker reads them.
GRANT SELECT, INSERT, UPDATE, DELETE ON medical_part TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE medical_part_id_seq TO kindly_web;
GRANT SELECT ON medical_part TO kindly_worker;
-- ADR-0146: building blocks and themes for groups only (a trial); no person in it
GRANT SELECT, INSERT, UPDATE, DELETE ON block_audience TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE block_audience_id_seq TO kindly_web;
GRANT SELECT ON block_audience TO kindly_worker;
-- A person's groups under the pseudonym (RLS): written by the administration in the person's context, read by
-- the worker (e.g. whether the assistant may recommend).
GRANT SELECT, INSERT, DELETE ON group_membership TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE group_membership_id_seq TO kindly_web;
GRANT SELECT ON group_membership TO kindly_worker;
GRANT SELECT, INSERT, DELETE ON observation, episode TO kindly_web, kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE observation_id_seq, episode_id_seq TO kindly_web, kindly_worker;
-- Analysis (ADR-0017): the web process writes orders and may delete them; the
-- worker does them and keeps the analysis data basis (features), which the
-- web process reads for the charts of the analysis page (ADR-0020).
GRANT SELECT, INSERT, DELETE ON analysis_run TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE analysis_run_id_seq TO kindly_web;
GRANT SELECT ON analysis_run TO kindly_worker;
GRANT UPDATE (status, started_at, finished_at, recipe_version, result, error, data_from, data_to)
    ON analysis_run TO kindly_worker;
GRANT SELECT, INSERT, DELETE ON feature_value TO kindly_worker;
GRANT UPDATE (value, version) ON feature_value TO kindly_worker;  -- only what changed (ADR-0115)
GRANT SELECT ON feature_value TO kindly_web;
-- The tabs of the analysis workspace (ADR-0021): the person's own, web only.
GRANT SELECT, INSERT, UPDATE, DELETE ON analysis_board TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE analysis_board_id_seq TO kindly_web;
GRANT SELECT, INSERT, UPDATE, DELETE ON analysis_trend_list TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE analysis_trend_list_id_seq TO kindly_web;
-- The start page (ADR-0024): the person's own layout, web only.
GRANT SELECT, INSERT, UPDATE, DELETE ON home_layout TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE home_layout_id_seq TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE feature_value_id_seq TO kindly_worker;

-- Linking (ADR-0016): the person's own decisions and chosen method, written by
-- the web process only; groups are computed when shown, so the worker needs
-- neither table.
GRANT SELECT, INSERT ON episode_link, linking_choice TO kindly_web;
GRANT UPDATE (decision) ON episode_link TO kindly_web;
GRANT UPDATE (method, params, updated_at) ON linking_choice TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE episode_link_id_seq, linking_choice_id_seq TO kindly_web;
GRANT INSERT ON raw_record TO kindly_web;
-- Only the bookkeeping of the translation: the web process never changes the
-- content of raw data (an own entry is changed by a new record).
GRANT UPDATE (mapped_version, mapped_sha256) ON raw_record TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE raw_record_id_seq TO kindly_web;
-- Schedule (ADR-0027): the administration sets fetch intervals and the hour
-- of the daily analyses (no personal data); the worker reads them.
GRANT SELECT, INSERT, UPDATE ON schedule_setting TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE schedule_setting_id_seq TO kindly_web;
GRANT SELECT ON schedule_setting TO kindly_worker;
-- Keys of the services kindly uses (ADR-0175): the administration stores a secret encrypted for the worker and
-- can never read it back (no SELECT on ciphertext); only the worker uses it.
GRANT SELECT (id, name, value, key_id, hint, updated_at), INSERT, UPDATE, DELETE ON service_key TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE service_key_id_seq TO kindly_web;
GRANT SELECT ON service_key TO kindly_worker;
-- The daily analyses (ADR-0027): due times per person. Both processes mark
-- new data; the worker starts the analyses at night and after new data and
-- deletes the daily results they replace.
GRANT SELECT, INSERT, UPDATE ON analysis_schedule TO kindly_web, kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE analysis_schedule_id_seq TO kindly_web, kindly_worker;
GRANT INSERT, DELETE ON analysis_run TO kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE analysis_run_id_seq TO kindly_worker;
-- Named periods (ADR-0028): the person's own, web only.
GRANT SELECT, INSERT, UPDATE, DELETE ON analysis_named_period TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE analysis_named_period_id_seq TO kindly_web;
GRANT SELECT, INSERT, UPDATE, DELETE ON health_month_view TO kindly_web;  -- month calendar (ADR-0028)
GRANT USAGE, SELECT ON SEQUENCE health_month_view_id_seq TO kindly_web;
GRANT SELECT, INSERT, UPDATE, DELETE ON health_source_priority TO kindly_web;  -- order of the sources (ADR-0030)
GRANT USAGE, SELECT ON SEQUENCE health_source_priority_id_seq TO kindly_web;
GRANT SELECT, INSERT, UPDATE, DELETE ON health_chart_axes TO kindly_web;  -- axes of the charts (ADR-0120)
GRANT USAGE, SELECT ON SEQUENCE health_chart_axes_id_seq TO kindly_web;
GRANT SELECT ON health_source_priority TO kindly_worker;  -- the analyses follow the person's order

-- Diary settings (ADR-0042): topics, tension zones, own skills, the crisis
-- plan (encrypted). The person's own, web only; the worker may read them for
-- a future assistant.
GRANT SELECT, INSERT, UPDATE, DELETE ON mind_settings TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE mind_settings_id_seq TO kindly_web;
GRANT SELECT ON mind_settings TO kindly_worker;

-- Address book (ADR-0043): the person's own, web only.
GRANT SELECT, INSERT, UPDATE, DELETE ON contacts_contact TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE contacts_contact_id_seq TO kindly_web;

-- Documents (ADR-0044): the person's own; the worker reads them to find
-- laboratory values and writes only what it found.
GRANT SELECT, INSERT, UPDATE, DELETE ON documents_document TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE documents_document_id_seq TO kindly_web;
GRANT SELECT ON documents_document TO kindly_worker;
GRANT UPDATE (extraction) ON documents_document TO kindly_worker;

-- Calendar (ADR-0045): the person's own, web only.
GRANT SELECT, INSERT, UPDATE, DELETE ON planner_entry TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE planner_entry_id_seq TO kindly_web;
-- the assistant process moves the assistant's trainings when an appointment comes on them (ADR-0191)
GRANT SELECT ON planner_entry TO kindly_worker;
GRANT UPDATE (day, start, "end", box) ON planner_entry TO kindly_worker;
-- with the person's full rights it enters, changes and removes entries itself, also in the morning analysis
-- (request, 2026-12-17; only as the person (subject_isolation) and only when they allowed it (assistant/actions.py)
GRANT INSERT, DELETE ON planner_entry TO kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE planner_entry_id_seq TO kindly_worker;
-- whether an appointment of a shared calendar concerns the person (ADR-0191): the assistant process assesses
-- and keeps the person's word from the chat; the web reads it for busy time and the advisor's checks
GRANT SELECT, DELETE ON planner_involvement TO kindly_web;
GRANT SELECT, INSERT, UPDATE, DELETE ON planner_involvement TO kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE planner_involvement_id_seq TO kindly_worker;
-- Beginnings of titles that never count as load (planner.routines, 2026-12-20): the person on the calendar page
-- and the personal assistant (web), kindly's assistant (worker role).
GRANT SELECT, INSERT, DELETE ON planner_load_rules TO kindly_web, kindly_worker;
GRANT UPDATE (box, updated_at) ON planner_load_rules TO kindly_web, kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE planner_load_rules_id_seq TO kindly_web, kindly_worker;

-- Reminders (ADR-0048): the person's own, web only (emails: housekeeping as owner).
GRANT SELECT, INSERT, UPDATE, DELETE ON reminder, reminder_mark TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE reminder_id_seq, reminder_mark_id_seq TO kindly_web;

-- Medication (ADR-0049): web only.
GRANT SELECT, INSERT, UPDATE, DELETE ON meds_medication, meds_event TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE meds_medication_id_seq, meds_event_id_seq TO kindly_web;
-- Photo of the package (ADR-0064): web only, the person's own rows.
GRANT SELECT, INSERT, UPDATE, DELETE ON meds_photo TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE meds_photo_id_seq TO kindly_web;
-- Reading the package and looking up the active ingredient (ADR-0065): the
-- worker reads waiting photos and lookups and writes only their results.
GRANT SELECT, INSERT, UPDATE, DELETE ON meds_lookup TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE meds_lookup_id_seq TO kindly_web;
GRANT SELECT ON meds_photo, meds_lookup TO kindly_worker;
GRANT UPDATE (reading) ON meds_photo TO kindly_worker;
GRANT UPDATE (status, box) ON meds_lookup TO kindly_worker;

-- Plan (ADR-0051): web only.
GRANT SELECT, INSERT, UPDATE, DELETE ON careplan_task TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE careplan_task_id_seq TO kindly_web;

-- Notes for the next session (ADR-0051): web only.
GRANT SELECT, INSERT, DELETE ON share_note TO kindly_web;
GRANT UPDATE (box) ON share_note TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE share_note_id_seq TO kindly_web;
-- Messages (ADR-0149): written once, only "read" is set afterwards (trigger share_message_immutable too).
GRANT SELECT, INSERT, DELETE ON share_message TO kindly_web;
GRANT UPDATE (read_at) ON share_message TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE share_message_id_seq TO kindly_web;

-- Report and emergency card (ADR-0052): web only.
GRANT SELECT, INSERT, UPDATE, DELETE ON visit_note, visit_emergency_card TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE visit_note_id_seq, visit_emergency_card_id_seq TO kindly_web;

-- Women's health (ADR-0053): web only.
GRANT SELECT, INSERT, UPDATE, DELETE ON women_settings TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE women_settings_id_seq TO kindly_web;

-- Goals and self-experiments (ADR-0055): web only.
GRANT SELECT, INSERT, UPDATE, DELETE ON goal, experiment TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE goal_id_seq, experiment_id_seq TO kindly_web;

-- Actions at a source (ADR-0056): asked by the web process, done by the worker.
GRANT SELECT, INSERT, DELETE ON source_action TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE source_action_id_seq TO kindly_web;
GRANT SELECT ON source_action TO kindly_worker;
GRANT UPDATE (status, result, done_at) ON source_action TO kindly_worker;

-- Assistant (ADR-0083): the web process keeps settings, chat and memory, and
-- stores the API key without being able to read it back (no SELECT on
-- ciphertext). The assistant process (role kindly_worker) reads the key,
-- the allowed data and the chat, and writes answers and memory.
GRANT SELECT (id, subject_id, provider, model, areas, proactive, key_id, key_hint, key_status, key_set, created_at,
              consent_version, consent_at, instructions, morning, effort, calendars,
              updated_at) ON assistant_settings TO kindly_web;
GRANT INSERT, UPDATE, DELETE ON assistant_settings TO kindly_web;
GRANT SELECT, INSERT, UPDATE, DELETE ON assistant_message, assistant_memory TO kindly_web;
-- what an outside advisor asked and what came of it (ADR-0191): the web answers the advisor, the person sees it
GRANT SELECT, INSERT, UPDATE, DELETE ON assistant_advisor_log TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE assistant_advisor_log_id_seq TO kindly_web;
-- and the assistant remembers those exchanges in the person's chat (assistant/exchange.py, request, 2026-12-18
GRANT SELECT ON assistant_advisor_log TO kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE assistant_settings_id_seq, assistant_message_id_seq, assistant_memory_id_seq
    TO kindly_web;
GRANT SELECT ON assistant_settings TO kindly_worker;
GRANT UPDATE (key_status, updated_at) ON assistant_settings TO kindly_worker;
GRANT SELECT, DELETE ON assistant_message TO kindly_worker;
-- the morning analysis (ADR-0172): the assistant process starts it itself, in the person's own context
GRANT INSERT ON assistant_message TO kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE assistant_message_id_seq TO kindly_worker;
GRANT UPDATE (status, box, error, seen, updated_at) ON assistant_message TO kindly_worker;
GRANT SELECT, INSERT, UPDATE, DELETE ON assistant_memory TO kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE assistant_memory_id_seq TO kindly_worker;
-- Shared research knowledge (ADR-0087): nothing about a person. The assistant
-- process adds checked statements; the administration may only take one out.
GRANT SELECT, UPDATE (status, approved, approved_at) ON assistant_knowledge TO kindly_web;
GRANT SELECT, INSERT, UPDATE ON assistant_knowledge TO kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE assistant_knowledge_id_seq TO kindly_worker;
-- kindly's food database (ADR-0089): tables and the name directory are shared and hold
-- nothing about a person; only the assistant process adds names. The pending markers are
-- personal (Row-Level Security) and set by whoever shows a day.
GRANT SELECT ON nutrition_food, nutrition_food_name TO kindly_web;
GRANT SELECT, INSERT ON nutrition_pending TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE nutrition_pending_id_seq TO kindly_web;
GRANT SELECT ON nutrition_food TO kindly_worker;
GRANT SELECT, INSERT, UPDATE ON nutrition_food_name TO kindly_worker;
GRANT SELECT, INSERT, DELETE ON nutrition_pending TO kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE nutrition_food_name_id_seq, nutrition_pending_id_seq TO kindly_worker;
-- What the assistant may read for the person (only the areas they allowed, assistant/data.py).
GRANT SELECT ON meds_medication TO kindly_worker;
-- Data export (DA-01, ADR-0113): the web process asks for it and downloads it,
-- the worker writes it and removes it after seven days; the housekeeping marks
-- that the notice went out (owner role, policy owner_notify_mark).
GRANT SELECT, INSERT, DELETE ON export_file TO kindly_web;
GRANT SELECT ON export_chunk TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE export_file_id_seq TO kindly_web;
GRANT SELECT, DELETE ON export_file TO kindly_worker;
GRANT UPDATE (status, size, chunks, error, finished_at, expires_at) ON export_file TO kindly_worker;
GRANT SELECT, INSERT, DELETE ON export_chunk TO kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE export_chunk_id_seq TO kindly_worker;
-- Profile settings under the pseudonym (ADR-0113): the person changes them on the web.
GRANT SELECT, INSERT, UPDATE ON profile_settings TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE profile_settings_id_seq TO kindly_web;
-- the person's time zone for the morning analysis (ADR-0172), in the person's own context
GRANT SELECT (subject_id, time_zone) ON profile_settings TO kindly_worker;

-- Old plain text is encrypted by the worker, person by person (job core.seal, ADR-0116).
GRANT UPDATE (title) ON documents_document TO kindly_worker;
GRANT UPDATE (note) ON contacts_contact TO kindly_worker;
GRANT UPDATE (name) ON analysis_board, analysis_named_period TO kindly_worker;
GRANT UPDATE (label) ON share TO kindly_worker;
GRANT UPDATE (skills) ON mind_settings TO kindly_worker;

-- The worker writes the data export (ADR-0113), in the person's own context:
-- it may read every personal table the web process reads (the rows are
-- still only the person's own, subject_isolation). Kept last, so it follows
-- the web grants above. Credentials stay as granted above.
DO $$
DECLARE t text;
BEGIN
  FOR t IN
    SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
     WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
       AND has_table_privilege('kindly_web', c.oid, 'SELECT')
       AND EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = c.oid AND NOT a.attisdropped
                    AND a.attname IN ('subject_id', 'share_id'))
  LOOP
    EXECUTE format('GRANT SELECT ON %I TO kindly_worker', t);
  END LOOP;
END $$;

-- The operations log (ADR-0148): no person in it. Both processes add lines and read them; nobody changes them.
-- Old lines are removed by the housekeeping job (owner role).
GRANT SELECT, INSERT ON ops_event TO kindly_web, kindly_worker;
GRANT USAGE, SELECT ON SEQUENCE ops_event_id_seq TO kindly_web, kindly_worker;

-- Connections backed by studies (ADR-0156): knowledge, nothing about a person. Written from analysis/evidence.json
-- after every migrate (as the owner); the processes only read.
GRANT SELECT ON analysis_evidence, analysis_study, analysis_evidence_study TO kindly_web, kindly_worker;

-- Offline use (ADR-0163): the person's devices and the entries taken once; web only. The device's keys are never here.
GRANT SELECT, INSERT, DELETE ON offline_device, offline_once TO kindly_web;
GRANT UPDATE (seen_at, removed_at) ON offline_device TO kindly_web;
GRANT USAGE, SELECT ON SEQUENCE offline_device_id_seq, offline_once_id_seq TO kindly_web;
