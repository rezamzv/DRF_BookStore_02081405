from django.urls import path

from .views import (
    WishlistView,
    AddWishlistItemView,
    RemoveWishlistItemView,
)

urlpatterns = [
    path('', WishlistView.as_view(), name='wishlist'),
    path('add/', AddWishlistItemView.as_view(), name='wishlist-add'),
    path('remove/<int:book_id>/', RemoveWishlistItemView.as_view(), name='wishlist-remove'
    ),
]