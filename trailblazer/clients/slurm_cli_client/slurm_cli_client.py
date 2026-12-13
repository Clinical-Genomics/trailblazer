from datetime import datetime

from trailblazer.clients.slurm_cli_client.models import SacctResult
from trailblazer.clients.slurm_cli_client.utils import cancel_slurm_job, get_slurm_queue


class SlurmCLIClient:
    def __init__(self, host: str):
        self.host = host

    def get_slurm_queue(
        self, job_ids: list[int], start_time: datetime | None = None
    ) -> SacctResult:
        return get_slurm_queue(job_ids=job_ids, analysis_host=self.host, start_time=start_time)

    def cancel_job(self, job_id: int) -> None:
        cancel_slurm_job(slurm_id=job_id, analysis_host=self.host)
