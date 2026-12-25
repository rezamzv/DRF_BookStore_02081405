
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from addresses.models import Address
from books.models import BookEdition
from cart.models import Cart, CartItem
from coupons.models import Coupon, CouponUsage
from coupons.services import (
    calculate_coupon_discount,
    release_order_coupon_usage,
)
from notifications.models import Notification
from notifications.utils import notify_user
from shipping.models import ShippingMethod

from .models import Order, OrderItem
from .serializers import OrderSerializer, UpdateOrderStatusSerializer
from .services import restore_order_stock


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
            ),
        })


def _notify_order_event(order, *, title, message, event):
    notify_user(
        user=order.user,
        notification_type=Notification.NotificationType.ORDER,
        title=title,
        message=message,
        metadata={
            'event': event,
            'order_number': order.order_number,
        },
    )


class CheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        address_id = request.data.get('address_id')

        if not address_id:
            raise ValidationError({
                'address_id': 'Please select a shipping address.',
            })

        shipping_address = get_object_or_404(
            Address,
            id=address_id,
            user=request.user,
        )

        shipping_method_id = request.data.get('shipping_method_id')

        if not shipping_method_id:
            raise ValidationError({
                'shipping_method_id': 'Please select a shipping method.',
            })

        shipping_method = get_object_or_404(
            ShippingMethod,
            id=shipping_method_id,
            is_active=True,
        )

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
                'cart': 'Your cart is empty.',
            })

        editions = {
            edition.id: edition
            for edition in BookEdition.objects.select_for_update()
            .filter(id__in=[item.edition_id for item in cart_items])
            .order_by('id')
        }

        subtotal = Decimal('0.00')

        for item in cart_items:
            edition = editions.get(item.edition_id)

            if edition is None:
                raise ValidationError({
                    'cart': 'An item in your cart no longer exists.',
                })

            if not edition.is_available:
                raise ValidationError({
                    'edition': f'{edition.book.title} is unavailable.',
                })

            if item.quantity > edition.stock_quantity:
                raise ValidationError({
                    'quantity': (
                        f'Insufficient stock for {edition.book.title}. '
                        f'Available: {edition.stock_quantity}.'
                    ),
                })

            subtotal += edition.price * item.quantity

        coupon = None
        coupon_discount = Decimal('0.00')

        if cart.coupon_id:
            coupon = Coupon.objects.select_for_update().get(
                pk=cart.coupon_id
            )

            coupon_discount = calculate_coupon_discount(
                coupon,
                request.user,
                subtotal,
            )

        shipping_cost = shipping_method.cost
        total = subtotal - coupon_discount + shipping_cost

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
            reservation_expires_at=timezone.now() + timedelta(minutes=30),
            subtotal=subtotal,
            coupon=coupon,
            coupon_code=coupon.code if coupon else '',
            discount_amount=coupon_discount,
            shipping_cost=shipping_cost,
            total=total,
            status='pending',
            stock_deducted=True,
        )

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

        if coupon:
            CouponUsage.objects.create(
                coupon=coupon,
                user=request.user,
                order=order,
                status='reserved',
            )

        CartItem.objects.filter(cart=cart).delete()

        if cart.coupon_id:
            cart.coupon = None
            cart.save(update_fields=['coupon', 'updated_at'])

        _notify_order_event(
            order,
            title="Order placed",
            message=(
                f"Your order {order.order_number} has been created. "
                "Please complete payment before the inventory reservation expires."
            ),
            event="order_created",
        )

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
                'status': 'Only pending orders can be cancelled.',
            })

        _check_order_can_be_cancelled(order)

        restore_order_stock(order)
        release_order_coupon_usage(order)

        order.status = 'cancelled'
        order.save(update_fields=['status', 'updated_at'])

        _notify_order_event(
            order,
            title="Order cancelled",
            message=(
                f"Your order {order.order_number} has been cancelled. "
                "Any reserved inventory has been released."
            ),
            event="order_cancelled",
        )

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

        old_status = order.status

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
                'status': 'Only pending orders can be cancelled.',
            })

        if new_status == 'cancelled':
            _check_order_can_be_cancelled(order)
            restore_order_stock(order)
            release_order_coupon_usage(order)

        serializer.save()

        if order.status != old_status:
            _notify_order_event(
                order,
                title="Order status updated",
                message=(
                    f"Your order {order.order_number} status has changed "
                    f"from '{old_status}' to '{order.status}'."
                ),
                event="order_status_changed",
            )

        return Response(
            {
                'message': 'Order status updated successfully.',
                'order': OrderSerializer(order).data,
            },
            status=status.HTTP_200_OK,
        )
