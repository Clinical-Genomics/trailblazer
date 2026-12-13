class TrailblazerError(Exception):
    pass


class JobServiceError(TrailblazerError):
    pass


class NoJobsError(JobServiceError):
    pass


class SlurmAccountingUnavailable(JobServiceError):
    """Retry tracking when accounting records are not yet available."""
