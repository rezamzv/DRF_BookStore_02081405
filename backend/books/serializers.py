
from rest_framework import serializers
from .models import Book, Category


class CategorySerializer(serializers.ModelSerializer):

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug']
        read_only_fields = ['id']


class BookSerializer(serializers.ModelSerializer):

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
            'author',
            'description',
            'price',
            'cover_image',
            'category',
            'category_id',
            'published_date',
            'created_by',
            'updated_by',
            'created_at',
            'updated_at',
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
