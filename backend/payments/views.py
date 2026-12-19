import requests

from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.models import Order

from .models import Payment
from .serializers import (
    InitiatePaymentSerializer,
    PaymentSerializer,
)
from .zarinpal import ZarinPalGateway


INITIATION_TIMEOUT = timedelta(minutes=2)
VERIFICATION_TIMEOUT = timedelta(minutes=10)


class InitiatePaymentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = InitiatePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order_number = serializer.validated_data['order_number']
        provider = serializer.validated_data['provider']

        now = timezone.now()

        with transaction.atomic():
            order = get_object_or_404(
                Order.objects.select_for_update(),
                order_number=order_number,
                user=request.user,
            )

            if order.status == 'cancelled':
                return Response(
                    {'detail': 'Cannot pay for a cancelled order.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if order.status != 'pending':
                return Response(
                    {'detail': 'This order is not awaiting payment.'},
                    status=status.HTTP_409_CONFLICT,
                )

            if (
                order.reservation_expires_at is not None
                and order.reservation_expires_at <= now
            ):
                return Response(
                    {
                        'detail': (
                            'The order reservation has expired. '
                            'Please create a new order.'
                        )
                    },
                    status=status.HTTP_410_GONE,
                )

            if not order.stock_deducted:
                return Response(
                    {'detail': 'The order inventory is no longer reserved.'},
                    status=status.HTTP_409_CONFLICT,
                )

            if order.payments.filter(
                status__in=['succeeded', 'refund_required'],
            ).exists():
                return Response(
                    {'detail': 'This order has already been paid.'},
                    status=status.HTTP_409_CONFLICT,
                )

            payment = (
                Payment.objects.select_for_update()
                .filter(
                    order=order,
                    provider=provider,
                    status__in=['pending', 'processing'],
                )
                .order_by('-created_at')
                .first()
            )

            if payment and payment.authority:
                if payment.status == 'processing':
                    return Response(
                        {'detail': 'Payment verification is in progress.'},
                        status=status.HTTP_202_ACCEPTED,
                    )

                return Response(
                    {
                        **PaymentSerializer(payment).data,
                        'authority': payment.authority,
                        'payment_url': ZarinPalGateway().get_payment_url(
                            payment.authority
                        ),
                    },
                    status=status.HTTP_200_OK,
                )

            if payment:
                if payment.updated_at >= now - INITIATION_TIMEOUT:
                    return Response(
                        {
                            'detail': (
                                'A payment request is already being processed.'
                            )
                        },
                        status=status.HTTP_202_ACCEPTED,
                    )

                payment.status = 'failed'
                payment.gateway_response = {
                    'error': 'Payment initiation request timed out.'
                }
                payment.save(update_fields=[
                    'status',
                    'gateway_response',
                    'updated_at',
                ])

            if order.total <= 0 or order.total != order.total.to_integral_value():
                return Response(
                    {'detail': 'Invalid order payment amount.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            payment = Payment.objects.create(
                order=order,
                provider=provider,
                amount=order.total,
                status='pending',
            )

            payment_id = payment.id
            payment_order_id = order.id
            payment_amount = payment.amount

        # Do not hold database locks while contacting the payment gateway.
        gateway = ZarinPalGateway()

        callback_url = request.build_absolute_uri(
            reverse('payment-callback')
        )

        try:
            gateway_response = gateway.request_payment(
                amount=payment_amount,
                description=f'Bookstore order {order_number}',
                callback_url=callback_url,
                mobile=getattr(request.user, 'phone_number', None),
                email=request.user.email,
            )
        except requests.RequestException:
            with transaction.atomic():
                order = Order.objects.select_for_update().get(
                    pk=payment_order_id
                )
                payment = Payment.objects.select_for_update().get(
                    pk=payment_id
                )

                if payment.status == 'pending' and not payment.authority:
                    payment.status = 'failed'
                    payment.gateway_response = {
                        'error': 'Could not connect to ZarinPal.'
                    }
                    payment.save(update_fields=[
                        'status',
                        'gateway_response',
                        'updated_at',
                    ])

            return Response(
                {'detail': 'Payment gateway is unavailable.'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if not isinstance(gateway_response, dict):
            gateway_response = {
                'error': 'Invalid response from ZarinPal.'
            }

        data = gateway_response.get('data') or {}
        authority = data.get('authority')
        code = data.get('code')

        with transaction.atomic():
            order = Order.objects.select_for_update().get(
                pk=payment_order_id
            )
            payment = Payment.objects.select_for_update().get(
                pk=payment_id
            )

            if payment.status != 'pending' or payment.authority:
                return Response(
                    {'detail': 'Payment state changed during initiation.'},
                    status=status.HTTP_409_CONFLICT,
                )

            if order.status != 'pending' or not order.stock_deducted:
                payment.status = 'cancelled'
                payment.gateway_response = gateway_response
                payment.save(update_fields=[
                    'status',
                    'gateway_response',
                    'updated_at',
                ])

                return Response(
                    {
                        'detail': (
                            'The order is no longer available for payment.'
                        )
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            if code != 100 or not authority:
                payment.status = 'failed'
                payment.gateway_response = gateway_response
                payment.save(update_fields=[
                    'status',
                    'gateway_response',
                    'updated_at',
                ])

                return Response(
                    {
                        'detail': 'ZarinPal rejected the payment request.',
                        'gateway_response': gateway_response,
                    },
                    status=status.HTTP_502_BAD_GATEWAY,
                )

            payment.authority = authority
            payment.gateway_response = gateway_response
            payment.save(update_fields=[
                'authority',
                'gateway_response',
                'updated_at',
            ])

        return Response(
            {
                **PaymentSerializer(payment).data,
                'authority': authority,
                'payment_url': gateway.get_payment_url(authority),
            },
            status=status.HTTP_201_CREATED,
        )


class ZarinPalCallbackView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        authority = request.query_params.get('Authority')
        gateway_status = request.query_params.get('Status')

        if not authority:
            return Response(
                {'detail': 'Missing payment authority.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Initial lookup is read-only. All subsequent locks follow
        # the same order: Order first, then Payment.
        payment_snapshot = get_object_or_404(
            Payment.objects.only('id', 'order_id'),
            authority=authority,
            provider='zarinpal',
        )

        with transaction.atomic():
            order = Order.objects.select_for_update().get(
                pk=payment_snapshot.order_id
            )
            payment = Payment.objects.select_for_update().get(
                pk=payment_snapshot.pk
            )

            if payment.status in ['succeeded', 'refund_required']:
                return Response({
                    'detail': 'Payment has already been verified.',
                    'transaction_id': payment.transaction_id,
                    'status': payment.status,
                })

            # Status=NOK is an untrusted browser callback.
            # Do not let it cancel a payment or change its database state.
            if gateway_status != 'OK':
                return Response(
                    {
                        'detail': (
                            'Payment was not completed. '
                            'The payment record remains unchanged.'
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if payment.status == 'processing':
                if payment.updated_at >= timezone.now() - VERIFICATION_TIMEOUT:
                    return Response(
                        {'detail': 'Payment verification is already in progress.'},
                        status=status.HTTP_202_ACCEPTED,
                    )

                # A previous verification attempt became stale.
                payment.status = 'pending'
                payment.save(update_fields=['status', 'updated_at'])

            if payment.status != 'pending':
                return Response(
                    {'detail': 'This payment cannot be verified.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            payment.status = 'processing'
            payment.save(update_fields=['status', 'updated_at'])

            # Use updated_at as an attempt identifier. A newer attempt
            # changes it, preventing an old failed result from overwriting it.
            payment.refresh_from_db(fields=['updated_at'])
            verification_started_at = payment.updated_at

            payment_id = payment.id
            payment_order_id = order.id
            payment_amount = payment.amount

        gateway = ZarinPalGateway()

        try:
            gateway_response = gateway.verify_payment(
                amount=payment_amount,
                authority=authority,
            )
        except requests.RequestException:
            Payment.objects.filter(
                id=payment_id,
                status='processing',
                updated_at=verification_started_at,
            ).update(
                status='pending',
                updated_at=timezone.now(),
            )

            return Response(
                {'detail': 'Could not verify payment with ZarinPal.'},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if not isinstance(gateway_response, dict):
            gateway_response = {
                'error': 'Invalid verification response from ZarinPal.'
            }

        data = gateway_response.get('data') or {}
        code = data.get('code')
        ref_id = data.get('ref_id')
        gateway_amount = data.get('amount')

        verification_succeeded = (
            code in [100, 101]
            and ref_id is not None
        )

        if gateway_amount is not None:
            try:
                verification_succeeded = (
                    verification_succeeded
                    and int(gateway_amount) == int(payment_amount)
                )
            except (TypeError, ValueError):
                verification_succeeded = False

        with transaction.atomic():
            order = Order.objects.select_for_update().get(
                pk=payment_order_id
            )
            payment = Payment.objects.select_for_update().get(
                pk=payment_id
            )

            if payment.status in ['succeeded', 'refund_required']:
                return Response({
                    'detail': 'Payment has already been verified.',
                    'transaction_id': payment.transaction_id,
                    'status': payment.status,
                })

            attempt_is_current = (
                payment.status == 'processing'
                and payment.updated_at == verification_started_at
            )

            if verification_succeeded:
                payment.transaction_id = str(ref_id)
                payment.paid_at = timezone.now()
                payment.gateway_response = gateway_response

                # A late successful payment must not silently become
                # an ordinary paid order after its inventory was released.
                if order.status == 'cancelled' or not order.stock_deducted:
                    payment.status = 'refund_required'
                    payment.save(update_fields=[
                        'status',
                        'transaction_id',
                        'paid_at',
                        'gateway_response',
                        'updated_at',
                    ])

                    return Response(
                        {
                            'detail': (
                                'Payment was successful, but the order '
                                'can no longer be fulfilled. A refund is required.'
                            ),
                            'transaction_id': payment.transaction_id,
                            'status': payment.status,
                        },
                        status=status.HTTP_409_CONFLICT,
                    )

                payment.status = 'succeeded'
                payment.save(update_fields=[
                    'status',
                    'transaction_id',
                    'paid_at',
                    'gateway_response',
                    'updated_at',
                ])

                if order.status == 'pending':
                    order.status = 'processing'
                    order.save(update_fields=['status', 'updated_at'])

                return Response({
                    'detail': 'Payment successfully verified.',
                    'transaction_id': payment.transaction_id,
                    'amount': str(payment.amount),
                    'status': payment.status,
                    'order_status': order.status,
                })

            # Do not let an old failed verification overwrite a newer attempt.
            if not attempt_is_current:
                return Response(
                    {'detail': 'Payment status changed during verification.'},
                    status=status.HTTP_409_CONFLICT,
                )

            payment.status = 'failed'
            payment.gateway_response = gateway_response
            payment.save(update_fields=[
                'status',
                'gateway_response',
                'updated_at',
            ])

            return Response(
                {'detail': 'Payment verification failed.'},
                status=status.HTTP_400_BAD_REQUEST,
            )


class PaymentHistoryView(generics.ListAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Payment.objects.filter(
            order__user=self.request.user
        ).select_related('order')


class PaymentDetailView(generics.RetrieveAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'reference'

    def get_queryset(self):
        return Payment.objects.filter(
            order__user=self.request.user
        ).select_related('order')