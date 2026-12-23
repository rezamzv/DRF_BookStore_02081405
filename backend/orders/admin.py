
from django.contrib import admin

from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False

    readonly_fields = (
        'edition',
        'book_title',
        'edition_format',
        'unit_price',
        'quantity',
        'subtotal',
    )

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_number',
        'user',
        'status',
        'total',
        'created_at',
    )

    list_filter = (
        'status',
        'created_at',
    )

    search_fields = (
        'order_number',
        'user__email',
    )

    list_select_related = (
        'user',
        'shipping_method',
        'coupon',
    )

    inlines = [OrderItemInline]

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
