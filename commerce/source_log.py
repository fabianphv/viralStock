from django.utils import timezone

from .models import SourceRun
from .provider_http import ProviderRateLimited


RATE_LIMIT_REFERENCE = "http429:"


def record(provider, operation, action):
    run = SourceRun.objects.create(provider=provider, operation=operation)
    try:
        result = action()
    except Exception as error:
        run.status = "error"
        run.detail = (str(error) if isinstance(error, ValueError) else type(error).__name__)[:300]
        if isinstance(error, ProviderRateLimited):
            run.reference = RATE_LIMIT_REFERENCE + error.resume_at.isoformat()
        raise
    else:
        run.status = "ok"
        run.count = result.get("added", 0)
        run.detail = result.get("detail", "")[:300]
        return result
    finally:
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "count", "detail", "finished_at", "reference"])

