# Test results (auto-generated)

- Run at: 2026-12-08T13:25:06
- Environment: BITS Prayogshala (Jupyter notebook)
- Machine: 69de6076bbae (Linux 6.8.0-149-generic)
- Python 3.12.3, pytest 9.2.0
- Summary: **55 passed, 0 failed, 1 skipped**

| # | Module | Test | Result | Time |
|---|---|---|---|---|
| 1 | `` | `tests.test_scenarios` | SKIP | 0.000s |
| 2 | `test_repository` | `test_normalize_ncr_id_accepts_loose_formats[NCR-007-NCR-007]` | PASS | 0.000s |
| 3 | `test_repository` | `test_normalize_ncr_id_accepts_loose_formats[ncr 7-NCR-007]` | PASS | 0.000s |
| 4 | `test_repository` | `test_normalize_ncr_id_accepts_loose_formats[ncr-0012-NCR-012]` | PASS | 0.000s |
| 5 | `test_repository` | `test_normalize_ncr_id_accepts_loose_formats[15-NCR-015]` | PASS | 0.000s |
| 6 | `test_repository` | `test_normalize_ncr_id_accepts_loose_formats[ NCR#3 -NCR-003]` | PASS | 0.000s |
| 7 | `test_repository` | `test_normalize_ncr_id_rejects_garbage[]` | PASS | 0.000s |
| 8 | `test_repository` | `test_normalize_ncr_id_rejects_garbage[abc]` | PASS | 0.000s |
| 9 | `test_repository` | `test_normalize_ncr_id_rejects_garbage[NCR-]` | PASS | 0.000s |
| 10 | `test_repository` | `test_normalize_ncr_id_rejects_garbage[column C4]` | PASS | 0.000s |
| 11 | `test_repository` | `test_normalize_ncr_id_rejects_garbage[None]` | PASS | 0.000s |
| 12 | `test_repository` | `test_normalize_block[b-Block B]` | PASS | 0.001s |
| 13 | `test_repository` | `test_normalize_block[Block b-Block B]` | PASS | 0.000s |
| 14 | `test_repository` | `test_normalize_block[BLOCK C-Block C]` | PASS | 0.000s |
| 15 | `test_repository` | `test_normalize_block[Tower 1 podium-Tower 1 podium]` | PASS | 0.000s |
| 16 | `test_repository` | `test_normalize_block[None-None]` | PASS | 0.000s |
| 17 | `test_repository` | `test_normalize_block[  -None]` | PASS | 0.000s |
| 18 | `test_repository` | `test_init_schema_is_idempotent` | PASS | 0.001s |
| 19 | `test_repository` | `test_schema_creates_all_tables` | PASS | 0.001s |
| 20 | `test_repository` | `test_add_user_rejects_unknown_role` | PASS | 0.001s |
| 21 | `test_repository` | `test_duplicate_username_fails_cleanly` | PASS | 0.001s |
| 22 | `test_repository` | `test_create_ncr_assigns_sequential_ids_and_defaults` | PASS | 0.001s |
| 23 | `test_repository` | `test_create_ncr_requires_title` | PASS | 0.001s |
| 24 | `test_repository` | `test_create_ncr_rejects_bad_severity` | PASS | 0.001s |
| 25 | `test_repository` | `test_create_ncr_unknown_user` | PASS | 0.001s |
| 26 | `test_repository` | `test_get_ncr_with_loose_id` | PASS | 0.001s |
| 27 | `test_repository` | `test_get_missing_ncr_raises_not_found` | PASS | 0.001s |
| 28 | `test_repository` | `test_find_ncr_returns_none_instead_of_raising` | PASS | 0.001s |
| 29 | `test_repository` | `test_update_status_and_close_sets_closed_fields` | PASS | 0.001s |
| 30 | `test_repository` | `test_update_status_rejects_unknown_status` | PASS | 0.001s |
| 31 | `test_repository` | `test_list_open_ncrs_in_block_older_than_7_days` | PASS | 0.003s |
| 32 | `test_repository` | `test_list_by_status_and_severity` | PASS | 0.003s |
| 33 | `test_repository` | `test_list_rejects_bad_filters` | PASS | 0.003s |
| 34 | `test_repository` | `test_corrective_action_lifecycle` | PASS | 0.001s |
| 35 | `test_repository` | `test_cannot_complete_action_twice` | PASS | 0.001s |
| 36 | `test_repository` | `test_action_on_missing_ncr_fails` | PASS | 0.001s |
| 37 | `test_repository` | `test_empty_action_description_fails` | PASS | 0.001s |
| 38 | `test_repository` | `test_add_and_list_evidence` | PASS | 0.001s |
| 39 | `test_repository` | `test_evidence_rejects_unknown_kind_and_empty_reference` | PASS | 0.001s |
| 40 | `test_repository` | `test_only_inspector_can_sign_off` | PASS | 0.001s |
| 41 | `test_repository` | `test_latest_signoff_wins` | PASS | 0.001s |
| 42 | `test_repository` | `test_closure_facts_for_fresh_ncr_lists_everything_missing` | PASS | 0.001s |
| 43 | `test_repository` | `test_closure_facts_progress_to_nothing_missing` | PASS | 0.002s |
| 44 | `test_repository` | `test_rejected_signoff_still_counts_as_missing` | PASS | 0.003s |
| 45 | `test_repository` | `test_successful_write_is_audited_as_success` | PASS | 0.001s |
| 46 | `test_repository` | `test_failed_write_is_audited_as_failed_not_success` | PASS | 0.001s |
| 47 | `test_repository` | `test_other_modules_can_log_blocked_and_pending` | PASS | 0.001s |
| 48 | `test_repository` | `test_closed_database_raises_repository_error_not_crash` | PASS | 0.001s |
| 49 | `test_repository` | `test_corrupt_database_file_raises_repository_error` | PASS | 0.003s |
| 50 | `test_repository` | `test_file_database_persists_between_connections` | PASS | 0.098s |
| 51 | `test_repository` | `test_foreign_keys_are_enforced` | PASS | 0.001s |
| 52 | `test_seed` | `test_seed_creates_users_and_ncrs` | PASS | 0.004s |
| 53 | `test_seed` | `test_seed_has_a_blockable_ncr` | PASS | 0.004s |
| 54 | `test_seed` | `test_seed_has_an_ncr_waiting_only_for_signoff` | PASS | 0.003s |
| 55 | `test_seed` | `test_seed_closed_ncr_is_consistent` | PASS | 0.003s |
| 56 | `test_seed` | `test_seed_uses_only_synthetic_users` | PASS | 0.003s |
