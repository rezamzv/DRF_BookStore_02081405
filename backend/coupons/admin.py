
from django.contrib import admin

from .models import Coupon, CouponUsage


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        'code',
        'discount_type',
        'discount_value',
        'is_active',
        'starts_at',
        'expires_at',
        'usage_limit',
    )

    list_filter = (
        'discount_type',
        'is_active',
    )

    search_fields = ('code',)
    readonly_fields = ('created_at', 'updated_at')


@admin.register(CouponUsage)
class CouponUsageAdmin(admin.ModelAdmin):
    list_display = (
        'coupon',
        'user',
        'order',
        'status',
        'created_at',
    )

    list_filter = ('status', 'coupon')
    search_fields = (
        'coupon__code',
        'user__email',
        'order__order_number',
    )

    readonly_fields = (
        'coupon',
        'user',
        'order',
        'status',
        'created_at',
        'updated_at',
    )
