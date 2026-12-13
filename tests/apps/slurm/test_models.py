from datetime import datetime

import pytest
from pydantic import ValidationError

from trailblazer.clients.slurm_cli_client.models import SacctJob
from trailblazer.constants import SlurmJobStatus


@pytest.mark.parametrize(
    "state,expected",
    [
        ("PENDING", "pending"),
        ("RUNNING", "running"),
        ("COMPLETING", "completing"),
        ("COMPLETED", "completed"),
        ("FAILED", "failed"),
        ("TIMEOUT", "timeout"),
        ("CANCELLED by 2191", "cancelled"),
        ("OUT_OF_MEMORY", "failed"),
        ("NODE_FAIL", "failed"),
        ("BOOT_FAIL", "failed"),
        ("PREEMPTED", "failed"),
        ("DEADLINE", "failed"),
        ("REVOKED", "failed"),
        ("REQUEUED", "pending"),
        ("REQUEUE_HOLD", "pending"),
        ("SUSPENDED", "running"),
        ("CONFIGURING", "running"),
    ],
)
def test_accounting_states(state, expected):
    job = SacctJob(
        JobIDRaw="123",
        JobName="analysis",
        State=state,
        ElapsedRaw="91732",
        Start="2020-10-22T11:43:33",
    )
    assert job.status == SlurmJobStatus(expected)
    assert job.time_elapsed == 1528
    assert job.started_at == datetime(2020, 10, 22, 11, 43, 33)


@pytest.mark.parametrize("start", ["Unknown", "N/A", "None", ""])
def test_pending_job_without_start_time(start):
    job = SacctJob(JobIDRaw="123", JobName="analysis", State="PENDING", ElapsedRaw="0", Start=start)
    assert job.started_at is None
    assert job.time_elapsed == 0


def test_unrecognized_state_is_not_treated_as_completed():
    with pytest.raises(ValidationError):
        SacctJob(JobIDRaw="123", JobName="analysis", State="UNRECOGNIZED", ElapsedRaw="0")
