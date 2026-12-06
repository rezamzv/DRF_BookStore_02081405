from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = [
        'reference',
        'order',
        'provider',
        'amount',
        'status',
        'created_at',
    ]

    list_filter = ['status', 'provider', 'created_at']

    search_fields = [
        'reference',
        'transaction_id',
        'order__order_number',
    ]

    readonly_fields = [
        'reference',
        'created_at',
        'updated_at',
        'paid_at',
    ]