
from django.urls import path

from .views import (
    BookListCreateView,
    BookDetailView,
    CategoryListCreateView,
    CategoryDetailView,
)

urlpatterns = [

    # Books
    path('', BookListCreateView.as_view(), name='book-list'),
    path('<int:pk>/', BookDetailView.as_view(), name='book-detail'),

    # Categories
    path(
        'categories/',
        CategoryListCreateView.as_view(),
        name='category-list'
    ),

    path(
        'categories/<int:pk>/',
        CategoryDetailView.as_view(),
        name='category-detail'
    ),
]
