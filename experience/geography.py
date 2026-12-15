import json
import unicodedata
from functools import lru_cache
from pathlib import Path

from django import forms

from .prices import REGIONS


COMMUNES = json.loads(Path(__file__).with_name("comunas.json").read_text(encoding="utf-8"))


def normalized(value):
    value = "".join(c for c in unicodedata.normalize("NFD", value.casefold()) if not unicodedata.combining(c))
    return " ".join(value.replace("’", "'").split())


REGION_NAMES = {normalized(name): code for code, name in REGIONS.items()}
REGION_NAMES.update({
    "libertador general bernardo o'higgins": 6, "libertador gral. bernardo o'higgins": 6,
    "metropolitana de santiago": 13, "aysen del general carlos ibanez del campo": 11,
    "magallanes y de la antartica chilena": 12,
    "magallanes y de la antartica": 12, "magallanes y antartica": 12,
    "bio-bio": 8, "araucania": 9,
})
COMMUNE_NAMES = {(int(code[:2]), normalized(name)): code for code, name in COMMUNES.items()}


@lru_cache(maxsize=128)
def region_code(value):
    label = normalized(value).removeprefix("region ")
    label = label.removeprefix("del ").removeprefix("de ")
    if len(label) <= 2 and label.isascii() and label.isdecimal():
        code = int(label)
        return code if code in REGIONS else None
    folded = "".join(c for c in label if c.isalnum())
    if folded in {"ohiggins", "libertadorgeneralbernardoohiggins", "libertadorgralbernardoohiggins",
                  "libgralbdoohiggins"}:
        return 6
    return REGION_NAMES.get(label)


@lru_cache(maxsize=4096)
def commune_code(region, value):
    if value in COMMUNES:
        return value if not region or int(value[:2]) == region else ""
    return COMMUNE_NAMES.get((region, normalized(value)), "")


COMMUNE_CHOICES = [
    (name, sorted(((key, label) for key, label in COMMUNES.items() if int(key[:2]) == code),
                  key=lambda option: normalized(option[1])))
    for code, name in REGIONS.items()
]


class CommuneSelect(forms.Select):
    def optgroups(self, name, value, attrs=None):
        groups = super().optgroups(name, value, attrs)
        for _, options, _ in groups:
            for option in options:
                if option["value"]:
                    option["attrs"]["data-region"] = int(option["value"][:2])
        return groups


class CommuneFormMixin:
    region_field = "region"
    store_commune_name = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields["commune"]
        self.fields["commune"] = forms.ChoiceField(
            label="Comuna", required=field.required,
            choices=[("", "Selecciona una comuna" if field.required else "Sin comuna seleccionada"), *COMMUNE_CHOICES],
            widget=CommuneSelect(attrs={"data-commune-for": self.add_prefix(self.region_field)}),
        )
        region_name = self.add_prefix(self.region_field)
        name = self.add_prefix("commune")
        region = region_code(str(self.data.get(region_name) or self.initial.get(self.region_field) or ""))
        if self.is_bound and self.data.get(name):
            legacy = commune_code(region, self.data[name])
            if legacy and legacy != self.data[name]:
                self.data = self.data.copy()
                self.data[name] = legacy
        if value := self.initial.get("commune"):
            self.initial["commune"] = commune_code(region, value)

    def clean(self):
        data = super().clean()
        if code := data.get("commune"):
            region = data.get(self.region_field)
            if not region or not commune_code(region, code):
                self.add_error("commune", "Selecciona una comuna de la región indicada.")
            elif self.store_commune_name:
                data["commune"] = COMMUNES[code]
        return data
