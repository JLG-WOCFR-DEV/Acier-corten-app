//! Workshop profile (schemas 2..=7) and response contracts.
//!
//! Mirrors `desktop/src/services/contracts/workshop.ts`.
use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::{
    primitives::{check_nonempty, check_positive, check_sha256, ExtraFields, OptionalField},
    project::ProjectSnapshot,
    ContractError, Validate,
};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum WorkshopRuleStatus {
    Provisional,
    Confirmed,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct WorkshopRule {
    pub value: String,
    pub source: String,
    pub date: String,
    pub confirmed_by: String,
    pub status: WorkshopRuleStatus,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub measurement: OptionalField<Value>,
    #[serde(default, skip_serializing_if = "OptionalField::is_missing")]
    pub domain: OptionalField<Value>,
}

impl Validate for WorkshopRule {
    fn validate(&self) -> Result<(), ContractError> {
        if self.value.chars().count() > 2000 {
            return Err(ContractError::validation("workshop_rule.value", "max 2000 chars"));
        }
        if self.source.chars().count() > 1000 {
            return Err(ContractError::validation("workshop_rule.source", "max 1000 chars"));
        }
        if self.confirmed_by.chars().count() > 120 {
            return Err(ContractError::validation("workshop_rule.confirmed_by", "max 120 chars"));
        }
        if !self.date.is_empty() && (self.date.len() != 10 || self.date.as_bytes()[4] != b'-' || self.date.as_bytes()[7] != b'-') {
            return Err(ContractError::validation("workshop_rule.date", "expected YYYY-MM-DD or empty"));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct WorkshopStockEntry {
    pub reference: String,
    pub grade: String,
    pub source: String,
    pub date: String,
    pub thickness_mm: f64,
    pub tolerance_mm: Option<f64>,
    pub width_mm: f64,
    pub height_mm: f64,
    pub process: String,
    pub availability: String,
}

impl Validate for WorkshopStockEntry {
    fn validate(&self) -> Result<(), ContractError> {
        check_positive("workshop.stock.thickness_mm", self.thickness_mm)?;
        check_positive("workshop.stock.width_mm", self.width_mm)?;
        check_positive("workshop.stock.height_mm", self.height_mm)?;
        if let Some(t) = self.tolerance_mm {
            check_positive("workshop.stock.tolerance_mm", t)?;
        }
        if !matches!(self.process.as_str(), "laser_fibre" | "plasma" | "jet_eau") {
            return Err(ContractError::validation("workshop.stock.process", "invalid process"));
        }
        if !matches!(self.availability.as_str(), "capacity" | "quote" | "confirmed") {
            return Err(ContractError::validation("workshop.stock.availability", "invalid availability"));
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct WorkshopProfile {
    pub schema_version: u8,
    pub kind: String,
    pub revision: u64,
    pub name: String,
    pub rules: BTreeMap<String, WorkshopRule>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub stock: Option<Vec<WorkshopStockEntry>>,
}

impl Validate for WorkshopProfile {
    fn validate(&self) -> Result<(), ContractError> {
        if !(2..=7).contains(&self.schema_version) {
            return Err(ContractError::validation("workshop_profile.schema_version", "must be in 2..=7"));
        }
        if self.kind != "WorkshopProfile" {
            return Err(ContractError::validation("workshop_profile.kind", "must be 'WorkshopProfile'"));
        }
        if self.name.chars().count() > 120 {
            return Err(ContractError::validation("workshop_profile.name", "max 120 chars"));
        }
        for (key, rule) in &self.rules {
            rule.validate()?;
            if rule.status == WorkshopRuleStatus::Confirmed
                && (self.name.trim().is_empty()
                    || rule.value.trim().is_empty()
                    || rule.source.trim().is_empty()
                    || rule.date.trim().is_empty()
                    || rule.confirmed_by.trim().is_empty())
            {
                return Err(ContractError::validation(
                    format!("workshop_profile.rules.{key}"),
                    "confirmed rule requires name, value, source, date, and confirmed_by",
                ));
            }
        }
        if let Some(ref stock) = self.stock {
            if stock.len() > 48 {
                return Err(ContractError::validation("workshop_profile.stock", "max 48 entries"));
            }
            for entry in stock {
                entry.validate()?;
            }
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct WorkshopResponse {
    pub profile: WorkshopProfile,
    pub etag: String,
    pub fields: BTreeMap<String, String>,
    pub confirmed_count: u64,
    pub status: WorkshopRuleStatus,
    pub missing: Vec<String>,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for WorkshopResponse {
    fn validate(&self) -> Result<(), ContractError> {
        self.profile.validate()?;
        check_sha256("workshop_response.etag", &self.etag)?;
        if self.confirmed_count > 22 {
            return Err(ContractError::validation("workshop_response.confirmed_count", "must be <= 22"));
        }
        for k in &self.missing {
            check_nonempty("workshop_response.missing", k)?;
        }
        Ok(())
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SaveWorkshopProfileResponse {
    pub profile: WorkshopProfile,
    pub etag: String,
    pub fields: BTreeMap<String, String>,
    pub confirmed_count: u64,
    pub status: WorkshopRuleStatus,
    pub missing: Vec<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub downgraded_stock_references: Option<Vec<String>>,
    pub project_snapshot: ProjectSnapshot,
    #[serde(flatten)]
    pub extra: ExtraFields,
}

impl Validate for SaveWorkshopProfileResponse {
    fn validate(&self) -> Result<(), ContractError> {
        self.profile.validate()?;
        check_sha256("save_workshop_profile.etag", &self.etag)?;
        self.project_snapshot.validate()?;
        Ok(())
    }
}
