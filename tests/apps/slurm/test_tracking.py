from datetime import datetime
from unittest.mock import Mock

import pytest

from trailblazer.clients.slurm_cli_client.slurm_cli_client import SlurmCLIClient
from trailblazer.constants import TrailblazerStatus, WorkflowManager
from trailblazer.services.analysis_service.analysis_service import AnalysisService
from trailblazer.services.job_service.job_service import JobService
from trailblazer.services.slurm.slurm_cli_service.slurm_cli_service import SlurmCLIService

ROW = "123|analysis|COMPLETED|3712|2026-12-10T12:00:00\n"


def make_services(tmp_path):
    config = tmp_path / "jobs.yaml"
    config.write_text("analysis: [123, 124]\n")
    analysis = Mock(
        id=1,
        case_id="case",
        started_at=datetime(2026, 12, 10),
        workflow_manager=WorkflowManager.SLURM,
        config_path=str(config),
    )
    store = Mock()
    store.get_analysis_with_id.return_value = analysis
    store.get_ongoing_analyses.return_value = [analysis]
    slurm = SlurmCLIService(SlurmCLIClient(None), store)
    jobs = JobService(store, slurm, Mock())
    return store, jobs, AnalysisService(store, jobs)


@pytest.mark.parametrize("response", ["", ROW])
def test_missing_accounting_preserves_analysis_and_jobs(mocker, tmp_path, response):
    mocker.patch("subprocess.check_output", return_value=response)
    store, jobs, analyses = make_services(tmp_path)
    analyses.update_ongoing_analyses()
    store.replace_jobs.assert_not_called()
    store.update_analysis_status.assert_not_called()
    store.update_analysis_progress.assert_not_called()
    jobs.tower_service.update_jobs.assert_not_called()


def test_complete_accounting_updates_all_jobs(mocker, tmp_path):
    output = mocker.patch("subprocess.check_output", return_value=ROW + ROW.replace("123|", "124|"))
    store, jobs, analyses = make_services(tmp_path)
    jobs.update_jobs(1)
    updated = store.replace_jobs.call_args.kwargs["jobs"]
    assert len(updated) == 2
    assert all(job.status == "completed" and job.elapsed == 61 for job in updated)
    assert all(job.started_at == datetime(2026, 12, 10, 12) for job in updated)
    assert output.call_count == 1


def test_upload_missing_accounting_does_not_block_other_uploads(mocker, tmp_path):
    mocker.patch("subprocess.check_output", side_effect=["", ROW])
    store, jobs, analyses = make_services(tmp_path)
    store.get_ongoing_upload_jobs.return_value = [
        Mock(id=1, slurm_id=124),
        Mock(id=2, slurm_id=123),
    ]
    jobs.update_upload_jobs()
    store.update_job.assert_called_once()
    assert store.update_job.call_args.kwargs["job_id"] == 2


def test_tower_tracking_does_not_query_accounting(mocker, tmp_path):
    output = mocker.patch("subprocess.check_output")
    store, jobs, analyses = make_services(tmp_path)
    store.get_analysis_with_id.return_value.workflow_manager = WorkflowManager.TOWER
    jobs.update_jobs(1)
    jobs.tower_service.update_jobs.assert_called_once_with(1)
    output.assert_not_called()


def test_unrelated_tracking_errors_are_still_reported(tmp_path):
    store, jobs, analyses = make_services(tmp_path)
    jobs.update_jobs = Mock(side_effect=RuntimeError("unexpected"))
    analyses.update_ongoing_analyses()
    store.update_analysis_status.assert_called_once_with(1, TrailblazerStatus.ERROR)
