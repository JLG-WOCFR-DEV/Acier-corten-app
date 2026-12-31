//! Primitive wire types, exact optional/nullable field wrapper, and shared configuration structs.
//!
//! Mirrors `desktop/src/services/contracts/primitives.ts` without duplicating Python business rules.
use std::collections::BTreeMap;

use serde::{Deserialize, Deserializer, Serialize, Serializer};
use serde_json::Value;

use crate::{ContractError, Validate};

/// Preserves the JSON distinction between an omitted key (`Missing`), an explicit `null` (`Null`),
/// and a present value (`Value(T)`), so decode -> serialize stays structurally lossless.
#[derive(Debug, Clone, PartialEq, Default)]
pub enum OptionalField<T> {
    #[default]
    Missing,
    Null,
    Value(T),
}

impl<T> OptionalField<T> {
    pub fn is_missing(&self) -> bool {
        matches!(self, Self::Missing)
    }

    pub fn as_option(&self) -> Option<&T> {
        match self {
            Self::Value(v) => Some(v),
            Self::Missing | Self::Null => None,
        }
    }
}

impl<'de, T: Deserialize<'de>> Deserialize<'de> for OptionalField<T> {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        Option::<T>::deserialize(deserializer).map(|opt| match opt {
            Some(v) => Self::Value(v),
            None => Self::Null,
        })
    }
}

impl<T: Serialize> Serialize for OptionalField<T> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        match self {
            Self::Missing | Self::Null => serializer.serialize_none(),
            Self::Value(v) => v.serialize(serializer),
        }
    }
}

pub type Point2 = [f64; 2];
pub type Vec3 = [f64; 3];
pub type RectMm = [f64; 4];

/// Either a legacy axis-aligned rectangle `[x, y, w, h]` or a painted polygon `[[x, y], ...]` (K2).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(untagged)]
pub enum ZoneShape {
    Rect(RectMm),
    Polygon(Vec<Point2>),
}

pub fn check_zone(field: &str, zone: &ZoneShape) -> Result<(), ContractError> {
    match zone {
        ZoneShape::Rect(rect) => check_rect(field, *rect),
        ZoneShape::Polygon(pts) => {
            if !(3..=64).contains(&pts.len()) {
                return Err(ContractError::validation(
                    field,
                    "painted polygon must have between 3 and 64 vertices",
                ));
            }
            for p in pts {
                check_nonnegative(field, p[0])?;
                check_nonnegative(field, p[1])?;
            }
            let mut twice = 0.0_f64;
            for i in 0..pts.len() {
                let a = pts[i];
                let b = pts[(i + 1) % pts.len()];
                twice += a[0] * b[1] - b[0] * a[1];
            }
            if twice.abs() * 0.5 <= 1e-6 {
                return Err(ContractError::validation(field, "painted polygon area must be > 0"));
            }
            Ok(())
        }
    }
}

pub fn check_preserved_zones(field: &str, zones: &[ZoneShape]) -> Result<(), ContractError> {
    if zones.len() > 16 {
        return Err(ContractError::validation(field, "max 16 preserved zones"));
    }
    for z in zones {
        check_zone(field, z)?;
    }
    Ok(())
}

pub fn check_nonempty(field: &str, value: &str) -> Result<(), ContractError> {
    if value.trim().is_empty() {
        return Err(ContractError::validation(field, "must not be empty"));
    }
    Ok(())
}

pub fn check_sha256(field: &str, value: &str) -> Result<(), ContractError> {
    if value.len() != 64 || !value.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f')) {
        return Err(ContractError::validation(
            field,
            "must be a 64-character lowercase hexadecimal SHA-256",
        ));
    }
    Ok(())
}

pub fn check_finite(field: &str, value: f64) -> Result<(), ContractError> {
    if !value.is_finite() {
        return Err(ContractError::validation(field, "must be finite"));
    }
    Ok(())
}

pub fn check_positive(field: &str, value: f64) -> Result<(), ContractError> {
    if !value.is_finite() || value <= 0.0 {
        return Err(ContractError::validation(field, "must be > 0"));
    }
    Ok(())
}

pub fn check_nonnegative(field: &str, value: f64) -> Result<(), ContractError> {
    if !value.is_finite() || value < 0.0 {
        return Err(ContractError::validation(field, "must be >= 0"));
    }
    Ok(())
}

pub fn check_between(field: &str, value: f64, min: f64, max: f64) -> Result<(), ContractError> {
    if !value.is_finite() || value < min || value > max {
        return Err(ContractError::validation(
            field,
            format!("must be in [{min}, {max}], got {value}"),
        ));
    }
    Ok(())
}

pub fn check_panel(field: &str, panel: u8) -> Result<(), ContractError> {
    if !matches!(panel, 1..=3) {
        return Err(ContractError::validation(field, "panel index must be 1, 2, or 3"));
    }
    Ok(())
}

pub fn check_rect(field: &str, rect: RectMm) -> Result<(), ContractError> {
    check_nonnegative(field, rect[0])?;
    check_nonnegative(field, rect[1])?;
    check_positive(field, rect[2])?;
    check_positive(field, rect[3])?;
    Ok(())
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ExecutionStatus {
    Prepared,
    Pending,
    Running,
    Completed,
    Failed,
    Cancelled,
    TimedOut,
    Unreadable,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum NumericalStatus {
    NotEvaluated,
    Insufficient,
    Satisfactory,
    NotConverged,
    PerVariant,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SolverKind {
    Aster,
    Calculix,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SupportKind {
    ClampedBottom,
    ClampedPerimeter,
    SimplySupportedPerimeter,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LoadApplication {
    Unspecified,
    SingleStatic,
    Repeated,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Settings {
    pub panel_width_mm: f64,
    pub panel_height_mm: f64,
    pub panels: u8,
    pub gap_mm: f64,
    pub thickness_mm: f64,
    pub density_kg_m3: f64,
    pub tolerance_mm: f64,
    pub ligament_alert_mm: f64,
    pub hole_alert_mm: f64,
    pub profile_name: String,
}

impl Validate for Settings {
    fn validate(&self) -> Result<(), ContractError> {
        check_positive("settings.panel_width_mm", self.panel_width_mm)?;
        check_positive("settings.panel_height_mm", self.panel_height_mm)?;
        check_panel("settings.panels", self.panels)?;
        check_nonnegative("settings.gap_mm", self.gap_mm)?;
        check_positive("settings.thickness_mm", self.thickness_mm)?;
        check_positive("settings.density_kg_m3", self.density_kg_m3)?;
        check_positive("settings.tolerance_mm", self.tolerance_mm)?;
        check_positive("settings.ligament_alert_mm", self.ligament_alert_mm)?;
        check_positive("settings.hole_alert_mm", self.hole_alert_mm)?;
        let limit = self.panel_width_mm.min(self.panel_height_mm) / 100.0;
        if self.tolerance_mm > limit {
            return Err(ContractError::validation(
                "settings.tolerance_mm",
                format!("exceeds min(width, height)/100 ({limit})"),
            ));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SettingsInput {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub panel_width_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub panel_height_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub panels: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub gap_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub thickness_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub density_kg_m3: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub tolerance_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub ligament_alert_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub hole_alert_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub profile_name: Option<String>,
}

impl Validate for SettingsInput {
    fn validate(&self) -> Result<(), ContractError> {
        if let Some(v) = self.panel_width_mm {
            check_positive("settings.panel_width_mm", v)?;
        }
        if let Some(v) = self.panel_height_mm {
            check_positive("settings.panel_height_mm", v)?;
        }
        if let Some(v) = self.panels {
            check_panel("settings.panels", v)?;
        }
        if let Some(v) = self.gap_mm {
            check_nonnegative("settings.gap_mm", v)?;
        }
        if let Some(v) = self.thickness_mm {
            check_positive("settings.thickness_mm", v)?;
        }
        if let Some(v) = self.density_kg_m3 {
            check_positive("settings.density_kg_m3", v)?;
        }
        if let Some(v) = self.tolerance_mm {
            check_positive("settings.tolerance_mm", v)?;
        }
        if let Some(v) = self.ligament_alert_mm {
            check_positive("settings.ligament_alert_mm", v)?;
        }
        if let Some(v) = self.hole_alert_mm {
            check_positive("settings.hole_alert_mm", v)?;
        }
        let w = self.panel_width_mm.unwrap_or(900.0);
        let h = self.panel_height_mm.unwrap_or(1800.0);
        let tol = self.tolerance_mm.unwrap_or(0.15);
        if tol > w.min(h) / 100.0 {
            return Err(ContractError::validation(
                "settings.tolerance_mm",
                "exceeds min(width, height)/100",
            ));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Raster {
    pub threshold: u16,
    pub invert: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub dust_area_mm2: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub smoothing_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub simplify_mm: Option<f64>,
}

impl Validate for Raster {
    fn validate(&self) -> Result<(), ContractError> {
        if self.threshold == 0 || self.threshold > 254 {
            return Err(ContractError::validation(
                "raster.threshold",
                "must be in 1..=254",
            ));
        }
        if let Some(v) = self.dust_area_mm2 {
            check_between("raster.dust_area_mm2", v, 0.0, 100.0)?;
        }
        if let Some(v) = self.smoothing_mm {
            check_between("raster.smoothing_mm", v, 0.0, 0.15)?;
        }
        if let Some(v) = self.simplify_mm {
            check_between("raster.simplify_mm", v, 0.0, 0.15)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct LoadsInput {
    #[serde(rename = "pressure_MPa", default, skip_serializing_if = "Option::is_none")]
    pub pressure_mpa: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub gravity_m_s2: Option<Vec3>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub application: Option<LoadApplication>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub cycles: OptionalField<u64>,
}

impl Validate for LoadsInput {
    fn validate(&self) -> Result<(), ContractError> {
        let p = self.pressure_mpa.unwrap_or(0.0);
        check_finite("loads.pressure_MPa", p)?;
        let g = self.gravity_m_s2.unwrap_or([0.0, 0.0, 0.0]);
        for c in g {
            check_finite("loads.gravity_m_s2", c)?;
        }
        if p == 0.0 && g.iter().all(|&c| c == 0.0) {
            return Err(ContractError::validation(
                "loads",
                "pressure_MPa and gravity_m_s2 cannot both be zero",
            ));
        }
        if let OptionalField::Value(cycles) = self.cycles {
            if cycles == 0 || cycles > 1_000_000_000_000 {
                return Err(ContractError::validation("loads.cycles", "must be in 1..=1e12"));
            }
            if self.application != Some(LoadApplication::Repeated) {
                return Err(ContractError::validation(
                    "loads.cycles",
                    "cycles requires application == 'repeated'",
                ));
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MaterialInput {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub grade: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub name: Option<String>,
    #[serde(rename = "E_MPa", default, skip_serializing_if = "Option::is_none")]
    pub e_mpa: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub poisson: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub density_kg_m3: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub qualification: Option<String>,
    #[serde(rename = "yield_strength_MPa", default, skip_serializing_if = "OptionalField::is_missing")]
    pub yield_strength_mpa: OptionalField<f64>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub yield_strength_source: OptionalField<String>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub yield_thickness_min_mm: OptionalField<f64>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub yield_thickness_max_mm: OptionalField<f64>,
}

impl Validate for MaterialInput {
    fn validate(&self) -> Result<(), ContractError> {
        if let Some(ref g) = self.grade {
            check_nonempty("material.grade", g)?;
            if g.chars().count() > 40 {
                return Err(ContractError::validation("material.grade", "max 40 chars"));
            }
        }
        if let Some(ref n) = self.name {
            check_nonempty("material.name", n)?;
        }
        if let Some(v) = self.e_mpa {
            check_positive("material.E_MPa", v)?;
        }
        if let Some(v) = self.poisson {
            check_between("material.poisson", v, -0.99, 0.499)?;
        }
        if let Some(v) = self.density_kg_m3 {
            check_positive("material.density_kg_m3", v)?;
        }
        if let Some(ref q) = self.qualification {
            if q != "experimental" {
                return Err(ContractError::validation(
                    "material.qualification",
                    "must be 'experimental'",
                ));
            }
        }
        match (
            self.yield_strength_mpa.as_option(),
            self.yield_strength_source.as_option(),
            self.yield_thickness_min_mm.as_option(),
            self.yield_thickness_max_mm.as_option(),
        ) {
            (None, None, None, None) => {}
            (Some(&sy), Some(src), Some(&tmin), Some(&tmax)) => {
                check_positive("material.yield_strength_MPa", sy)?;
                check_nonempty("material.yield_strength_source", src)?;
                check_positive("material.yield_thickness_min_mm", tmin)?;
                check_positive("material.yield_thickness_max_mm", tmax)?;
                if tmax < tmin {
                    return Err(ContractError::validation(
                        "material.yield_thickness_max_mm",
                        "must be >= yield_thickness_min_mm",
                    ));
                }
            }
            _ => {
                return Err(ContractError::validation(
                    "material.yield_strength_MPa",
                    "yield strength, source, and thickness range must be all set or all null",
                ));
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MeshInput {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub size_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub local_size_mm: OptionalField<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub refine_distance_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub algorithm: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub max_triangles: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub timeout_seconds: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub levels: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub max_levels: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub size_source_policy: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub contour_order: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub contour_detail: Option<String>,
}

impl Validate for MeshInput {
    fn validate(&self) -> Result<(), ContractError> {
        let size = self.size_mm.unwrap_or(15.0);
        check_positive("mesh.size_mm", size)?;
        if let Some(&local) = self.local_size_mm.as_option() {
            check_positive("mesh.local_size_mm", local)?;
            if local > size {
                return Err(ContractError::validation(
                    "mesh.local_size_mm",
                    "must be <= size_mm",
                ));
            }
        }
        if let Some(v) = self.refine_distance_mm {
            check_positive("mesh.refine_distance_mm", v)?;
        }
        if let Some(a) = self.algorithm {
            if !matches!(a, 5 | 6) {
                return Err(ContractError::validation("mesh.algorithm", "must be 5 or 6"));
            }
        }
        if let Some(m) = self.max_triangles {
            if m == 0 || m > 2_000_000 {
                return Err(ContractError::validation("mesh.max_triangles", "must be in 1..=2_000_000"));
            }
        }
        if let Some(t) = self.timeout_seconds {
            check_between("mesh.timeout_seconds", t, 0.1, 3600.0)?;
        }
        let levels = self.levels.unwrap_or(3);
        let max_levels = self.max_levels.unwrap_or(4);
        if !matches!(levels, 3 | 4) || !matches!(max_levels, 3 | 4) || levels > max_levels {
            return Err(ContractError::validation(
                "mesh.levels",
                "levels and max_levels must be 3 or 4 with levels <= max_levels",
            ));
        }
        if let Some(ref policy) = self.size_source_policy {
            if policy != "legacy" && policy != "background_field" {
                return Err(ContractError::validation(
                    "mesh.size_source_policy",
                    "must be 'legacy' or 'background_field'",
                ));
            }
            if policy == "background_field" && self.local_size_mm.as_option().is_none() {
                return Err(ContractError::validation(
                    "mesh.size_source_policy",
                    "background_field requires local_size_mm",
                ));
            }
        }
        if let Some(ref order) = self.contour_order {
            if order != "source" && order != "canonical_v1" {
                return Err(ContractError::validation(
                    "mesh.contour_order",
                    "must be 'source' or 'canonical_v1'",
                ));
            }
        }
        if let Some(ref detail) = self.contour_detail {
            if detail != "exact" && detail != "simplified_v1" {
                return Err(ContractError::validation(
                    "mesh.contour_detail",
                    "must be 'exact' or 'simplified_v1'",
                ));
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ResourcesInput {
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub cpus: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub memory_mb: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub timeout_seconds: Option<f64>,
}

impl Validate for ResourcesInput {
    fn validate(&self) -> Result<(), ContractError> {
        if let Some(c) = self.cpus {
            check_between("resources.cpus", c, 0.1, 64.0)?;
        }
        if let Some(m) = self.memory_mb {
            if !(512..=262_144).contains(&m) {
                return Err(ContractError::validation("resources.memory_mb", "must be in 512..=262144"));
            }
        }
        if let Some(t) = self.timeout_seconds {
            check_between("resources.timeout_seconds", t, 1.0, 86400.0)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MechanicalInput {
    pub support: SupportKind,
    pub loads: LoadsInput,
    pub material: MaterialInput,
    pub mesh: MeshInput,
    pub resources: ResourcesInput,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub aster_postprocessing: Option<String>,
}

impl Validate for MechanicalInput {
    fn validate(&self) -> Result<(), ContractError> {
        self.loads.validate()?;
        self.material.validate()?;
        self.mesh.validate()?;
        self.resources.validate()?;
        if let Some(ref post) = self.aster_postprocessing {
            if post != "auto" && post != "force" {
                return Err(ContractError::validation(
                    "mechanical.aster_postprocessing",
                    "must be 'auto' or 'force'",
                ));
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SiteSupport {
    TwoPosts,
    TopBottomRails,
    FourEdges,
    PostsWithBrackets,
    GroundStakes,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "shape", rename_all = "snake_case")]
pub enum StiffenerSection {
    Tube {
        depth_mm: f64,
        breadth_mm: f64,
        wall_mm: f64,
    },
    Flat {
        depth_mm: f64,
        breadth_mm: f64,
    },
}

impl Validate for StiffenerSection {
    fn validate(&self) -> Result<(), ContractError> {
        match *self {
            Self::Tube {
                depth_mm,
                breadth_mm,
                wall_mm,
            } => {
                check_between("site.horizontal_stiffeners.section.depth_mm", depth_mm, 1.0, 500.0)?;
                check_between("site.horizontal_stiffeners.section.breadth_mm", breadth_mm, 1.0, 500.0)?;
                check_positive("site.horizontal_stiffeners.section.wall_mm", wall_mm)?;
                if wall_mm > 500.0 || 2.0 * wall_mm >= depth_mm.min(breadth_mm) {
                    return Err(ContractError::validation(
                        "site.horizontal_stiffeners.section.wall_mm",
                        "2 * wall_mm must be < min(depth_mm, breadth_mm)",
                    ));
                }
            }
            Self::Flat {
                depth_mm,
                breadth_mm,
            } => {
                check_between("site.horizontal_stiffeners.section.depth_mm", depth_mm, 1.0, 500.0)?;
                check_between("site.horizontal_stiffeners.section.breadth_mm", breadth_mm, 1.0, 500.0)?;
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct HorizontalStiffeners {
    pub count: u8,
    pub profile: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub section: Option<StiffenerSection>,
}

impl Validate for HorizontalStiffeners {
    fn validate(&self) -> Result<(), ContractError> {
        if !(1..=3).contains(&self.count) {
            return Err(ContractError::validation(
                "site.horizontal_stiffeners.count",
                "must be in 1..=3",
            ));
        }
        check_nonempty("site.horizontal_stiffeners.profile", &self.profile)?;
        if self.profile.chars().count() > 120 {
            return Err(ContractError::validation(
                "site.horizontal_stiffeners.profile",
                "max 120 chars",
            ));
        }
        if let Some(ref sec) = self.section {
            sec.validate()?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Site {
    pub schema_version: u8,
    #[serde(rename = "wind_pressure_kN_m2")]
    pub wind_pressure_kn_m2: f64,
    pub cp_net: f64,
    pub load_factor: f64,
    pub supports: SiteSupport,
    pub brackets_per_edge: Option<u8>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub embedment_mm: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub horizontal_stiffeners: Option<HorizontalStiffeners>,
    pub deflection_ratio: f64,
    pub source: String,
}

impl Validate for Site {
    fn validate(&self) -> Result<(), ContractError> {
        if self.schema_version != 1 {
            return Err(ContractError::validation("site.schema_version", "must be 1"));
        }
        check_between("site.wind_pressure_kN_m2", self.wind_pressure_kn_m2, 0.05, 5.0)?;
        check_between("site.cp_net", self.cp_net, 0.1, 4.0)?;
        check_between("site.load_factor", self.load_factor, 1.0, 3.0)?;
        check_between("site.deflection_ratio", self.deflection_ratio, 20.0, 1000.0)?;
        if self.source.chars().count() > 1000 {
            return Err(ContractError::validation("site.source", "max 1000 chars"));
        }
        if let Some(b) = self.brackets_per_edge {
            if !(2..=12).contains(&b) {
                return Err(ContractError::validation("site.brackets_per_edge", "must be in 2..=12"));
            }
        }
        if let Some(emb) = self.embedment_mm {
            check_between("site.embedment_mm", emb, 50.0, 1000.0)?;
        }
        if let Some(ref hs) = self.horizontal_stiffeners {
            hs.validate()?;
        }
        if (self.supports == SiteSupport::PostsWithBrackets) != self.brackets_per_edge.is_some() {
            return Err(ContractError::validation(
                "site.brackets_per_edge",
                "required iff supports == 'posts_with_brackets'",
            ));
        }
        if (self.supports == SiteSupport::GroundStakes) != self.embedment_mm.is_some() {
            return Err(ContractError::validation(
                "site.embedment_mm",
                "required iff supports == 'ground_stakes'",
            ));
        }
        if self.supports == SiteSupport::GroundStakes && self.horizontal_stiffeners.is_some() {
            return Err(ContractError::validation(
                "site.horizontal_stiffeners",
                "forbidden when supports == 'ground_stakes'",
            ));
        }
        Ok(())
    }
}

/// Extension fields map used on open JSON records (`record(...)` in TypeScript).
pub type ExtraFields = BTreeMap<String, Value>;

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn zone_shape_roundtrips_rectangles_and_painted_polygons_fail_closed() {
        let mixed: Vec<ZoneShape> = serde_json::from_str(
            r#"[[5.0, 5.0, 10.0, 10.0], [[30.0, 70.0], [60.0, 70.0], [60.0, 82.0], [42.0, 82.0], [42.0, 120.0], [30.0, 120.0]]]"#,
        )
        .expect("mixed zones deserialize");
        assert!(matches!(mixed[0], ZoneShape::Rect(_)));
        assert!(matches!(mixed[1], ZoneShape::Polygon(_)));
        check_preserved_zones("test.preserved_zones", &mixed).expect("mixed zones validate");
        let back: Vec<ZoneShape> =
            serde_json::from_str(&serde_json::to_string(&mixed).unwrap()).unwrap();
        assert_eq!(back, mixed);

        // Fail closed on < 3 vertices, collinear zero-area, negative coordinate, > 16 zones.
        assert!(check_zone("z", &ZoneShape::Polygon(vec![[0.0, 0.0], [10.0, 0.0]])).is_err());
        assert!(check_zone("z", &ZoneShape::Polygon(vec![[0.0, 0.0], [5.0, 0.0], [10.0, 0.0]])).is_err());
        assert!(check_zone("z", &ZoneShape::Polygon(vec![[-1.0, 0.0], [5.0, 0.0], [5.0, 5.0]])).is_err());
        let too_many: Vec<ZoneShape> = (0..17)
            .map(|i| ZoneShape::Polygon(vec![[0.0, i as f64], [5.0, i as f64], [2.0, i as f64 + 1.0]]))
            .collect();
        assert!(check_preserved_zones("z", &too_many).is_err());
    }
}
