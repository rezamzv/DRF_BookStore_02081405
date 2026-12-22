
from rest_framework import serializers

from .models import Review


class ReviewSerializer(serializers.ModelSerializer):

    username = serializers.CharField(
        source='user.email',
        read_only=True,
    )

    class Meta:
        model = Review
        fields = [
            'id',
            'book',
            'username',
            'rating',
            'title',
            'comment',
            'is_verified_purchase',
            'status',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'book',
            'username',
            'is_verified_purchase',
            'status',
            'created_at',
            'updated_at',
        ]

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError(
                'Rating must be between 1 and 5.'
            )
        return value


class ReviewCreateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Review
        fields = [
            'rating',
            'title',
            'comment',
        ]

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError(
                'Rating must be between 1 and 5.'
            )
        return value


class ReviewModerationSerializer(serializers.ModelSerializer):

    class Meta:
        model = Review
        fields = [
            'status',
            'moderation_note',
        ]

    def validate_status(self, value):
        if value not in ['approved', 'rejected', 'hidden']:
            raise serializers.ValidationError(
                'Invalid moderation status.'
            )
        return value
