from django.conf import settings
from django.db import models


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    region_code = models.PositiveSmallIntegerField(null=True, blank=True)
    commune = models.CharField(max_length=5, blank=True)
    theme = models.CharField(
        max_length=6, choices=[("system", "Del dispositivo"), ("light", "Claro"), ("dark", "Oscuro")],
        default="system",
    )


class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    reference = models.ForeignKey("marketdata.WeeklyReferencePrice", on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "reference"], name="experience_unique_favorite"),
        ]


class ShoppingList(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)


class ShoppingItem(models.Model):
    shopping_list = models.ForeignKey(ShoppingList, on_delete=models.CASCADE, related_name="items")
    reference = models.ForeignKey("marketdata.WeeklyReferencePrice", on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=9, decimal_places=3)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["shopping_list", "reference"], name="experience_unique_list_item"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="experience_positive_quantity"),
        ]

