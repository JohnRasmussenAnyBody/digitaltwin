# models.py
"""
Django ORM model definition for a digital twin application.

Design goals:
- Django/Postgres holds: users, subjects, trials/sessions, taxonomy labels,
  scalar measurements, and metadata needed for auditing and searching.
- High-volume movement/time-series data is stored externally (e.g., Parquet files),
  and Django stores only a stable reference (URI/path) + metadata.
- GDPR-friendly: store "age at event" (age_days) with each trial/session; birth_date
  can be purged when the user quits.

Core entities:
1) auth_user (Django built-in)
2) Subject: a person/entity with optional link to a Django user
3) Taxonomy: standardized labels with aliases
4) Trial: a session/acquisition/event for a subject (multi-modality) + age_days at event time
5) MeasurementData: scalar values per (trial, taxonomy)
6) MovementData: pointer to Parquet payload + metadata (no blobs in DB)
"""

from __future__ import annotations

import uuid
from datetime import date

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


def compute_age_days(birth_date: date, dt) -> int:
    """
    Compute age in days at datetime dt.

    - birth_date is a datetime.date
    - dt is a datetime.datetime (timezone-aware or naive)
    """
    return (dt.date() - birth_date).days


class Taxonomy(models.Model):
    """
    Stores taxonomy labels (codes) and possible aliases.

    Example taxonomy code:
        anthro.functional.ANSUR.STATURE
    """
    code = models.TextField(unique=True, help_text="Unique measurement label / code.")
    aliases = models.JSONField(
        default=list,
        blank=True,
        help_text="List of alternative names for the code (strings).",
    )

    class Meta:
        indexes = [
            models.Index(fields=["code"]),
        ]

    def __str__(self) -> str:
        return self.code


class Subject(models.Model):
    """
    Represents an entity for which we have measurements.

    - If 'user' is set, this subject corresponds to a real Django user.
    - If 'user' is None, this subject might be external or anonymized.
    - 'anonymized_at' records when PII linkage was removed.
    - 'birth_date' is optional and can be purged after computing age_days on trials.
    """

    class Sex(models.IntegerChoices):
        UNKNOWN = 0, "Unknown"
        MAN = 1, "Man"
        WOMAN = 2, "Woman"

    user = models.OneToOneField(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        help_text="Link to a Django user, if any.",
    )
    anonymized_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When this subject was anonymized (no longer linked to user PII).",
    )

    # Birth date is optional; you can purge it after computing age_days in Trial records.
    birth_date = models.DateField(null=True, blank=True, help_text="Birth date, if known.")
    sex = models.SmallIntegerField(
        choices=Sex.choices,
        default=Sex.UNKNOWN,
        help_text="Recorded sex.",
    )

    created_at = models.DateTimeField(default=timezone.now, editable=False)

    def anonymize(self) -> None:
        """Break link to auth_user and mark anonymization time."""
        self.user = None
        self.anonymized_at = timezone.now()
        self.save(update_fields=["user", "anonymized_at"])

    def purge_birth_date(self) -> None:
        """
        Remove birth_date (PII minimization). Safe if your workflow stores age_days on trials.
        """
        self.birth_date = None
        self.save(update_fields=["birth_date"])

    def __str__(self) -> str:
        if self.anonymized_at:
            return f"Subject {self.pk} (anonymized)"
        if self.user:
            return f"Subject {self.pk} (User={self.user.username})"
        return f"Subject {self.pk} (external)"


class Trial(models.Model):
    """
    A session / acquisition / event for a given subject.

    Examples:
    - "ANSUR intake"
    - "CT scan"
    - "X-ray"
    - "Gait trial (C3D)"
    - "Running trial with IMUs"
    """

    class Modality(models.TextChoices):
        UNKNOWN = "unknown", "Unknown"
        ANTHRO = "anthro", "Anthropometrics"
        CLINICAL = "clinical", "Clinical"
        XRAY = "xray", "X-ray"
        CT = "ct", "CT"
        MRI = "mri", "MRI"
        DICOM = "dicom", "DICOM study"
        MOCAP_C3D = "mocap_c3d", "Motion capture (C3D)"
        IMU = "imu", "IMU"
        FORCE_PLATE = "force_plate", "Force plate"
        DIGITAL_TWIN = "digital_twin", "Digital twin / simulation"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="trials",
        help_text="Subject this trial/session belongs to.",
    )

    modality = models.CharField(
        max_length=32,
        choices=Modality.choices,
        default=Modality.UNKNOWN,
        help_text="High-level modality for this trial/session.",
    )
    label = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Human-friendly label (optional), e.g. 'Treadmill trial 3'.",
    )

    # Links to external systems / identifiers (useful for DICOM, PACS, lab systems, file repositories)
    source_system = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text="Origin system, e.g. 'PACS', 'Vicon', 'Xsens', 'ResearchRepo'.",
    )
    external_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="External identifier (e.g., DICOM StudyInstanceUID, lab accession, acquisition UUID).",
    )

    # When the session happened
    datetime = models.DateTimeField(default=timezone.now, help_text="When this measurement/session occurred.")

    # Age at event time (GDPR-friendly derived value). Compute from birth_date while available, then purge birth_date later.
    age_days = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Age in days at the time of this trial/session.",
    )

    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        indexes = [
            models.Index(fields=["subject", "datetime"]),
            models.Index(fields=["modality", "datetime"]),
            models.Index(fields=["source_system", "external_id"]),
        ]

    def save(self, *args, **kwargs):
        """
        Auto-fill age_days if missing and if the subject.birth_date is available.
        """
        if self.age_days is None and self.subject_id and self.datetime:
            bd = getattr(self.subject, "birth_date", None)
            if bd:
                self.age_days = compute_age_days(bd, self.datetime)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        base = f"Trial {self.id} ({self.get_modality_display()})"
        if self.label:
            base += f" - {self.label}"
        return base


class MeasurementData(models.Model):
    """
    Scalar measurements associated with a trial.

    Examples:
    - height, weight, BMI
    - gait speed
    - summary stats / digital twin parameters (scalars)

    NOTE:
    - Age-at-event is stored on Trial.age_days.
    - If later you record measurements whose timestamp differs materially from Trial.datetime,
      you can add an optional age_days field here as an override.
    """

    trial = models.ForeignKey(
        Trial,
        on_delete=models.CASCADE,
        related_name="measurements",
        help_text="Trial/session this value belongs to.",
    )
    tax = models.ForeignKey(
        Taxonomy,
        on_delete=models.CASCADE,
        related_name="measurements",
        help_text="Taxonomy code describing what this value represents.",
    )
    is_predicted = models.BooleanField(
        default=False,
        help_text="Whether this value is predicted (e.g., ML/model) rather than observed.",
    )
    value = models.FloatField(help_text="Measured or predicted scalar value.")
    unit = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text="Optional unit string (e.g. 'kg', 'm', 'deg', 'm/s').",
    )
    recorded_at = models.DateTimeField(
        default=timezone.now,
        help_text="When this value was recorded/entered (may differ from trial datetime).",
    )

    class Meta:
        constraints = [
            # Typically: one scalar per (trial, taxonomy, predicted/observed)
            models.UniqueConstraint(
                fields=["trial", "tax", "is_predicted"],
                name="uq_measurement_trial_tax_pred",
            )
        ]
        indexes = [
            models.Index(fields=["trial", "tax"]),
            models.Index(fields=["tax", "recorded_at"]),
        ]

    def __str__(self) -> str:
        subj_id = self.trial.subject_id
        suffix = "pred" if self.is_predicted else "obs"
        unit = f" {self.unit}" if self.unit else ""
        age = f", age_days={self.trial.age_days}" if self.trial.age_days is not None else ""
        return f"{self.tax.code} = {self.value}{unit} ({suffix}, Subject {subj_id}{age})"


class MovementData(models.Model):
    """
    Metadata + reference to externally stored movement / time-series payload.

    The Parquet file is not stored in the database. Instead we store:
    - a stable URI/path to the parquet object
    - minimal metadata to help search / validate / reproduce pipelines

    Recommended parquet layout:
    - rows: time samples (or frames)
    - columns: signals (marker coords, joint angles, GRF components, etc.)

    NOTE:
    - Age-at-event is stored on Trial.age_days.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    trial = models.ForeignKey(
        Trial,
        on_delete=models.CASCADE,
        related_name="movement_payloads",
        help_text="Trial/session this movement data belongs to.",
    )

    parquet_uri = models.TextField(
        help_text=(
            "Location of the Parquet file (e.g., path, s3://bucket/key, "
            "azure://container/blob). This is the system of record for movement payload."
        )
    )

    # Optional description of what the parquet contains (signals/taxonomies)
    signal_taxonomy_codes = models.JSONField(
        default=list,
        blank=True,
        help_text="List of taxonomy codes describing signals stored in the parquet (optional).",
    )

    # Useful for quick filtering and validation
    n_samples = models.IntegerField(null=True, blank=True, help_text="Number of time samples/frames, if known.")
    sampling_hz = models.FloatField(null=True, blank=True, help_text="Sampling frequency in Hz, if known.")

    # Provenance / reproducibility
    pipeline_name = models.CharField(
        max_length=128,
        blank=True,
        default="",
        help_text="Name of processing pipeline that produced the parquet (optional).",
    )
    pipeline_version = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text="Pipeline version or git commit hash (optional).",
    )
    checksum_sha256 = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text="Optional SHA256 checksum of parquet object for integrity checks.",
    )

    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        indexes = [
            models.Index(fields=["trial", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"MovementData {self.id} for Trial {self.trial_id}"
