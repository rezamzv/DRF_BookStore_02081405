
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

    readonly_fields = (
        'created_at',
        'updated_at',
        'is_verified_purchase',
    )

    list_select_related = (
        'book',
        'user',
        'moderated_by',
    )
