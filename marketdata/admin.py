from django.contrib import admin

from .models import WeeklyReferencePrice


@admin.register(WeeklyReferencePrice)
class WeeklyReferencePriceAdmin(admin.ModelAdmin):
    list_display = (
        "product", "unit", "region_code", "sector", "outlet_type", "week_start",
        "minimum_clp", "maximum_clp", "average_clp", "source",
    )
    list_filter = ("source", "region_code", "outlet_type")
    search_fields = ("product", "sector")
    list_select_related = ("source",)
    show_full_result_count = False

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
