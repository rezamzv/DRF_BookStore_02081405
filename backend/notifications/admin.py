
from django.contrib import admin

from .models import Notification, NotificationDelivery


class NotificationDeliveryInline(admin.StackedInline):
    model = NotificationDelivery
    extra = 0
    can_delete = False
    readonly_fields = (
        'recipient',
        'subject',
        'status',
        'attempts',
        'error_message',
        'sent_at',
        'created_at',
        'updated_at',
    )

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'notification_type',
        'title',
        'is_read',
        'email_status',
        'created_at',
    )

    list_filter = (
        'notification_type',
        'is_read',
        'email_status',
        'created_at',
    )

    search_fields = (
        'user__email',
        'title',
        'message',
    )

    list_select_related = ('user',)

    readonly_fields = tuple(
        field.name
        for field in Notification._meta.concrete_fields
    )

    inlines = [NotificationDeliveryInline]

    def has_add_permission(self, request):
        return False


@admin.register(NotificationDelivery)
class NotificationDeliveryAdmin(admin.ModelAdmin):
    list_display = (
        'recipient',
        'subject',
        'status',
        'attempts',
        'sent_at',
        'created_at',
    )

    list_filter = (
        'status',
        'created_at',
    )

    search_fields = (
        'recipient',
        'subject',
    )

    readonly_fields = tuple(
        field.name
        for field in NotificationDelivery._meta.concrete_fields
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
