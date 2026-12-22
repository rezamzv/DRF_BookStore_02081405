
from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import Book, Category
from .serializers import BookSerializer, CategorySerializer
from .permissions import IsStaffOrReadOnly
from .pagination import BookPagination
from django.db.models import Avg, Count, Q


def get_book_queryset():
    return (
        Book.objects
        .select_related(
            'category',
            'author',
            'publisher',
            'created_by',
            'updated_by',
        )
        .prefetch_related(
            'images',
            'editions',
        )
        .annotate(
            average_rating=Avg(
                'reviews__rating',
                filter=Q(reviews__status='approved'),
            ),
            review_count=Count(
                'reviews',
                filter=Q(reviews__status='approved'),
                distinct=True,
            ),
        )
    )
# BOOK VIEWS
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, filters

class BookListCreateView(generics.ListCreateAPIView):

    queryset = get_book_queryset()

    serializer_class = BookSerializer
    permission_classes = [IsStaffOrReadOnly]
    pagination_class = BookPagination

    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    filterset_fields = {
        'category__slug': ['exact'],
        'author__first_name': ['exact', 'icontains'],
        'author__last_name': ['exact', 'icontains'],
        'publisher__name': ['exact', 'icontains'],
        'language': ['exact', 'icontains'],
        'price': ['exact', 'gte', 'lte'],
    }

    search_fields = [
        'title',
        'description',
        'author__first_name',
        'author__last_name',
        'publisher__name',
        'isbn_10',
        'isbn_13',
    ]

    ordering_fields = [
        'title',
        'price',
        'created_at',
        'publication_date',
    ]

    ordering = ['-created_at']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class BookDetailView(generics.RetrieveUpdateDestroyAPIView):

    queryset = get_book_queryset()

    serializer_class = BookSerializer
    permission_classes = [IsStaffOrReadOnly]

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)


# CATEGORY VIEWS

class CategoryListCreateView(generics.ListCreateAPIView):

    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsStaffOrReadOnly]


class CategoryDetailView(generics.RetrieveUpdateDestroyAPIView):

    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsStaffOrReadOnly]
