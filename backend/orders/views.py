
from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from addresses.models import Address
from books.models import BookEdition
from cart.models import Cart, CartItem
from shipping.models import ShippingMethod

from .models import Order, OrderItem
from .serializers import OrderSerializer, UpdateOrderStatusSerializer


def _check_order_can_be_cancelled(order):
    active_payment = order.payments.filter(
        status__in=['pending', 'processing'],
        authority__isnull=False,
    ).exists()

    if active_payment:
        raise ValidationError({
            'payment': (
                'This order has an active payment. '
                'Complete or cancel the payment before cancelling the order.'
            )
        })


def _restore_order_stock(order):
    """
    Restore inventory once, only if this order previously deducted stock.
    The caller must be inside transaction.atomic() and hold the order lock.
    """
    if not order.stock_deducted:
        return

    quantities = defaultdict(int)

    for edition_id, quantity in order.items.values_list(
        'edition_id',
        'quantity',
    ):
        quantities[edition_id] += quantity

    editions = {
        edition.id: edition
        for edition in BookEdition.objects.select_for_update()
        .filter(id__in=quantities.keys())
        .order_by('id')
    }

    if len(editions) != len(quantities):
        raise ValidationError({
            'inventory': 'An edition belonging to this order could not be found.'
        })

    for edition_id, quantity in quantities.items():
        edition = editions[edition_id]
        edition.stock_quantity += quantity
        edition.save(update_fields=['stock_quantity'])

    order.stock_deducted = False
    order.save(update_fields=['stock_deducted', 'updated_at'])


class CheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):

        address_id = request.data.get('address_id')

        if not address_id:
            raise ValidationError({
                'address_id': 'Please select a shipping address.'
            })

        shipping_address = get_object_or_404(
            Address,
            id=address_id,
            user=request.user,
        )

        shipping_method_id = request.data.get('shipping_method_id')

        if not shipping_method_id:
            raise ValidationError({
                'shipping_method_id': 'Please select a shipping method.'
            })

        shipping_method = get_object_or_404(
            ShippingMethod,
            id=shipping_method_id,
            is_active=True,
        )

        # Lock the cart to prevent simultaneous checkouts.
        cart = get_object_or_404(
            Cart.objects.select_for_update(),
            user=request.user,
        )

        cart_items = list(
            CartItem.objects.select_for_update()
            .filter(cart=cart)
            .select_related('edition', 'edition__book')
            .order_by('edition_id')
        )

        if not cart_items:
            raise ValidationError({
                'cart': 'Your cart is empty.'
            })

        # Lock all editions in a consistent order.
        editions = {
            edition.id: edition
            for edition in BookEdition.objects.select_for_update()
            .filter(
                id__in=[item.edition_id for item in cart_items]
            )
            .order_by('id')
        }

        subtotal = Decimal('0.00')

        # Validate all items before deducting any stock.
        for item in cart_items:
            edition = editions.get(item.edition_id)

            if edition is None:
                raise ValidationError({
                    'cart': 'An item in your cart no longer exists.'
                })

            if not edition.is_available:
                raise ValidationError({
                    'edition': f'{edition.book.title} is unavailable.'
                })

            if item.quantity > edition.stock_quantity:
                raise ValidationError({
                    'quantity': (
                        f'Insufficient stock for {edition.book.title}. '
                        f'Available: {edition.stock_quantity}.'
                    )
                })

            subtotal += edition.price * item.quantity

        shipping_cost = shipping_method.cost
        total = subtotal + shipping_cost

        order = Order.objects.create(
            user=request.user,

            shipping_address=shipping_address,
            shipping_full_name=shipping_address.full_name,
            shipping_phone_number=shipping_address.phone_number,
            shipping_address_line_1=shipping_address.address_line_1,
            shipping_address_line_2=shipping_address.address_line_2,
            shipping_city=shipping_address.city,
            shipping_state=shipping_address.state,
            shipping_postal_code=shipping_address.postal_code,
            shipping_country=shipping_address.country,

            shipping_method=shipping_method,
            shipping_method_name=shipping_method.name,

            subtotal=subtotal,
            shipping_cost=shipping_cost,
            total=total,
            status='pending',
            stock_deducted=True,
        )

        # Create order items and reserve stock.
        for item in cart_items:
            edition = editions[item.edition_id]

            OrderItem.objects.create(
                order=order,
                edition=edition,
                book_title=edition.book.title,
                edition_format=edition.format,
                unit_price=edition.price,
                quantity=item.quantity,
                subtotal=edition.price * item.quantity,
            )

            edition.stock_quantity -= item.quantity
            edition.save(update_fields=['stock_quantity'])

        # Clear the cart only after successful order creation.
        CartItem.objects.filter(cart=cart).delete()

        return Response(
            {
                'message': 'Order created successfully.',
                'order': OrderSerializer(order).data,
            },
            status=status.HTTP_201_CREATED,
        )


class OrderHistoryView(generics.ListAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (
            Order.objects
            .filter(user=self.request.user)
            .prefetch_related('items')
        )


class OrderDetailView(generics.RetrieveAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'order_number'

    def get_queryset(self):
        return (
            Order.objects
            .filter(user=self.request.user)
            .prefetch_related('items')
        )


class CancelOrderView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, order_number):

        order = get_object_or_404(
            Order.objects.select_for_update(),
            user=request.user,
            order_number=order_number,
        )

        if order.status != 'pending':
            raise ValidationError({
                'status': 'Only pending orders can be cancelled.'
            })

        _check_order_can_be_cancelled(order)

        _restore_order_stock(order)

        order.status = 'cancelled'
        order.save(update_fields=['status', 'updated_at'])

        return Response(
            {
                'message': 'Order cancelled successfully.',
                'order': OrderSerializer(order).data,
            },
            status=status.HTTP_200_OK,
        )


class UpdateOrderStatusView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def patch(self, request, order_number):

        if not request.user.is_staff:
            return Response(
                {'detail': 'Staff access required.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        order = get_object_or_404(
            Order.objects.select_for_update(),
            order_number=order_number,
        )

        serializer = UpdateOrderStatusSerializer(
            order,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)

        new_status = serializer.validated_data.get(
            'status',
            order.status,
        )

        if new_status == 'cancelled' and order.status != 'pending':
            raise ValidationError({
                'status': 'Only pending orders can be cancelled.'
            })

        if new_status == 'cancelled':
            _check_order_can_be_cancelled(order)
            _restore_order_stock(order)

        serializer.save()

        return Response(
            {
                'message': 'Order status updated successfully.',
                'order': OrderSerializer(order).data,
            },
            status=status.HTTP_200_OK,
        )
