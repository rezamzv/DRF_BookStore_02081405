from django.contrib import admin

from .models import Book, Category, Author, Publisher, BookImage, BookEdition


class BookImageInline(admin.TabularInline):
    model = BookImage
    extra = 1


class BookEditionInline(admin.TabularInline):
    model = BookEdition
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'slug']
    search_fields = ['name']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):

    inlines = [
        BookImageInline,
        BookEditionInline,
    ]

    list_display = [
        'id',
        'title',
        'author',
        'category',
        'publisher',
        'isbn_13',
        'price',
        'created_by',
        'updated_by',
    ]

    list_filter = [
        'category',
        'created_at',
        'updated_at',
    ]

    search_fields = [
        'title',
        'author__first_name',
        'author__last_name',
        'publisher__name',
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


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ['id', 'first_name', 'last_name']
    search_fields = ['first_name', 'last_name']


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'country', 'website']
    search_fields = ['name', 'country']


@admin.register(BookImage)
class BookImageAdmin(admin.ModelAdmin):
    list_display = ['id', 'book', 'is_primary', 'display_order']
    list_filter = ['is_primary']