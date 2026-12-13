import csv
import subprocess
from datetime import datetime
from io import StringIO

from trailblazer.clients.slurm_cli_client.models import SacctResult
from trailblazer.exceptions import SlurmAccountingUnavailable

SACCT_FIELDS = ("JobIDRaw", "JobName", "State", "ElapsedRaw", "Start")


def cancel_slurm_job(slurm_id: int, analysis_host: str | None = None) -> None:
    """Cancel SLURM job by SLURM job id."""
    scancel_commands: list[str] = ["scancel", str(slurm_id)]
    if analysis_host:
        scancel_commands = ["ssh", analysis_host] + scancel_commands
    subprocess.Popen(scancel_commands)


def get_slurm_queue(
    job_ids: list[int], analysis_host: str | None = None, start_time: datetime | None = None
) -> SacctResult:
    """Fetch all requested allocations before replacing any stored job metadata."""
    if not job_ids:
        raise SlurmAccountingUnavailable("No Slurm job IDs available yet")
    output = get_slurm_queue_output(
        job_ids=",".join(map(str, job_ids)), analysis_host=analysis_host, start_time=start_time
    )
    result = get_sacct_result(output)
    returned_ids = [job.id for job in result.jobs]
    if set(returned_ids) != set(job_ids) or len(returned_ids) != len(set(job_ids)):
        raise SlurmAccountingUnavailable("Slurm accounting returned incomplete or ambiguous jobs")
    return result


def get_slurm_queue_output(
    job_ids: str, analysis_host: str | None = None, start_time: datetime | None = None
) -> str:
    """Query job allocations only; never request every job in the accounting database."""
    commands = [
        "env",
        "SLURM_TIME_FORMAT=standard",
        "sacct",
        "--allocations",
        "--allusers",
        "--noheader",
        "--parsable2",
        "--jobs",
        job_ids,
        "--format",
        "JobIDRaw,JobName%256,State%40,ElapsedRaw,Start",
    ]
    if start_time:
        commands += ["--starttime", start_time.strftime("%Y-%m-%dT%H:%M:%S")]
    if analysis_host:
        commands = ["ssh", analysis_host] + commands
    try:
        return subprocess.check_output(commands, text=True, timeout=60)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        raise SlurmAccountingUnavailable(
            "Unable to read Slurm accounting; retry next scan"
        ) from error


def get_sacct_result(response: str) -> SacctResult:
    """Parse allocation rows, defensively excluding .batch and .extern job steps."""
    jobs = []
    for row in csv.reader(StringIO(response), delimiter="|"):
        if not row or "." in row[0]:
            continue
        jobs.append(dict(zip(SACCT_FIELDS, row, strict=True)))
    return SacctResult(jobs=jobs)
