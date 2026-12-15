from django.contrib import admin

from .models import CommercialSource, RetailPrice, RetailProduct, TrendObservation, TrendSeries, TrialPlan

admin.site.register(CommercialSource)
admin.site.register(RetailProduct)
admin.site.register(RetailPrice)
admin.site.register(TrendSeries)
admin.site.register(TrendObservation)


@admin.register(TrialPlan)
class TrialPlanAdmin(admin.ModelAdmin):
    list_display = ("user", "plan", "expires")
    autocomplete_fields = ("user",)
    list_filter = ("plan",)

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    has_add_permission = has_view_permission
    has_change_permission = has_view_permission
    has_delete_permission = has_view_permission

