# Kiểm thử bản 6 mẫu và matcher v2

Ngày 06/12/2026. Toàn bộ **177/177** bài trong lượt đầy đủ trên bản sao chỉ gồm các tệp công khai PASS trong 73,212 giây. Các bài dùng ảnh tổng hợp, sensor/API giả và database tạm; không gọi WBF để thu vân tay người dùng. Kết quả này không phải FAR/FRR thật.

## Thay đổi được kiểm tra

- Đăng ký mặc định 6 lần đặt cùng ngón, có chỉ dẫn từng vị trí trong cửa sổ cảm biến. Mỗi mẫu mới phải khớp mẫu đầu; từ mẫu thứ ba còn cần một mẫu đã nhận khác hỗ trợ. Chỉ lưu sau đủ mẫu, giao dịch nguyên tử giữ mẫu cũ khi hủy/thất bại.
- Matcher v2 tìm góc ±25° từng 1° và dịch ±24 px từng pixel. Mask của cả hai ảnh tham gia NCC; padding không tính là foreground. Cần chồng lấp ít nhất 70% foreground lớn hơn và tối thiểu 1.024 pixel. Không scale, không ghép ảnh, không hạ ngưỡng.
- Bộ 6 mẫu dùng NCC cao thứ hai để quyết định: ít nhất 2 mẫu phải đạt ngưỡng đang chọn. Q55, pair .45 và NCC .65/.75/.85 vẫn là mặc định kỹ thuật chưa hiệu chuẩn.
- Template v1 hai ảnh giữ nguyên blob và dùng đúng thuật toán v1. Đăng ký mới thành công mới thay template của phương pháp tương ứng. Research lưu phiên bản/số mẫu/policy trong config; các protocol khác nhau không được gộp khi so sánh.
- Lỗi thu giữ HRESULT/reject detail; các reject code WBF có giải thích tiếng Việt khi thiết bị cung cấp. Lỗi không có stderr ghi mã thoát và số byte thực nhận, không suy đoán là do ngón đặt sai.

## Cách chạy lại

Từ thư mục gốc, sau khi cài dependencies:

```powershell
.\.venv\Scripts\python.exe tools\run_tests.py
.\.venv\Scripts\python.exe tools\gui_smoke.py
.\.venv\Scripts\python.exe tools\benchmark_matcher.py
.\.venv\Scripts\python.exe -m compileall -q final_project
```

Script ghi bằng chứng tại audit/ trên máy đang chạy. Không cần database cá nhân, mật khẩu quản trị thật hoặc ngón tay để chạy các phép thử phần mềm. Bản sử dụng không có tùy chọn simulation; fixture tổng hợp chỉ nằm trong đường kiểm thử.

## Phạm vi

| Suite | Số bài | Nội dung |
|---|---:|---|
| test_cli_unicode | 3 | CLI, UTF-8, pythonw thiếu streams |
| test_core_regressions | 14 | Hủy, concurrency, retry, dữ liệu sai và research/attendance |
| test_experiment_regressions | 9 | Mẫu số, lỗi/trùng dữ liệu, calibration pilot, config tách biệt |
| test_gui_workflows | 16 | Quản trị, consent, CRUD, chọn protocol hai mẫu, session, duplicate, lỗi RAW |
| test_multiview_ui | 3 | Luồng mặc định 6 mẫu, từng chỉ dẫn, tiến độ, kết quả hai mẫu hỗ trợ và hủy ở mẫu 5 |
| test_partial_matching | 22 | NCC đối chiếu công thức độc lập, dịch/xoay, mẫu gây nhầm, 6 mẫu, rollback, v1, research và worker |
| test_real_only | 5 | Không simulation trong sản phẩm, readiness, profile và bố cục 5 kích thước logic |
| test_sensor_readiness | 20 | Quyền/readiness, foreground, transport nhị phân, timeout/cancel/cleanup |
| test_service_acceptance | 19 | DPAPI/profile, thay reference, identity/policy, đóng băng evaluation, hủy trước lưu |
| test_system | 37 | Công thức Q/parity, matcher, SQLite, CSV và hồi quy backend |
| test_ui_acceptance | 26 | Ảnh giữ pixel, trạng thái, consent, worker/timer, late cancel và lựa chọn sinh viên/buổi |
| test_ui_preferences | 3 | Đọc mặc định Reduce Motion, lưu preference, không đổi setting Windows |

## Benchmark hình học nhân tạo

Nguồn ảnh: textured_pattern(seed=8) trong bộ test, không phải vân tay người thật. Cùng ảnh được biến đổi bằng OpenCV với tham số biết trước, nên phép thử kiểm tra căn chỉnh, không đo sự khác biệt giữa hai lần đặt ngón thật.

| Tình huống | NCC v1 | NCC v2 |
|---|---:|---:|
| identity | 1.000 | 1.000 |
| shift_13_0 | 0.178 | 0.997 |
| shift_-17_1 | 0.135 | 0.996 |
| shift_1_-15 | 0.213 | 0.995 |
| rotation_-21 | 0.147 | 0.993 |
| rotation_17 | 0.175 | 0.992 |
| rotation_24 | 0.123 | 0.992 |
| different_texture_1 | 0.163 | 0.213 |
| different_texture_2 | 0.156 | 0.238 |
| different_texture_3 | 0.185 | 0.269 |
| different_texture_5 | 0.219 | 0.253 |
| different_texture_13 | 0.187 | 0.268 |
| different_texture_29 | 0.176 | 0.279 |
| periodic_distractor_27 | 0.287 | 0.372 |
| periodic_distractor_42 | 0.575 | 0.622 |
| periodic_distractor_991 | 0.087 | 0.358 |

Trung vị 3 lần đo extraction + 6 comparisons: **325.7 ms** trên máy kiểm tra. Không gồm thu cảm biến, DPAPI, database hoặc UI; không phải cam kết thời gian quét. Bộ thử gây nhầm ở bảng đều dưới ngưỡng .65; đây là các regression cụ thể, không chứng minh FAR=0.

NCC là phép so ảnh còn hạn chế với vân có đường song song hoặc vùng chồng lấp ít. Trong quá trình thử đã thấy tìm rộng kèm scaling và chỉ 50% overlap có thể cho score sai cao trên các mẫu tuần hoàn. Bản giao bỏ scaling, tăng yêu cầu overlap lên 70% và có regression cho các trường hợp đó. Việc này chưa thay thế hiệu chuẩn genuine/impostor thật.

## Giao diện và tài liệu

Smoke Qt dùng platform Windows, theme thật và database tạm: dựng đủ 8 trang, thêm sinh viên → 6 lần thu fixture → lưu template → mở buổi → điểm danh → từ chối trùng → xem 3 ảnh chất lượng đúng pixel. Không gọi thu ELAN. Các bài bố cục kiểm tra 1024×768, 1280×720, 1366×768, 1600×900, 1920×1080 theo kích thước logic; không thay Windows display scaling.

Hướng dẫn Word/PDF đã cập nhật 6 mẫu. PDF có 5 trang, đã render và xem từng trang; không trang rỗng hoặc ký tự vượt mép kiểm tra. Thông tin nghiên cứu dài nằm trong file hướng dẫn, giao diện chỉ hiển thị bước hiện tại và kết quả cần thao tác.

## Phần cần đo bằng người tham gia

Chưa có phép đánh giá matcher v2/bộ 6 mẫu trên ảnh thu thật mới. Các lượt sử dụng phiên bản trước không đủ suy ra FRR/FAR cho bản mới. Cần đăng ký lại, thu probe đúng ngón và khác ngón mới theo [protocol thu thật](reports/HUMAN_SENSOR_TEST_PROTOCOL.md), ghi mọi NO_MATCH/lỗi thu và giữ ground truth độc lập với kết quả.

Không tuyên bố giảm FRR 30%, đạt độ chính xác thương mại hoặc có liveness. Các tham chiếu 80 × 80 vẫn chỉ chứa một phần nhỏ của vân; căn chỉnh không tạo lại thông tin chưa thu được. Q cao không chứng minh đúng người và Q v2 không phải NFIQ 2.

## Cơ sở API

Công thức correlation dựa trên [OpenCV Template Matching](https://docs.opencv.org/4.x/df/dfb/group__imgproc__object.html); NCC ở đây tự tính tổng/mean/variance theo giao của hai mask. Mã reject được đối chiếu [Microsoft WINBIO_CAPTURE_DATA](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/winbio_ioctl/ns-winbio_ioctl-_winbio_capture_data) và [WINBIO_REJECT_DETAIL](https://learn.microsoft.com/en-us/windows/win32/secbiomet/winbio-reject-detail-constants). Thu RAW/focus/quyền tuân theo [WinBioCaptureSample](https://learn.microsoft.com/en-us/windows/win32/api/winbio/nf-winbio-winbiocapturesample).

## Danh sách trường hợp đã chạy

Bảng lấy từ kết quả tự động. Các bài cũ về hai mẫu đặt target_samples=2 rõ ràng để tiếp tục kiểm tra tính tương thích; các bài GUI thông thường và bộ multiview kiểm tra mặc định 6. Sau lượt đầy đủ, nút thu mẫu được làm nổi bật theo bước hiện tại và thông báo lặp được rút gọn; **50/50 bài GUI** được chạy lại và PASS trong **41,091 giây** cho phần chỉnh này.

| Case | Kết quả | Giây |
|---|---|---:|
| test_cli_unicode.CLIUnicodeTests.test_pythonw_missing_standard_streams_do_not_break_startup | PASS | 0.011 |
| test_cli_unicode.CLIUnicodeTests.test_student_list_is_utf8_even_under_cp1252_pipes | PASS | 0.566 |
| test_cli_unicode.CLIUnicodeTests.test_test_double_streams_without_reconfigure_are_supported | PASS | 0.003 |
| test_core_regressions.CoreRegressionTests.test_cancel_during_capture_never_records_attendance | PASS | 0.400 |
| test_core_regressions.CoreRegressionTests.test_cancel_during_matching_never_records_attendance | PASS | 0.548 |
| test_core_regressions.CoreRegressionTests.test_cancelled_research_capture_is_logged_separately | PASS | 0.285 |
| test_core_regressions.CoreRegressionTests.test_capture_error_is_retained_and_final_draft_rejects_more_attempts | PASS | 0.160 |
| test_core_regressions.CoreRegressionTests.test_deletion_normalizes_id_and_reports_unknown_student | PASS | 0.226 |
| test_core_regressions.CoreRegressionTests.test_draft_created_before_evaluation_cannot_replace_reference | PASS | 0.581 |
| test_core_regressions.CoreRegressionTests.test_invalid_captures_consume_enrollment_retry_budget | PASS | 0.201 |
| test_core_regressions.CoreRegressionTests.test_invalid_template_archive_and_mask_are_rejected | PASS | 0.162 |
| test_core_regressions.CoreRegressionTests.test_missing_identifier_and_invalid_participant_phase_are_user_errors | PASS | 0.145 |
| test_core_regressions.CoreRegressionTests.test_precancelled_real_capture_does_not_start_a_process | PASS | 0.147 |
| test_core_regressions.CoreRegressionTests.test_research_trial_cannot_record_attendance | PASS | 0.245 |
| test_core_regressions.CoreRegressionTests.test_sensor_start_failure_is_classified_as_acquisition_error | PASS | 0.163 |
| test_core_regressions.CoreRegressionTests.test_settings_require_exactly_three_finite_thresholds | PASS | 0.169 |
| test_core_regressions.CoreRegressionTests.test_two_concurrent_verifications_record_only_once | PASS | 0.477 |
| test_experiment_regressions.ExperimentRegressions.test_calibration_rejects_nonfinite_scores_and_covers_negative_thresholds | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_cancellation_is_separate_and_does_not_fill_evaluation_slot | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_comparison_retains_config_identity | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_duplicate_trial_does_not_change_denominators | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_export_retains_bad_raw_record_but_excludes_it_from_metrics | PASS | 0.062 |
| test_experiment_regressions.ExperimentRegressions.test_missing_score_does_not_crash_or_count_as_decision | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_nonfinite_and_malformed_fields_are_excluded | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_pilot_classes_from_different_configs_cannot_form_a_curve | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_threshold_sweep_keeps_configuration_snapshots_separate | PASS | 0.000 |
| test_gui_workflows.GUIWorkflows.test_active_enrollment_blocks_template_deletion | PASS | 0.555 |
| test_gui_workflows.GUIWorkflows.test_cancel_after_capture_never_saves_template | PASS | 0.441 |
| test_gui_workflows.GUIWorkflows.test_claimed_identity_selection_is_synchronized_across_pages | PASS | 0.434 |
| test_gui_workflows.GUIWorkflows.test_fresh_profile_controls_and_cancelled_setup | PASS | 0.168 |
| test_gui_workflows.GUIWorkflows.test_full_non_default_journey_duplicate_closed_and_reopen | PASS | 2.520 |
| test_gui_workflows.GUIWorkflows.test_injected_different_identity_displays_no_match | PASS | 1.998 |
| test_gui_workflows.GUIWorkflows.test_new_student_gets_different_anonymous_participant | PASS | 1.638 |
| test_gui_workflows.GUIWorkflows.test_no_consent_creates_no_template_or_attendance | PASS | 0.467 |
| test_gui_workflows.GUIWorkflows.test_non_default_student_propagates_to_prebuilt_pages | PASS | 0.407 |
| test_gui_workflows.GUIWorkflows.test_raw_error_is_actionable_in_enrollment | PASS | 0.420 |
| test_gui_workflows.GUIWorkflows.test_real_product_has_no_synthetic_settings_or_mode_switch | PASS | 0.156 |
| test_gui_workflows.GUIWorkflows.test_setup_mismatch_short_cancel_confirmation_and_success | PASS | 0.283 |
| test_gui_workflows.GUIWorkflows.test_small_window_all_pages_reachable_by_scroll | PASS | 0.453 |
| test_gui_workflows.GUIWorkflows.test_translated_options_map_to_service_values | PASS | 0.185 |
| test_gui_workflows.GUIWorkflows.test_two_samples_controls_progress_and_success | PASS | 0.720 |
| test_gui_workflows.GUIWorkflows.test_wrong_existing_password_remains_locked | PASS | 0.449 |
| test_multiview_ui.MultiViewUI.test_cancel_after_fifth_capture_discards_draft_without_a_template | PASS | 1.316 |
| test_multiview_ui.MultiViewUI.test_default_six_capture_journey_shows_each_step_and_saves_only_at_six | PASS | 1.685 |
| test_multiview_ui.MultiViewUI.test_six_view_result_explains_when_only_one_reference_meets_threshold | PASS | 0.155 |
| test_partial_matching.AlignmentTests.test_different_textures_and_periodic_distractors_fail_all_default_levels | PASS | 0.588 |
| test_partial_matching.AlignmentTests.test_insufficient_overlap_never_yields_a_match | PASS | 0.059 |
| test_partial_matching.AlignmentTests.test_larger_rotations_recover_a_known_spatial_pattern | PASS | 0.208 |
| test_partial_matching.AlignmentTests.test_legacy_dispatch_uses_the_unchanged_algorithm | PASS | 0.037 |
| test_partial_matching.AlignmentTests.test_masked_ncc_maps_agree_with_independent_direct_sums | PASS | 0.001 |
| test_partial_matching.AlignmentTests.test_odd_pixel_and_larger_translation_are_recovered | PASS | 0.278 |
| test_partial_matching.AlignmentTests.test_six_float32_views_roundtrip_but_oversized_archives_fail | PASS | 0.032 |
| test_partial_matching.AlignmentTests.test_six_view_decision_requires_two_scores_not_the_single_best | PASS | 0.006 |
| test_partial_matching.CaptureFeedbackTests.test_empty_worker_failure_has_transport_details_instead_of_empty_error | PASS | 0.001 |
| test_partial_matching.CaptureFeedbackTests.test_prompt_is_a_separate_worker_argument_and_does_not_change_image_transport | PASS | 0.001 |
| test_partial_matching.CaptureFeedbackTests.test_reject_feedback_keeps_unknown_causes_explicit | PASS | 0.000 |
| test_partial_matching.MultiViewServiceTests.test_cancel_at_every_intermediate_stage_retains_old_template | PASS | 1.761 |
| test_partial_matching.MultiViewServiceTests.test_cancel_during_sixth_sample_protection_retains_old_template | PASS | 1.216 |
| test_partial_matching.MultiViewServiceTests.test_default_six_sample_enrollment_saves_only_after_the_last_capture | PASS | 1.083 |
| test_partial_matching.MultiViewServiceTests.test_different_artificial_pattern_cannot_contaminate_the_bank | PASS | 0.370 |
| test_partial_matching.MultiViewServiceTests.test_each_later_view_needs_anchor_and_another_view | PASS | 0.248 |
| test_partial_matching.MultiViewServiceTests.test_existing_v1_references_stay_usable_without_rewriting_any_blob | PASS | 0.282 |
| test_partial_matching.MultiViewServiceTests.test_invalid_capture_count_does_not_start_a_draft | PASS | 0.167 |
| test_partial_matching.MultiViewServiceTests.test_research_does_not_pool_two_view_and_six_view_protocols | PASS | 1.530 |
| test_partial_matching.MultiViewServiceTests.test_retry_budget_resets_for_each_accepted_sample | PASS | 1.156 |
| test_partial_matching.MultiViewServiceTests.test_six_view_attendance_and_negative_probe_use_real_computed_scores | PASS | 2.008 |
| test_partial_matching.MultiViewServiceTests.test_varied_acquisitions_enroll_then_recognize_a_new_displaced_probe | PASS | 2.150 |
| test_real_only.QtLayoutAccessibility.test_admin_relaunch_preserves_custom_profile_without_spawning_uac | PASS | 0.143 |
| test_real_only.QtLayoutAccessibility.test_all_pages_fit_target_logical_sizes_without_horizontal_scroll | PASS | 1.935 |
| test_real_only.QtLayoutAccessibility.test_reduce_motion_preference_disables_transition_animations | PASS | 0.425 |
| test_real_only.RealOnlyEntrypoint.test_diagnose_remains_read_only_json_without_constructing_window | PASS | 0.003 |
| test_real_only.RealOnlyEntrypoint.test_simulation_argument_is_rejected_before_window_or_hardware | PASS | 0.004 |
| test_sensor_readiness.CapturePromptProtocolTests.test_cancel_before_focus_does_not_call_capture | PASS | 0.000 |
| test_sensor_readiness.CapturePromptProtocolTests.test_capture_waits_for_worker_foreground_and_only_starts_once | PASS | 0.001 |
| test_sensor_readiness.CapturePromptProtocolTests.test_child_cancel_marker_sets_parent_cancel_event | PASS | 0.001 |
| test_sensor_readiness.CapturePromptProtocolTests.test_focus_check_requires_current_worker_process | PASS | 0.001 |
| test_sensor_readiness.CapturePromptProtocolTests.test_native_error_is_preserved | PASS | 0.001 |
| test_sensor_readiness.CapturePromptProtocolTests.test_pythonw_parent_can_receive_exact_binary_worker_output | PASS | 0.074 |
| test_sensor_readiness.CapturePromptProtocolTests.test_stdout_contamination_never_becomes_an_image | PASS | 0.001 |
| test_sensor_readiness.CaptureWindowCleanupTests.test_cancel_stops_progress_and_cancels_all_pending_callbacks | PASS | 0.029 |
| test_sensor_readiness.CaptureWindowCleanupTests.test_success_stops_progress_and_cancels_pending_focus_timer_before_destroy | PASS | 0.003 |
| test_sensor_readiness.ProcessTokenTests.test_failed_token_query_is_unknown_and_handle_still_closed | PASS | 0.001 |
| test_sensor_readiness.ProcessTokenTests.test_queries_actual_elevation_flag_and_closes_token | PASS | 0.002 |
| test_sensor_readiness.ReadinessTests.test_access_denied_and_unelevated_has_manual_action | PASS | 0.001 |
| test_sensor_readiness.ReadinessTests.test_access_denied_when_elevated_does_not_promise_elevation_fix | PASS | 0.000 |
| test_sensor_readiness.ReadinessTests.test_close_failure_not_reported_ready | PASS | 0.000 |
| test_sensor_readiness.ReadinessTests.test_empty_sensor_list_does_not_open_raw | PASS | 0.000 |
| test_sensor_readiness.ReadinessTests.test_enumeration_failure_frees_any_returned_buffer | PASS | 0.000 |
| test_sensor_readiness.ReadinessTests.test_raw_session_success_closes_without_claiming_capture_pass | PASS | 0.001 |
| test_sensor_readiness.ReadinessTests.test_unknown_token_state_is_not_reported_as_false | PASS | 0.001 |
| test_sensor_readiness.ReadinessTests.test_unsupported_raw_is_explained | PASS | 0.000 |
| test_sensor_readiness.ReadinessTests.test_wbf_missing_is_structured | PASS | 0.000 |
| test_service_acceptance.ServiceAcceptance.test_blank_attendance_session_cannot_silently_become_verification | PASS | 0.246 |
| test_service_acceptance.ServiceAcceptance.test_cancel_during_enrollment_comparison_creates_no_template | PASS | 0.284 |
| test_service_acceptance.ServiceAcceptance.test_cancel_during_enrollment_comparison_preserves_replaced_reference | PASS | 0.394 |
| test_service_acceptance.ServiceAcceptance.test_cancel_during_enrollment_protection_creates_no_template | PASS | 0.230 |
| test_service_acceptance.ServiceAcceptance.test_cancel_during_enrollment_protection_preserves_replaced_reference | PASS | 0.347 |
| test_service_acceptance.ServiceAcceptance.test_cancel_during_first_sample_analysis_or_extraction_keeps_no_sample | PASS | 0.196 |
| test_service_acceptance.ServiceAcceptance.test_concurrent_drafts_recheck_identity_at_atomic_save | PASS | 0.325 |
| test_service_acceptance.ServiceAcceptance.test_deleting_reference_during_capture_revokes_pending_attendance | PASS | 0.410 |
| test_service_acceptance.ServiceAcceptance.test_evaluation_reference_completeness_counts_pairs_and_two_fingers | PASS | 0.576 |
| test_service_acceptance.ServiceAcceptance.test_incomplete_research_details_do_not_capture_or_log_normal_verification | PASS | 0.310 |
| test_service_acceptance.ServiceAcceptance.test_invalid_reference_float_overflow_and_flat_arrays_are_rejected | PASS | 0.173 |
| test_service_acceptance.ServiceAcceptance.test_non_numeric_settings_are_friendly_validation_errors | PASS | 0.137 |
| test_service_acceptance.ServiceAcceptance.test_precancelled_enrollment_does_not_analyze | PASS | 0.162 |
| test_service_acceptance.ServiceAcceptance.test_profile_reopen_retains_enrollment_session_and_attendance | PASS | 0.498 |
| test_service_acceptance.ServiceAcceptance.test_replacing_reference_during_capture_rejects_stale_verification | PASS | 0.493 |
| test_service_acceptance.ServiceAcceptance.test_research_snapshot_keeps_actual_enrollment_policy_after_q_changes | PASS | 0.418 |
| test_service_acceptance.ServiceAcceptance.test_screening_and_baseline_reference_policy_mismatch_is_not_pooled | PASS | 0.631 |
| test_service_acceptance.ServiceAcceptance.test_two_methods_cannot_silently_represent_different_fingers_or_people | PASS | 0.325 |
| test_service_acceptance.ServiceAcceptance.test_vietnamese_roster_search_accepts_case_accents_and_plain_typing | PASS | 0.173 |
| test_system.SoftwareTests.test_admin_and_consent | PASS | 0.253 |
| test_system.SoftwareTests.test_baseline_skips_extra_q_filter | PASS | 0.269 |
| test_system.SoftwareTests.test_bir_parser_bounds_and_layout | PASS | 0.155 |
| test_system.SoftwareTests.test_blank_and_noise_quality_do_not_crash | PASS | 0.183 |
| test_system.SoftwareTests.test_calibration_uses_pilot_only | PASS | 0.137 |
| test_system.SoftwareTests.test_cancelled_sensor | PASS | 0.159 |
| test_system.SoftwareTests.test_capture_child_pipe_and_timeout | PASS | 0.370 |
| test_system.SoftwareTests.test_capture_failures_during_enrollment | PASS | 0.171 |
| test_system.SoftwareTests.test_constant_image_cannot_match | PASS | 0.144 |
| test_system.SoftwareTests.test_csv_export_and_formula_safety | PASS | 0.177 |
| test_system.SoftwareTests.test_database_unique_and_foreign_key_constraints | PASS | 0.152 |
| test_system.SoftwareTests.test_empty_metrics_are_not_zero_accuracy | PASS | 0.164 |
| test_system.SoftwareTests.test_end_to_end_attendance_and_duplicate | PASS | 0.373 |
| test_system.SoftwareTests.test_enrollment_requires_two_consistent_samples | PASS | 0.233 |
| test_system.SoftwareTests.test_evaluation_freezes_thresholds_and_templates | PASS | 0.355 |
| test_system.SoftwareTests.test_experiment_ground_truth_and_no_attendance | PASS | 0.474 |
| test_system.SoftwareTests.test_failed_replacement_retains_old_template | PASS | 0.280 |
| test_system.SoftwareTests.test_inconsistent_samples_and_cancel | PASS | 0.236 |
| test_system.SoftwareTests.test_matching_identity_shift_rotation_and_impostor | PASS | 0.404 |
| test_system.SoftwareTests.test_metric_denominators_exclude_acquisition_failure | PASS | 0.162 |
| test_system.SoftwareTests.test_missing_template | PASS | 0.137 |
| test_system.SoftwareTests.test_no_match_never_records_attendance | PASS | 0.443 |
| test_system.SoftwareTests.test_original_core_regression | PASS | 0.160 |
| test_system.SoftwareTests.test_partial_coverage_and_blur | PASS | 0.168 |
| test_system.SoftwareTests.test_plan_has_no_fabricated_results | PASS | 0.240 |
| test_system.SoftwareTests.test_quality_formula_and_old_equivalence | PASS | 0.172 |
| test_system.SoftwareTests.test_quality_invalid_shape_and_dtype | PASS | 0.238 |
| test_system.SoftwareTests.test_quality_retries_have_limit | PASS | 0.162 |
| test_system.SoftwareTests.test_qv2_parity_with_original_source | PASS | 0.183 |
| test_system.SoftwareTests.test_real_and_synthetic_db_cannot_mix | PASS | 0.150 |
| test_system.SoftwareTests.test_real_dpapi_roundtrip | PASS | 0.167 |
| test_system.SoftwareTests.test_sensor_failure_separate_from_nonmatch | PASS | 0.222 |
| test_system.SoftwareTests.test_session_closed_between_capture_and_write | PASS | 0.411 |
| test_system.SoftwareTests.test_students_crud_and_status | PASS | 0.264 |
| test_system.SoftwareTests.test_template_roundtrip | PASS | 0.231 |
| test_system.SoftwareTests.test_unknown_student_session_and_closed | PASS | 0.198 |
| test_system.SoftwareTests.test_unusable_capture_separate_from_nonmatch | PASS | 0.221 |
| test_ui_acceptance.UIAcceptance.test_automatic_selection_after_student_deletion_clears_old_result_and_consent | PASS | 2.166 |
| test_ui_acceptance.UIAcceptance.test_blocked_readiness_prevents_capture_without_touching_hardware | PASS | 0.213 |
| test_ui_acceptance.UIAcceptance.test_cancel_after_attendance_commit_displays_the_recorded_truth | PASS | 2.241 |
| test_ui_acceptance.UIAcceptance.test_cancel_after_enrollment_commit_does_not_hide_the_saved_template | PASS | 0.591 |
| test_ui_acceptance.UIAcceptance.test_cancel_after_first_enrollment_sample_discards_draft_and_disables_second | PASS | 0.482 |
| test_ui_acceptance.UIAcceptance.test_cancel_after_pilot_event_commit_displays_the_recorded_truth | PASS | 0.374 |
| test_ui_acceptance.UIAcceptance.test_cancel_after_research_trial_commit_keeps_recorded_match_decision | PASS | 2.455 |
| test_ui_acceptance.UIAcceptance.test_capture_lifecycle_cancel_stops_waiting_animation | PASS | 0.294 |
| test_ui_acceptance.UIAcceptance.test_changing_claimed_student_clears_old_success_and_consent | PASS | 2.423 |
| test_ui_acceptance.UIAcceptance.test_close_disposes_window_timers_and_animation | PASS | 0.218 |
| test_ui_acceptance.UIAcceptance.test_close_while_capture_active_waits_and_discards_late_image | PASS | 0.216 |
| test_ui_acceptance.UIAcceptance.test_enrollment_sample_one_requires_second_capture_without_premature_save | PASS | 0.462 |
| test_ui_acceptance.UIAcceptance.test_gui_enrollment_cancel_during_comparison_does_not_save_template | PASS | 0.621 |
| test_ui_acceptance.UIAcceptance.test_gui_sensor_cancellation_ends_enrollment_without_consuming_retry | PASS | 0.438 |
| test_ui_acceptance.UIAcceptance.test_known_unavailable_sensor_stays_blocked_after_page_and_attempt_reset | PASS | 1.936 |
| test_ui_acceptance.UIAcceptance.test_persistent_real_product_settings_survive_reopen | PASS | 0.579 |
| test_ui_acceptance.UIAcceptance.test_primary_navigation_opens_two_named_features | PASS | 0.248 |
| test_ui_acceptance.UIAcceptance.test_product_identifies_only_real_sensor_without_fake_ready | PASS | 0.140 |
| test_ui_acceptance.UIAcceptance.test_quality_capture_and_clear_never_create_attendance_or_templates | PASS | 0.278 |
| test_ui_acceptance.UIAcceptance.test_quality_summary_uses_measured_values_and_usability | PASS | 0.173 |
| test_ui_acceptance.UIAcceptance.test_readiness_failure_before_opening_quality_keeps_scan_blocked | PASS | 0.204 |
| test_ui_acceptance.UIAcceptance.test_readiness_retry_allows_new_capture_without_stale_error | PASS | 0.230 |
| test_ui_acceptance.UIAcceptance.test_selected_closed_session_stays_selected_when_opening_sessions | PASS | 2.020 |
| test_ui_acceptance.UIAcceptance.test_selected_template_and_open_session_enable_computed_verification | PASS | 2.348 |
| test_ui_acceptance.UIAcceptance.test_selected_unenrolled_student_stays_selected_when_opening_registration | PASS | 1.738 |
| test_ui_acceptance.UIAcceptance.test_waiting_capture_does_not_claim_an_image_or_completed_match | PASS | 0.303 |
| test_ui_preferences.SystemMotionPreferenceTests.test_disabled_windows_animations_default_to_reduced_motion | PASS | 0.000 |
| test_ui_preferences.SystemMotionPreferenceTests.test_enabled_windows_animations_do_not_force_reduced_motion | PASS | 0.000 |
| test_ui_preferences.SystemMotionPreferenceTests.test_unavailable_query_and_other_platform_fall_back_without_writes | PASS | 0.000 |
