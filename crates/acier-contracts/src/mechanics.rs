//! Mechanical run summaries, 3D scene contracts (`View3D`), and stability contracts.
//!
//! Mirrors `desktop/src/services/contracts/mechanics.ts`.
use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::{
    primitives::{
        check_between, check_finite, check_nonempty, check_nonnegative, check_panel, check_positive,
        check_sha256, ExecutionStatus, ExtraFields, LoadApplication, LoadsInput, MaterialInput,
        MeshInput, NumericalStatus, OptionalField, Point2, ResourcesInput, SolverKind,
        StiffenerSection, SupportKind, Vec3,
    },
    ContractError, Validate,
};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum YieldStatus {
    MissingData,
    ThicknessOutsideSource,
    LimitReached,
    BelowSuppliedLimit,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ModelAssessmentStatus {
    BeyondElasticModel,
    ReviewRequired,
    MissingData,
    NoLimitDetected,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct YieldAssessment {
    pub status: YieldStatus,
    #[serde(rename = "strength_MPa")]
    pub strength_mpa: Option<f64>,
    #[serde(rename = "stress_MPa")]
    pub stress_mpa: f64,
    pub ratio: Option<f64>,
    pub source: Option<String>,
    pub thickness_range_mm: Option<[f64; 2]>,
    pub criterion: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for YieldAssessment {
    fn validate(&self) -> Result<(), ContractError> {
        if let Some(s) = self.strength_mpa {
            check_positive("model_assessment.yield.strength_MPa", s)?;
        }
        check_nonnegative("model_assessment.yield.stress_MPa", self.stress_mpa)?;
        if let Some(r) = self.ratio {
            check_nonnegative("model_assessment.yield.ratio", r)?;
        }
        if let Some(range) = self.thickness_range_mm {
            check_positive("model_assessment.yield.thickness_range_mm[0]", range[0])?;
            check_positive("model_assessment.yield.thickness_range_mm[1]", range[1])?;
        }
        if self.criterion != "max_von_mises_over_supplied_yield_no_safety_factor" {
            return Err(ContractError::validation(
                "model_assessment.yield.criterion",
                "unexpected criterion literal",
            ));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct GeometricAssessment {
    pub status: String,
    pub max_normal_mm: f64,
    pub deflection_over_thickness: f64,
    pub indicative_threshold: f64,
    pub normative: bool,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for GeometricAssessment {
    fn validate(&self) -> Result<(), ContractError> {
        if self.status != "review_required" && self.status != "no_alert" {
            return Err(ContractError::validation("model_assessment.geometric.status", "invalid status"));
        }
        check_nonnegative("model_assessment.geometric.max_normal_mm", self.max_normal_mm)?;
        check_nonnegative("model_assessment.geometric.deflection_over_thickness", self.deflection_over_thickness)?;
        check_positive("model_assessment.geometric.indicative_threshold", self.indicative_threshold)?;
        if self.normative {
            return Err(ContractError::validation("model_assessment.geometric.normative", "must be false"));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct FatigueAssessment {
    pub status: String,
    pub application: LoadApplication,
    pub cycles: Option<u64>,
    pub life_cycles: Option<Value>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ModelAssessment {
    pub schema_version: u8,
    pub status: ModelAssessmentStatus,
    #[serde(rename = "yield")]
    pub yield_check: YieldAssessment,
    pub geometric: GeometricAssessment,
    pub fatigue: FatigueAssessment,
    pub permanent_set: Value,
    pub buckling: Value,
    pub qualification_status: String,
    pub messages: Vec<String>,
    pub limitations: Vec<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for ModelAssessment {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("model_assessment.schema_version", "must be 1"));
        }
        if self.qualification_status != "not_evaluated" {
            return Err(ContractError::validation(
                "model_assessment.qualification_status",
                "must be 'not_evaluated'",
            ));
        }
        self.yield_check.validate()?;
        self.geometric.validate()?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CaseSummary {
    pub width_mm: f64,
    pub height_mm: f64,
    pub thickness_mm: f64,
    pub support: SupportKind,
    pub loads: LoadsInput,
    pub material: MaterialInput,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub schema_version: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub kind: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub units: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub source_coordinates: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub mesh: Option<MeshInput>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub resources: Option<ResourcesInput>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub source_sha256: Option<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CaseSummary {
    fn validate(&self) -> Result<(), ContractError> {
        check_positive("case.width_mm", self.width_mm)?;
        check_positive("case.height_mm", self.height_mm)?;
        check_positive("case.thickness_mm", self.thickness_mm)?;
        self.loads.validate()?;
        self.material.validate()?;
        if let Some(ref m) = self.mesh {
            m.validate()?;
        }
        if let Some(ref r) = self.resources {
            r.validate()?;
        }
        if let Some(ref h) = self.source_sha256 {
            check_sha256("case.source_sha256", h)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MechanicalResults {
    pub mass_kg: f64,
    pub max_displacement_mm: f64,
    #[serde(rename = "max_von_mises_MPa")]
    pub max_von_mises_mpa: f64,
    pub units: String,
    pub coordinates: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub min_uz_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub max_uz_mm: Option<f64>,
    pub stress_method: String,
    pub numerical_status: NumericalStatus,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub model_assessment: Option<ModelAssessment>,
    #[serde(rename = "applied_force_N")]
    pub applied_force_n: Vec3,
    #[serde(rename = "reaction_force_N")]
    pub reaction_force_n: Vec3,
    #[serde(rename = "applied_moment_Nmm")]
    pub applied_moment_nmm: Vec3,
    #[serde(rename = "reaction_moment_Nmm")]
    pub reaction_moment_nmm: Vec3,
    pub warnings: Vec<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for MechanicalResults {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonnegative("results.mass_kg", self.mass_kg)?;
        check_nonnegative("results.max_displacement_mm", self.max_displacement_mm)?;
        check_nonnegative("results.max_von_mises_MPa", self.max_von_mises_mpa)?;
        if self.units != "mm,N,MPa,s" {
            return Err(ContractError::validation("results.units", "must be 'mm,N,MPa,s'"));
        }
        if self.coordinates != "X right, Y up, Z normal" {
            return Err(ContractError::validation("results.coordinates", "unexpected coordinate system"));
        }
        if let Some(v) = self.min_uz_mm {
            check_finite("results.min_uz_mm", v)?;
        }
        if let Some(v) = self.max_uz_mm {
            check_finite("results.max_uz_mm", v)?;
        }
        check_nonempty("results.stress_method", &self.stress_method)?;
        if let Some(ref ma) = self.model_assessment {
            ma.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RunData {
    pub case: CaseSummary,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub schema_version: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub kind: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub execution_status: Option<ExecutionStatus>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub numerical_status: Option<NumericalStatus>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub qualification_status: Option<String>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub results: OptionalField<MechanicalResults>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub runs: Option<Vec<Value>>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for RunData {
    fn validate(&self) -> Result<(), ContractError> {
        self.case.validate()?;
        if let Some(r) = self.results.as_option() {
            r.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct HistoryRecord {
    pub id: String,
    pub directory: String,
    pub revision: String,
    pub panel: u8,
    pub solver: SolverKind,
    pub study: bool,
    pub created_utc: String,
    pub configuration_sha256: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub input_sha256: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub result_manifest_sha256: Option<String>,
    pub execution_status: ExecutionStatus,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub numerical_status: Option<NumericalStatus>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub qualification_status: Option<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for HistoryRecord {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("history.id", &self.id)?;
        check_nonempty("history.directory", &self.directory)?;
        check_nonempty("history.revision", &self.revision)?;
        check_panel("history.panel", self.panel)?;
        check_nonempty("history.created_utc", &self.created_utc)?;
        check_sha256("history.configuration_sha256", &self.configuration_sha256)?;
        if let Some(ref h) = self.input_sha256 {
            check_sha256("history.input_sha256", h)?;
        }
        if let Some(ref h) = self.result_manifest_sha256 {
            check_sha256("history.result_manifest_sha256", h)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Run {
    pub id: String,
    pub directory: String,
    pub revision: String,
    pub panel: u8,
    pub solver: SolverKind,
    pub study: bool,
    pub created_utc: String,
    pub configuration_sha256: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub input_sha256: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub result_manifest_sha256: Option<String>,
    pub execution_status: ExecutionStatus,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub numerical_status: Option<NumericalStatus>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub qualification_status: Option<String>,
    pub current: bool,
    pub results: Option<MechanicalResults>,
    pub report_path: String,
    pub data: Option<RunData>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub read_error: OptionalField<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for Run {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("run.id", &self.id)?;
        check_panel("run.panel", self.panel)?;
        check_sha256("run.configuration_sha256", &self.configuration_sha256)?;
        if let Some(ref r) = self.results {
            r.validate()?;
        }
        if let Some(ref d) = self.data {
            d.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PolygonRings {
    pub outer: Vec<Point2>,
    pub holes: Vec<Vec<Point2>>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for PolygonRings {
    fn validate(&self) -> Result<(), ContractError> {
        if self.outer.len() < 4 {
            return Err(ContractError::validation("polygon.outer", "must have >= 4 vertices"));
        }
        for p in &self.outer {
            check_finite("polygon.outer", p[0])?;
            check_finite("polygon.outer", p[1])?;
        }
        for hole in &self.holes {
            if hole.len() < 4 {
                return Err(ContractError::validation("polygon.holes", "each hole must have >= 4 vertices"));
            }
            for p in hole {
                check_finite("polygon.holes", p[0])?;
                check_finite("polygon.holes", p[1])?;
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct GeometryTiles {
    pub size_mm: f64,
    pub x_mm: Vec<f64>,
    pub y_mm: Vec<f64>,
    pub polygons: Vec<PolygonRings>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for GeometryTiles {
    fn validate(&self) -> Result<(), ContractError> {
        check_positive("tiles.size_mm", self.size_mm)?;
        if self.x_mm.len() < 2 || self.y_mm.len() < 2 {
            return Err(ContractError::validation("tiles", "x_mm and y_mm must have >= 2 ticks"));
        }
        for p in &self.polygons {
            p.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "location", rename_all = "snake_case")]
pub enum StressField {
    NodeFaces {
        units: String,
        #[serde(rename = "max_MPa")]
        max_mpa: f64,
        display_method: String,
        source_method: String,
        #[serde(rename = "top_MPa")]
        top_mpa: Vec<f64>,
        #[serde(rename = "bottom_MPa")]
        bottom_mpa: Vec<f64>,
        #[serde(flatten)]
        extra: ExtraFields,
    },
    ElementEnvelope {
        units: String,
        #[serde(rename = "max_MPa")]
        max_mpa: f64,
        display_method: String,
        source_method: String,
        #[serde(rename = "element_MPa")]
        element_mpa: Vec<f64>,
        #[serde(flatten)]
        extra: ExtraFields,
    },
}

impl StressField {
    pub fn validate_against_mesh(&self, vertex_count: usize, triangle_count: usize) -> Result<(), ContractError> {
        match self {
            Self::NodeFaces {
                units,
                max_mpa,
                top_mpa,
                bottom_mpa,
                ..
            } => {
                if units != "MPa" {
                    return Err(ContractError::validation("stress.units", "must be 'MPa'"));
                }
                check_nonnegative("stress.max_MPa", *max_mpa)?;
                if top_mpa.len() != vertex_count || bottom_mpa.len() != vertex_count {
                    return Err(ContractError::validation(
                        "stress.top_MPa",
                        "node_faces stress vectors must match positions_mm length",
                    ));
                }
                for &v in top_mpa.iter().chain(bottom_mpa.iter()) {
                    check_nonnegative("stress.face_MPa", v)?;
                }
            }
            Self::ElementEnvelope {
                units,
                max_mpa,
                element_mpa,
                ..
            } => {
                if units != "MPa" {
                    return Err(ContractError::validation("stress.units", "must be 'MPa'"));
                }
                check_nonnegative("stress.max_MPa", *max_mpa)?;
                if element_mpa.len() != triangle_count {
                    return Err(ContractError::validation(
                        "stress.element_MPa",
                        "element_envelope stress vector must match triangles length",
                    ));
                }
                for &v in element_mpa {
                    check_nonnegative("stress.element_MPa", v)?;
                }
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AnchorPoint {
    pub position_mm: Vec3,
    pub dofs: Vec<u8>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AvailableLoadContext {
    pub coordinates: String,
    pub support: SupportKind,
    pub support_segments_mm: Vec<[Vec3; 2]>,
    pub anchors: Vec<AnchorPoint>,
    #[serde(rename = "pressure_MPa")]
    pub pressure_mpa: f64,
    #[serde(rename = "pressure_force_N")]
    pub pressure_force_n: Vec3,
    pub pressure_points_mm: Vec<Vec3>,
    pub gravity_m_s2: Vec3,
    #[serde(rename = "gravity_force_N")]
    pub gravity_force_n: Vec3,
    pub centroid_mm: Vec3,
    #[serde(rename = "applied_force_N")]
    pub applied_force_n: Vec3,
    pub symbol_convention: String,
    pub source: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "status", rename_all = "snake_case")]
pub enum LoadContext {
    Unavailable {
        reason: String,
        #[serde(flatten)]
        extra: ExtraFields,
    },
    Available(Box<AvailableLoadContext>),
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PeakNormal {
    pub signed_mm: f64,
    pub position_mm: Vec3,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub displacement_mm: Option<Vec3>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct GeometryView {
    pub schema_version: u8,
    pub panel: u8,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub revision_id: Option<String>,
    pub current: bool,
    pub width_mm: f64,
    pub height_mm: f64,
    pub thickness_mm: f64,
    pub mass_kg: f64,
    #[serde(rename = "weight_N")]
    pub weight_n: f64,
    pub weight_reference_m_s2: f64,
    pub polygons: Vec<PolygonRings>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub tiles: Option<GeometryTiles>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for GeometryView {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("view_3d.schema_version", "must be 1"));
        }
        check_panel("view_3d.panel", self.panel)?;
        check_positive("view_3d.width_mm", self.width_mm)?;
        check_positive("view_3d.height_mm", self.height_mm)?;
        check_positive("view_3d.thickness_mm", self.thickness_mm)?;
        check_nonnegative("view_3d.mass_kg", self.mass_kg)?;
        check_nonnegative("view_3d.weight_N", self.weight_n)?;
        if self.weight_reference_m_s2 != 9.80665 {
            return Err(ContractError::validation("view_3d.weight_reference_m_s2", "must be 9.80665"));
        }
        if self.polygons.is_empty() {
            return Err(ContractError::validation("view_3d.polygons", "must not be empty"));
        }
        for p in &self.polygons {
            p.validate()?;
        }
        if let Some(ref tiles) = self.tiles {
            tiles.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ResultView {
    pub schema_version: u8,
    pub panel: u8,
    pub revision_id: String,
    pub run_id: String,
    pub current: bool,
    pub study_level: Option<u64>,
    pub width_mm: f64,
    pub height_mm: f64,
    pub thickness_mm: f64,
    pub mass_kg: f64,
    #[serde(rename = "weight_N")]
    pub weight_n: f64,
    pub weight_reference_m_s2: f64,
    pub positions_mm: Vec<Vec3>,
    pub triangles: Vec<[usize; 3]>,
    pub displacements_mm: Vec<Vec3>,
    pub stress: StressField,
    pub model_assessment: ModelAssessment,
    pub load_context: LoadContext,
    #[serde(rename = "self_weight_force_N")]
    pub self_weight_force_n: Vec3,
    pub solver: SolverKind,
    pub numerical_status: NumericalStatus,
    pub qualification_status: String,
    pub physical_sha256: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub peak_normal: Option<PeakNormal>,
    pub max_displacement_mm: f64,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for ResultView {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("result_view.schema_version", "must be 1"));
        }
        check_panel("result_view.panel", self.panel)?;
        check_nonempty("result_view.revision_id", &self.revision_id)?;
        check_nonempty("result_view.run_id", &self.run_id)?;
        check_positive("result_view.width_mm", self.width_mm)?;
        check_positive("result_view.height_mm", self.height_mm)?;
        check_positive("result_view.thickness_mm", self.thickness_mm)?;
        check_nonnegative("result_view.mass_kg", self.mass_kg)?;
        check_nonnegative("result_view.weight_N", self.weight_n)?;
        if self.weight_reference_m_s2 != 9.80665 {
            return Err(ContractError::validation("result_view.weight_reference_m_s2", "must be 9.80665"));
        }
        if self.positions_mm.len() < 3 || self.positions_mm.len() != self.displacements_mm.len() {
            return Err(ContractError::validation(
                "result_view.positions_mm",
                "must have >= 3 vertices matching displacements_mm length",
            ));
        }
        if self.triangles.is_empty() || self.triangles.len() > 200_000 {
            return Err(ContractError::validation(
                "result_view.triangles",
                "must have 1..=200000 triangles",
            ));
        }
        let n = self.positions_mm.len();
        for &[a, b, c] in &self.triangles {
            if a >= n || b >= n || c >= n || a == b || b == c || c == a {
                return Err(ContractError::validation(
                    "result_view.triangles",
                    "triangle indices out of bounds or degenerate",
                ));
            }
        }
        self.stress.validate_against_mesh(n, self.triangles.len())?;
        self.model_assessment.validate()?;
        check_sha256("result_view.physical_sha256", &self.physical_sha256)?;
        check_nonnegative("result_view.max_displacement_mm", self.max_displacement_mm)?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum View3D {
    Geometry(Box<GeometryView>),
    Result(Box<ResultView>),
}

impl Validate for View3D {
    fn validate(&self) -> Result<(), ContractError> {
        match self {
            Self::Geometry(g) => g.validate(),
            Self::Result(r) => r.validate(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "status", rename_all = "snake_case")]
pub enum StabilityStatus {
    Unavailable {
        reason: String,
    },
    Completed {
        panel: u8,
        run_id: String,
        revision_id: String,
        qualification: String,
        convergence: String,
        #[serde(flatten)]
        extra: ExtraFields,
    },
}

impl Validate for StabilityStatus {
    fn validate(&self) -> Result<(), ContractError> {
        match self {
            Self::Unavailable { reason } => check_nonempty("stability.reason", reason),
            Self::Completed {
                panel,
                run_id,
                revision_id,
                qualification,
                ..
            } => {
                check_panel("stability.panel", *panel)?;
                check_nonempty("stability.run_id", run_id)?;
                check_nonempty("stability.revision_id", revision_id)?;
                if qualification != "experimental" {
                    return Err(ContractError::validation("stability.qualification", "must be 'experimental'"));
                }
                Ok(())
            }
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct StiffenerEval {
    pub status: String,
    pub effective: bool,
    pub deflection_mm: Option<f64>,
    pub deflection_limit_mm: Option<f64>,
    #[serde(rename = "max_stress_MPa")]
    pub max_stress_mpa: Option<f64>,
    #[serde(rename = "yield_MPa")]
    pub yield_mpa: Option<f64>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct FeaMatchSummary {
    pub run_id: String,
    pub solver: SolverKind,
    pub support: SupportKind,
    pub revision: String,
    pub current: bool,
    pub stale_reason: Option<String>,
    pub out_of_plane_mm: Option<f64>,
    pub total_displacement_mm: f64,
    #[serde(rename = "max_von_mises_MPa")]
    pub max_von_mises_mpa: f64,
    pub numerical_status: NumericalStatus,
    pub qualification_status: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct HandlingSelfWeight {
    pub mass_kg: f64,
    #[serde(rename = "weight_N")]
    pub weight_n: f64,
    pub handling_class: String,
    pub flat_out_of_plane_mm: Option<f64>,
    #[serde(rename = "flat_stress_MPa")]
    pub flat_stress_mpa: Option<f64>,
    pub position_mm: Point2,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct InstalledSelfWeight {
    #[serde(rename = "weight_N")]
    pub weight_n: f64,
    pub load_direction: String,
    pub buckling_assessed: bool,
    pub note: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BenchmarkNormalEval {
    #[serde(rename = "pressure_Pa")]
    pub pressure_pa: f64,
    pub is_site_load: bool,
    pub out_of_plane_mm: Option<f64>,
    pub deflection_limit_mm: f64,
    #[serde(rename = "max_stress_MPa")]
    pub max_stress_mpa: Option<f64>,
    pub yield_ratio: Option<f64>,
    pub position_mm: Point2,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub stiffener: Option<StiffenerEval>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SiteWindEval {
    #[serde(rename = "wind_pressure_kN_m2")]
    pub wind_pressure_kn_m2: f64,
    pub cp_net: f64,
    pub pressure_coefficient: f64,
    pub pressure_coefficient_rule: String,
    pub load_factor: f64,
    #[serde(rename = "design_pressure_kN_m2")]
    pub design_pressure_kn_m2: f64,
    pub site_declared: bool,
    pub out_of_plane_mm: Option<f64>,
    pub deflection_limit_mm: f64,
    #[serde(rename = "max_stress_MPa")]
    pub max_stress_mpa: Option<f64>,
    pub yield_ratio: Option<f64>,
    pub position_mm: Point2,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub stiffener: Option<StiffenerEval>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MechanicalSolutionRow {
    pub mounting_id: String,
    pub mounting_label: String,
    pub thickness_mm: f64,
    pub is_active_thickness: bool,
    pub method: String,
    pub fea_covered: bool,
    pub fea_coverage_note: String,
    pub fea_match: Option<FeaMatchSummary>,
    pub physical_measurement: String,
    pub handling_self_weight: HandlingSelfWeight,
    pub installed_self_weight: InstalledSelfWeight,
    pub benchmark_normal: BenchmarkNormalEval,
    pub site_wind: SiteWindEval,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct TraverseGainRow {
    pub thickness_mm: f64,
    #[serde(rename = "pressure_Pa")]
    pub pressure_pa: f64,
    pub deflection_without_traverse_mm: Option<f64>,
    pub deflection_with_traverse_mm: Option<f64>,
    pub deflection_reduction_percent: Option<f64>,
    #[serde(rename = "stress_without_traverse_MPa")]
    pub stress_without_traverse_mpa: Option<f64>,
    #[serde(rename = "stress_with_traverse_MPa")]
    pub stress_with_traverse_mpa: Option<f64>,
    pub stiffener_effective: bool,
    pub stiffener_status: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MountingDescriptor {
    pub id: String,
    pub label: String,
    pub fea_covered: bool,
    pub fea_coverage_note: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ComparisonMaterial {
    pub name: String,
    #[serde(rename = "E_MPa")]
    pub e_mpa: f64,
    pub density_kg_m3: f64,
    #[serde(rename = "yield_strength_MPa")]
    pub yield_strength_mpa: Option<f64>,
    pub yield_source: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ComparisonStiffener {
    pub count: u8,
    pub profile: String,
    pub section: StiffenerSection,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MechanicalSolutionsComparison {
    pub schema_version: u8,
    pub purpose: String,
    pub panel: u8,
    pub revision_id: Option<String>,
    pub width_mm: f64,
    pub height_mm: f64,
    pub active_thickness_mm: f64,
    pub thicknesses_mm: Vec<f64>,
    pub solidity: f64,
    #[serde(rename = "benchmark_pressure_Pa")]
    pub benchmark_pressure_pa: f64,
    pub benchmark_note: String,
    pub material: ComparisonMaterial,
    pub stiffener: ComparisonStiffener,
    pub mountings: Vec<MountingDescriptor>,
    pub rows: Vec<MechanicalSolutionRow>,
    pub traverse_gain: Vec<TraverseGainRow>,
    pub validity_guards: Vec<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for MechanicalSolutionsComparison {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("mechanical_comparison.schema_version", "must be 1"));
        }
        if self.purpose != "mechanical_solutions_comparison" {
            return Err(ContractError::validation("mechanical_comparison.purpose", "unexpected literal"));
        }
        check_panel("mechanical_comparison.panel", self.panel)?;
        check_positive("mechanical_comparison.width_mm", self.width_mm)?;
        check_positive("mechanical_comparison.height_mm", self.height_mm)?;
        check_positive("mechanical_comparison.active_thickness_mm", self.active_thickness_mm)?;
        check_between("mechanical_comparison.solidity", self.solidity, 0.0, 1.0)?;
        check_between("mechanical_comparison.benchmark_pressure_Pa", self.benchmark_pressure_pa, 50.0, 5000.0)?;
        if self.thicknesses_mm.is_empty() || self.thicknesses_mm.len() > 6 {
            return Err(ContractError::validation("mechanical_comparison.thicknesses_mm", "must have 1..=6 items"));
        }
        self.stiffener.section.validate()?;
        if self.mountings.len() < 3 || self.validity_guards.is_empty() {
            return Err(ContractError::validation("mechanical_comparison", "mountings and validity_guards required"));
        }
        for row in &self.rows {
            if row.method != "rapid_estimate" {
                return Err(ContractError::validation("mechanical_comparison.row.method", "must be 'rapid_estimate'"));
            }
            if row.physical_measurement != "absent" {
                return Err(ContractError::validation("mechanical_comparison.row.physical_measurement", "must be 'absent'"));
            }
            if row.benchmark_normal.is_site_load {
                return Err(ContractError::validation("mechanical_comparison.benchmark_normal.is_site_load", "must be false"));
            }
            if row.installed_self_weight.buckling_assessed {
                return Err(ContractError::validation("mechanical_comparison.installed_self_weight.buckling_assessed", "must be false"));
            }
        }
        Ok(())
    }
}
