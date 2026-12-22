
from django.urls import path

from .views import (
    BookReviewListView,
    ReviewCreateView,
    MyReviewsView,
    ReviewDetailView,
    StaffReviewListView,
    StaffReviewModerationView,
)

urlpatterns = [
    path(
        'books/<int:book_id>/',
        BookReviewListView.as_view(),
        name='book-reviews',
    ),
    path(
        'books/<int:book_id>/create/',
        ReviewCreateView.as_view(),
        name='review-create',
    ),
    path(
        'my/',
        MyReviewsView.as_view(),
        name='my-reviews',
    ),
    path(
        '<int:pk>/',
        ReviewDetailView.as_view(),
        name='review-detail',
    ),
    path(
        'staff/',
        StaffReviewListView.as_view(),
        name='staff-review-list',
    ),
    path(
        'staff/<int:pk>/moderate/',
        StaffReviewModerationView.as_view(),
        name='staff-review-moderate',
    ),
]
