use std::{
    collections::HashSet,
    path::{Path, PathBuf},
    process::Command,
};

use acier_contracts::{
    decode_progress, decode_response,
    geometry::{CorrectionPayload, PrivacySightlines, Verdict},
    json_values_equivalent,
    mechanics::View3D,
    primitives::Site,
    ContractError, DecodedResponse, Validate, KNOWN_OPERATIONS,
};
use serde_json::{json, Value};

fn repo_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .ancestors()
        .nth(2)
        .expect("crates/acier-contracts sits two levels under repo root")
        .to_path_buf()
}

fn python_executable(root: &Path) -> PathBuf {
    if let Some(explicit) = std::env::var_os("ACIER_CORTEN_BASE_PYTHON") {
        return PathBuf::from(explicit);
    }
    let venv = root.join(".venv/bin/python");
    if venv.is_file() {
        return venv;
    }
    PathBuf::from("python3")
}

#[test]
fn float_roundtrip_and_strict_equivalence_catch_one_ulp_and_null_vs_missing() {
    let raw = r#"{"operation":"bridge","parameters":{"start":[110.08264005969985,150.08977321903745],"end":[9.963793151101406,150.08977321903745],"width_mm":6.0}}"#;
    let parsed: Value = serde_json::from_str(raw).unwrap();
    let typed: CorrectionPayload = serde_json::from_value(parsed.clone()).unwrap();
    typed.validate().unwrap();
    let encoded = serde_json::to_value(&typed).unwrap();
    assert!(json_values_equivalent(&parsed, &encoded));

    // A true 1-ULP shift on the coordinate must be detected immediately.
    let one_ulp = f64::from_bits(110.08264005969985_f64.to_bits() + 1);
    let drifted = json!({
        "operation": "bridge",
        "parameters": {
            "start": [one_ulp, 150.08977321903745_f64],
            "end": [9.963793151101406_f64, 150.08977321903745_f64],
            "width_mm": 6.0
        }
    });
    assert!(!json_values_equivalent(&parsed, &drifted));

    // Missing key and explicit null are structurally distinct.
    assert!(!json_values_equivalent(&json!({"a": null}), &json!({})));
    assert!(json_values_equivalent(&json!({"w": 200}), &json!({"w": 200.0})));
}

#[test]
fn rejects_unknown_operation_and_domain_invariant_violations() {
    let err = decode_response("nonexistent_operation", json!({})).unwrap_err();
    assert!(matches!(err, ContractError::UnknownOperation(_)));

    // ground_stakes forbids horizontal_stiffeners
    let bad_site: Site = serde_json::from_value(json!({
        "schema_version": 1,
        "wind_pressure_kN_m2": 0.6,
        "cp_net": 1.3,
        "load_factor": 1.5,
        "supports": "ground_stakes",
        "brackets_per_edge": null,
        "embedment_mm": 250.0,
        "horizontal_stiffeners": {
            "count": 1,
            "profile": "Tube 40x40x3"
        },
        "deflection_ratio": 100.0,
        "source": ""
    }))
    .unwrap();
    assert!(bad_site.validate().is_err());

    // posts_with_brackets requires brackets_per_edge
    let bad_brackets: Site = serde_json::from_value(json!({
        "schema_version": 1,
        "wind_pressure_kN_m2": 0.6,
        "cp_net": 1.3,
        "load_factor": 1.5,
        "supports": "posts_with_brackets",
        "brackets_per_edge": null,
        "deflection_ratio": 100.0,
        "source": ""
    }))
    .unwrap();
    assert!(bad_brackets.validate().is_err());

    // Tube wall thickness too large (2 * 20 >= 40)
    let bad_tube: Site = serde_json::from_value(json!({
        "schema_version": 1,
        "wind_pressure_kN_m2": 0.6,
        "cp_net": 1.3,
        "load_factor": 1.5,
        "supports": "two_posts",
        "brackets_per_edge": null,
        "horizontal_stiffeners": {
            "count": 1,
            "profile": "Tube impossible",
            "section": { "shape": "tube", "depth_mm": 40.0, "breadth_mm": 40.0, "wall_mm": 20.0 }
        },
        "deflection_ratio": 100.0,
        "source": ""
    }))
    .unwrap();
    assert!(bad_tube.validate().is_err());

    // Verdict missing criteria fails canonical ordering check
    let bad_verdict: Verdict = serde_json::from_value(json!({
        "schema_version": 1,
        "status": "ok",
        "label": "OK",
        "source": "default",
        "criteria": []
    }))
    .unwrap();
    assert!(bad_verdict.validate().is_err());

    // Privacy fraction > 1.0 fails validation
    let privacy = |visible: f64, verdict: &str| -> PrivacySightlines {
        serde_json::from_value(json!({
            "schema_version": 2,
            "purpose": "geometric_privacy_sightlines",
            "measurement": {
                "current": true,
                "stale_reason": null,
                "verdict": verdict,
                "least_favourable": 0,
                "situations": [{
                    "name": "Rue",
                    "limit": null,
                    "verdict": verdict,
                    "margin_points": null,
                    "visible_fraction": visible,
                    "breakdown": {
                        "blocked_by_metal": 0.0,
                        "through_cutout": 1.0,
                        "through_gap": 0.0,
                        "around_frame": 0.0
                    },
                    "by_panel": []
                }],
                "metal_ratio": 0.5,
                "visible_fraction": visible,
                "occluded_fraction": 0.0,
                "scene": {
                    "panels": 1,
                    "panel_width_mm": 900.0,
                    "panel_height_mm": 1800.0,
                    "thickness_mm": 3.0,
                    "gap_mm": 30.0,
                    "post_width_mm": 0.0,
                    "ground_clearance_mm": 0.0,
                    "assembly_width_mm": 900.0,
                    "observer_distance_mm": 3000.0,
                    "observer_eye_mm": 1650.0,
                    "observer_x_mm": 450.0,
                    "target_distance_mm": 3000.0,
                    "target_width_mm": 900.0,
                    "target_bottom_mm": 800.0,
                    "target_top_mm": 1700.0,
                    "target_x_mm": 450.0
                }
            }
        }))
        .unwrap()
    };
    assert!(privacy(1.0, "undefined").validate().is_ok());
    let bad_privacy = privacy(1.2, "undefined");
    // A verdict without a limit to compare with is refused.
    assert!(privacy(1.0, "met").validate().is_err());
    assert!(bad_privacy.validate().is_err());
}

#[test]
fn preview_project_fixture_decodes_geometry_and_fea_result_views_losslessly() {
    let root = repo_root();
    let fixture_path = root.join("desktop/public/preview-project.json");
    let raw = std::fs::read_to_string(&fixture_path)
        .unwrap_or_else(|e| panic!("failed to read {}: {e}", fixture_path.display()));
    let fixture: Value = serde_json::from_str(&raw).unwrap();

    // Decode the embedded project snapshot (removing preview_3d which is fixture-only)
    let mut snapshot_value = fixture.clone();
    let views = snapshot_value
        .as_object_mut()
        .unwrap()
        .remove("preview_3d")
        .expect("preview-project.json has preview_3d");
    let decoded_snapshot = decode_response("open_project", snapshot_value.clone())
        .expect("preview-project snapshot must decode");
    assert!(matches!(decoded_snapshot, DecodedResponse::ProjectSnapshot(_)));
    let reencoded_snapshot = decoded_snapshot.to_value().unwrap();
    assert!(json_values_equivalent(&snapshot_value, &reencoded_snapshot));

    let mut saw_geometry = false;
    let mut saw_result = false;
    for (name, view_val) in views.as_object().unwrap() {
        let view: View3D = serde_json::from_value(view_val.clone())
            .unwrap_or_else(|e| panic!("preview_3d[{name}] failed to deserialize: {e}"));
        view.validate()
            .unwrap_or_else(|e| panic!("preview_3d[{name}] failed validation: {e}"));
        match view {
            View3D::Geometry(_) => saw_geometry = true,
            View3D::Result(_) => saw_result = true,
        }
        let roundtripped = serde_json::to_value(&view).unwrap();
        assert!(
            json_values_equivalent(view_val, &roundtripped),
            "preview_3d[{name}] lost information across roundtrip"
        );
    }
    assert!(saw_geometry && saw_result, "expected both geometry and result View3D fixtures");
}

#[test]
fn known_operations_match_python_dispatcher_inventory_and_decode_all_real_corpus_responses() {
    let root = repo_root();
    let python = python_executable(&root);

    // 1. Verify static dispatcher inventory matches KNOWN_OPERATIONS 1-for-1.
    let inv_output = Command::new(&python)
        .args(["-I", "desktop/scripts/worker-operation-inventory.py"])
        .current_dir(&root)
        .output()
        .expect("failed to execute worker-operation-inventory.py");
    assert!(
        inv_output.status.success(),
        "inventory script failed: {}",
        String::from_utf8_lossy(&inv_output.stderr)
    );
    let inventory: Value = serde_json::from_slice(&inv_output.stdout).unwrap();
    let mut py_ops: Vec<String> = inventory["operations"]
        .as_array()
        .unwrap()
        .iter()
        .map(|v| v.as_str().unwrap().to_owned())
        .collect();
    py_ops.sort();
    let rust_ops: Vec<String> = KNOWN_OPERATIONS.iter().map(|s| (*s).to_owned()).collect();
    assert_eq!(
        rust_ops, py_ops,
        "KNOWN_OPERATIONS in acier-contracts diverged from oxypanel.desktop_worker.dispatch"
    );

    // 2. Capture real responses across its operations from Python without starting solvers.
    let corpus_output = Command::new(&python)
        .arg("desktop/scripts/worker-contract-corpus.py")
        .env("PYTHONPATH", root.join("src"))
        .current_dir(&root)
        .output()
        .expect("failed to execute worker-contract-corpus.py");
    assert!(
        corpus_output.status.success(),
        "corpus script failed: {}",
        String::from_utf8_lossy(&corpus_output.stderr)
    );
    let corpus: Value = serde_json::from_slice(&corpus_output.stdout).unwrap();
    let records = corpus["records"].as_array().expect("corpus.records array");

    let mut seen_ops = HashSet::new();
    let mut strongly_typed_count = 0usize;
    let mut progress_count = 0usize;

    for (idx, record) in records.iter().enumerate() {
        let operation = record["request"]["operation"]
            .as_str()
            .unwrap_or_else(|| panic!("record #{idx} missing request.operation"));
        seen_ops.insert(operation.to_owned());

        let response = record["response"].clone();
        let decoded = decode_response(operation, response.clone())
            .unwrap_or_else(|e| panic!("record #{idx} ({operation}) failed contract decode: {e}"));
        if decoded.is_strongly_typed() {
            strongly_typed_count += 1;
        }
        let reencoded = decoded
            .to_value()
            .unwrap_or_else(|e| panic!("record #{idx} ({operation}) failed to re-serialize: {e}"));
        assert!(
            json_values_equivalent(&response, &reencoded),
            "record #{idx} ({operation}) changed across decode -> serialize roundtrip"
        );

        // Verify core operations are decoded into strongly-typed Rust structs, not Secondary.
        if matches!(
            operation,
            "new_project"
                | "open_project"
                | "configure"
                | "analyze"
                | "view_3d"
                | "stability_modes"
                | "stability_cycle"
                | "propose_correction"
                | "preview_correction"
                | "propose_junction_variants"
                | "reinsert_ai_retouch"
                | "repair_finding"
                | "search_reinforcements"
                | "measure_privacy"
                | "compare_mechanical_solutions"
                | "load_workshop_profile"
                | "save_workshop_profile"
                | "list_drafts"
                | "doctor"
                | "motif_catalog"
                | "check_generated_svg"
                | "export_panel_dxf"
                | "export_panel_svg"
                | "export_panel_step"
                | "propose_composition_variants"
                | "derive_composition_variant"
                | "save_composition_library_entry"
                | "list_composition_library"
                | "create_project_from_composition"
                | "prepare_ai_retouch_handoff"
                | "export_cutting_package"
        ) {
            assert!(
                decoded.is_strongly_typed(),
                "core operation '{operation}' must decode into a strongly-typed variant"
            );
        }

        for event in record["progress"].as_array().unwrap() {
            let progress = decode_progress(event.clone())
                .unwrap_or_else(|e| panic!("record #{idx} ({operation}) progress failed: {e}"));
            let roundtripped = serde_json::to_value(&progress).unwrap();
            assert!(
                json_values_equivalent(event, &roundtripped),
                "record #{idx} ({operation}) progress event drifted on roundtrip"
            );
            progress_count += 1;
        }
    }

    assert_eq!(seen_ops.len(), 136, "expected 136 unique operations in corpus");
    assert!(
        strongly_typed_count >= 90,
        "expected >= 90 strongly typed records out of {}, got {strongly_typed_count}",
        records.len()
    );
    assert!(progress_count > 0, "expected real progress events in corpus");
}
