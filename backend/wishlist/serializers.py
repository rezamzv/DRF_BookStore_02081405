
from rest_framework import serializers

from .models import Wishlist, WishlistItem
from books.serializers import BookSerializer
from books.models import Book

class WishlistItemSerializer(serializers.ModelSerializer):
    book = BookSerializer(read_only=True)
  
    class Meta:
        model = WishlistItem
        fields = [
            'id',
            'book',
            'added_at',
        ]
        read_only_fields = ['id', 'added_at']


class WishlistSerializer(serializers.ModelSerializer):
    items = WishlistItemSerializer(many=True, read_only=True)

    class Meta:
        model = Wishlist
        fields = [
            'id',
            'items',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields

class AddWishlistItemSerializer(serializers.Serializer):
    book_id = serializers.PrimaryKeyRelatedField(
        queryset=Book.objects.all(),
        source='book'
    )