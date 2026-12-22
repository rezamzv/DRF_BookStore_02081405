
from rest_framework import serializers
from .models import Book, Category, Author, Publisher, BookImage, BookEdition


class CategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug']
        read_only_fields = ['id']


class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Author
        fields = [
            'id',
            'first_name',
            'last_name',
            'biography',
            'birth_date',
        ]


class BookEditionSerializer(serializers.ModelSerializer):

    class Meta:
        model = BookEdition
        fields = [
            'id',
            'format',
            'isbn_13',
            'price',
            'stock_quantity',
            'is_available',
            'created_at',
        ]

        read_only_fields = ['id', 'created_at']

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                'Price must be greater than zero.'
            )
        return value

class PublisherSerializer(serializers.ModelSerializer):
    class Meta:
        model = Publisher
        fields = [
            'id',
            'name',
            'description',
            'website',
            'country',
        ]

        read_only_fields = ['id']


class BookImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookImage
        fields = [
            'id',
            'image',
            'alt_text',
            'is_primary',
            'display_order',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']

        
class BookSerializer(serializers.ModelSerializer):
    author = AuthorSerializer(read_only=True)
    publisher = PublisherSerializer(read_only=True)
    images = BookImageSerializer(many=True, read_only=True)
    average_rating = serializers.FloatField(read_only=True)
    review_count = serializers.IntegerField(read_only=True)
    editions = BookEditionSerializer(
    many=True,
    read_only=True
)

    publisher_id = serializers.PrimaryKeyRelatedField(
        queryset=Publisher.objects.all(),
        source='publisher',
        write_only=True,
        required=False,
        allow_null=True
    )

    category = CategorySerializer(read_only=True)

    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        source='category',
        write_only=True
    )

    created_by = serializers.StringRelatedField(read_only=True)
    updated_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Book
        fields = [
            'id',
            'title',
            'images',
            'author',
            'author_id',
            'description',
            'publisher',
            'publisher_id',
            'price',
            'cover_image',
            'category',
            'category_id',
            'published_date',
            'isbn_10',
            'isbn_13',
            'language',
            'pages',
            'edition',
            'editions',
            'publication_date',
            'created_by',
            'updated_by',
            'created_at',
            'updated_at',
            'average_rating',
            'review_count',
        ]

        read_only_fields = [
            'id',
            'created_by',
            'updated_by',
            'created_at',
            'updated_at',
        ]

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                'Price must be greater than zero.'
            )
        return value

    def validate_pages(self, value):
        if value is not None and value <= 0:
            raise serializers.ValidationError(
                'Page count must be greater than zero.'
            )
        return value
