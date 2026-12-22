
from django.db.models import Avg, Q
from django.shortcuts import get_object_or_404

from rest_framework import generics
from rest_framework.permissions import (
    AllowAny,
    IsAuthenticated,
    IsAdminUser,
)
from rest_framework.exceptions import ValidationError

from books.models import Book

from .models import Review
from .serializers import (
    ReviewSerializer,
    ReviewCreateSerializer,
    ReviewModerationSerializer,
)
from .services import has_verified_purchase
from .permissions import IsReviewOwnerOrStaff


class BookReviewListView(generics.ListAPIView):

    serializer_class = ReviewSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        book_id = self.kwargs['book_id']

        return Review.objects.filter(
            book_id=book_id,
            status='approved',
        ).select_related('user', 'book')


class ReviewCreateView(generics.CreateAPIView):

    serializer_class = ReviewCreateSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        book = get_object_or_404(
            Book,
            pk=self.kwargs['book_id'],
        )

        if Review.objects.filter(
            book=book,
            user=self.request.user,
        ).exists():
            raise ValidationError(
                'You have already reviewed this book.'
            )

        verified = has_verified_purchase(
            self.request.user,
            book,
        )

        serializer.save(
            book=book,
            user=self.request.user,
            is_verified_purchase=verified,
        )


class MyReviewsView(generics.ListAPIView):

    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Review.objects.filter(
            user=self.request.user,
        ).select_related('book')


class ReviewDetailView(generics.RetrieveUpdateDestroyAPIView):

    serializer_class = ReviewCreateSerializer
    permission_classes = [
        IsAuthenticated,
        IsReviewOwnerOrStaff,
    ]

    def get_queryset(self):
        queryset = Review.objects.select_related(
            'book',
            'user',
        )

        if self.request.user.is_staff:
            return queryset

        return queryset.filter(
            Q(status='approved')
            | Q(user=self.request.user)
        )

    def perform_update(self, serializer):
        review = self.get_object()

        if review.user_id != self.request.user.id:
            raise ValidationError(
                'You cannot edit another user review.'
            )

        serializer.save(
            status='pending',
            moderated_by=None,
            moderation_note='',
        )


class StaffReviewListView(generics.ListAPIView):

    serializer_class = ReviewSerializer
    permission_classes = [IsAdminUser]

    queryset = Review.objects.select_related(
        'book',
        'user',
        'moderated_by',
    )


class StaffReviewModerationView(generics.UpdateAPIView):

    serializer_class = ReviewModerationSerializer
    permission_classes = [IsAdminUser]

    queryset = Review.objects.all()

    def perform_update(self, serializer):
        serializer.save(moderated_by=self.request.user)
