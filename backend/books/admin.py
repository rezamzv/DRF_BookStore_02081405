
from django.contrib import admin

from .models import Book, Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):

    list_display = ['id', 'name', 'slug']
    search_fields = ['name']
    prepopulated_fields = {
        'slug': ('name',)
    }


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):

    list_display = [
        'id',
        'title',
        'author',
        'category',
        'price',
        'created_by',
        'updated_by',
        'updated_at',
    ]

    list_filter = [
        'category',
        'created_at',
        'updated_at',
    ]

    search_fields = [
        'title',
        'author',
    ]

    readonly_fields = [
        'created_by',
        'updated_by',
        'created_at',
        'updated_at',
    ]

    def save_model(self, request, obj, form, change):

        if change:
            obj.updated_by = request.user
        else:
            obj.created_by = request.user

        super().save_model(request, obj, form, change)

