//! Geometry analysis, panel reports, verdicts, corrections, junction variants, and privacy sightlines.
//!
//! Mirrors `desktop/src/services/contracts/geometry.ts`.
use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::{
    primitives::{
        check_between, check_finite, check_nonempty, check_nonnegative, check_panel,
        check_positive, check_rect, check_sha256, ExtraFields, OptionalField, Point2, RectMm,
        Settings,
    },
    ContractError, Validate,
};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum GeometryStatus {
    Rejected,
    ReviewRequired,
    CheckedInSupportedScope,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Severity {
    Error,
    Warning,
    Info,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Finding {
    pub code: String,
    pub severity: Severity,
    pub message: String,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub position_mm: OptionalField<Point2>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cluster_bounds_mm: Option<[f64; 4]>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for Finding {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("finding.code", &self.code)?;
        check_nonempty("finding.message", &self.message)?;
        if let Some(p) = self.position_mm.as_option() {
            check_finite("finding.position_mm[0]", p[0])?;
            check_finite("finding.position_mm[1]", p[1])?;
        }
        if let Some(b) = self.cluster_bounds_mm {
            for c in b {
                check_finite("finding.cluster_bounds_mm", c)?;
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct OcclusionHeightBand {
    pub bottom_mm: f64,
    pub top_mm: f64,
    pub occluded_0_deg: f64,
    pub occluded_45_deg: f64,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for OcclusionHeightBand {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonnegative("occlusion.height_bands.bottom_mm", self.bottom_mm)?;
        check_positive("occlusion.height_bands.top_mm", self.top_mm)?;
        check_between("occlusion.height_bands.occluded_0_deg", self.occluded_0_deg, 0.0, 1.0)?;
        check_between("occlusion.height_bands.occluded_45_deg", self.occluded_45_deg, 0.0, 1.0)?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Occlusion {
    pub angles_deg: Vec<f64>,
    pub occluded: Vec<f64>,
    pub thickness_mm: f64,
    pub step_mm: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub height_bands: Option<Vec<OcclusionHeightBand>>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for Occlusion {
    fn validate(&self) -> Result<(), ContractError> {
        for &a in &self.angles_deg {
            check_finite("occlusion.angles_deg", a)?;
        }
        for &o in &self.occluded {
            check_between("occlusion.occluded", o, 0.0, 1.0)?;
        }
        check_positive("occlusion.thickness_mm", self.thickness_mm)?;
        check_positive("occlusion.step_mm", self.step_mm)?;
        if let Some(ref bands) = self.height_bands {
            for b in bands {
                b.validate()?;
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Metrics {
    pub metal_area_mm2: f64,
    pub open_area_percent: f64,
    pub mass_kg: f64,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub centroid_mm: OptionalField<Point2>,
    pub cut_length_mm: f64,
    pub metal_components: u64,
    pub holes: u64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub closed_cut_contours: Option<u64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub occlusion: Option<Occlusion>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for Metrics {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonnegative("metrics.metal_area_mm2", self.metal_area_mm2)?;
        check_between("metrics.open_area_percent", self.open_area_percent, 0.0, 100.0)?;
        check_nonnegative("metrics.mass_kg", self.mass_kg)?;
        if let Some(c) = self.centroid_mm.as_option() {
            check_finite("metrics.centroid_mm[0]", c[0])?;
            check_finite("metrics.centroid_mm[1]", c[1])?;
        }
        check_nonnegative("metrics.cut_length_mm", self.cut_length_mm)?;
        if let Some(ref occ) = self.occlusion {
            occ.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Roundtrip {
    pub passed: bool,
    pub symmetric_difference_mm2: f64,
    pub boundary_deviation_mm: f64,
    pub tolerance_mm: f64,
    pub topology_before: [u64; 2],
    pub topology_after: [u64; 2],
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for Roundtrip {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonnegative("roundtrip.symmetric_difference_mm2", self.symmetric_difference_mm2)?;
        check_nonnegative("roundtrip.boundary_deviation_mm", self.boundary_deviation_mm)?;
        check_positive("roundtrip.tolerance_mm", self.tolerance_mm)?;
        Ok(())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum VerdictStatus {
    Ok,
    Review,
    Blocked,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum VerdictSource {
    Confirmed,
    Declared,
    Default,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum VerdictCriterion {
    Cutting,
    Stiffness,
    Flatness,
    Format,
    Thickness,
    Handling,
}

pub const VERDICT_CRITERIA_ORDER: [VerdictCriterion; 6] = [
    VerdictCriterion::Cutting,
    VerdictCriterion::Stiffness,
    VerdictCriterion::Flatness,
    VerdictCriterion::Format,
    VerdictCriterion::Thickness,
    VerdictCriterion::Handling,
];

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct VerdictLine {
    pub criterion: VerdictCriterion,
    pub label: String,
    pub status: VerdictStatus,
    pub status_label: String,
    pub source: VerdictSource,
    pub source_text: String,
    pub finding_indices: Vec<u64>,
    pub codes: Vec<String>,
    pub detail: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for VerdictLine {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("verdict_line.label", &self.label)?;
        check_nonempty("verdict_line.status_label", &self.status_label)?;
        check_nonempty("verdict_line.source_text", &self.source_text)?;
        for c in &self.codes {
            check_nonempty("verdict_line.codes", c)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Verdict {
    pub schema_version: u8,
    pub status: VerdictStatus,
    pub label: String,
    pub source: VerdictSource,
    pub criteria: Vec<VerdictLine>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for Verdict {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("verdict.schema_version", "must be 1"));
        }
        check_nonempty("verdict.label", &self.label)?;
        if self.criteria.len() != VERDICT_CRITERIA_ORDER.len()
            || self
                .criteria
                .iter()
                .zip(VERDICT_CRITERIA_ORDER)
                .any(|(line, expected)| line.criterion != expected)
        {
            return Err(ContractError::validation(
                "verdict.criteria",
                "must contain the 6 criteria in canonical order",
            ));
        }
        for line in &self.criteria {
            line.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct GeometryAnalysis {
    pub geometry_status: GeometryStatus,
    pub manufacturing_status: String,
    pub mechanical_status: String,
    pub metrics: Metrics,
    pub findings: Vec<Finding>,
    pub limitations: Vec<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub verdict: Option<Verdict>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for GeometryAnalysis {
    fn validate(&self) -> Result<(), ContractError> {
        if self.manufacturing_status != "not_evaluated_supplier_profile_unconfirmed" {
            return Err(ContractError::validation(
                "geometry.manufacturing_status",
                "unexpected manufacturing_status literal",
            ));
        }
        if self.mechanical_status != "not_evaluated" {
            return Err(ContractError::validation(
                "geometry.mechanical_status",
                "must be 'not_evaluated'",
            ));
        }
        self.metrics.validate()?;
        for f in &self.findings {
            f.validate()?;
        }
        if let Some(ref v) = self.verdict {
            v.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PanelReport {
    pub index: u8,
    pub geometry_status: GeometryStatus,
    pub manufacturing_status: String,
    pub mechanical_status: String,
    pub metrics: Metrics,
    pub findings: Vec<Finding>,
    pub limitations: Vec<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub verdict: Option<Verdict>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub geometry_sha256: Option<String>,
    pub preview_svg: String,
    pub report_path: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub dxf_roundtrip: Option<Roundtrip>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub dxf_file: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub dxf_sha256: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub export_purpose: Option<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for PanelReport {
    fn validate(&self) -> Result<(), ContractError> {
        check_panel("panel_report.index", self.index)?;
        if self.manufacturing_status != "not_evaluated_supplier_profile_unconfirmed" {
            return Err(ContractError::validation(
                "panel_report.manufacturing_status",
                "unexpected manufacturing_status literal",
            ));
        }
        if self.mechanical_status != "not_evaluated" {
            return Err(ContractError::validation(
                "panel_report.mechanical_status",
                "must be 'not_evaluated'",
            ));
        }
        self.metrics.validate()?;
        for f in &self.findings {
            f.validate()?;
        }
        if let Some(ref v) = self.verdict {
            v.validate()?;
        }
        if let Some(ref h) = self.geometry_sha256 {
            check_sha256("panel_report.geometry_sha256", h)?;
        }
        check_nonempty("panel_report.preview_svg", &self.preview_svg)?;
        if let Some(ref rt) = self.dxf_roundtrip {
            rt.validate()?;
        }
        if let Some(ref f) = self.dxf_file {
            check_nonempty("panel_report.dxf_file", f)?;
        }
        if let Some(ref h) = self.dxf_sha256 {
            check_sha256("panel_report.dxf_sha256", h)?;
        }
        if let Some(ref purpose) = self.export_purpose {
            if purpose != "review_only_not_approved_for_manufacturing" {
                return Err(ContractError::validation(
                    "panel_report.export_purpose",
                    "unexpected export_purpose literal",
                ));
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BridgeParams {
    pub start: Point2,
    pub end: Point2,
    pub width_mm: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub center: Option<Point2>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub radius_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub amount_mm: Option<f64>,
}

impl Validate for BridgeParams {
    fn validate(&self) -> Result<(), ContractError> {
        for c in [self.start[0], self.start[1], self.end[0], self.end[1]] {
            check_finite("bridge.point", c)?;
        }
        check_positive("bridge.width_mm", self.width_mm)?;
        if let Some(v) = self.radius_mm {
            check_positive("bridge.radius_mm", v)?;
        }
        if let Some(v) = self.amount_mm {
            check_positive("bridge.amount_mm", v)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ThickenParams {
    pub center: Point2,
    pub radius_mm: f64,
    pub amount_mm: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub start: Option<Point2>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub end: Option<Point2>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub width_mm: Option<f64>,
}

impl Validate for ThickenParams {
    fn validate(&self) -> Result<(), ContractError> {
        check_finite("thicken.center[0]", self.center[0])?;
        check_finite("thicken.center[1]", self.center[1])?;
        check_positive("thicken.radius_mm", self.radius_mm)?;
        check_positive("thicken.amount_mm", self.amount_mm)?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RemoveHoleParams {
    pub center: Point2,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub start: Option<Point2>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub end: Option<Point2>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub width_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub radius_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub amount_mm: Option<f64>,
}

impl Validate for RemoveHoleParams {
    fn validate(&self) -> Result<(), ContractError> {
        check_finite("remove_hole.center[0]", self.center[0])?;
        check_finite("remove_hole.center[1]", self.center[1])?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SimplifyParams {
    pub tolerance_mm: f64,
}

impl Validate for SimplifyParams {
    fn validate(&self) -> Result<(), ContractError> {
        check_positive("simplify.tolerance_mm", self.tolerance_mm)
    }
}

/// The drawing traced again from the image a mask project keeps.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RetraceParams {
    pub image_sha256: String,
    /// Corrections made since the image was traced: they leave the drawing.
    pub corrections: u64,
    pub cleaned_detail_mm: Option<f64>,
}

impl Validate for RetraceParams {
    fn validate(&self) -> Result<(), ContractError> {
        check_sha256("retrace.image_sha256", &self.image_sha256)?;
        match self.cleaned_detail_mm {
            Some(detail) => check_positive("retrace.cleaned_detail_mm", detail),
            None => Ok(()),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SpecksParams {
    pub area_mm2: f64,
    pub count: u64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BridgeGroupParams {
    pub bridges: Vec<BridgeParams>,
    /// Detached specks taken out first; the group may then need no bridge at all.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub specks: Option<SpecksParams>,
}

impl Validate for BridgeGroupParams {
    fn validate(&self) -> Result<(), ContractError> {
        if let Some(specks) = &self.specks {
            if specks.count == 0 || !specks.area_mm2.is_finite() || specks.area_mm2 <= 0.0 {
                return Err(ContractError::validation("bridge_group.specks", "must describe removed specks"));
            }
        }
        if (self.bridges.is_empty() && self.specks.is_none()) || self.bridges.len() > 64 {
            return Err(ContractError::validation(
                "bridge_group.bridges",
                "must contain 1..=64 bridges",
            ));
        }
        for b in &self.bridges {
            b.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ReinforceJunctionParams {
    pub zone_mm: RectMm,
    pub fillet_radius_mm: f64,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub fill_mm: OptionalField<RectMm>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub preserved_zones: Option<Vec<RectMm>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub reject_if_aggravated: Option<bool>,
}

impl Validate for ReinforceJunctionParams {
    fn validate(&self) -> Result<(), ContractError> {
        check_rect("reinforce_junction.zone_mm", self.zone_mm)?;
        check_between("reinforce_junction.fillet_radius_mm", self.fillet_radius_mm, 0.5, 25.0)?;
        if let Some(&fill) = self.fill_mm.as_option() {
            check_rect("reinforce_junction.fill_mm", fill)?;
        }
        if let Some(ref zones) = self.preserved_zones {
            if zones.len() > 16 {
                return Err(ContractError::validation(
                    "reinforce_junction.preserved_zones",
                    "max 16 preserved zones",
                ));
            }
            for &z in zones {
                check_rect("reinforce_junction.preserved_zones", z)?;
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct JunctionSummary {
    pub mass_delta_g: f64,
    pub cut_length_delta_mm: f64,
    pub outside_zone_change_mm2: f64,
    pub preserved_change_mm2: f64,
    pub preserved_zones_intact: bool,
    pub target_findings_before: u64,
    pub target_findings_after: u64,
    pub errors_before: u64,
    pub errors_after: u64,
    pub new_findings: BTreeMap<String, u64>,
    pub resolved_findings: BTreeMap<String, u64>,
    pub aggravates_target: bool,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for JunctionSummary {
    fn validate(&self) -> Result<(), ContractError> {
        check_finite("junction_summary.mass_delta_g", self.mass_delta_g)?;
        check_finite("junction_summary.cut_length_delta_mm", self.cut_length_delta_mm)?;
        check_nonnegative("junction_summary.outside_zone_change_mm2", self.outside_zone_change_mm2)?;
        check_nonnegative("junction_summary.preserved_change_mm2", self.preserved_change_mm2)?;
        for &count in self.new_findings.values() {
            if count == 0 {
                return Err(ContractError::validation("junction_summary.new_findings", "counts must be > 0"));
            }
        }
        for &count in self.resolved_findings.values() {
            if count == 0 {
                return Err(ContractError::validation("junction_summary.resolved_findings", "counts must be > 0"));
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ChangeMetrics {
    pub boundary_deviation_mm: f64,
    pub vertices_before: u64,
    pub vertices_after: u64,
    pub difference_fraction_of_metal: f64,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for ChangeMetrics {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonnegative("change_metrics.boundary_deviation_mm", self.boundary_deviation_mm)?;
        check_nonnegative("change_metrics.difference_fraction_of_metal", self.difference_fraction_of_metal)?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AiRetouchParams {
    pub zone_mm: RectMm,
    pub source_sha256: String,
    pub provider: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub threshold: Option<u16>,
    pub black_is_metal: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub preserved_zones: Option<Vec<RectMm>>,
    pub enforce_nominal_metal: bool,
    pub reject_if_aggravated: bool,
}

impl Validate for AiRetouchParams {
    fn validate(&self) -> Result<(), ContractError> {
        check_rect("ai_retouch.zone_mm", self.zone_mm)?;
        check_sha256("ai_retouch.source_sha256", &self.source_sha256)?;
        if !matches!(self.provider.as_str(), "chatgpt_image" | "comfyui" | "manual") {
            return Err(ContractError::validation(
                "ai_retouch.provider",
                "must be chatgpt_image, comfyui, or manual",
            ));
        }
        if let Some(t) = self.threshold {
            if t > 254 {
                return Err(ContractError::validation("ai_retouch.threshold", "must be in 0..=254"));
            }
        }
        if let Some(ref zones) = self.preserved_zones {
            if zones.len() > 16 {
                return Err(ContractError::validation(
                    "ai_retouch.preserved_zones",
                    "max 16 preserved zones",
                ));
            }
            for &z in zones {
                check_rect("ai_retouch.preserved_zones", z)?;
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum ReinforcementStep {
    Bridge { points: Vec<Point2>, width_mm: f64, fillet_radius_mm: f64 },
    Fillet { center: Point2, radius_mm: f64, fillet_radius_mm: f64 },
    Thicken { center: Point2, radius_mm: f64, amount_mm: f64 },
    Offset { amount_mm: f64 },
    Fill { point: Point2 },
}

impl Validate for ReinforcementStep {
    fn validate(&self) -> Result<(), ContractError> {
        match self {
            Self::Bridge { points, width_mm, fillet_radius_mm } => {
                if !(2..=8).contains(&points.len()) {
                    return Err(ContractError::validation("reinforcement_step.points", "2 to 8 points"));
                }
                for p in points {
                    check_finite("reinforcement_step.points", p[0])?;
                    check_finite("reinforcement_step.points", p[1])?;
                }
                check_positive("reinforcement_step.width_mm", *width_mm)?;
                check_between("reinforcement_step.fillet_radius_mm", *fillet_radius_mm, 0.0, 25.0)
            }
            Self::Fillet { center, radius_mm, fillet_radius_mm } => {
                check_finite("reinforcement_step.center", center[0])?;
                check_finite("reinforcement_step.center", center[1])?;
                check_positive("reinforcement_step.radius_mm", *radius_mm)?;
                check_between("reinforcement_step.fillet_radius_mm", *fillet_radius_mm, 0.5, 25.0)
            }
            Self::Thicken { center, radius_mm, amount_mm } => {
                check_finite("reinforcement_step.center", center[0])?;
                check_finite("reinforcement_step.center", center[1])?;
                check_positive("reinforcement_step.radius_mm", *radius_mm)?;
                check_positive("reinforcement_step.amount_mm", *amount_mm)
            }
            Self::Offset { amount_mm } => check_between("reinforcement_step.amount_mm", *amount_mm, 0.05, 3.0),
            Self::Fill { point } => {
                check_finite("reinforcement_step.point", point[0])?;
                check_finite("reinforcement_step.point", point[1])
            }
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ReinforcementSetParams {
    pub steps: Vec<ReinforcementStep>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub preserved_zones: Option<Vec<RectMm>>,
}

impl Validate for ReinforcementSetParams {
    fn validate(&self) -> Result<(), ContractError> {
        if !(1..=16).contains(&self.steps.len()) {
            return Err(ContractError::validation("reinforcement_set.steps", "1 to 16 steps"));
        }
        for step in &self.steps {
            step.validate()?;
        }
        if let Some(ref zones) = self.preserved_zones {
            if zones.len() > 16 {
                return Err(ContractError::validation(
                    "reinforcement_set.preserved_zones",
                    "max 16 preserved zones",
                ));
            }
            for &z in zones {
                check_rect("reinforcement_set.preserved_zones", z)?;
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ReinforcementCheck {
    pub mesh_mm: f64,
    pub baseline_mm: f64,
    pub final_mm: f64,
    pub improvement_percent: f64,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

/// Screening rounds and run summaries stay in `extra`; the verified deflections are typed.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ReinforcementSearchReport {
    pub schema_version: u8,
    pub solver: String,
    pub screen_mesh_mm: f64,
    pub verify_meshes_mm: Vec<f64>,
    pub target_mm: Option<f64>,
    pub baseline_screen_mm: f64,
    pub final_screen_mm: f64,
    pub verification: Vec<ReinforcementCheck>,
    pub meets_target: Option<bool>,
    pub stop_reason: String,
    pub added_mass_g: f64,
    pub work_directory: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for ReinforcementSearchReport {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("reinforcement_search.schema_version", "must be 1"));
        }
        if !matches!(self.solver.as_str(), "calculix" | "aster") {
            return Err(ContractError::validation("reinforcement_search.solver", "calculix or aster"));
        }
        check_positive("reinforcement_search.screen_mesh_mm", self.screen_mesh_mm)?;
        if !(1..=2).contains(&self.verify_meshes_mm.len()) || self.verification.len() != self.verify_meshes_mm.len() {
            return Err(ContractError::validation(
                "reinforcement_search.verification",
                "one check per verification mesh",
            ));
        }
        for (check, &mesh) in self.verification.iter().zip(&self.verify_meshes_mm) {
            check_positive("reinforcement_search.verify_meshes_mm", mesh)?;
            if check.mesh_mm != mesh {
                return Err(ContractError::validation("reinforcement_search.verification", "mesh order"));
            }
            check_nonnegative("reinforcement_search.verification.baseline_mm", check.baseline_mm)?;
            check_nonnegative("reinforcement_search.verification.final_mm", check.final_mm)?;
            check_finite("reinforcement_search.verification.improvement_percent", check.improvement_percent)?;
        }
        if let Some(target) = self.target_mm {
            check_positive("reinforcement_search.target_mm", target)?;
        }
        check_nonnegative("reinforcement_search.baseline_screen_mm", self.baseline_screen_mm)?;
        check_nonnegative("reinforcement_search.final_screen_mm", self.final_screen_mm)?;
        if !matches!(self.stop_reason.as_str(), "target_reached" | "no_gain" | "no_candidate" | "max_rounds") {
            return Err(ContractError::validation("reinforcement_search.stop_reason", "unknown stop reason"));
        }
        check_nonnegative("reinforcement_search.added_mass_g", self.added_mass_g)?;
        check_nonempty("reinforcement_search.work_directory", &self.work_directory)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RetouchArchiveSummary {
    pub archive_path: String,
    pub source_sha256: String,
    pub brief_sha256: Option<String>,
    pub provider: String,
    pub discarded_outside_drift_mm2: f64,
    pub nominal_restored_mm2: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub seam_restored_mm2: Option<f64>,
    pub tracing_threshold: Option<u16>,
    pub pixels: Option<[u64; 2]>,
    pub traced_pixels: Option<[u64; 2]>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for RetouchArchiveSummary {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("retouch_archive.archive_path", &self.archive_path)?;
        check_sha256("retouch_archive.source_sha256", &self.source_sha256)?;
        if let Some(ref b) = self.brief_sha256 {
            check_sha256("retouch_archive.brief_sha256", b)?;
        }
        if !matches!(self.provider.as_str(), "chatgpt_image" | "comfyui" | "manual") {
            return Err(ContractError::validation("retouch_archive.provider", "invalid provider"));
        }
        check_nonnegative(
            "retouch_archive.discarded_outside_drift_mm2",
            self.discarded_outside_drift_mm2,
        )?;
        check_nonnegative("retouch_archive.nominal_restored_mm2", self.nominal_restored_mm2)?;
        if let Some(area) = self.seam_restored_mm2 {
            check_nonnegative("retouch_archive.seam_restored_mm2", area)?;
        }
        if let Some(t) = self.tracing_threshold {
            if t > 254 {
                return Err(ContractError::validation("retouch_archive.tracing_threshold", "must be in 0..=254"));
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "operation", content = "parameters", rename_all = "snake_case")]
pub enum CorrectionPayload {
    Bridge(BridgeParams),
    Thicken(ThickenParams),
    RemoveHole(RemoveHoleParams),
    SimplifyContours(SimplifyParams),
    BridgeGroup(BridgeGroupParams),
    ReinforceJunction(ReinforceJunctionParams),
    AiRetouch(AiRetouchParams),
    ReinforcementSet(ReinforcementSetParams),
    Retrace(RetraceParams),
}

impl Validate for CorrectionPayload {
    fn validate(&self) -> Result<(), ContractError> {
        match self {
            Self::Bridge(p) => p.validate(),
            Self::Thicken(p) => p.validate(),
            Self::RemoveHole(p) => p.validate(),
            Self::SimplifyContours(p) => p.validate(),
            Self::BridgeGroup(p) => p.validate(),
            Self::ReinforceJunction(p) => p.validate(),
            Self::AiRetouch(p) => p.validate(),
            Self::ReinforcementSet(p) => p.validate(),
            Self::Retrace(p) => p.validate(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CorrectionPreview {
    pub schema_version: u8,
    pub purpose: String,
    pub persisted: bool,
    pub base_revision: String,
    #[serde(flatten)]
    pub correction: CorrectionPayload,
    pub change_metrics: ChangeMetrics,
    pub panel: u8,
    pub difference_area_mm2: f64,
    pub added_metal_mm2: f64,
    pub removed_metal_mm2: f64,
    pub before: GeometryAnalysis,
    pub after: GeometryAnalysis,
    pub preview_svg: String,
    pub added_svg: String,
    pub removed_svg: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub junction_summary: Option<JunctionSummary>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub retouch_archive: Option<RetouchArchiveSummary>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub preserved_zones: Option<Vec<RectMm>>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CorrectionPreview {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("correction_preview.schema_version", "must be 1"));
        }
        if self.purpose != "transient_preview_not_a_revision" {
            return Err(ContractError::validation("correction_preview.purpose", "unexpected literal"));
        }
        if self.persisted {
            return Err(ContractError::validation("correction_preview.persisted", "must be false"));
        }
        check_nonempty("correction_preview.base_revision", &self.base_revision)?;
        self.correction.validate()?;
        self.change_metrics.validate()?;
        check_panel("correction_preview.panel", self.panel)?;
        check_nonnegative("correction_preview.difference_area_mm2", self.difference_area_mm2)?;
        check_nonnegative("correction_preview.added_metal_mm2", self.added_metal_mm2)?;
        check_nonnegative("correction_preview.removed_metal_mm2", self.removed_metal_mm2)?;
        self.before.validate()?;
        self.after.validate()?;
        check_nonempty("correction_preview.preview_svg", &self.preview_svg)?;
        if let Some(ref js) = self.junction_summary {
            js.validate()?;
        }
        if let Some(ref ra) = self.retouch_archive {
            ra.validate()?;
        }
        if let Some(ref zones) = self.preserved_zones {
            if zones.len() > 16 {
                return Err(ContractError::validation(
                    "correction_preview.preserved_zones",
                    "at most 16 rectangles",
                ));
            }
            for z in zones {
                check_rect("correction_preview.preserved_zones", *z)?;
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CorrectionProposal {
    pub schema_version: u8,
    pub id: String,
    pub purpose: String,
    pub base_revision: String,
    pub base_source_sha256: String,
    pub geometry_sha256: String,
    #[serde(flatten)]
    pub correction: CorrectionPayload,
    pub change_metrics: ChangeMetrics,
    pub panel: u8,
    pub difference_area_mm2: f64,
    pub added_metal_mm2: f64,
    pub removed_metal_mm2: f64,
    pub before: GeometryAnalysis,
    pub after: GeometryAnalysis,
    pub preview_svg: String,
    pub added_svg: String,
    pub removed_svg: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub junction_summary: Option<JunctionSummary>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub retouch_archive: Option<RetouchArchiveSummary>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub reinforcement_search: Option<ReinforcementSearchReport>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub preserved_zones: Option<Vec<RectMm>>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CorrectionProposal {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("correction_proposal.schema_version", "must be 1"));
        }
        check_nonempty("correction_proposal.id", &self.id)?;
        if self.purpose != "proposal_only_not_applied" {
            return Err(ContractError::validation("correction_proposal.purpose", "unexpected literal"));
        }
        check_nonempty("correction_proposal.base_revision", &self.base_revision)?;
        check_sha256("correction_proposal.base_source_sha256", &self.base_source_sha256)?;
        check_sha256("correction_proposal.geometry_sha256", &self.geometry_sha256)?;
        self.correction.validate()?;
        self.change_metrics.validate()?;
        check_panel("correction_proposal.panel", self.panel)?;
        check_nonnegative("correction_proposal.difference_area_mm2", self.difference_area_mm2)?;
        check_nonnegative("correction_proposal.added_metal_mm2", self.added_metal_mm2)?;
        check_nonnegative("correction_proposal.removed_metal_mm2", self.removed_metal_mm2)?;
        self.before.validate()?;
        self.after.validate()?;
        check_nonempty("correction_proposal.preview_svg", &self.preview_svg)?;
        if let Some(ref js) = self.junction_summary {
            js.validate()?;
        }
        if let Some(ref ra) = self.retouch_archive {
            ra.validate()?;
        }
        if let Some(ref rs) = self.reinforcement_search {
            rs.validate()?;
        }
        if let Some(ref zones) = self.preserved_zones {
            if zones.len() > 16 {
                return Err(ContractError::validation(
                    "correction_proposal.preserved_zones",
                    "at most 16 rectangles",
                ));
            }
            for z in zones {
                check_rect("correction_proposal.preserved_zones", *z)?;
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum JunctionVariantStatus {
    Proposed,
    Rejected,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct JunctionVariant {
    pub label: String,
    pub fillet_radius_mm: f64,
    pub status: JunctionVariantStatus,
    pub proposal: Option<CorrectionProposal>,
    pub error: Option<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for JunctionVariant {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("junction_variant.label", &self.label)?;
        check_positive("junction_variant.fillet_radius_mm", self.fillet_radius_mm)?;
        if let Some(ref p) = self.proposal {
            p.validate()?;
        }
        if let Some(ref e) = self.error {
            check_nonempty("junction_variant.error", e)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct JunctionVariants {
    pub schema_version: u8,
    pub purpose: String,
    pub base_revision: String,
    pub panel: u8,
    pub zone_mm: RectMm,
    pub original: GeometryAnalysis,
    pub variants: Vec<JunctionVariant>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for JunctionVariants {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("junction_variants.schema_version", "must be 1"));
        }
        if self.purpose != "junction_variants_comparison" {
            return Err(ContractError::validation("junction_variants.purpose", "unexpected literal"));
        }
        check_nonempty("junction_variants.base_revision", &self.base_revision)?;
        check_panel("junction_variants.panel", self.panel)?;
        check_rect("junction_variants.zone_mm", self.zone_mm)?;
        self.original.validate()?;
        if self.variants.is_empty() || self.variants.len() > 4 {
            return Err(ContractError::validation(
                "junction_variants.variants",
                "must contain 1..=4 variants",
            ));
        }
        for v in &self.variants {
            v.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PrivacyBreakdown {
    pub blocked_by_metal: f64,
    pub through_cutout: f64,
    pub through_gap: f64,
    pub around_frame: f64,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for PrivacyBreakdown {
    fn validate(&self) -> Result<(), ContractError> {
        check_between("privacy.breakdown.blocked_by_metal", self.blocked_by_metal, 0.0, 1.0)?;
        check_between("privacy.breakdown.through_cutout", self.through_cutout, 0.0, 1.0)?;
        check_between("privacy.breakdown.through_gap", self.through_gap, 0.0, 1.0)?;
        check_between("privacy.breakdown.around_frame", self.around_frame, 0.0, 1.0)?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PrivacyPanelResult {
    pub panel: u8,
    pub metal_ratio: f64,
    pub target_share: f64,
    pub visible_fraction: Option<f64>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for PrivacyPanelResult {
    fn validate(&self) -> Result<(), ContractError> {
        check_panel("privacy.by_panel.panel", self.panel)?;
        check_between("privacy.by_panel.metal_ratio", self.metal_ratio, 0.0, 1.0)?;
        check_between("privacy.by_panel.target_share", self.target_share, 0.0, 1.0)?;
        if let Some(vf) = self.visible_fraction {
            check_between("privacy.by_panel.visible_fraction", vf, 0.0, 1.0)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PrivacyScene {
    pub panels: u64,
    pub panel_width_mm: f64,
    pub panel_height_mm: f64,
    pub thickness_mm: f64,
    pub gap_mm: f64,
    pub post_width_mm: f64,
    pub ground_clearance_mm: f64,
    pub assembly_width_mm: f64,
    pub observer_distance_mm: f64,
    pub observer_eye_mm: f64,
    pub observer_x_mm: f64,
    pub target_distance_mm: f64,
    pub target_width_mm: f64,
    pub target_bottom_mm: f64,
    pub target_top_mm: f64,
    pub target_x_mm: f64,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for PrivacyScene {
    fn validate(&self) -> Result<(), ContractError> {
        if self.panels == 0 {
            return Err(ContractError::validation("privacy.scene.panels", "must be > 0"));
        }
        check_positive("privacy.scene.panel_width_mm", self.panel_width_mm)?;
        check_positive("privacy.scene.panel_height_mm", self.panel_height_mm)?;
        check_positive("privacy.scene.thickness_mm", self.thickness_mm)?;
        check_nonnegative("privacy.scene.gap_mm", self.gap_mm)?;
        check_nonnegative("privacy.scene.post_width_mm", self.post_width_mm)?;
        check_nonnegative("privacy.scene.ground_clearance_mm", self.ground_clearance_mm)?;
        check_positive("privacy.scene.assembly_width_mm", self.assembly_width_mm)?;
        check_positive("privacy.scene.observer_distance_mm", self.observer_distance_mm)?;
        check_positive("privacy.scene.observer_eye_mm", self.observer_eye_mm)?;
        check_finite("privacy.scene.observer_x_mm", self.observer_x_mm)?;
        check_positive("privacy.scene.target_distance_mm", self.target_distance_mm)?;
        check_positive("privacy.scene.target_width_mm", self.target_width_mm)?;
        check_nonnegative("privacy.scene.target_bottom_mm", self.target_bottom_mm)?;
        check_positive("privacy.scene.target_top_mm", self.target_top_mm)?;
        check_finite("privacy.scene.target_x_mm", self.target_x_mm)?;
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PrivacyLimit {
    pub sense: String,
    pub visible_percent: f64,
    pub tolerance_points: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PrivacySituation {
    pub name: String,
    pub limit: Option<PrivacyLimit>,
    pub verdict: String,
    pub margin_points: Option<f64>,
    pub visible_fraction: f64,
    pub breakdown: PrivacyBreakdown,
    pub by_panel: Vec<PrivacyPanelResult>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

fn check_privacy_verdict(field: &str, value: &str) -> Result<(), ContractError> {
    if !["undefined", "met", "review", "missed"].contains(&value) {
        return Err(ContractError::validation(field, "unexpected literal"));
    }
    Ok(())
}

impl Validate for PrivacySituation {
    fn validate(&self) -> Result<(), ContractError> {
        check_privacy_verdict("privacy.situation.verdict", &self.verdict)?;
        check_between("privacy.situation.visible_fraction", self.visible_fraction, 0.0, 1.0)?;
        if let Some(limit) = &self.limit {
            if !["at_most", "at_least"].contains(&limit.sense.as_str()) {
                return Err(ContractError::validation("privacy.limit.sense", "unexpected literal"));
            }
            check_between("privacy.limit.visible_percent", limit.visible_percent, 0.0, 100.0)?;
            check_between("privacy.limit.tolerance_points", limit.tolerance_points, 0.0, 50.0)?;
        }
        // Without a limit there is a measurement and no verdict.
        if self.limit.is_none() != (self.verdict == "undefined") || self.limit.is_none() != self.margin_points.is_none() {
            return Err(ContractError::validation("privacy.situation.verdict", "must match the limit"));
        }
        self.breakdown.validate()?;
        for p in &self.by_panel {
            p.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PrivacyMeasurement {
    pub current: bool,
    pub stale_reason: Option<String>,
    pub verdict: String,
    pub least_favourable: u64,
    pub situations: Vec<PrivacySituation>,
    pub metal_ratio: f64,
    pub visible_fraction: f64,
    pub occluded_fraction: f64,
    pub scene: PrivacyScene,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for PrivacyMeasurement {
    fn validate(&self) -> Result<(), ContractError> {
        check_privacy_verdict("privacy.verdict", &self.verdict)?;
        if self.situations.is_empty()
            || self.situations.len() > 8
            || self.least_favourable >= self.situations.len() as u64
        {
            return Err(ContractError::validation("privacy.situations", "1 to 8, with the least favourable among them"));
        }
        for situation in &self.situations {
            situation.validate()?;
        }
        check_between("privacy.metal_ratio", self.metal_ratio, 0.0, 1.0)?;
        check_between("privacy.visible_fraction", self.visible_fraction, 0.0, 1.0)?;
        check_between("privacy.occluded_fraction", self.occluded_fraction, 0.0, 1.0)?;
        self.scene.validate()
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PrivacySightlines {
    pub schema_version: u8,
    pub purpose: String,
    pub measurement: PrivacyMeasurement,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for PrivacySightlines {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 2 {
            return Err(ContractError::validation("privacy.schema_version", "must be 2"));
        }
        if self.purpose != "geometric_privacy_sightlines" {
            return Err(ContractError::validation("privacy.purpose", "unexpected literal"));
        }
        self.measurement.validate()
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CuttingSpec {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub protected_zones: Option<Vec<RectMm>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub stock_reference: Option<String>,
    pub width_mm: f64,
    pub height_mm: f64,
    pub thickness_mm: f64,
    pub bridge_mm: f64,
    pub hole_mm: f64,
    pub border_mm: f64,
    pub tolerance_mm: f64,
    pub process: String,
    pub material: String,
    pub supplier: String,
}

impl Validate for CuttingSpec {
    fn validate(&self) -> Result<(), ContractError> {
        check_positive("cutting_spec.width_mm", self.width_mm)?;
        check_positive("cutting_spec.height_mm", self.height_mm)?;
        check_positive("cutting_spec.thickness_mm", self.thickness_mm)?;
        check_positive("cutting_spec.bridge_mm", self.bridge_mm)?;
        check_positive("cutting_spec.hole_mm", self.hole_mm)?;
        check_positive("cutting_spec.border_mm", self.border_mm)?;
        check_positive("cutting_spec.tolerance_mm", self.tolerance_mm)?;
        if !matches!(self.process.as_str(), "laser" | "plasma" | "to_confirm") {
            return Err(ContractError::validation("cutting_spec.process", "invalid process"));
        }
        check_nonempty("cutting_spec.material", &self.material)?;
        check_nonempty("cutting_spec.supplier", &self.supplier)?;
        if let Some(ref zones) = self.protected_zones {
            if zones.len() > 16 {
                return Err(ContractError::validation("cutting_spec.protected_zones", "max 16 zones"));
            }
            for &z in zones {
                check_rect("cutting_spec.protected_zones", z)?;
            }
        }
        let min_dim = self.width_mm.min(self.height_mm);
        if self.bridge_mm.max(self.hole_mm).max(self.border_mm) * 2.0 >= min_dim {
            return Err(ContractError::validation(
                "cutting_spec",
                "2 * max(bridge, hole, border) must be < min(width, height)",
            ));
        }
        if self.tolerance_mm > min_dim / 100.0 {
            return Err(ContractError::validation(
                "cutting_spec.tolerance_mm",
                "must be <= min(width, height) / 100",
            ));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SvgCheck {
    pub geometry_status: GeometryStatus,
    pub manufacturing_status: String,
    pub mechanical_status: String,
    pub metrics: Metrics,
    pub findings: Vec<Finding>,
    pub limitations: Vec<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub verdict: Option<Verdict>,
    pub preview_svg: String,
    pub source_sha256: String,
    pub settings: Settings,
    pub spec: CuttingSpec,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for SvgCheck {
    fn validate(&self) -> Result<(), ContractError> {
        if self.manufacturing_status != "not_evaluated_supplier_profile_unconfirmed" {
            return Err(ContractError::validation("svg_check.manufacturing_status", "unexpected literal"));
        }
        if self.mechanical_status != "not_evaluated" {
            return Err(ContractError::validation("svg_check.mechanical_status", "must be 'not_evaluated'"));
        }
        self.metrics.validate()?;
        for f in &self.findings {
            f.validate()?;
        }
        if let Some(ref v) = self.verdict {
            v.validate()?;
        }
        check_nonempty("svg_check.preview_svg", &self.preview_svg)?;
        if self.preview_svg.len() > 300_000 {
            return Err(ContractError::validation("svg_check.preview_svg", "exceeds 300 KB"));
        }
        check_sha256("svg_check.source_sha256", &self.source_sha256)?;
        self.settings.validate()?;
        self.spec.validate()?;
        Ok(())
    }
}

fn check_unit_fraction(field: &str, value: f64) -> Result<(), ContractError> {
    check_nonnegative(field, value)?;
    if value > 1.0 {
        return Err(ContractError::validation(field, "must be <= 1.0"));
    }
    Ok(())
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompositionCard {
    pub svg: String,
    pub metal_ratio: f64,
    pub open_area_percent: f64,
    pub mass_kg: f64,
    pub cut_length_mm: f64,
    pub closed_contours: u64,
    pub findings_count: u64,
    pub findings_codes: Vec<String>,
    pub band_metal_ratios: [f64; 3],
    pub normalized_sha256: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CompositionCard {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("composition_card.svg", &self.svg)?;
        check_unit_fraction("composition_card.metal_ratio", self.metal_ratio)?;
        check_nonnegative("composition_card.open_area_percent", self.open_area_percent)?;
        if self.open_area_percent > 100.0 {
            return Err(ContractError::validation("composition_card.open_area_percent", "must be <= 100"));
        }
        check_nonnegative("composition_card.mass_kg", self.mass_kg)?;
        check_nonnegative("composition_card.cut_length_mm", self.cut_length_mm)?;
        for r in self.band_metal_ratios {
            check_unit_fraction("composition_card.band_metal_ratios", r)?;
        }
        check_sha256("composition_card.normalized_sha256", &self.normalized_sha256)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompositionConsequences {
    pub metal_ratio_delta: f64,
    pub mass_delta_kg: f64,
    pub piercings_delta: i64,
    pub cut_length_delta_mm: f64,
    pub findings_delta: i64,
    pub modified_area_mm2: f64,
    pub modified_area_percent: f64,
    pub modified_bands: Vec<String>,
    pub modified_bbox_mm: Option<RectMm>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CompositionConsequences {
    fn validate(&self) -> Result<(), ContractError> {
        check_finite("composition_consequences.metal_ratio_delta", self.metal_ratio_delta)?;
        check_finite("composition_consequences.mass_delta_kg", self.mass_delta_kg)?;
        check_finite("composition_consequences.cut_length_delta_mm", self.cut_length_delta_mm)?;
        check_nonnegative("composition_consequences.modified_area_mm2", self.modified_area_mm2)?;
        check_nonnegative("composition_consequences.modified_area_percent", self.modified_area_percent)?;
        if self.modified_area_percent > 100.0 {
            return Err(ContractError::validation(
                "composition_consequences.modified_area_percent",
                "must be <= 100",
            ));
        }
        for band in &self.modified_bands {
            if !matches!(band.as_str(), "bas" | "centre" | "haut") {
                return Err(ContractError::validation(
                    "composition_consequences.modified_bands",
                    "unknown band label",
                ));
            }
        }
        if let Some(bbox) = self.modified_bbox_mm {
            check_rect("composition_consequences.modified_bbox_mm", bbox)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompositionSeamSummary {
    pub seam_y_mm: f64,
    pub seam_width_mm: f64,
    pub keep_band: String,
    pub split_y_ratio: f64,
    pub pruned_fragments: u64,
    pub filled_seam_pinholes: u64,
    pub connected_to_frame: bool,
    pub disconnected_finding: bool,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CompositionSeamSummary {
    fn validate(&self) -> Result<(), ContractError> {
        check_positive("composition_seam.seam_y_mm", self.seam_y_mm)?;
        check_positive("composition_seam.seam_width_mm", self.seam_width_mm)?;
        if !matches!(self.keep_band.as_str(), "bottom" | "top") {
            return Err(ContractError::validation("composition_seam.keep_band", "must be bottom or top"));
        }
        if !self.split_y_ratio.is_finite() || !(0.25..=0.75).contains(&self.split_y_ratio) {
            return Err(ContractError::validation("composition_seam.split_y_ratio", "must be in [0.25, 0.75]"));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompositionVariantCard {
    pub id: String,
    pub label: String,
    pub layout: String,
    pub seed: u64,
    pub parameters: serde_json::Value,
    pub svg: String,
    pub metal_ratio: f64,
    pub open_area_percent: f64,
    pub mass_kg: f64,
    pub cut_length_mm: f64,
    pub closed_contours: u64,
    pub findings_count: u64,
    pub findings_codes: Vec<String>,
    pub band_metal_ratios: [f64; 3],
    pub normalized_sha256: String,
    pub silhouette_distance: f64,
    pub band_deltas: [f64; 3],
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub consequences_vs_original: Option<CompositionConsequences>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub opening_mode: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub opening_zone_metal_mm2: Option<f64>,
    pub duration_ms: f64,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CompositionVariantCard {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("composition_variant.id", &self.id)?;
        check_nonempty("composition_variant.label", &self.label)?;
        if !matches!(
            self.layout.as_str(),
            "offcenter_grove"
                | "vertical_curtain"
                | "diagonal_opening"
                | "single_trunk"
                | "twin_trees"
                | "continuous_canopy"
                | "lower_masses"
                | "sparse_canopy"
                | "light_clearings"
                | "slow_swell"
                | "dual_rhythm"
                | "oblique_ribbons"
                | "regular_grid"
                | "local_gradient"
                | "direction_shift"
        ) {
            return Err(ContractError::validation("composition_variant.layout", "unknown layout"));
        }
        check_nonempty("composition_variant.svg", &self.svg)?;
        check_unit_fraction("composition_variant.metal_ratio", self.metal_ratio)?;
        check_nonnegative("composition_variant.open_area_percent", self.open_area_percent)?;
        if self.open_area_percent > 100.0 {
            return Err(ContractError::validation("composition_variant.open_area_percent", "must be <= 100"));
        }
        check_nonnegative("composition_variant.mass_kg", self.mass_kg)?;
        check_nonnegative("composition_variant.cut_length_mm", self.cut_length_mm)?;
        for r in self.band_metal_ratios {
            check_unit_fraction("composition_variant.band_metal_ratios", r)?;
        }
        check_sha256("composition_variant.normalized_sha256", &self.normalized_sha256)?;
        check_unit_fraction("composition_variant.silhouette_distance", self.silhouette_distance)?;
        for d in self.band_deltas {
            check_finite("composition_variant.band_deltas", d)?;
        }
        if let Some(ref c) = self.consequences_vs_original {
            c.validate()?;
        }
        if let Some(ref mode) = self.opening_mode {
            if !matches!(mode.as_str(), "leafless" | "clear") {
                return Err(ContractError::validation("composition_variant.opening_mode", "invalid mode"));
            }
        }
        if let Some(area) = self.opening_zone_metal_mm2 {
            check_nonnegative("composition_variant.opening_zone_metal_mm2", area)?;
        }
        check_nonnegative("composition_variant.duration_ms", self.duration_ms)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompositionRejected {
    pub id: String,
    pub label: String,
    pub layout: String,
    pub seed: u64,
    pub category: String,
    pub reason: String,
    pub duration_ms: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub silhouette_distance: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub normalized_sha256: Option<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CompositionRejected {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("composition_rejected.id", &self.id)?;
        check_nonempty("composition_rejected.label", &self.label)?;
        if !matches!(
            self.category.as_str(),
            "constraint" | "duplicate_fingerprint" | "duplicate_silhouette" | "cap_reached"
        ) {
            return Err(ContractError::validation("composition_rejected.category", "unknown category"));
        }
        check_nonempty("composition_rejected.reason", &self.reason)?;
        check_nonnegative("composition_rejected.duration_ms", self.duration_ms)?;
        if let Some(d) = self.silhouette_distance {
            check_unit_fraction("composition_rejected.silhouette_distance", d)?;
        }
        if let Some(ref sha) = self.normalized_sha256 {
            check_sha256("composition_rejected.normalized_sha256", sha)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompositionVariants {
    pub schema_version: u8,
    pub purpose: String,
    pub base_revision: String,
    pub panel: u8,
    pub panel_width_mm: f64,
    pub panel_height_mm: f64,
    pub thickness_mm: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub density_kg_m3: Option<f64>,
    pub original: CompositionCard,
    pub variants: Vec<CompositionVariantCard>,
    pub rejected: Vec<CompositionRejected>,
    pub tried_count: u64,
    pub total_duration_ms: f64,
    pub dedup_thresholds: serde_json::Value,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub dense_zone_note: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub preserved_zones: Option<Vec<RectMm>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub study_arbitration: Option<serde_json::Value>,
    pub scope_fingerprint: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CompositionVariants {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("composition_variants.schema_version", "must be 1"));
        }
        if self.purpose != "composition_variants_comparison" {
            return Err(ContractError::validation("composition_variants.purpose", "unexpected literal"));
        }
        check_nonempty("composition_variants.base_revision", &self.base_revision)?;
        check_panel("composition_variants.panel", self.panel)?;
        check_positive("composition_variants.panel_width_mm", self.panel_width_mm)?;
        check_positive("composition_variants.panel_height_mm", self.panel_height_mm)?;
        check_positive("composition_variants.thickness_mm", self.thickness_mm)?;
        if let Some(density) = self.density_kg_m3 {
            check_positive("composition_variants.density_kg_m3", density)?;
        }
        self.original.validate()?;
        if self.variants.len() > 2 {
            return Err(ContractError::validation("composition_variants.variants", "at most 2 alternatives"));
        }
        for v in &self.variants {
            v.validate()?;
        }
        for r in &self.rejected {
            r.validate()?;
        }
        check_nonnegative("composition_variants.total_duration_ms", self.total_duration_ms)?;
        if let Some(ref zones) = self.preserved_zones {
            if zones.len() > 16 {
                return Err(ContractError::validation("composition_variants.preserved_zones", "at most 16 rectangles"));
            }
            for z in zones {
                check_rect("composition_variants.preserved_zones", *z)?;
            }
        }
        check_sha256("composition_variants.scope_fingerprint", &self.scope_fingerprint)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompositionVariantDerivation {
    pub schema_version: u8,
    pub purpose: String,
    pub action: String,
    pub base_revision: String,
    pub panel: u8,
    pub panel_width_mm: f64,
    pub panel_height_mm: f64,
    pub thickness_mm: f64,
    pub density_kg_m3: f64,
    pub variant: CompositionVariantCard,
    pub consequences_vs_source: CompositionConsequences,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub consequences_vs_partner: Option<CompositionConsequences>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub seam_summary: Option<CompositionSeamSummary>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub preserved_zones: Option<Vec<RectMm>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub study_arbitration: Option<serde_json::Value>,
    pub scope_fingerprint: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CompositionVariantDerivation {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("composition_derivation.schema_version", "must be 1"));
        }
        if self.purpose != "composition_variant_derivation" {
            return Err(ContractError::validation("composition_derivation.purpose", "unexpected literal"));
        }
        if !matches!(self.action.as_str(), "vary_rhythm" | "combine_band") {
            return Err(ContractError::validation("composition_derivation.action", "unknown action"));
        }
        check_nonempty("composition_derivation.base_revision", &self.base_revision)?;
        check_panel("composition_derivation.panel", self.panel)?;
        check_positive("composition_derivation.panel_width_mm", self.panel_width_mm)?;
        check_positive("composition_derivation.panel_height_mm", self.panel_height_mm)?;
        check_positive("composition_derivation.thickness_mm", self.thickness_mm)?;
        check_positive("composition_derivation.density_kg_m3", self.density_kg_m3)?;
        self.variant.validate()?;
        self.consequences_vs_source.validate()?;
        if let Some(ref cp) = self.consequences_vs_partner {
            cp.validate()?;
        }
        if let Some(ref seam) = self.seam_summary {
            seam.validate()?;
        }
        if let Some(ref zones) = self.preserved_zones {
            if zones.len() > 16 {
                return Err(ContractError::validation(
                    "composition_derivation.preserved_zones",
                    "at most 16 rectangles",
                ));
            }
            for z in zones {
                check_rect("composition_derivation.preserved_zones", *z)?;
            }
        }
        check_sha256("composition_derivation.scope_fingerprint", &self.scope_fingerprint)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AiRetouchScale {
    pub width_mm: f64,
    pub height_mm: f64,
    pub aspect_ratio: f64,
    pub recommended_pixels: [u64; 2],
    pub recommended_px_per_mm: f64,
    pub actual_pixels: Option<[u64; 2]>,
    pub actual_px_per_mm: Option<f64>,
    pub polarity: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for AiRetouchScale {
    fn validate(&self) -> Result<(), ContractError> {
        check_positive("ai_retouch_scale.width_mm", self.width_mm)?;
        check_positive("ai_retouch_scale.height_mm", self.height_mm)?;
        check_positive("ai_retouch_scale.aspect_ratio", self.aspect_ratio)?;
        if self.recommended_pixels[0] == 0 || self.recommended_pixels[1] == 0 {
            return Err(ContractError::validation("ai_retouch_scale.recommended_pixels", "must be > 0"));
        }
        check_positive("ai_retouch_scale.recommended_px_per_mm", self.recommended_px_per_mm)?;
        if let Some(px) = self.actual_pixels {
            if px[0] == 0 || px[1] == 0 {
                return Err(ContractError::validation("ai_retouch_scale.actual_pixels", "must be > 0"));
            }
        }
        if let Some(ppm) = self.actual_px_per_mm {
            check_positive("ai_retouch_scale.actual_px_per_mm", ppm)?;
        }
        if !matches!(self.polarity.as_str(), "black_is_metal" | "white_is_metal") {
            return Err(ContractError::validation("ai_retouch_scale.polarity", "invalid polarity"));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AiRetouchOutboundDisclosure {
    pub automatic_upload: bool,
    pub mode: String,
    pub summary: String,
    pub would_leave_machine: Vec<String>,
    pub stays_local: Vec<String>,
    pub offline_fallback_note: String,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for AiRetouchOutboundDisclosure {
    fn validate(&self) -> Result<(), ContractError> {
        if self.automatic_upload {
            return Err(ContractError::validation(
                "ai_retouch_outbound.automatic_upload",
                "must be false",
            ));
        }
        if !matches!(self.mode.as_str(), "external_manual" | "local_manual") {
            return Err(ContractError::validation("ai_retouch_outbound.mode", "invalid mode"));
        }
        check_nonempty("ai_retouch_outbound.summary", &self.summary)?;
        check_nonempty("ai_retouch_outbound.offline_fallback_note", &self.offline_fallback_note)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AiRetouchHandoff {
    pub schema_version: u8,
    pub purpose: String,
    pub base_revision: String,
    pub panel: u8,
    pub provider: String,
    pub composition_scope_note: String,
    pub template_svg: String,
    pub mask_svg: String,
    pub zone_mm: RectMm,
    pub preserved_zones: Vec<RectMm>,
    pub allowed_area_mm2: f64,
    pub scale: AiRetouchScale,
    pub outbound_disclosure: AiRetouchOutboundDisclosure,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for AiRetouchHandoff {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("ai_retouch_handoff.schema_version", "must be 1"));
        }
        if self.purpose != "ai_retouch_handoff_preview" {
            return Err(ContractError::validation("ai_retouch_handoff.purpose", "unexpected literal"));
        }
        check_nonempty("ai_retouch_handoff.base_revision", &self.base_revision)?;
        check_panel("ai_retouch_handoff.panel", self.panel)?;
        if !matches!(self.provider.as_str(), "chatgpt_image" | "comfyui" | "manual") {
            return Err(ContractError::validation("ai_retouch_handoff.provider", "unknown provider"));
        }
        check_nonempty("ai_retouch_handoff.composition_scope_note", &self.composition_scope_note)?;
        check_nonempty("ai_retouch_handoff.template_svg", &self.template_svg)?;
        check_nonempty("ai_retouch_handoff.mask_svg", &self.mask_svg)?;
        check_rect("ai_retouch_handoff.zone_mm", self.zone_mm)?;
        if self.preserved_zones.len() > 16 {
            return Err(ContractError::validation(
                "ai_retouch_handoff.preserved_zones",
                "at most 16 rectangles",
            ));
        }
        for z in &self.preserved_zones {
            check_rect("ai_retouch_handoff.preserved_zones", *z)?;
        }
        check_positive("ai_retouch_handoff.allowed_area_mm2", self.allowed_area_mm2)?;
        self.scale.validate()?;
        self.outbound_disclosure.validate()
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AiRetouchArchiveCheck {
    pub proposal_id: String,
    pub provider: String,
    pub created_utc: String,
    pub source_name: String,
    pub source_sha256: Option<String>,
    pub geometry_sha256: Option<String>,
    pub status: String,
    pub detail: String,
    pub is_active: bool,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for AiRetouchArchiveCheck {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("ai_retouch_archive_check.proposal_id", &self.proposal_id)?;
        if !matches!(self.provider.as_str(), "chatgpt_image" | "comfyui" | "manual") {
            return Err(ContractError::validation("ai_retouch_archive_check.provider", "unknown provider"));
        }
        if let Some(ref h) = self.source_sha256 {
            check_sha256("ai_retouch_archive_check.source_sha256", h)?;
        }
        if let Some(ref h) = self.geometry_sha256 {
            check_sha256("ai_retouch_archive_check.geometry_sha256", h)?;
        }
        if !matches!(self.status.as_str(), "verified" | "missing" | "mismatch") {
            return Err(ContractError::validation("ai_retouch_archive_check.status", "unknown status"));
        }
        check_nonempty("ai_retouch_archive_check.detail", &self.detail)
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompositionProvenance {
    pub source: String,
    pub rights: String,
    pub client_asset_consent: bool,
    pub client_file_excluded: bool,
    pub provider: String,
    pub generator_version: u8,
    pub duration_ms: f64,
    pub known_cost_eur: Option<f64>,
    pub attempts: u64,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CompositionProvenance {
    fn validate(&self) -> Result<(), ContractError> {
        check_nonempty("composition_provenance.source", &self.source)?;
        if !matches!(self.rights.as_str(), "internal_project" | "reusable_library" | "client_restricted") {
            return Err(ContractError::validation("composition_provenance.rights", "unknown rights"));
        }
        if !self.client_file_excluded {
            return Err(ContractError::validation(
                "composition_provenance.client_file_excluded",
                "must be true",
            ));
        }
        check_nonempty("composition_provenance.provider", &self.provider)?;
        if !matches!(self.generator_version, 1 | 2) {
            return Err(ContractError::validation(
                "composition_provenance.generator_version",
                "must be 1 or 2",
            ));
        }
        check_nonnegative("composition_provenance.duration_ms", self.duration_ms)?;
        if let Some(cost) = self.known_cost_eur {
            check_nonnegative("composition_provenance.known_cost_eur", cost)?;
        }
        if self.attempts == 0 {
            return Err(ContractError::validation("composition_provenance.attempts", "must be >= 1"));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompositionLibraryEntry {
    pub schema_version: u8,
    pub kind: String,
    pub id: String,
    pub title: String,
    pub saved_utc: String,
    pub family: String,
    pub layout: String,
    pub parameters: serde_json::Value,
    pub dimensions_mm: [f64; 2],
    pub thickness_mm: f64,
    pub metal_ratio: f64,
    pub open_area_percent: f64,
    pub normalized_sha256: String,
    pub svg_sha256: String,
    pub provenance: CompositionProvenance,
    pub integrity: String,
    pub preview_svg: Option<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CompositionLibraryEntry {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("composition_library_entry.schema_version", "must be 1"));
        }
        if self.kind != "CompositionLibraryEntry" {
            return Err(ContractError::validation("composition_library_entry.kind", "unexpected literal"));
        }
        check_nonempty("composition_library_entry.id", &self.id)?;
        check_nonempty("composition_library_entry.title", &self.title)?;
        check_nonempty("composition_library_entry.saved_utc", &self.saved_utc)?;
        if !matches!(self.family.as_str(), "bamboo" | "branches" | "foliage" | "waves" | "lattice") {
            return Err(ContractError::validation("composition_library_entry.family", "unknown family"));
        }
        check_positive("composition_library_entry.dimensions_mm[0]", self.dimensions_mm[0])?;
        check_positive("composition_library_entry.dimensions_mm[1]", self.dimensions_mm[1])?;
        check_positive("composition_library_entry.thickness_mm", self.thickness_mm)?;
        check_unit_fraction("composition_library_entry.metal_ratio", self.metal_ratio)?;
        check_nonnegative("composition_library_entry.open_area_percent", self.open_area_percent)?;
        check_sha256("composition_library_entry.normalized_sha256", &self.normalized_sha256)?;
        check_sha256("composition_library_entry.svg_sha256", &self.svg_sha256)?;
        self.provenance.validate()?;
        if !matches!(self.integrity.as_str(), "verified" | "missing" | "mismatch") {
            return Err(ContractError::validation("composition_library_entry.integrity", "unknown integrity"));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CompositionLibrary {
    pub schema_version: u8,
    pub kind: String,
    pub directory: String,
    pub entries: Vec<CompositionLibraryEntry>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for CompositionLibrary {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("composition_library.schema_version", "must be 1"));
        }
        if self.kind != "CompositionLibrary" {
            return Err(ContractError::validation("composition_library.kind", "unexpected literal"));
        }
        check_nonempty("composition_library.directory", &self.directory)?;
        for entry in &self.entries {
            entry.validate()?;
        }
        Ok(())
    }
}
