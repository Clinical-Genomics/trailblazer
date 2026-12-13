import subprocess
from datetime import datetime

import pytest

from trailblazer.clients.slurm_cli_client.utils import (
    cancel_slurm_job,
    get_sacct_result,
    get_slurm_queue,
)
from trailblazer.exceptions import SlurmAccountingUnavailable

ROW = "123|analysis,with-comma|COMPLETED|3712|2026-12-10T12:00:00\n"


def test_parse_single_allocation_and_ignore_steps():
    result = get_sacct_result(
        ROW + "123.batch|batch|FAILED|0|Unknown\n123.extern|extern|COMPLETED|0|Unknown\n"
    )
    assert len(result.jobs) == 1
    assert result.jobs[0].id == 123
    assert result.jobs[0].step == "analysis,with-comma"
    assert result.jobs[0].time_elapsed == 61


@pytest.mark.parametrize("host", [None, "hasta"])
def test_query_known_jobs_locally_and_over_ssh(mocker, host):
    output = mocker.patch("subprocess.check_output", return_value=ROW)
    result = get_slurm_queue([123], analysis_host=host, start_time=datetime(2026, 12, 9))
    assert result.jobs[0].status == "completed"
    command = output.call_args.args[0]
    if host:
        assert command[:2] == ["ssh", host]
    assert "sacct" in command and "squeue" not in command
    assert "--allocations" in command and "--allusers" in command
    assert command[command.index("--jobs") + 1] == "123"
    assert command[command.index("--starttime") + 1] == "2026-12-09T00:00:00"
    assert "SLURM_TIME_FORMAT=standard" in command
    output.assert_called_once_with(command, text=True, timeout=60)


@pytest.mark.parametrize("response", ["", ROW, ROW + ROW, ROW.replace("123|", "456|")])
def test_missing_partial_duplicate_and_unexpected_records_are_deferred(mocker, response):
    mocker.patch("subprocess.check_output", return_value=response)
    with pytest.raises(SlurmAccountingUnavailable):
        get_slurm_queue([123, 124])


def test_no_ids_does_not_query_entire_database(mocker):
    output = mocker.patch("subprocess.check_output")
    with pytest.raises(SlurmAccountingUnavailable):
        get_slurm_queue([])
    output.assert_not_called()


@pytest.mark.parametrize(
    "error", [subprocess.TimeoutExpired("sacct", 60), subprocess.CalledProcessError(1, "sacct")]
)
def test_accounting_failure_can_be_retried(mocker, error):
    mocker.patch("subprocess.check_output", side_effect=error)
    with pytest.raises(SlurmAccountingUnavailable):
        get_slurm_queue([123])


@pytest.mark.parametrize("host", [None, "hasta"])
def test_cancellation_command_is_unchanged(mocker, host):
    popen = mocker.patch("subprocess.Popen")
    cancel_slurm_job(123, analysis_host=host)
    expected = ["scancel", "123"]
    if host:
        expected = ["ssh", host] + expected
    popen.assert_called_once_with(expected)
