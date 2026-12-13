from trailblazer.clients.slurm_cli_client.models import SacctJob
from trailblazer.services.slurm.dtos import SlurmJobInfo


def create_job_info_dto(job: SacctJob) -> SlurmJobInfo:
    return SlurmJobInfo(
        name=job.step,
        slurm_id=job.id,
        status=job.status,
        started_at=job.started_at,
        elapsed=job.time_elapsed,
    )
