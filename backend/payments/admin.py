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

    readonly_fields = (
        'reference',
        'created_at',
        'updated_at',
        'paid_at',
        'gateway_response',
    )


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

    readonly_fields = (
        'reference',
        'created_at',
        'updated_at',
        'processed_at',
        'gateway_response',
    )