
from django.contrib import admin

from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'book',
        'user',
        'rating',
        'is_verified_purchase',
        'status',
        'created_at',
    )

    list_filter = (
        'status',
        'rating',
        'is_verified_purchase',
        'created_at',
    )

    search_fields = (
        'book__title',
        'user__email',
        'title',
        'comment',
    )

    list_select_related = (
        'book',
        'user',
        'moderated_by',
    )

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return tuple(
                field.name
                for field in self.model._meta.concrete_fields
                if field.name != 'status'
            )
        return ()

    def save_model(self, request, obj, form, change):
        if change and 'status' in form.changed_data:
            obj.moderated_by = request.user

        super().save_model(request, obj, form, change)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
