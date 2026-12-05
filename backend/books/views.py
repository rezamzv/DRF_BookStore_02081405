
from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import Book, Category
from .serializers import BookSerializer, CategorySerializer
from .permissions import IsStaffOrReadOnly


# BOOK VIEWS

class BookListCreateView(generics.ListCreateAPIView):

    queryset = Book.objects.select_related(
        'category',
        'created_by',
        'updated_by'
    )

    serializer_class = BookSerializer
    permission_classes = [IsStaffOrReadOnly]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class BookDetailView(generics.RetrieveUpdateDestroyAPIView):

    queryset = Book.objects.select_related(
        'category',
        'created_by',
        'updated_by'
    )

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
