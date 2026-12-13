from pathlib import Path

import pytest

from trailblazer.clients.slurm_cli_client.slurm_cli_client import SlurmCLIClient
from trailblazer.constants import TrailblazerStatus
from trailblazer.services.slurm.slurm_cli_service.slurm_cli_service import SlurmCLIService


def use_accounting(analysis_service):
    jobs = analysis_service.job_service
    jobs.slurm_service = SlurmCLIService(SlurmCLIClient(None), jobs.store)


@pytest.mark.parametrize(
    "state,expected",
    [
        ("PENDING", "pending"),
        ("RUNNING", "running"),
        ("COMPLETED", "completed"),
        ("FAILED", "failed"),
        ("OUT_OF_MEMORY", "failed"),
        ("CANCELLED by 2191", "cancelled"),
        ("TIMEOUT", "failed"),
    ],
)
def test_accounting_updates_persisted_analysis(
    mocker, analysis_service, slurm_analysis, state, expected
):
    use_accounting(analysis_service)
    mocker.patch("subprocess.check_output", return_value=f"6123780|analysis|{state}|120|Unknown\n")
    analysis_service.update_analysis_meta_data(slurm_analysis.id)
    assert slurm_analysis.status == expected
    assert slurm_analysis.jobs[0].status == ("timeout" if state == "TIMEOUT" else expected)
    assert slurm_analysis.progress == (1 if state == "COMPLETED" else 0)


def test_partial_accounting_preserves_jobs_until_next_scan(
    mocker, analysis_service, slurm_analysis
):
    use_accounting(analysis_service)
    output = mocker.patch(
        "subprocess.check_output", return_value="6123780|analysis|RUNNING|120|Unknown\n"
    )
    analysis_service.update_analysis_meta_data(slurm_analysis.id)
    previous_job_id = slurm_analysis.jobs[0].id
    Path(slurm_analysis.config_path).write_text("analysis: [6123780, 6123781]\n")
    output.return_value = "6123780|analysis|COMPLETED|180|Unknown\n"
    analysis_service.update_ongoing_analyses()
    assert slurm_analysis.status == TrailblazerStatus.RUNNING
    assert slurm_analysis.progress == 0
    assert slurm_analysis.jobs[0].id == previous_job_id
    assert slurm_analysis.jobs[0].status == "running"
    output.return_value += "6123781|analysis|COMPLETED|60|Unknown\n"
    analysis_service.update_ongoing_analyses()
    assert slurm_analysis.status == TrailblazerStatus.COMPLETED
    assert slurm_analysis.progress == 1
    assert len(slurm_analysis.jobs) == 2
