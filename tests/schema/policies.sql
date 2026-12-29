-- policy analysis_board.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy analysis_named_period.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy analysis_run.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy analysis_run.worker_pending PERMISSIVE SELECT TO kindly_worker
   USING ((status)::text = ANY ((ARRAY['queued'::character varying, 'running'::character varying])::text[]))
   CHECK 

-- policy analysis_schedule.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy analysis_schedule.worker_schedule PERMISSIVE SELECT TO kindly_worker
   USING true
   CHECK 

-- policy analysis_trend_list.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy assistant_advisor_log.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy assistant_memory.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy assistant_message.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy assistant_message.worker_old PERMISSIVE SELECT TO kindly_worker
   USING (created_at < (now() - '90 days'::interval))
   CHECK 

-- policy assistant_message.worker_old_delete PERMISSIVE DELETE TO kindly_worker
   USING (created_at < (now() - '90 days'::interval))
   CHECK 

-- policy assistant_message.worker_pending PERMISSIVE SELECT TO kindly_worker
   USING (((status)::text = 'pending'::text) AND ((role)::text = 'assistant'::text))
   CHECK 

-- policy assistant_message.worker_stale PERMISSIVE SELECT TO kindly_worker
   USING (((status)::text = 'running'::text) AND (updated_at < (now() - '00:10:00'::interval)))
   CHECK 

-- policy assistant_message.worker_stale_update PERMISSIVE UPDATE TO kindly_worker
   USING (((status)::text = 'running'::text) AND (updated_at < (now() - '00:10:00'::interval)))
   CHECK ((status)::text = 'error'::text)

-- policy assistant_settings.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy assistant_settings.worker_morning PERMISSIVE SELECT TO kindly_worker
   USING (morning @> '{"on": true}'::jsonb)
   CHECK 

-- policy blob.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy blob_chunk.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy careplan_task.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy careplan_task.suggest_add PERMISSIVE INSERT TO kindly_web
   USING 
   CHECK ((subject_id = kindly_current_viewing_subject_id()) AND (suggested_by = kindly_current_subject_id()) AND ((origin)::text = 'professional'::text) AND ((status)::text = 'suggested'::text) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = careplan_task.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND ((s.kind)::text = 'account'::text) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND ('suggest_plan'::text = ANY ((s.items)::text[]))))))

-- policy careplan_task.suggest_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND (suggested_by = kindly_current_subject_id()) AND ((origin)::text = 'professional'::text) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = careplan_task.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND ((s.kind)::text = 'account'::text) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND ('suggest_plan'::text = ANY ((s.items)::text[]))))))
   CHECK 

-- policy careplan_task.suggest_withdraw PERMISSIVE DELETE TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND (suggested_by = kindly_current_subject_id()) AND ((origin)::text = 'professional'::text) AND ((status)::text = 'suggested'::text) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = careplan_task.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND ((s.kind)::text = 'account'::text) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND ('suggest_plan'::text = ANY ((s.items)::text[]))))))
   CHECK 

-- policy contacts_contact.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy documents_document.shared_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = documents_document.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND (((documents_document.category)::text = ANY ((s.document_categories)::text[])) OR (documents_document.uid = ANY (s.documents)))))))
   CHECK 

-- policy documents_document.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy documents_document.worker_pending PERMISSIVE SELECT TO kindly_worker
   USING ((extraction ->> 'status'::text) = 'pending'::text)
   CHECK 

-- policy episode.guest_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND ((kind)::text = ANY (( SELECT kindly_guest_concepts() AS kindly_guest_concepts)::text[])))
   CHECK 

-- policy episode.shared_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND ((kind)::text = ANY (( SELECT kindly_shared_concepts() AS kindly_shared_concepts)::text[])))
   CHECK 

-- policy episode.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy episode.web_own_entries_delete RESTRICTIVE DELETE TO kindly_web
   USING ((source)::text = 'kindly'::text)
   CHECK 

-- policy episode.web_own_entries_insert RESTRICTIVE INSERT TO kindly_web
   USING 
   CHECK ((source)::text = 'kindly'::text)

-- policy episode_link.shared_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = episode_link.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND ((episode_link.kind)::text = ANY ((s.domains)::text[])) AND ((NOT ((episode_link.kind)::text = ANY ((s.limited_domains)::text[]))) OR (EXISTS ( SELECT 1
           FROM concept c
          WHERE (((c.code)::text = ANY ((s.only_values)::text[])) AND ((c.kind)::text = 'episode'::text) AND ((episode_link.kind)::text = ANY ((c.domains)::text[]))))))))))
   CHECK 

-- policy episode_link.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy experiment.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy export_chunk.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy export_file.owner_notify PERMISSIVE SELECT TO kindly_owner
   USING ((status)::text = 'done'::text)
   CHECK 

-- policy export_file.owner_notify_mark PERMISSIVE UPDATE TO kindly_owner
   USING (((status)::text = 'done'::text) AND (notified_at IS NULL))
   CHECK ((status)::text = 'done'::text)

-- policy export_file.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy export_file.worker_pending PERMISSIVE SELECT TO kindly_worker
   USING (((status)::text = 'pending'::text) OR (expires_at < now()))
   CHECK 

-- policy feature_value.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy file_upload.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy file_upload.worker_pending PERMISSIVE SELECT TO kindly_worker
   USING ((status)::text = ANY ((ARRAY['receiving'::character varying, 'uploaded'::character varying, 'processing'::character varying])::text[]))
   CHECK 

-- policy goal.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy group_membership.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy health_chart_axes.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy health_month_view.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy health_source_priority.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy home_layout.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy import_run.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy linking_choice.shared_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = linking_choice.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND ((linking_choice.kind)::text = ANY ((s.domains)::text[])) AND ((NOT ((linking_choice.kind)::text = ANY ((s.limited_domains)::text[]))) OR (EXISTS ( SELECT 1
           FROM concept c
          WHERE (((c.code)::text = ANY ((s.only_values)::text[])) AND ((c.kind)::text = 'episode'::text) AND ((linking_choice.kind)::text = ANY ((c.domains)::text[]))))))))))
   CHECK 

-- policy linking_choice.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy meds_event.shared_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = meds_event.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND ((s.kind)::text = 'account'::text) AND ('medication'::text = ANY ((s.domains)::text[]))))))
   CHECK 

-- policy meds_event.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy meds_lookup.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy meds_lookup.worker_pending PERMISSIVE SELECT TO kindly_worker
   USING ((status)::text = 'pending'::text)
   CHECK 

-- policy meds_medication.shared_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = meds_medication.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND ((s.kind)::text = 'account'::text) AND ('medication'::text = ANY ((s.domains)::text[]))))))
   CHECK 

-- policy meds_medication.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy meds_photo.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy meds_photo.worker_pending PERMISSIVE SELECT TO kindly_worker
   USING ((reading ->> 'status'::text) = 'pending'::text)
   CHECK 

-- policy mind_settings.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy nutrition_pending.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy nutrition_pending.worker_pending PERMISSIVE SELECT TO kindly_worker
   USING true
   CHECK 

-- policy nutrition_pending.worker_pending_delete PERMISSIVE DELETE TO kindly_worker
   USING true
   CHECK 

-- policy observation.guest_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND ((concept)::text = ANY (( SELECT kindly_guest_concepts() AS kindly_guest_concepts)::text[])))
   CHECK 

-- policy observation.shared_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND ((concept)::text = ANY (( SELECT kindly_shared_concepts() AS kindly_shared_concepts)::text[])))
   CHECK 

-- policy observation.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy observation.web_own_entries_delete RESTRICTIVE DELETE TO kindly_web
   USING ((source)::text = 'kindly'::text)
   CHECK 

-- policy observation.web_own_entries_insert RESTRICTIVE INSERT TO kindly_web
   USING 
   CHECK ((source)::text = 'kindly'::text)

-- policy offline_device.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy offline_once.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy planner_entry.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy planner_entry.suggest_add PERMISSIVE INSERT TO kindly_web
   USING 
   CHECK ((subject_id = kindly_current_viewing_subject_id()) AND (suggested_by = kindly_current_subject_id()) AND ((origin)::text = 'professional'::text) AND ((status)::text = 'suggested'::text) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = planner_entry.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND ((s.kind)::text = 'account'::text) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND ('suggest_plan'::text = ANY ((s.items)::text[]))))))

-- policy planner_entry.suggest_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND (suggested_by = kindly_current_subject_id()) AND ((origin)::text = 'professional'::text) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = planner_entry.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND ((s.kind)::text = 'account'::text) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND ('suggest_plan'::text = ANY ((s.items)::text[]))))))
   CHECK 

-- policy planner_entry.suggest_withdraw PERMISSIVE DELETE TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND (suggested_by = kindly_current_subject_id()) AND ((origin)::text = 'professional'::text) AND ((status)::text = 'suggested'::text) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = planner_entry.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND ((s.kind)::text = 'account'::text) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND ('suggest_plan'::text = ANY ((s.items)::text[]))))))
   CHECK 

-- policy planner_entry.worker_follow PERMISSIVE SELECT TO kindly_worker
   USING (((origin)::text = 'assistant'::text) AND ((status)::text = 'planned'::text))
   CHECK 

-- policy planner_involvement.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy planner_load_rules.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy profile_settings.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy raw_file.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy raw_record.guest_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = kindly_current_guest_share_id()) AND ((s.kind)::text = 'link'::text) AND (s.subject_id = raw_record.subject_id) AND (s.revoked_at IS NULL) AND (s.valid_until > now()) AND (s.failed_attempts < 10) AND ((s.token_hash)::text = NULLIF(current_setting('kindly.link_token'::text, true), ''::text)) AND (EXISTS ( SELECT 1
           FROM data_type_domain d
          WHERE (((d.source)::text = (raw_record.source)::text) AND ((d.data_type)::text = (raw_record.data_type)::text) AND ((d.domain)::text = ANY ((s.domains)::text[]))))) AND (NOT (EXISTS ( SELECT 1
           FROM data_type_domain d
          WHERE (((d.source)::text = (raw_record.source)::text) AND ((d.data_type)::text = (raw_record.data_type)::text) AND ((d.domain)::text = ANY ((s.limited_domains)::text[]))))))))))
   CHECK 

-- policy raw_record.shared_read PERMISSIVE SELECT TO kindly_web
   USING ((subject_id = kindly_current_viewing_subject_id()) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.subject_id = raw_record.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())) AND (EXISTS ( SELECT 1
           FROM data_type_domain d
          WHERE (((d.source)::text = (raw_record.source)::text) AND ((d.data_type)::text = (raw_record.data_type)::text) AND ((d.domain)::text = ANY ((s.domains)::text[]))))) AND (NOT (EXISTS ( SELECT 1
           FROM data_type_domain d
          WHERE (((d.source)::text = (raw_record.source)::text) AND ((d.data_type)::text = (raw_record.data_type)::text) AND ((d.domain)::text = ANY ((s.limited_domains)::text[]))))))))))
   CHECK 

-- policy raw_record.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy raw_record.web_own_entries_insert RESTRICTIVE INSERT TO kindly_web
   USING 
   CHECK ((source)::text = 'kindly'::text)

-- policy raw_record.web_own_entries_update RESTRICTIVE UPDATE TO kindly_web
   USING ((source)::text = 'kindly'::text)
   CHECK ((source)::text = 'kindly'::text)

-- policy reminder.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy reminder_mark.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy share.share_claim PERMISSIVE UPDATE TO public
   USING ((grantee_id IS NULL) AND ((grantee_hmac)::text = ANY (string_to_array(NULLIF(current_setting('kindly.claim_hmacs'::text, true), ''::text), ','::text))))
   CHECK (grantee_id = kindly_current_subject_id())

-- policy share.share_claimable PERMISSIVE SELECT TO public
   USING ((grantee_id IS NULL) AND ((grantee_hmac)::text = ANY (string_to_array(NULLIF(current_setting('kindly.claim_hmacs'::text, true), ''::text), ','::text))))
   CHECK 

-- policy share.share_grantee_end PERMISSIVE UPDATE TO public
   USING (grantee_id = kindly_current_subject_id())
   CHECK (grantee_id = kindly_current_subject_id())

-- policy share.share_grantee_read PERMISSIVE SELECT TO public
   USING (grantee_id = kindly_current_subject_id())
   CHECK 

-- policy share.share_link_attempt PERMISSIVE UPDATE TO kindly_web
   USING (((kind)::text = 'link'::text) AND ((token_hash)::text <> ''::text) AND ((token_hash)::text = NULLIF(current_setting('kindly.link_token'::text, true), ''::text)))
   CHECK ((kind)::text = 'link'::text)

-- policy share.share_link_lookup PERMISSIVE SELECT TO kindly_web
   USING (((kind)::text = 'link'::text) AND ((token_hash)::text <> ''::text) AND ((token_hash)::text = NULLIF(current_setting('kindly.link_token'::text, true), ''::text)))
   CHECK 

-- policy share.share_owner PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy share_access.share_access_guest_read PERMISSIVE SELECT TO kindly_web
   USING (share_id = kindly_current_guest_share_id())
   CHECK 

-- policy share_access.share_access_guest_write PERMISSIVE INSERT TO kindly_web
   USING 
   CHECK (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_access.share_id) AND (s.id = kindly_current_guest_share_id()) AND ((s.kind)::text = 'link'::text) AND (s.subject_id = s.subject_id) AND (s.revoked_at IS NULL) AND (s.valid_until > now()) AND (s.failed_attempts < 10) AND ((s.token_hash)::text = NULLIF(current_setting('kindly.link_token'::text, true), ''::text)))))

-- policy share_access.share_access_read PERMISSIVE SELECT TO public
   USING (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_access.share_id) AND ((s.subject_id = kindly_current_subject_id()) OR (s.grantee_id = kindly_current_subject_id())))))
   CHECK 

-- policy share_access.share_access_write PERMISSIVE INSERT TO public
   USING 
   CHECK (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_access.share_id) AND (s.grantee_id = kindly_current_subject_id()))))

-- policy share_message.share_message_grantee_mark PERMISSIVE UPDATE TO kindly_web
   USING (((sender)::text = 'person'::text) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_message.share_id) AND (s.subject_id = share_message.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND ((s.kind)::text = 'account'::text) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now()))))))
   CHECK (((sender)::text = 'person'::text) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_message.share_id) AND (s.subject_id = share_message.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND ((s.kind)::text = 'account'::text) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now()))))))

-- policy share_message.share_message_grantee_read PERMISSIVE SELECT TO kindly_web
   USING (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_message.share_id) AND (s.subject_id = share_message.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND ((s.kind)::text = 'account'::text) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())))))
   CHECK 

-- policy share_message.share_message_grantee_write PERMISSIVE INSERT TO kindly_web
   USING 
   CHECK (((sender)::text = 'grantee'::text) AND (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_message.share_id) AND (s.subject_id = share_message.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND ((s.kind)::text = 'account'::text) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now()))))) AND (NOT ( SELECT s.messages_off
   FROM share s
  WHERE (s.id = share_message.share_id))))

-- policy share_message.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy share_note.share_note_reader PERMISSIVE SELECT TO kindly_web
   USING (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_note.share_id) AND (s.subject_id = share_note.subject_id) AND (s.grantee_id = kindly_current_subject_id()) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())))))
   CHECK 

-- policy share_note.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy share_request.share_request_asker PERMISSIVE ALL TO public
   USING (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_request.share_id) AND (s.grantee_id = kindly_current_subject_id()) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())))))
   CHECK (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_request.share_id) AND (s.grantee_id = kindly_current_subject_id()) AND (s.revoked_at IS NULL) AND ((s.valid_until IS NULL) OR (s.valid_until > now())))))

-- policy share_request.share_request_owner_decide PERMISSIVE DELETE TO public
   USING (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_request.share_id) AND (s.subject_id = kindly_current_subject_id()))))
   CHECK 

-- policy share_request.share_request_owner_read PERMISSIVE SELECT TO public
   USING (EXISTS ( SELECT 1
   FROM share s
  WHERE ((s.id = share_request.share_id) AND (s.subject_id = kindly_current_subject_id()))))
   CHECK 

-- policy source_action.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy source_action.worker_pending PERMISSIVE SELECT TO kindly_worker
   USING ((status)::text = 'pending'::text)
   CHECK 

-- policy source_connection.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy source_connection.worker_calendar_write PERMISSIVE SELECT TO kindly_worker
   USING (((source)::text = ANY ((ARRAY['gcal_write'::character varying, 'outlook_write'::character varying])::text[])) AND ((status)::text = 'active'::text) AND (((options ->> 'due'::text) = 'true'::text) OR (NOT (options ? 'written_at'::text))))
   CHECK 

-- policy source_connection.worker_pending PERMISSIVE SELECT TO kindly_worker
   USING ((status)::text = 'pending'::text)
   CHECK 

-- policy source_connection.worker_shared_calendars PERMISSIVE SELECT TO kindly_worker
   USING (((source)::text = 'outlook_write'::text) AND ((status)::text = 'active'::text) AND (COALESCE(((options -> 'write'::text) ->> 'shared_note'::text), ''::text) <> ''::text))
   CHECK 

-- policy source_credential.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy source_device.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy subject.owner_list PERMISSIVE SELECT TO kindly_owner
   USING true
   CHECK 

-- policy subject.subject_isolation PERMISSIVE ALL TO public
   USING (id = kindly_current_subject_id())
   CHECK (id = kindly_current_subject_id())

-- policy sync_state.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy sync_state.worker_schedule PERMISSIVE SELECT TO kindly_worker
   USING true
   CHECK 

-- policy visit_emergency_card.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy visit_note.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- policy women_settings.subject_isolation PERMISSIVE ALL TO public
   USING (subject_id = kindly_current_subject_id())
   CHECK (subject_id = kindly_current_subject_id())

-- trigger careplan_task.careplan_task_sender_gone
CREATE TRIGGER careplan_task_sender_gone BEFORE UPDATE OF suggested_by ON public.careplan_task FOR EACH ROW EXECUTE FUNCTION kindly_suggestion_orphaned()

-- trigger planner_entry.planner_entry_sender_gone
CREATE TRIGGER planner_entry_sender_gone BEFORE UPDATE OF suggested_by ON public.planner_entry FOR EACH ROW EXECUTE FUNCTION kindly_suggestion_orphaned()

-- trigger share.share_grantee_gone
CREATE TRIGGER share_grantee_gone BEFORE UPDATE OF grantee_id ON public.share FOR EACH ROW EXECUTE FUNCTION kindly_share_grantee_gone()

-- trigger share.share_guard
CREATE TRIGGER share_guard BEFORE UPDATE ON public.share FOR EACH ROW EXECUTE FUNCTION kindly_share_guard()

-- trigger share_message.share_message_immutable
CREATE TRIGGER share_message_immutable BEFORE UPDATE ON public.share_message FOR EACH ROW EXECUTE FUNCTION kindly_message_immutable()

-- function kindly_current_guest_share_id
CREATE OR REPLACE FUNCTION public.kindly_current_guest_share_id()
 RETURNS bigint
 LANGUAGE sql
 STABLE PARALLEL SAFE
AS $function$ SELECT NULLIF(current_setting('kindly.guest_share_id', true), '')::bigint $function$

-- function kindly_current_subject_id
CREATE OR REPLACE FUNCTION public.kindly_current_subject_id()
 RETURNS uuid
 LANGUAGE sql
 STABLE PARALLEL SAFE
AS $function$ SELECT NULLIF(current_setting('kindly.subject_id', true), '')::uuid $function$

-- function kindly_current_viewing_subject_id
CREATE OR REPLACE FUNCTION public.kindly_current_viewing_subject_id()
 RETURNS uuid
 LANGUAGE sql
 STABLE PARALLEL SAFE
AS $function$ SELECT NULLIF(current_setting('kindly.viewing_subject_id', true), '')::uuid $function$

-- function kindly_guest_concepts
CREATE OR REPLACE FUNCTION public.kindly_guest_concepts()
 RETURNS text[]
 LANGUAGE sql
 STABLE PARALLEL SAFE
AS $function$
      SELECT coalesce(array_agg(DISTINCT c.code), '{}') FROM share s JOIN concept c ON EXISTS (
        SELECT 1 FROM unnest(c.domains) AS a(d)
         WHERE a.d = ANY(s.domains) AND (NOT a.d = ANY(s.limited_domains) OR c.code = ANY(s.only_values)))
       WHERE s.id = kindly_current_guest_share_id()
         AND s.kind = 'link'
         AND s.subject_id = kindly_current_viewing_subject_id()
         AND s.revoked_at IS NULL
         AND s.valid_until > now()
         AND s.failed_attempts < 10
         AND s.token_hash = NULLIF(current_setting('kindly.link_token', true), '')
    $function$

-- function kindly_message_immutable
CREATE OR REPLACE FUNCTION public.kindly_message_immutable()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
BEGIN
  IF NEW.box IS DISTINCT FROM OLD.box OR NEW.sender IS DISTINCT FROM OLD.sender
     OR NEW.subject_id IS DISTINCT FROM OLD.subject_id OR NEW.share_id IS DISTINCT FROM OLD.share_id
     OR NEW.uid IS DISTINCT FROM OLD.uid OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
    RAISE EXCEPTION 'a message is not changed after it was written (ADR-0149)';
  END IF;
  RETURN NEW;
END $function$

-- function kindly_share_grantee_gone
CREATE OR REPLACE FUNCTION public.kindly_share_grantee_gone()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
    BEGIN
      IF OLD.grantee_id IS NOT NULL AND NEW.grantee_id IS NULL THEN
        NEW.revoked_at := coalesce(OLD.revoked_at, now());
        NEW.grantee_hmac := '';
      END IF;
      RETURN NEW;
    END $function$

-- function kindly_share_guard
CREATE OR REPLACE FUNCTION public.kindly_share_guard()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
       BEGIN
         IF current_user <> 'kindly_owner' AND kindly_current_subject_id() IS DISTINCT FROM OLD.subject_id THEN
           IF (NEW.subject_id, NEW.kind, NEW.label, NEW.role, NEW.domains, NEW.items, NEW.valid_until,
               NEW.token_hash, NEW.code_hash, NEW.grantee_hmac, NEW.consent_version, NEW.focus::text, NEW.limited_domains, NEW.only_values, NEW.document_categories, NEW.documents, NEW.paused_domains)
              IS DISTINCT FROM
              (OLD.subject_id, OLD.kind, OLD.label, OLD.role, OLD.domains, OLD.items, OLD.valid_until,
               OLD.token_hash, OLD.code_hash, OLD.grantee_hmac, OLD.consent_version, OLD.focus::text, OLD.limited_domains, OLD.only_values, OLD.document_categories, OLD.documents, OLD.paused_domains)
              OR NEW.failed_attempts < OLD.failed_attempts
              OR (OLD.revoked_at IS NOT NULL AND NEW.revoked_at IS DISTINCT FROM OLD.revoked_at) THEN
             RAISE EXCEPTION 'permission denied: only the sharing person changes a share' USING ERRCODE = '42501';
           END IF;
         END IF;
         RETURN NEW;
       END $function$

-- function kindly_shared_concepts
CREATE OR REPLACE FUNCTION public.kindly_shared_concepts()
 RETURNS text[]
 LANGUAGE sql
 STABLE PARALLEL SAFE
AS $function$
      SELECT coalesce(array_agg(DISTINCT c.code), '{}') FROM share s JOIN concept c ON EXISTS (
        SELECT 1 FROM unnest(c.domains) AS a(d)
         WHERE a.d = ANY(s.domains) AND (NOT a.d = ANY(s.limited_domains) OR c.code = ANY(s.only_values)))
       WHERE s.subject_id = kindly_current_viewing_subject_id()
         AND s.grantee_id = kindly_current_subject_id()
         AND s.revoked_at IS NULL
         AND (s.valid_until IS NULL OR s.valid_until > now())
    $function$

-- function kindly_suggestion_orphaned
CREATE OR REPLACE FUNCTION public.kindly_suggestion_orphaned()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
    BEGIN
      IF OLD.suggested_by IS NOT NULL AND NEW.suggested_by IS NULL AND NEW.status = 'suggested' THEN
        NEW.status := 'declined';
      END IF;
      RETURN NEW;
    END $function$
