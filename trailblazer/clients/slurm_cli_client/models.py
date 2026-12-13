from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from trailblazer.constants import SlurmJobStatus


class SacctJob(BaseModel):
    """Allocation metadata from sacct, in Trailblazer's existing units and states."""

    id: int = Field(alias="JobIDRaw")
    step: str = Field(alias="JobName")
    status: SlurmJobStatus = Field(alias="State")
    time_elapsed: int = Field(alias="ElapsedRaw")
    started_at: datetime | None = Field(None, alias="Start")

    @field_validator("status", mode="before")
    @classmethod
    def convert_status(cls, raw_status: str) -> str:
        status = raw_status.split()[0].lower()
        if status in {
            "out_of_memory",
            "node_fail",
            "boot_fail",
            "deadline",
            "preempted",
            "revoked",
        }:
            return SlurmJobStatus.FAILED
        if status in {"requeued", "requeue_fed", "requeue_hold", "resv_del_hold"}:
            return SlurmJobStatus.PENDING
        if status in {"configuring", "resizing", "signaling", "stage_out", "suspended", "stopped"}:
            return SlurmJobStatus.RUNNING
        return status

    @field_validator("time_elapsed", mode="before")
    @classmethod
    def convert_elapsed_to_minutes(cls, seconds: str) -> int:
        return int(seconds) // 60

    @field_validator("started_at", mode="before")
    @classmethod
    def convert_started_at(cls, value: str) -> str | None:
        return None if value in {"Unknown", "N/A", "None", ""} else value


class SacctResult(BaseModel):
    jobs: list[SacctJob]
