import re
import unicodedata
from datetime import timedelta
from email.utils import parsedate_to_datetime
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser
from xml.etree import ElementTree

from django.db import transaction
from django.utils import timezone

from .models import Alert, RssFavorite, RssTrend

FEED = "https://trends.google.com/trending/rss?geo=CL"
ROBOTS = "https://trends.google.com/robots.txt"
AGENT = "ViralStock"
PROVIDER = "google-rss"
LIMIT = 1024 * 1024
BLOCK = re.compile(
    r"\b(vs|contra|goles?|marcador|partido|fixture|liga|nba|mundial|copa|clasificacion|alineacion|"
    r"resultados?|elecciones?|presidente|presidencial|ministro|senador|congreso|gobierno|"
    r"terremoto|sismo|incendio|fallecio|muerte|accidente|noticias?|en vivo|horario|"
    r"boxeo|ufc|director tecnico|sentencia|juicio|detenido|arancel|crisis|retiran|retirado)\b"
)
RULES = (
    ("perfume", r"perfumes?|fragancias?|eau de parfum|colonia arabe"),
    ("phones", r"fundas? (?:para |de )?(?:celular|iphone|samsung|movil)|cargadores?|power ?banks?|magsafe"),
    ("beauty", r"maquillaje|serum|mascara de pestanas|labiales?|protector solar|crema facial"),
    ("pets", r"arena sanitaria|rascador|correa para perro|alimento para (?:perros|gatos)|cama para mascotas"),
    ("gaming", r"consola(?:s)?|nintendo switch|playstation [45]|xbox series|mando gamer|videojuegos?"),
    ("tech", r"iphone(?: \d{1,2})?|galaxy s\d+|tablets?|notebooks?|audifonos|smartwatch|tarjeta grafica|monitores? gamer|impresoras? 3d|teclados? mecanicos?|proyectores? portatiles?"),
    ("home", r"freidoras? de aire|aspiradora|sabanas|humidificador|cafetera|organizador de cocina|ventiladores? portatiles?|luces? led recargables?"),
    ("fashion", r"zapatillas|chaquetas|vestidos|ropa termica|poleras"),
    ("viral", r"labubu|fidget spinner|pop it|tamagotchi"),
)


def normalize(value):
    plain = unicodedata.normalize("NFKD", value.casefold())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in plain if not unicodedata.combining(c))))


def classify(key):
    if not key or BLOCK.search(key):
        return None
    return next((category for category, words in RULES if re.search(rf"\b(?:{words})\b", key)), None)


def recent_matching_signals(query):
    key = normalize(query)
    if len(key) < 4:
        return []
    now = timezone.now()
    candidates = RssTrend.objects.filter(
        normalized__contains=key, published_at__range=(now - timedelta(days=7), now),
    ).order_by("-published_at", "term")
    phrase = re.compile(rf"\b{re.escape(key)}\b")
    return [row for row in candidates[:50] if phrase.search(row.normalized)][:3]


def parse_feed(raw, now):
    if len(raw) > LIMIT or re.search(br"<!\s*(DOCTYPE|ENTITY)", raw, re.IGNORECASE):
        raise ValueError("El RSS supera los límites o contiene declaraciones XML inesperadas.")
    try:
        root = ElementTree.fromstring(raw)
    except ElementTree.ParseError as error:
        raise ValueError("Google Trends no devolvió XML RSS válido.") from error
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise ValueError("Google Trends no devolvió el canal RSS esperado.")
    items = {}
    discarded = 0
    for row in channel.findall("item"):
        term = (row.findtext("title") or "").strip()
        key = normalize(term)
        category = classify(key)
        try:
            published = parsedate_to_datetime(row.findtext("pubDate") or "")
        except (ValueError, TypeError, OverflowError):
            discarded += 1
            continue
        if (not category or len(term) > 180 or len(key) > 180 or timezone.is_naive(published)
                or not now - timedelta(days=7) <= published <= now + timedelta(minutes=5)):
            discarded += 1
            continue
        traffic = (row.findtext("{https://trends.google.com/trending/rss}approx_traffic") or "").strip()
        match = re.fullmatch(r"([0-9]{1,3}(?:,[0-9]{3})*|[0-9]{1,9})\+", traffic)
        floor = int(match[1].replace(",", "")) if match else None
        floor = floor if floor and floor <= 2_147_483_647 else None
        previous = items.get(key)
        if previous is None or published > previous["published_at"]:
            items[key] = dict(term=term, category=category, published_at=published, traffic_floor=floor)
    return items, discarded


def read(url):
    request = Request(url, headers={"User-Agent": f"{AGENT}/1.0"})
    with urlopen(request, timeout=15) as response:
        if response.geturl() != url:
            raise ValueError("El origen oficial redirigió a otra URL.")
        return response.read(LIMIT + 1)


@transaction.atomic
def save_signals(items, now):
    added = 0
    for key, data in items.items():
        trend, created = RssTrend.objects.get_or_create(normalized=key, defaults=data | {"checked_at": now})
        if not created and data["published_at"] < trend.published_at:
            continue
        renewed = created or data["published_at"] > trend.published_at
        if not created:
            RssTrend.objects.filter(pk=trend.pk).update(**data, checked_at=now)
        if renewed:
            users = RssFavorite.objects.filter(trend=trend, user__is_active=True).values_list("user_id", flat=True)
            Alert.objects.bulk_create([
                Alert(user_id=user_id, kind=Alert.Kind.RSS, target_id=trend.pk,
                      event_key=f"rss:{trend.pk}:{int(data['published_at'].timestamp())}",
                      title=f"Volvió a aparecer · {data['term']}"[:200],
                      text="Google Trends volvió a mostrar esta búsqueda favorita en el RSS de Chile.")
                for user_id in users
            ], ignore_conflicts=True)
        added += int(created)
    return added


def refresh():
    rules = read(ROBOTS)
    if len(rules) > LIMIT or b"user-agent:" not in rules.lower():
        raise ValueError("No fue posible comprobar las instrucciones de acceso de Google.")
    policy = RobotFileParser()
    policy.parse(rules.decode("utf-8-sig").splitlines())
    if not policy.can_fetch(AGENT, FEED):
        raise ValueError("Las instrucciones de Google impiden la consulta automática del RSS.")
    raw = read(FEED)
    now = timezone.now()
    items, discarded = parse_feed(raw, now)
    added = save_signals(items, now)
    return {"added": added, "detail": f"{len(items)} candidatas únicas, {discarded} descartadas."}

