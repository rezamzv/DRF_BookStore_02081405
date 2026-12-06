from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from books.models import Book
from .models import Wishlist, WishlistItem
from .serializers import WishlistSerializer, AddWishlistItemSerializer


class WishlistView(generics.RetrieveAPIView):
    serializer_class = WishlistSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        wishlist, created = Wishlist.objects.get_or_create(
            user=self.request.user
        )
        return wishlist


class AddWishlistItemView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AddWishlistItemSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        book = serializer.validated_data['book']

        wishlist, created = Wishlist.objects.get_or_create(
            user=request.user
        )

        item, item_created = WishlistItem.objects.get_or_create(
            wishlist=wishlist,
            book=book
        )

        if not item_created:
            return Response(
                {'message': 'Book is already in your wishlist.'},
                status=status.HTTP_200_OK
            )

        return Response(
            {'message': 'Book added to wishlist successfully.'},
            status=status.HTTP_201_CREATED
        )



class RemoveWishlistItemView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, book_id):
        try:
            wishlist = Wishlist.objects.get(user=request.user)
        except Wishlist.DoesNotExist:
            return Response(
                {'error': 'Wishlist not found.'},
                status=status.HTTP_404_NOT_FOUND
            )

        try:
            item = WishlistItem.objects.get(
                wishlist=wishlist,
                book_id=book_id
            )
        except WishlistItem.DoesNotExist:
            return Response(
                {'error': 'Book is not in your wishlist.'},
                status=status.HTTP_404_NOT_FOUND
            )

        item.delete()

        return Response(
            {'message': 'Book removed from wishlist.'},
            status=status.HTTP_200_OK
        )
