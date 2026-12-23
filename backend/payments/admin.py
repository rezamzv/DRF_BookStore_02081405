
from django.contrib import admin

from .models import Payment, Refund


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'reference',
        'order',
        'provider',
        'amount',
        'status',
        'created_at',
        'updated_at',
    )

    list_filter = (
        'status',
        'provider',
        'created_at',
    )

    search_fields = (
        'reference',
        'transaction_id',
        'authority',
        'order__id',
    )

    list_select_related = (
        'order',
    )

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return tuple(
                field.name
                for field in self.model._meta.concrete_fields
            )
        return ()

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = (
        'reference',
        'payment',
        'amount',
        'reason',
        'status',
        'requested_by',
        'reviewed_by',
        'created_at',
        'processed_at',
    )

    list_filter = (
        'status',
        'reason',
        'created_at',
    )

    search_fields = (
        'reference',
        'payment__reference',
        'requested_by__email',
        'provider_refund_id',
    )

    list_select_related = (
        'payment',
        'requested_by',
        'reviewed_by',
    )

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return tuple(
                field.name
                for field in self.model._meta.concrete_fields
            )
        return ()

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
