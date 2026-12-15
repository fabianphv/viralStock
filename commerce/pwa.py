from django.conf import settings
from django.http import FileResponse, JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_safe

from .briefing import public_brief


@require_safe
def manifest(request):
    return JsonResponse({
        "id": "/", "name": "ViralStock · Compra inteligente. Vende mejor.",
        "short_name": "ViralStock", "lang": "es-CL", "start_url": reverse("home"),
        "scope": "/", "display": "standalone", "theme_color": "#125847", "background_color": "#f6f8f5",
        "icons": [
            {"src": f"/static/pwa-{size}.png", "sizes": f"{size}x{size}",
             "type": "image/png", "purpose": "any maskable"} for size in (192, 512)
        ],
    }, content_type="application/manifest+json")


@require_safe
def worker(request):
    response = FileResponse(
        (settings.BASE_DIR / "static" / "service-worker.js").open("rb"),
        content_type="application/javascript",
    )
    response["Cache-Control"] = "no-cache"
    return response


@require_safe
def offline_public(request):
    from django.utils import timezone
    brief = public_brief()
    response = JsonResponse({
        "captured_at": timezone.now().isoformat(),
        "wholesale": brief["wholesale_date"], "retail": brief["weekly_date"],
        "bacan": brief["bacan_date"], "pairs": brief["pairs"],
    })
    response["X-ViralStock-Public"] = "1"
    return response

