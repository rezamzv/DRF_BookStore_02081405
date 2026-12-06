
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import F

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError

from books.models import BookEdition
from .models import Cart, CartItem
from .serializers import (
    CartSerializer,
    AddCartItemSerializer,
    UpdateCartItemSerializer,
)


class CartView(generics.RetrieveAPIView):
    serializer_class = CartSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        cart, created = Cart.objects.prefetch_related(
            'items__edition',
            'items__edition__book'
        ).get_or_create(
            user=self.request.user
        )

        return cart


class AddCartItemView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):

        serializer = AddCartItemSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        edition = serializer.validated_data['edition']
        quantity = serializer.validated_data['quantity']

        with transaction.atomic():

            edition = get_object_or_404(
                BookEdition.objects.select_for_update(),
                id=edition.id
            )

            if not edition.is_available:
                raise ValidationError({
                    'edition_id': 'This edition is unavailable.'
                })

            cart, created = Cart.objects.get_or_create(
                user=request.user
            )

            item = CartItem.objects.filter(
                cart=cart,
                edition=edition
            ).first()

            current_quantity = item.quantity if item else 0
            new_quantity = current_quantity + quantity

            if new_quantity > edition.stock_quantity:
                raise ValidationError({
                    'quantity': (
                        f'Only {edition.stock_quantity} copies are available. '
                        f'Your cart already contains {current_quantity}.'
                    )
                })

            if item:
                item.quantity = new_quantity
                item.save(update_fields=['quantity'])
            else:
                CartItem.objects.create(
                    cart=cart,
                    edition=edition,
                    quantity=quantity
                )

        return Response(
            {
                'message': 'Item added to cart successfully.',
                'quantity': new_quantity,
            },
            status=status.HTTP_201_CREATED
        )
    

class CartItemDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, item_id):

        serializer = UpdateCartItemSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        quantity = serializer.validated_data['quantity']

        with transaction.atomic():

            cart = get_object_or_404(
                Cart,
                user=request.user
            )

            item = get_object_or_404(
                CartItem.objects.select_related('edition'),
                cart=cart,
                id=item_id
            )

            edition = get_object_or_404(
                BookEdition.objects.select_for_update(),
                id=item.edition_id
            )

            if not edition.is_available:
                raise ValidationError({
                    'edition': 'This edition is unavailable.'
                })

            if quantity > edition.stock_quantity:
                raise ValidationError({
                    'quantity': (
                        f'Only {edition.stock_quantity} copies are available.'
                    )
                })

            item.quantity = quantity
            item.save(update_fields=['quantity'])

        return Response(
            {
                'message': 'Cart item updated successfully.',
                'quantity': item.quantity,
            },
            status=status.HTTP_200_OK
        )

    def delete(self, request, item_id):

        cart = get_object_or_404(
            Cart,
            user=request.user
        )

        item = get_object_or_404(
            CartItem,
            cart=cart,
            id=item_id
        )

        item.delete()

        return Response(
            {'message': 'Cart item removed successfully.'},
            status=status.HTTP_200_OK
        )

class CartValidationView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):

        cart = get_object_or_404(
            Cart,
            user=request.user
        )

        items = CartItem.objects.select_related(
            'edition',
            'edition__book'
        ).filter(cart=cart)

        errors = []

        for item in items:
            edition = item.edition

            if not edition.is_available:
                errors.append({
                    'item_id': item.id,
                    'book': edition.book.title,
                    'error': 'This edition is unavailable.'
                })

            elif item.quantity > edition.stock_quantity:
                errors.append({
                    'item_id': item.id,
                    'book': edition.book.title,
                    'requested_quantity': item.quantity,
                    'available_stock': edition.stock_quantity,
                    'error': 'Insufficient stock.'
                })

        return Response({
            'valid': len(errors) == 0,
            'errors': errors
        })