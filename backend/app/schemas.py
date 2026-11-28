from typing import Any

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    email: str
    password: str


class PatientIn(BaseModel):
    """Ingest payload. Clinical fields follow the UCI Diabetes 130 column semantics."""

    name: str | None = None
    mrn: str | None = None
    language: str = "en"
    age: str = "[60-70)"
    race: str = "Unknown"
    gender: str = "Unknown"
    department: str = "Internal Medicine"
    admission_type_id: int = 1
    discharge_disposition_id: int = 1
    admission_source_id: int = 7
    time_in_hospital: int = Field(3, ge=1, le=60)
    num_lab_procedures: int = Field(30, ge=0)
    num_procedures: int = Field(0, ge=0)
    num_medications: int = Field(10, ge=0)
    number_outpatient: int = Field(0, ge=0)
    number_emergency: int = Field(0, ge=0)
    number_inpatient: int = Field(0, ge=0)
    diag_1: str = "250"
    diag_2: str = "Unknown"
    diag_3: str = "Unknown"
    number_diagnoses: int = Field(5, ge=1, le=20)
    a1c_result: str = "None"
    insulin: str = "No"
    med_change: str = "No"
    diabetes_med: str = "Yes"
    days_until_discharge: int = 2


class ClinicalUpdate(BaseModel):
    changes: dict[str, Any]


class WhatIfIn(BaseModel):
    catalog_ids: list[int] = []
    overrides: dict[str, Any] | None = None


class OptimizeIn(BaseModel):
    capacity: dict[str, int] | None = None
    department: str | None = None


class ReviewIn(BaseModel):
    patient_id: int
    decision: str
    comment: str | None = None
    cancel_intervention_ids: list[int] = []
    add_catalog_ids: list[int] = []


class InterventionIn(BaseModel):
    catalog_id: int
    status: str = "planned"


class InterventionPatch(BaseModel):
    status: str


class FollowupPatch(BaseModel):
    status: str | None = None
    outcome_notes: str | None = None
    readmitted_flag: bool | None = None
    assignee_id: int | None = None


class ChatIn(BaseModel):
    patient_id: int
    question: str = Field(min_length=1, max_length=500)


class DischargeIn(BaseModel):
    language: str = "en"


class AssignIn(BaseModel):
    assignee_id: int | None
