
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

    readonly_fields = (
        'created_at',
        'updated_at',
    )


@admin.register(CouponUsage)
class CouponUsageAdmin(admin.ModelAdmin):
    list_display = (
        'coupon',
        'user',
        'order',
        'status',
        'created_at',
    )

    list_filter = (
        'status',
        'coupon',
    )

    search_fields = (
        'coupon__code',
        'user__email',
        'order__order_number',
    )

    list_select_related = (
        'coupon',
        'user',
        'order',
    )

    readonly_fields = tuple(
        field.name
        for field in CouponUsage._meta.concrete_fields
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
