//! Typed wire contracts between the Python worker (`oxypanel.desktop_worker`) and the native shell.
//!
//! This crate carries strict `serde` models + structural invariant validation, using `serde_json`
//! with `float_roundtrip` so floating-point coordinates and measurements roundtrip without ULP
//! drift. Business rules (cutting thresholds, verdicts, revision hashing) stay exclusively in Python.
pub mod geometry;
pub mod mechanics;
pub mod primitives;
pub mod project;
pub mod workshop;

use std::fmt;

use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::{
    geometry::{
        AiRetouchHandoff, CompositionLibrary, CompositionLibraryEntry, CompositionVariantDerivation,
        CompositionVariants, CorrectionPreview, CorrectionProposal, Finding, GeometryStatus, JunctionVariants,
        PrivacySightlines, Roundtrip, SvgCheck,
    },
    mechanics::{MechanicalSolutionsComparison, StabilityStatus, View3D},
    primitives::{check_nonempty, check_panel, check_sha256, ExtraFields},
    project::{DraftList, ProjectSnapshot},
    workshop::{SaveWorkshopProfileResponse, WorkshopResponse},
};

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ContractError {
    UnknownOperation(String),
    Deserialize { operation: String, message: String },
    Validation { field: String, message: String },
}

impl ContractError {
    pub fn validation(field: impl Into<String>, message: impl Into<String>) -> Self {
        Self::Validation {
            field: field.into(),
            message: message.into(),
        }
    }
}

impl fmt::Display for ContractError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::UnknownOperation(op) => write!(f, "unknown worker operation: {op}"),
            Self::Deserialize { operation, message } => {
                write!(f, "failed to deserialize response for '{operation}': {message}")
            }
            Self::Validation { field, message } => {
                write!(f, "contract invariant failed on '{field}': {message}")
            }
        }
    }
}

impl std::error::Error for ContractError {}

pub trait Validate {
    fn validate(&self) -> Result<(), ContractError>;
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct WorkerProgress {
    pub stage: String,
    pub message: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub level: Option<u64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub levels_authorized: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub variant_index: Option<u64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub variant_count: Option<u64>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for WorkerProgress {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("progress.stage", &self.stage)?;
        check_nonempty("progress.message", &self.message)?;
        if let Some(auth) = self.levels_authorized {
            if !matches!(auth, 3 | 4) {
                return Err(ContractError::validation(
                    "progress.levels_authorized",
                    "must be 3 or 4",
                ));
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct WorkerErrorPayload {
    pub kind: String,
    pub message: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub code: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub operation: Option<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Diagnosis {
    pub schema_version: u8,
    pub python: Value,
    pub host: Value,
    pub worker_runtime: Value,
    pub gmsh: Value,
    pub docker: Value,
    pub solvers: Value,
    pub ready_for_geometry: bool,
    pub ready_for_meshing: bool,
    pub qualification_status: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for Diagnosis {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("diagnosis.schema_version", "must be 1"));
        }
        if self.qualification_status != "not_evaluated" {
            return Err(ContractError::validation("diagnosis.qualification_status", "must be 'not_evaluated'"));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MotifEntry {
    pub id: String,
    pub version: u64,
    pub title: String,
    pub summary: String,
    pub category: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub collection: Option<String>,
    pub family: String,
    pub polarity: String,
    #[serde(rename = "expectedGeometry")]
    pub expected_geometry: String,
    pub panels: u8,
    #[serde(rename = "panelWidthMm")]
    pub panel_width_mm: f64,
    #[serde(rename = "panelHeightMm")]
    pub panel_height_mm: f64,
    pub source: String,
    pub thumbnail: String,
    #[serde(rename = "sourceSha256")]
    pub source_sha256: String,
    #[serde(rename = "thumbnailSha256")]
    pub thumbnail_sha256: String,
    pub provenance: Value,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MotifCatalog {
    #[serde(rename = "schemaVersion")]
    pub schema_version: u8,
    pub kind: String,
    pub entries: Vec<MotifEntry>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for MotifCatalog {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("motif_catalog.schemaVersion", "must be 1"));
        }
        if self.kind != "AcierCortenMotifCatalog" {
            return Err(ContractError::validation("motif_catalog.kind", "unexpected literal"));
        }
        if self.entries.is_empty() {
            return Err(ContractError::validation("motif_catalog.entries", "must not be empty"));
        }
        for e in &self.entries {
            check_nonempty("motif.id", &e.id)?;
            check_panel("motif.panels", e.panels)?;
            check_sha256("motif.sourceSha256", &e.source_sha256)?;
            check_sha256("motif.thumbnailSha256", &e.thumbnail_sha256)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PanelExport {
    pub format: String,
    pub file: String,
    pub sha256: String,
    pub revision: String,
    pub panel: u8,
    pub geometry_status: GeometryStatus,
    pub findings: Vec<Finding>,
    pub manufacturing_status: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub dxf_roundtrip: Option<Roundtrip>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub svg_roundtrip: Option<Roundtrip>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub step_roundtrip: Option<Roundtrip>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for PanelExport {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("panel_export.file", &self.file)?;
        check_sha256("panel_export.sha256", &self.sha256)?;
        check_nonempty("panel_export.revision", &self.revision)?;
        check_panel("panel_export.panel", self.panel)?;
        match self.format.as_str() {
            "dxf" => self
                .dxf_roundtrip
                .as_ref()
                .ok_or_else(|| ContractError::validation("panel_export.dxf_roundtrip", "required for dxf"))?
                .validate()?,
            "svg" => self
                .svg_roundtrip
                .as_ref()
                .ok_or_else(|| ContractError::validation("panel_export.svg_roundtrip", "required for svg"))?
                .validate()?,
            "step" => self
                .step_roundtrip
                .as_ref()
                .ok_or_else(|| ContractError::validation("panel_export.step_roundtrip", "required for step"))?
                .validate()?,
            _ => {
                return Err(ContractError::validation(
                    "panel_export.format",
                    "must be 'dxf', 'svg' or 'step'",
                ))
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CuttingPackageExport {
    pub file: String,
    pub revision: String,
    pub sha256: String,
    pub panels: u8,
    pub quantity_per_panel: Option<u64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub quantities_by_panel: Option<Vec<u64>>,
    pub archive_verified: bool,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CuttingPackageExport {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("cutting_package.file", &self.file)?;
        check_nonempty("cutting_package.revision", &self.revision)?;
        check_sha256("cutting_package.sha256", &self.sha256)?;
        check_panel("cutting_package.panels", self.panels)?;
        if !self.archive_verified {
            return Err(ContractError::validation("cutting_package.archive_verified", "must be true"));
        }
        Ok(())
    }
}

/// All operations declared by `oxypanel.desktop_worker.dispatch`.
/// Kept in sync with `desktop/scripts/worker-operation-inventory.py` by integration tests.
pub const KNOWN_OPERATIONS: &[&str] = &[
    "accept_cutting_review",
    "accept_dossier_review",
    "add_coupon_photo",
    "add_recipe_step",
    "adopt_recipe",
    "analyze",
    "apply_correction",
    "apply_coupon_profile_update",
    "apply_import_candidate",
    "apply_privacy_variant",
    "apply_recipe",
    "apply_supplier_rules",
    "backup_project",
    "calculate",
    "cancel_workshop_export",
    "check_generated_svg",
    "compare_cuttings",
    "compare_mechanical_solutions",
    "compare_project_results",
    "configure",
    "create_generated_svg_draft",
    "create_motif_draft",
    "create_project_from_composition",
    "create_variant_study",
    "declare_workshop_sent",
    "derive_composition_variant",
    "describe_sheet_lot",
    "designate_output",
    "dismiss_settings_draft",
    "doctor",
    "duplicate_project",
    "duplicate_recipe_step",
    "duplicate_variant_study",
    "evaluate_recipe",
    "examine_cutting_item",
    "examine_dossier_item",
    "export_cutting_package",
    "export_frozen_package",
    "export_frozen_plan",
    "export_panel_dxf",
    "export_panel_step",
    "export_panel_svg",
    "export_project_comparison",
    "export_review",
    "export_trial_coupon",
    "export_variant_study",
    "freeze_workshop_pieces",
    "generate_local_svg",
    "inspect_cutting_review",
    "inspect_dossier_review",
    "inspect_frozen_pieces",
    "inspect_journal_recovery",
    "inspect_laser_zones",
    "inspect_metal_width_map",
    "inspect_project_creation",
    "inspect_project_creation_repair",
    "inspect_review_history",
    "inspect_workshop_exports",
    "inspect_workshop_package",
    "inspect_workshop_preparation",
    "launch_variant_study",
    "list_composition_library",
    "list_drafts",
    "load_dossier_inputs",
    "load_workshop_profile",
    "measure_privacy",
    "motif_catalog",
    "motif_gaps",
    "new_project",
    "new_project_from_motif",
    "new_project_from_preset",
    "new_project_from_trial",
    "open_project",
    "prepare_ai_retouch_handoff",
    "prepare_import_candidate",
    "prepare_trial_coupon",
    "prepare_workshop_export",
    "preview_correction",
    "preview_format",
    "preview_import",
    "preview_recipe_step",
    "project_drawing",
    "project_result_choices",
    "propose_composition_variants",
    "propose_correction",
    "propose_coupon_profile_update",
    "propose_junction_variants",
    "propose_privacy_variants",
    "publish_workshop_export",
    "record_coupon_reading",
    "record_supplier_quote",
    "record_supplier_response",
    "recover_project",
    "recover_recipe",
    "redo",
    "reinsert_ai_retouch",
    "rename_variant_study",
    "repair_finding",
    "repair_journal",
    "resolve_command",
    "resolve_project_creation",
    "resolve_project_creation_repair",
    "restore_project",
    "restore_workshop_rule",
    "resume_cutting_workflow",
    "resume_pending_project",
    "resume_variant_study",
    "resume_workshop_export",
    "revoke_review",
    "save_composition_library_entry",
    "save_dossier_choices",
    "save_dossier_inputs",
    "save_settings_draft",
    "save_workshop_profile",
    "search_reinforcements",
    "second_review",
    "set_import_framing",
    "stability_cycle",
    "stability_modes",
    "straighten_photo",
    "suggest_bridge",
    "suggest_bridges",
    "suggest_readings",
    "supplier_questions",
    "threshold_origins",
    "undo",
    "undo_recipe",
    "update_recipe_step",
    "update_review_people",
    "variant_comparison",
    "variant_names_history",
    "variant_view",
    "view_3d",
    "view_coupon_photos",
    "withdraw_coupon_photo",
    "workshop_delivery_summary",
];

#[derive(Debug, Clone, PartialEq)]
pub enum DecodedResponse {
    ProjectSnapshot(Box<ProjectSnapshot>),
    View3D(Box<View3D>),
    Stability(Box<StabilityStatus>),
    CorrectionProposal(Box<CorrectionProposal>),
    CorrectionPreview(Box<CorrectionPreview>),
    CompositionVariants(Box<CompositionVariants>),
    CompositionVariantDerivation(Box<CompositionVariantDerivation>),
    CompositionLibraryEntry(Box<CompositionLibraryEntry>),
    CompositionLibrary(Box<CompositionLibrary>),
    AiRetouchHandoff(Box<AiRetouchHandoff>),
    JunctionVariants(Box<JunctionVariants>),
    PrivacySightlines(Box<PrivacySightlines>),
    MechanicalSolutionsComparison(Box<MechanicalSolutionsComparison>),
    Workshop(Box<WorkshopResponse>),
    SaveWorkshopProfile(Box<SaveWorkshopProfileResponse>),
    DraftList(Box<DraftList>),
    Diagnosis(Box<Diagnosis>),
    MotifCatalog(Box<MotifCatalog>),
    SvgCheck(Box<SvgCheck>),
    PanelExport(Box<PanelExport>),
    CuttingPackageExport(Box<CuttingPackageExport>),
    /// Secondary operations whose full schemas are progressively promoted as NHS phases consume them.
    Secondary {
        operation: String,
        value: Value,
    },
}

impl DecodedResponse {
    pub fn to_value(&self) -> Result<Value, serde_json::Error> {
        match self {
            Self::ProjectSnapshot(v) => serde_json::to_value(v),
            Self::View3D(v) => serde_json::to_value(v),
            Self::Stability(v) => serde_json::to_value(v),
            Self::CorrectionProposal(v) => serde_json::to_value(v),
            Self::CorrectionPreview(v) => serde_json::to_value(v),
            Self::CompositionVariants(v) => serde_json::to_value(v),
            Self::CompositionVariantDerivation(v) => serde_json::to_value(v),
            Self::CompositionLibraryEntry(v) => serde_json::to_value(v),
            Self::CompositionLibrary(v) => serde_json::to_value(v),
            Self::AiRetouchHandoff(v) => serde_json::to_value(v),
            Self::JunctionVariants(v) => serde_json::to_value(v),
            Self::PrivacySightlines(v) => serde_json::to_value(v),
            Self::MechanicalSolutionsComparison(v) => serde_json::to_value(v),
            Self::Workshop(v) => serde_json::to_value(v),
            Self::SaveWorkshopProfile(v) => serde_json::to_value(v),
            Self::DraftList(v) => serde_json::to_value(v),
            Self::Diagnosis(v) => serde_json::to_value(v),
            Self::MotifCatalog(v) => serde_json::to_value(v),
            Self::SvgCheck(v) => serde_json::to_value(v),
            Self::PanelExport(v) => serde_json::to_value(v),
            Self::CuttingPackageExport(v) => serde_json::to_value(v),
            Self::Secondary { value, .. } => Ok(value.clone()),
        }
    }

    pub fn is_strongly_typed(&self) -> bool {
        !matches!(self, Self::Secondary { .. })
    }
}

fn parse_and_validate<T>(operation: &str, value: Value) -> Result<T, ContractError>
where
    T: for<'de> Deserialize<'de> + Validate,
{
    let decoded: T = serde_json::from_value(value).map_err(|e| ContractError::Deserialize {
        operation: operation.to_owned(),
        message: e.to_string(),
    })?;
    decoded.validate()?;
    Ok(decoded)
}

/// Decodes and validates a raw JSON response from `oxypanel.desktop_worker.dispatch`
/// against the contract for `operation`.
pub fn decode_response(operation: &str, value: Value) -> Result<DecodedResponse, ContractError> {
    if KNOWN_OPERATIONS.binary_search(&operation).is_err() {
        return Err(ContractError::UnknownOperation(operation.to_owned()));
    }
    match operation {
        // Core project snapshot operations
        "accept_cutting_review"
        | "accept_dossier_review"
        | "add_recipe_step"
        | "adopt_recipe"
        | "analyze"
        | "apply_correction"
        | "apply_import_candidate"
        | "apply_privacy_variant"
        | "apply_recipe"
        | "calculate"
        | "cancel_workshop_export"
        | "configure"
        | "create_generated_svg_draft"
        | "create_motif_draft"
        | "create_project_from_composition"
        | "create_variant_study"
        | "declare_workshop_sent"
        | "record_supplier_response"
        | "designate_output"
        | "duplicate_project"
        | "duplicate_recipe_step"
        | "duplicate_variant_study"
        | "evaluate_recipe"
        | "examine_cutting_item"
        | "examine_dossier_item"
        | "freeze_workshop_pieces"
        | "launch_variant_study"
        | "new_project"
        | "new_project_from_motif"
        | "new_project_from_preset"
        | "new_project_from_trial"
        | "open_project"
        | "prepare_workshop_export"
        | "publish_workshop_export"
        | "recover_project"
        | "recover_recipe"
        | "redo"
        | "rename_variant_study"
        | "repair_journal"
        | "resolve_command"
        | "restore_workshop_rule"
        | "resume_pending_project"
        | "resume_variant_study"
        | "resume_workshop_export"
        | "revoke_review"
        | "save_dossier_choices"
        | "second_review"
        | "set_import_framing"
        | "undo"
        | "undo_recipe"
        | "update_recipe_step"
        | "update_review_people"
        | "variant_names_history" => Ok(DecodedResponse::ProjectSnapshot(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        // Resolve creation operations return either a ProjectSnapshot or a terminal {path, state} record.
        "resolve_project_creation" | "resolve_project_creation_repair" => {
            if value.get("project").is_some() {
                Ok(DecodedResponse::ProjectSnapshot(Box::new(
                    parse_and_validate(operation, value)?,
                )))
            } else if value.is_object() {
                Ok(DecodedResponse::Secondary {
                    operation: operation.to_owned(),
                    value,
                })
            } else {
                Err(ContractError::Deserialize {
                    operation: operation.to_owned(),
                    message: "expected JSON object".into(),
                })
            }
        }
        "view_3d" => Ok(DecodedResponse::View3D(Box::new(parse_and_validate(operation, value)?))),
        "stability_modes" | "stability_cycle" => Ok(DecodedResponse::Stability(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        "propose_correction"
        | "suggest_bridge"
        | "suggest_bridges"
        | "reinsert_ai_retouch"
        | "repair_finding"
        | "search_reinforcements" => Ok(
            DecodedResponse::CorrectionProposal(Box::new(parse_and_validate(operation, value)?)),
        ),
        "preview_correction" => Ok(DecodedResponse::CorrectionPreview(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        "propose_composition_variants" => Ok(DecodedResponse::CompositionVariants(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        "derive_composition_variant" => Ok(DecodedResponse::CompositionVariantDerivation(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        "save_composition_library_entry" => Ok(DecodedResponse::CompositionLibraryEntry(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        "list_composition_library" => Ok(DecodedResponse::CompositionLibrary(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        "prepare_ai_retouch_handoff" => Ok(DecodedResponse::AiRetouchHandoff(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        "propose_junction_variants" => Ok(DecodedResponse::JunctionVariants(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        "measure_privacy" => Ok(DecodedResponse::PrivacySightlines(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        "compare_mechanical_solutions" => Ok(DecodedResponse::MechanicalSolutionsComparison(
            Box::new(parse_and_validate(operation, value)?),
        )),
        "load_workshop_profile" => Ok(DecodedResponse::Workshop(Box::new(parse_and_validate(
            operation, value,
        )?))),
        "save_workshop_profile" | "apply_supplier_rules" => Ok(
            DecodedResponse::SaveWorkshopProfile(Box::new(parse_and_validate(operation, value)?)),
        ),
        "list_drafts" => Ok(DecodedResponse::DraftList(Box::new(parse_and_validate(
            operation, value,
        )?))),
        "doctor" => Ok(DecodedResponse::Diagnosis(Box::new(parse_and_validate(
            operation, value,
        )?))),
        "motif_catalog" => Ok(DecodedResponse::MotifCatalog(Box::new(parse_and_validate(
            operation, value,
        )?))),
        "check_generated_svg" => Ok(DecodedResponse::SvgCheck(Box::new(parse_and_validate(
            operation, value,
        )?))),
        "export_panel_dxf" | "export_panel_svg" | "export_panel_step" => Ok(DecodedResponse::PanelExport(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        "export_cutting_package" => Ok(DecodedResponse::CuttingPackageExport(Box::new(
            parse_and_validate(operation, value)?,
        ))),
        _ => {
            if !value.is_object() {
                return Err(ContractError::Deserialize {
                    operation: operation.to_owned(),
                    message: "expected JSON object".into(),
                });
            }
            Ok(DecodedResponse::Secondary {
                operation: operation.to_owned(),
                value,
            })
        }
    }
}

pub fn decode_progress(value: Value) -> Result<WorkerProgress, ContractError> {
    parse_and_validate("progress", value)
}

/// Checks exact structural & numerical equivalence between two JSON values:
/// - Objects must have identical key sets (omitted key != `null`).
/// - Arrays must have identical lengths and element-wise equivalence.
/// - Numbers must match to the exact IEEE-754 bit pattern (`f64::to_bits`), catching even 1 ULP drift,
///   while allowing JSON `200` and `200.0` to represent the same exact numeric value.
pub fn json_values_equivalent(left: &Value, right: &Value) -> bool {
    match (left, right) {
        (Value::Null, Value::Null) => true,
        (Value::Bool(a), Value::Bool(b)) => a == b,
        (Value::String(a), Value::String(b)) => a == b,
        (Value::Number(a), Value::Number(b)) => {
            if let (Some(ai), Some(bi)) = (a.as_i64(), b.as_i64()) {
                return ai == bi;
            }
            if let (Some(au), Some(bu)) = (a.as_u64(), b.as_u64()) {
                return au == bu;
            }
            match (a.as_f64(), b.as_f64()) {
                (Some(af), Some(bf)) => af.to_bits() == bf.to_bits(),
                _ => false,
            }
        }
        (Value::Array(a), Value::Array(b)) => {
            a.len() == b.len() && a.iter().zip(b.iter()).all(|(x, y)| json_values_equivalent(x, y))
        }
        (Value::Object(a), Value::Object(b)) => {
            a.len() == b.len()
                && a.iter()
                    .all(|(k, v)| b.get(k).is_some_and(|rv| json_values_equivalent(v, rv)))
        }
        _ => false,
    }
}
