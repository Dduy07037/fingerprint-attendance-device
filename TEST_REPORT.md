# Kiểm thử — Fingerprint Attendance Device with Image Quality Analysis

Bản chốt redesign ngày 06/12/2026 (Asia/Saigon): **152/152 PASS trong 53.244 giây**, không FAIL/ERROR/SKIP. Đây là lần chạy sau khi GUI, capture worker, design tokens và các bản sửa tính nhất quán trạng thái đã chốt. Kết quả máy đọc: audit/test_results.json; transcript: audit/test_run.txt.

## Chạy lại và ranh giới bằng chứng

Từ D:\biometric chạy `.venv\Scripts\python.exe tools\run_tests.py`, sau đó `.venv\Scripts\python.exe tools\gui_smoke.py`. Syntax/import được kiểm tra bằng `.venv\Scripts\python.exe -m compileall -q final_project`.

Sản phẩm dùng **PySide6 6.12.1 / Qt**, nguồn ELAN thật; không còn lựa chọn mô phỏng, seed hoặc đổi nguồn trong UI/CLI. Parser từ chối `--simulation`. Các pixel SYNTHETIC, SyntheticSensor và DB tạm trong tests chỉ là fixture lập trình, không phải tính năng cho người dùng và không phải dữ liệu thực nghiệm. Những test dùng mode SIMULATION bảo vệ kho fixture riêng; test CLI/DPAPI dùng mode REAL với byte giả và sensor inject khi cần. Không mở profile sản xuất để ghi test.

Các cửa sổ test Qt dùng platform **windows** trên Windows, cùng apply_theme như entrypoint thật; tiêu đề là “KIỂM THỬ TỰ ĐỘNG — dữ liệu tổng hợp”. Các hộp thoại/password/API được mock có kiểm soát hoặc điền vào QLineEdit của dialog test; không tuyên bố đã gõ thủ công mọi dialog. Fixture cấm gọi thư viện WBF. Qt tests thay cho 35 bài frontend Tk trước đây; backend/công thức/schema/định dạng mẫu vẫn được regression.

| Suite | Case | Phạm vi |
|---|---|---|
| test_cli_unicode | 3 | CLI real-only: UTF-8 qua pipe cp1252 với tên Việt, pythonw thiếu streams, stream test không có reconfigure. DB REAL tạm và byte DPAPI giả; sensor được inject, không WBF. |
| test_core_regressions | 14 | Hủy capture/matching, cấu hình hữu hạn, retry, template sai, concurrency, khóa evaluation và không lẫn research với attendance. |
| test_experiment_regressions | 9 | Mẫu số, dữ liệu sai/trùng, config tách biệt, calibration pilot và cancellation không lấp slot evaluation. |
| test_gui_workflows | 16 | 16 hành trình Qt thay 16 hành trình Tk: mật khẩu/consent, CRUD/ID ngoài mặc định, hai mẫu/retry/rollback, session, duplicate, non-match, lỗi RAW và không có SIM UI. |
| test_real_only | 5 | Từ chối --simulation trước DB/UI/WBF; diagnose chỉ JSON; 5 kích thước logic, Reduce Motion cho cả button tạo sau và giữ profile khi relaunch UAC (Popen mock). |
| test_sensor_readiness | 20 | Token/quyền/readiness, focus trước capture, BIR/6400 bytes, timeout/cancel/cleanup, Pythonw transport; Win32/WBF boundary được mock. |
| test_service_acceptance | 19 | DB lưu lại, search Việt, reference thay đổi, identity/policy, 24 ngón/48 references và hủy enrollment sau analyze/extract/compare/protect giữ mẫu cũ. |
| test_system | 37 | 37 regression gốc: Q/parity, matcher, enrollment, SQLite, CSV, DPAPI byte giả, study metrics và Attendance Core RAM cũ. |
| test_ui_acceptance | 26 | 26 acceptance Qt: ảnh kỹ thuật giữ đúng pixel, trạng thái/readiness, consent, close/worker/timer, late cancel trước/sau commit, pilot/research truth, selection và preferences. |
| test_ui_preferences | 3 | 3 Win32 API giả kiểm tra mặc định Reduce Motion của Windows, lỗi query và nền tảng khác; không thay setting hệ thống. |

## Smoke Qt và đóng ứng dụng

Smoke script đã dựng đủ tám trang: Trang chủ, Sinh viên, Đăng ký, Điểm danh, Buổi, Chất lượng ảnh, Thực nghiệm và Cài đặt. Hành trình trên DB TemporaryDirectory: thêm sinh viên → hai mẫu → template → tạo/mở buổi → tính matcher và ghi attendance → từ chối trùng → phân tích và xem ba ảnh. Kiểm tra ảnh gốc đúng pixel fixture, không chỉ xem widget xuất hiện. Audit/gui_smoke.json ghi rõ framework Qt, physical_capture_called=False và “Injected SYNTHETIC software fixture only; not ELAN hardware evidence”.

Có test giữ worker đang chờ rồi đóng cửa sổ: cancel được gửi, UI chờ worker, không gọi display callback với ảnh tới muộn và không ghi dữ liệu của quality capture. Timers/page/scanner animations dừng khi đóng; Reduce Motion tắt cả transition và hover của button được tạo ở trang mở sau. Preference đã lưu được ưu tiên hơn mặc định OS.

## Các lỗi thực tế đã phát hiện và sửa trong redesign

- Enrollment bị mất chi tiết HRESULT khi biến SensorError thành retry: hiện giữ lỗi thực trong kết quả/scanner; 0x80070005 không bị đổi thành success.
- Sau khi DB đã commit nhưng Event hủy tới trước callback Qt, UI từng có thể hiện Cancelled sai sự thật. Hiện attendance/template/pilot/research đã lưu hiển thị đúng kết quả đã commit. Có test MATCH và NO_MATCH nghiên cứu; không tạo attendance từ trial.
- Hủy trước commit không ghi template/attendance. Hủy sau mẫu enrollment thứ nhất kết thúc draft, xóa mẫu RAM và không mở Thu mẫu 2. SensorError do cancel không trừ retry.
- Khi sinh viên được chọn bị xóa ở cửa sổ khác, refresh tự chọn ID còn lại phải xóa consent và kết quả cũ; có regression.
- Cảm biến chưa kiểm tra/đã bị chặn không hiện Ready giả. Chuyển trang/reset lượt/start enrollment giữ UNAVAILABLE và khóa nút capture phù hợp.
- SAMPLE_1_ACCEPTED là IDLE để chờ mẫu 2; ảnh bị từ chối còn lượt là RETRY; hết retry là FAILED; template cũ được giữ nguyên khi replacement thất bại.
- Settings bị ép rộng thêm 30px ở cửa sổ 1024 do QLabel chứa đường dẫn DB dài không có điểm ngắt: thay bằng QLineEdit read-only có tooltip, chọn/copy đúng đường dẫn. Hành trình nhỏ không còn horizontal workspace scroll.
- Relaunch nâng quyền từng có thể mất `--data-dir`: hiện chuyển đúng `-DataDir` cho launcher. Regression mock Popen, không mở UAC trong test.

## Kiểm tra giao diện trực tiếp, không phải fixture giả phần cứng

Đã mở sản phẩm Qt thật và quan sát Trang chủ, Điều hướng Chất lượng ảnh và Cài đặt trên Windows. Các vùng dữ liệu chưa thu vẫn rỗng, nguồn thật được ghi ELAN; không dùng ảnh tổng hợp để điền kết quả trong sản phẩm. Kiểm tra này khác với unit/widget fixtures ở trên.

Popup capture tối mới được mở bằng script kiểm tra trực tiếp với preview=True và callback SYNTHETIC chờ 90 giây, **không gọi WBF**. Cửa sổ hiển thị rõ “KIỂM THỬ … KHÔNG ĐỌC ELAN”. Qua computer use đã nhấn Hủy và xác nhận cửa sổ biến mất. Script gọi trực tiếp không bắt CapturePromptCancelled nên thoát mã 1 như dự kiến; đây là exception hủy của kiểm tra thủ công, không phải một case FAIL trong suite 152 bài. Các ca cancel/cleanup tự động riêng đều PASS. Không chấp nhận UAC và không đặt ngón/capture thật trong phiên này.

Các lượt nhập DEMO001/BUOI_DEMO, SV777/BUOI777 và chạy START_SIMULATION.bat với Q=85.6 thuộc bản Tk/mô phỏng trước redesign; là lịch sử, không dùng để chứng minh UI real-only hiện tại hoặc độ chính xác ELAN.

## Hardware, nghiên cứu và hiệu năng còn giới hạn

Chẩn đoán đã lưu tại audit/sensor_diagnostic.json: ELAN eFSA80SA, unit 3 tại thời điểm đo, is_elevated=False, RAW open 0x80070005, capture_checked=False và ready_for_capture=False. Unit có thể thay đổi nên không hard-code. Native focus window và UAC launcher không tự chứng minh đã thu được pixel thật hoặc đã được cấp RAW. Agent chưa chấp nhận UAC. Dùng cùng tài khoản Windows khi người dùng tự launch được phép; không đổi Hello/driver/security.

Chưa có capture/enrollment/verification ELAN mới, calibration nhiều người, liveness, FAR/FRR người thật hay bằng chứng giảm FRR 30%. Q không phải xác suất đúng người, NCC chưa được xác thực trên nhiều người và Q v2 không phải NFIQ 2. CSV lịch sử chỉ có chín quality development captures và một pilot riêng, không có matching outcomes.

Qt layout tests chạy năm kích thước logic 1024×768, 1280×720, 1366×768, 1600×900 và 1920×1080 bằng platform Windows. Chúng không phải bằng chứng đã đổi Windows display scaling lần lượt 100/125/150%. Chưa đo 60 FPS, CPU/GPU/idle benchmark đầy đủ; không tự tuyên bố đạt các mức đó hoặc tự chấm 90/100. Native screenshots và các tiêu chí visual do kiểm tra riêng ghi lại.

## Lịch sử kiểm thử

Các mốc 37/76/106/126/137 là trước/bước giữa thay đổi. Trong redesign, lượt 143 bài từng bắt đúng lỗi horizontal overflow 30px ở Settings; đây là lỗi đã sửa, không bị bỏ assertion để làm PASS. Các lượt 149/152 trong khi source còn thay đổi là trung gian. Bản kết luận hiện hành chỉ dùng lượt 152 sau chốt source, 53.244 giây.

## Danh sách case hiện hành

Tên, trạng thái và thời gian dưới đây lấy trực tiếp từ JSON của lần chạy chốt, làm tròn 3 chữ số thập phân.

### test_cli_unicode — 3 case

| Exact case ID | Status | Seconds |
|---|---|---|
| test_cli_unicode.CLIUnicodeTests.test_pythonw_missing_standard_streams_do_not_break_startup | PASS | 0.015 |
| test_cli_unicode.CLIUnicodeTests.test_student_list_is_utf8_even_under_cp1252_pipes | PASS | 0.802 |
| test_cli_unicode.CLIUnicodeTests.test_test_double_streams_without_reconfigure_are_supported | PASS | 0.004 |

### test_core_regressions — 14 case

| Exact case ID | Status | Seconds |
|---|---|---|
| test_core_regressions.CoreRegressionTests.test_cancel_during_capture_never_records_attendance | PASS | 0.405 |
| test_core_regressions.CoreRegressionTests.test_cancel_during_matching_never_records_attendance | PASS | 0.378 |
| test_core_regressions.CoreRegressionTests.test_cancelled_research_capture_is_logged_separately | PASS | 0.300 |
| test_core_regressions.CoreRegressionTests.test_capture_error_is_retained_and_final_draft_rejects_more_attempts | PASS | 0.253 |
| test_core_regressions.CoreRegressionTests.test_deletion_normalizes_id_and_reports_unknown_student | PASS | 0.298 |
| test_core_regressions.CoreRegressionTests.test_draft_created_before_evaluation_cannot_replace_reference | PASS | 0.502 |
| test_core_regressions.CoreRegressionTests.test_invalid_captures_consume_enrollment_retry_budget | PASS | 0.279 |
| test_core_regressions.CoreRegressionTests.test_invalid_template_archive_and_mask_are_rejected | PASS | 0.229 |
| test_core_regressions.CoreRegressionTests.test_missing_identifier_and_invalid_participant_phase_are_user_errors | PASS | 0.216 |
| test_core_regressions.CoreRegressionTests.test_precancelled_real_capture_does_not_start_a_process | PASS | 0.239 |
| test_core_regressions.CoreRegressionTests.test_research_trial_cannot_record_attendance | PASS | 0.297 |
| test_core_regressions.CoreRegressionTests.test_sensor_start_failure_is_classified_as_acquisition_error | PASS | 0.222 |
| test_core_regressions.CoreRegressionTests.test_settings_require_exactly_three_finite_thresholds | PASS | 0.230 |
| test_core_regressions.CoreRegressionTests.test_two_concurrent_verifications_record_only_once | PASS | 0.632 |

### test_experiment_regressions — 9 case

| Exact case ID | Status | Seconds |
|---|---|---|
| test_experiment_regressions.ExperimentRegressions.test_calibration_rejects_nonfinite_scores_and_covers_negative_thresholds | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_cancellation_is_separate_and_does_not_fill_evaluation_slot | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_comparison_retains_config_identity | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_duplicate_trial_does_not_change_denominators | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_export_retains_bad_raw_record_but_excludes_it_from_metrics | PASS | 0.101 |
| test_experiment_regressions.ExperimentRegressions.test_missing_score_does_not_crash_or_count_as_decision | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_nonfinite_and_malformed_fields_are_excluded | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_pilot_classes_from_different_configs_cannot_form_a_curve | PASS | 0.000 |
| test_experiment_regressions.ExperimentRegressions.test_threshold_sweep_keeps_configuration_snapshots_separate | PASS | 0.001 |

### test_gui_workflows — 16 case

| Exact case ID | Status | Seconds |
|---|---|---|
| test_gui_workflows.GUIWorkflows.test_active_enrollment_blocks_template_deletion | PASS | 0.735 |
| test_gui_workflows.GUIWorkflows.test_cancel_after_capture_never_saves_template | PASS | 0.561 |
| test_gui_workflows.GUIWorkflows.test_claimed_identity_selection_is_synchronized_across_pages | PASS | 0.548 |
| test_gui_workflows.GUIWorkflows.test_fresh_profile_controls_and_cancelled_setup | PASS | 0.233 |
| test_gui_workflows.GUIWorkflows.test_full_non_default_journey_duplicate_closed_and_reopen | PASS | 1.569 |
| test_gui_workflows.GUIWorkflows.test_injected_different_identity_displays_no_match | PASS | 1.285 |
| test_gui_workflows.GUIWorkflows.test_new_student_gets_different_anonymous_participant | PASS | 1.143 |
| test_gui_workflows.GUIWorkflows.test_no_consent_creates_no_template_or_attendance | PASS | 0.629 |
| test_gui_workflows.GUIWorkflows.test_non_default_student_propagates_to_prebuilt_pages | PASS | 0.591 |
| test_gui_workflows.GUIWorkflows.test_raw_error_is_actionable_in_enrollment | PASS | 0.622 |
| test_gui_workflows.GUIWorkflows.test_real_product_has_no_synthetic_settings_or_mode_switch | PASS | 0.251 |
| test_gui_workflows.GUIWorkflows.test_setup_mismatch_short_cancel_confirmation_and_success | PASS | 0.450 |
| test_gui_workflows.GUIWorkflows.test_small_window_all_pages_reachable_by_scroll | PASS | 0.486 |
| test_gui_workflows.GUIWorkflows.test_translated_options_map_to_service_values | PASS | 0.267 |
| test_gui_workflows.GUIWorkflows.test_two_samples_controls_progress_and_success | PASS | 1.249 |
| test_gui_workflows.GUIWorkflows.test_wrong_existing_password_remains_locked | PASS | 0.594 |

### test_real_only — 5 case

| Exact case ID | Status | Seconds |
|---|---|---|
| test_real_only.QtLayoutAccessibility.test_admin_relaunch_preserves_custom_profile_without_spawning_uac | PASS | 0.197 |
| test_real_only.QtLayoutAccessibility.test_all_pages_fit_target_logical_sizes_without_horizontal_scroll | PASS | 2.430 |
| test_real_only.QtLayoutAccessibility.test_reduce_motion_preference_disables_transition_animations | PASS | 0.437 |
| test_real_only.RealOnlyEntrypoint.test_diagnose_remains_read_only_json_without_constructing_window | PASS | 0.010 |
| test_real_only.RealOnlyEntrypoint.test_simulation_argument_is_rejected_before_window_or_hardware | PASS | 0.011 |

### test_sensor_readiness — 20 case

| Exact case ID | Status | Seconds |
|---|---|---|
| test_sensor_readiness.CapturePromptProtocolTests.test_cancel_before_focus_does_not_call_capture | PASS | 0.000 |
| test_sensor_readiness.CapturePromptProtocolTests.test_capture_waits_for_worker_foreground_and_only_starts_once | PASS | 0.001 |
| test_sensor_readiness.CapturePromptProtocolTests.test_child_cancel_marker_sets_parent_cancel_event | PASS | 0.001 |
| test_sensor_readiness.CapturePromptProtocolTests.test_focus_check_requires_current_worker_process | PASS | 0.001 |
| test_sensor_readiness.CapturePromptProtocolTests.test_native_error_is_preserved | PASS | 0.001 |
| test_sensor_readiness.CapturePromptProtocolTests.test_pythonw_parent_can_receive_exact_binary_worker_output | PASS | 0.092 |
| test_sensor_readiness.CapturePromptProtocolTests.test_stdout_contamination_never_becomes_an_image | PASS | 0.001 |
| test_sensor_readiness.CaptureWindowCleanupTests.test_cancel_stops_progress_and_cancels_all_pending_callbacks | PASS | 0.031 |
| test_sensor_readiness.CaptureWindowCleanupTests.test_success_stops_progress_and_cancels_pending_focus_timer_before_destroy | PASS | 0.005 |
| test_sensor_readiness.ProcessTokenTests.test_failed_token_query_is_unknown_and_handle_still_closed | PASS | 0.001 |
| test_sensor_readiness.ProcessTokenTests.test_queries_actual_elevation_flag_and_closes_token | PASS | 0.001 |
| test_sensor_readiness.ReadinessTests.test_access_denied_and_unelevated_has_manual_action | PASS | 0.001 |
| test_sensor_readiness.ReadinessTests.test_access_denied_when_elevated_does_not_promise_elevation_fix | PASS | 0.001 |
| test_sensor_readiness.ReadinessTests.test_close_failure_not_reported_ready | PASS | 0.001 |
| test_sensor_readiness.ReadinessTests.test_empty_sensor_list_does_not_open_raw | PASS | 0.000 |
| test_sensor_readiness.ReadinessTests.test_enumeration_failure_frees_any_returned_buffer | PASS | 0.001 |
| test_sensor_readiness.ReadinessTests.test_raw_session_success_closes_without_claiming_capture_pass | PASS | 0.001 |
| test_sensor_readiness.ReadinessTests.test_unknown_token_state_is_not_reported_as_false | PASS | 0.001 |
| test_sensor_readiness.ReadinessTests.test_unsupported_raw_is_explained | PASS | 0.001 |
| test_sensor_readiness.ReadinessTests.test_wbf_missing_is_structured | PASS | 0.000 |

### test_service_acceptance — 19 case

| Exact case ID | Status | Seconds |
|---|---|---|
| test_service_acceptance.ServiceAcceptance.test_blank_attendance_session_cannot_silently_become_verification | PASS | 0.282 |
| test_service_acceptance.ServiceAcceptance.test_cancel_during_enrollment_comparison_creates_no_template | PASS | 0.284 |
| test_service_acceptance.ServiceAcceptance.test_cancel_during_enrollment_comparison_preserves_replaced_reference | PASS | 0.425 |
| test_service_acceptance.ServiceAcceptance.test_cancel_during_enrollment_protection_creates_no_template | PASS | 0.260 |
| test_service_acceptance.ServiceAcceptance.test_cancel_during_enrollment_protection_preserves_replaced_reference | PASS | 0.387 |
| test_service_acceptance.ServiceAcceptance.test_cancel_during_first_sample_analysis_or_extraction_keeps_no_sample | PASS | 0.272 |
| test_service_acceptance.ServiceAcceptance.test_concurrent_drafts_recheck_identity_at_atomic_save | PASS | 0.344 |
| test_service_acceptance.ServiceAcceptance.test_deleting_reference_during_capture_revokes_pending_attendance | PASS | 0.367 |
| test_service_acceptance.ServiceAcceptance.test_evaluation_reference_completeness_counts_pairs_and_two_fingers | PASS | 0.527 |
| test_service_acceptance.ServiceAcceptance.test_incomplete_research_details_do_not_capture_or_log_normal_verification | PASS | 0.275 |
| test_service_acceptance.ServiceAcceptance.test_invalid_reference_float_overflow_and_flat_arrays_are_rejected | PASS | 0.228 |
| test_service_acceptance.ServiceAcceptance.test_non_numeric_settings_are_friendly_validation_errors | PASS | 0.223 |
| test_service_acceptance.ServiceAcceptance.test_precancelled_enrollment_does_not_analyze | PASS | 0.251 |
| test_service_acceptance.ServiceAcceptance.test_profile_reopen_retains_enrollment_session_and_attendance | PASS | 0.535 |
| test_service_acceptance.ServiceAcceptance.test_replacing_reference_during_capture_rejects_stale_verification | PASS | 0.435 |
| test_service_acceptance.ServiceAcceptance.test_research_snapshot_keeps_actual_enrollment_policy_after_q_changes | PASS | 0.386 |
| test_service_acceptance.ServiceAcceptance.test_screening_and_baseline_reference_policy_mismatch_is_not_pooled | PASS | 0.495 |
| test_service_acceptance.ServiceAcceptance.test_two_methods_cannot_silently_represent_different_fingers_or_people | PASS | 0.344 |
| test_service_acceptance.ServiceAcceptance.test_vietnamese_roster_search_accepts_case_accents_and_plain_typing | PASS | 0.217 |

### test_system — 37 case

| Exact case ID | Status | Seconds |
|---|---|---|
| test_system.SoftwareTests.test_admin_and_consent | PASS | 0.360 |
| test_system.SoftwareTests.test_baseline_skips_extra_q_filter | PASS | 0.331 |
| test_system.SoftwareTests.test_bir_parser_bounds_and_layout | PASS | 0.188 |
| test_system.SoftwareTests.test_blank_and_noise_quality_do_not_crash | PASS | 0.224 |
| test_system.SoftwareTests.test_calibration_uses_pilot_only | PASS | 0.215 |
| test_system.SoftwareTests.test_cancelled_sensor | PASS | 0.240 |
| test_system.SoftwareTests.test_capture_child_pipe_and_timeout | PASS | 0.500 |
| test_system.SoftwareTests.test_capture_failures_during_enrollment | PASS | 0.272 |
| test_system.SoftwareTests.test_constant_image_cannot_match | PASS | 0.233 |
| test_system.SoftwareTests.test_csv_export_and_formula_safety | PASS | 0.265 |
| test_system.SoftwareTests.test_database_unique_and_foreign_key_constraints | PASS | 0.255 |
| test_system.SoftwareTests.test_empty_metrics_are_not_zero_accuracy | PASS | 0.240 |
| test_system.SoftwareTests.test_end_to_end_attendance_and_duplicate | PASS | 0.380 |
| test_system.SoftwareTests.test_enrollment_requires_two_consistent_samples | PASS | 0.298 |
| test_system.SoftwareTests.test_evaluation_freezes_thresholds_and_templates | PASS | 0.396 |
| test_system.SoftwareTests.test_experiment_ground_truth_and_no_attendance | PASS | 0.456 |
| test_system.SoftwareTests.test_failed_replacement_retains_old_template | PASS | 0.333 |
| test_system.SoftwareTests.test_inconsistent_samples_and_cancel | PASS | 0.333 |
| test_system.SoftwareTests.test_matching_identity_shift_rotation_and_impostor | PASS | 0.321 |
| test_system.SoftwareTests.test_metric_denominators_exclude_acquisition_failure | PASS | 0.219 |
| test_system.SoftwareTests.test_missing_template | PASS | 0.236 |
| test_system.SoftwareTests.test_no_match_never_records_attendance | PASS | 0.377 |
| test_system.SoftwareTests.test_original_core_regression | PASS | 0.235 |
| test_system.SoftwareTests.test_partial_coverage_and_blur | PASS | 0.233 |
| test_system.SoftwareTests.test_plan_has_no_fabricated_results | PASS | 0.269 |
| test_system.SoftwareTests.test_quality_formula_and_old_equivalence | PASS | 0.242 |
| test_system.SoftwareTests.test_quality_invalid_shape_and_dtype | PASS | 0.220 |
| test_system.SoftwareTests.test_quality_retries_have_limit | PASS | 0.271 |
| test_system.SoftwareTests.test_qv2_parity_with_original_source | PASS | 0.243 |
| test_system.SoftwareTests.test_real_and_synthetic_db_cannot_mix | PASS | 0.233 |
| test_system.SoftwareTests.test_real_dpapi_roundtrip | PASS | 0.221 |
| test_system.SoftwareTests.test_sensor_failure_separate_from_nonmatch | PASS | 0.307 |
| test_system.SoftwareTests.test_session_closed_between_capture_and_write | PASS | 0.374 |
| test_system.SoftwareTests.test_students_crud_and_status | PASS | 0.329 |
| test_system.SoftwareTests.test_template_roundtrip | PASS | 0.254 |
| test_system.SoftwareTests.test_unknown_student_session_and_closed | PASS | 0.257 |
| test_system.SoftwareTests.test_unusable_capture_separate_from_nonmatch | PASS | 0.300 |

### test_ui_acceptance — 26 case

| Exact case ID | Status | Seconds |
|---|---|---|
| test_ui_acceptance.UIAcceptance.test_automatic_selection_after_student_deletion_clears_old_result_and_consent | PASS | 1.105 |
| test_ui_acceptance.UIAcceptance.test_blocked_readiness_prevents_capture_without_touching_hardware | PASS | 0.259 |
| test_ui_acceptance.UIAcceptance.test_cancel_after_attendance_commit_displays_the_recorded_truth | PASS | 1.149 |
| test_ui_acceptance.UIAcceptance.test_cancel_after_enrollment_commit_does_not_hide_the_saved_template | PASS | 0.718 |
| test_ui_acceptance.UIAcceptance.test_cancel_after_first_enrollment_sample_discards_draft_and_disables_second | PASS | 0.572 |
| test_ui_acceptance.UIAcceptance.test_cancel_after_pilot_event_commit_displays_the_recorded_truth | PASS | 0.520 |
| test_ui_acceptance.UIAcceptance.test_cancel_after_research_trial_commit_keeps_recorded_match_decision | PASS | 1.029 |
| test_ui_acceptance.UIAcceptance.test_capture_lifecycle_cancel_stops_waiting_animation | PASS | 0.344 |
| test_ui_acceptance.UIAcceptance.test_changing_claimed_student_clears_old_success_and_consent | PASS | 1.183 |
| test_ui_acceptance.UIAcceptance.test_close_disposes_window_timers_and_animation | PASS | 0.296 |
| test_ui_acceptance.UIAcceptance.test_close_while_capture_active_waits_and_discards_late_image | PASS | 0.294 |
| test_ui_acceptance.UIAcceptance.test_enrollment_sample_one_requires_second_capture_without_premature_save | PASS | 0.626 |
| test_ui_acceptance.UIAcceptance.test_gui_enrollment_cancel_during_comparison_does_not_save_template | PASS | 0.704 |
| test_ui_acceptance.UIAcceptance.test_gui_sensor_cancellation_ends_enrollment_without_consuming_retry | PASS | 0.592 |
| test_ui_acceptance.UIAcceptance.test_known_unavailable_sensor_stays_blocked_after_page_and_attempt_reset | PASS | 0.988 |
| test_ui_acceptance.UIAcceptance.test_persistent_real_product_settings_survive_reopen | PASS | 0.733 |
| test_ui_acceptance.UIAcceptance.test_primary_navigation_opens_two_named_features | PASS | 0.343 |
| test_ui_acceptance.UIAcceptance.test_product_identifies_only_real_sensor_without_fake_ready | PASS | 0.214 |
| test_ui_acceptance.UIAcceptance.test_quality_capture_and_clear_never_create_attendance_or_templates | PASS | 0.393 |
| test_ui_acceptance.UIAcceptance.test_quality_summary_uses_measured_values_and_usability | PASS | 0.216 |
| test_ui_acceptance.UIAcceptance.test_readiness_failure_before_opening_quality_keeps_scan_blocked | PASS | 0.236 |
| test_ui_acceptance.UIAcceptance.test_readiness_retry_allows_new_capture_without_stale_error | PASS | 0.310 |
| test_ui_acceptance.UIAcceptance.test_selected_closed_session_stays_selected_when_opening_sessions | PASS | 0.927 |
| test_ui_acceptance.UIAcceptance.test_selected_template_and_open_session_enable_computed_verification | PASS | 1.155 |
| test_ui_acceptance.UIAcceptance.test_selected_unenrolled_student_stays_selected_when_opening_registration | PASS | 0.888 |
| test_ui_acceptance.UIAcceptance.test_waiting_capture_does_not_claim_an_image_or_completed_match | PASS | 0.325 |

### test_ui_preferences — 3 case

| Exact case ID | Status | Seconds |
|---|---|---|
| test_ui_preferences.SystemMotionPreferenceTests.test_disabled_windows_animations_default_to_reduced_motion | PASS | 0.001 |
| test_ui_preferences.SystemMotionPreferenceTests.test_enabled_windows_animations_do_not_force_reduced_motion | PASS | 0.000 |
| test_ui_preferences.SystemMotionPreferenceTests.test_unavailable_query_and_other_platform_fall_back_without_writes | PASS | 0.001 |
