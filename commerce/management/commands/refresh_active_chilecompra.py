import os
from datetime import datetime, timedelta
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from commerce.active_procurement import refresh_agile, refresh_tenders
from commerce.models import SourceRun
from commerce.provider_http import ProviderError
from commerce.source_log import RATE_LIMIT_REFERENCE, record


class Command(BaseCommand):
    help = "Verifica licitaciones y Compras Ágiles con el ticket oficial de ChileCompra."

    @sensitive_variables("ticket", "fetch")
    def handle(self, **options):
        ticket = os.environ.get("VIRALSTOCK_CHILECOMPRA_TICKET", "").strip()
        try:
            UUID(ticket)
        except ValueError:
            raise CommandError("Configura VIRALSTOCK_CHILECOMPRA_TICKET con tu ticket personal.") from None
        failed = False
        for provider, fetch in (("chilecompra-tender", refresh_tenders), ("chilecompra-agile", refresh_agile)):
            now = timezone.now()
            previous = SourceRun.objects.filter(provider=provider).order_by("-started_at", "-pk").first()
            if previous and previous.reference.startswith(RATE_LIMIT_REFERENCE):
                resume = datetime.fromisoformat(previous.reference.removeprefix(RATE_LIMIT_REFERENCE))
                if resume > now:
                    self.stdout.write(f"{provider}: espera indicada por el límite de solicitudes.")
                    continue
            if previous and previous.started_at >= now - timedelta(minutes=30):
                self.stdout.write(f"{provider}: verificación reciente, se conserva la cuota.")
                continue
            try:
                result = record(provider, "avisos vigentes", lambda: fetch(ticket))
            except ProviderError as error:
                failed = True
                self.stderr.write(f"{provider}: {error}")
            else:
                self.stdout.write(result["detail"])
        if failed:
            raise CommandError("Al menos una fuente no se pudo verificar. Consulta el registro de actualizaciones.")
