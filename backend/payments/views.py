
import requests
import uuid

from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone

from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.models import Notification
from notifications.utils import notify_user
from orders.models import Order

from .models import Payment
from .serializers import (
    InitiatePaymentSerializer,
    PaymentSerializer,
)
from .services import finalize_successful_payment
from .zarinpal import ZarinPalGateway


INITIATION_TIMEOUT = timedelta(minutes=2)
VERIFICATION_TIMEOUT = timedelta(minutes=10)


def _notify_payment_event(
    payment,
    *,
    title,
    message,
    event,
    notification_type=Notification.NotificationType.PAYMENT,
):
    notify_user(
        user=payment.order.user,
        notification_type=notification_type,
        title=title,
        message=message,
        metadata={
            'event': event,
            'order_number': payment.order.order_number,
            'payment_id': payment.pk,
        },
    )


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
                    {'detail': 'The order reservation has expired.'},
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
                    status__in=[
                        'pending',
                        'processing',
                        'initiation_unknown',
                        'verification_unknown',
                    ],
                )
                .order_by('-created_at')
                .first()
            )

            if payment:
                if payment.authority and payment.status == 'pending':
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

                if payment.status == 'processing':
                    return Response(
                        {'detail': 'Payment verification is in progress.'},
                        status=status.HTTP_202_ACCEPTED,
                    )

                if payment.status in [
                    'initiation_unknown',
                    'verification_unknown',
                ]:
                    return Response(
                        {
                            'detail': (
                                'The previous payment outcome is unknown. '
                                'It must be reconciled before another payment '
                                'can be initiated.'
                            )
                        },
                        status=status.HTTP_202_ACCEPTED,
                    )

                if payment.updated_at >= now - INITIATION_TIMEOUT:
                    return Response(
                        {
                            'detail': (
                                'A payment request is already being processed.'
                            )
                        },
                        status=status.HTTP_202_ACCEPTED,
                    )

                payment.status = 'initiation_unknown'
                payment.gateway_response = {
                    'error': 'Payment initiation response was not received.'
                }
                payment.save(update_fields=[
                    'status',
                    'gateway_response',
                    'updated_at',
                ])

                return Response(
                    {
                        'detail': (
                            'The previous payment request has an unknown '
                            'outcome and requires reconciliation.'
                        )
                    },
                    status=status.HTTP_202_ACCEPTED,
                )

            if (
                order.total <= 0
                or order.total != order.total.to_integral_value()
            ):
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
            Payment.objects.filter(
                pk=payment_id,
                status='pending',
                authority__isnull=True,
            ).update(
                status='initiation_unknown',
                gateway_response={
                    'error': 'ZarinPal request outcome is unknown.'
                },
            )

            return Response(
                {
                    'detail': (
                        'The payment request outcome is unknown. '
                        'Please wait for reconciliation before retrying.'
                    )
                },
                status=status.HTTP_202_ACCEPTED,
            )

        if not isinstance(gateway_response, dict):
            gateway_response = None

        data = (
            (gateway_response or {}).get('data') or {}
        )
        authority = data.get('authority')
        code = data.get('code')

        with transaction.atomic():
            order = Order.objects.select_for_update().get(
                pk=payment_order_id,
            )
            payment = Payment.objects.select_for_update().get(
                pk=payment_id,
            )

            if payment.authority:
                return Response(
                    {'detail': 'Payment authority has already been recorded.'},
                    status=status.HTTP_409_CONFLICT,
                )

            if code == 100 and authority:
                payment.authority = authority
                payment.status = 'pending'
                payment.gateway_response = gateway_response

                payment.save(update_fields=[
                    'authority',
                    'status',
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

            if code is not None and code != 100:
                payment.status = 'failed'
                payment.gateway_response = gateway_response or {}
                payment.save(update_fields=[
                    'status',
                    'gateway_response',
                    'updated_at',
                ])

                _notify_payment_event(
                    payment,
                    title="Payment initiation failed",
                    message=(
                        f"The payment request for order "
                        f"{order.order_number} was rejected by the payment "
                        "gateway. You can try initiating payment again."
                    ),
                    event="payment_initiation_failed",
                )

                return Response(
                    {
                        'detail': 'ZarinPal rejected the payment request.',
                        'gateway_response': gateway_response,
                    },
                    status=status.HTTP_502_BAD_GATEWAY,
                )

            payment.status = 'initiation_unknown'
            payment.gateway_response = gateway_response or {
                'error': 'Invalid or incomplete gateway response.'
            }
            payment.save(update_fields=[
                'status',
                'gateway_response',
                'updated_at',
            ])

            return Response(
                {
                    'detail': (
                        'The payment request outcome is unknown. '
                        'It requires reconciliation.'
                    )
                },
                status=status.HTTP_202_ACCEPTED,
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

        payment_snapshot = get_object_or_404(
            Payment.objects.only('id', 'order_id'),
            authority=authority,
            provider='zarinpal',
        )

        with transaction.atomic():
            order = Order.objects.select_for_update().get(
                pk=payment_snapshot.order_id,
            )

            payment = Payment.objects.select_for_update().get(
                pk=payment_snapshot.pk,
            )

            if payment.status in ['succeeded', 'refund_required']:
                return Response({
                    'detail': 'Payment has already been verified.',
                    'transaction_id': payment.transaction_id,
                    'status': payment.status,
                })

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
                if (
                    payment.updated_at
                    >= timezone.now() - VERIFICATION_TIMEOUT
                ):
                    return Response(
                        {'detail': 'Payment verification is in progress.'},
                        status=status.HTTP_202_ACCEPTED,
                    )

                payment.status = 'verification_unknown'

            if payment.status not in [
                'pending',
                'verification_unknown',
            ]:
                return Response(
                    {'detail': 'This payment cannot be verified.'},
                    status=status.HTTP_409_CONFLICT,
                )

            verification_token = uuid.uuid4()

            payment.status = 'processing'
            payment.verification_token = verification_token

            payment.save(update_fields=[
                'status',
                'verification_token',
                'updated_at',
            ])

            payment_id = payment.id
            payment_amount = payment.amount

        gateway = ZarinPalGateway()

        try:
            gateway_response = gateway.verify_payment(
                amount=payment_amount,
                authority=authority,
            )

        except requests.RequestException:
            Payment.objects.filter(
                pk=payment_id,
                status='processing',
                verification_token=verification_token,
            ).update(
                status='verification_unknown',
                verification_token=None,
            )

            return Response(
                {
                    'detail': (
                        'Verification outcome is unknown. '
                        'The payment will be reconciled.'
                    )
                },
                status=status.HTTP_202_ACCEPTED,
            )

        if not isinstance(gateway_response, dict):
            Payment.objects.filter(
                pk=payment_id,
                status='processing',
                verification_token=verification_token,
            ).update(
                status='verification_unknown',
                verification_token=None,
                gateway_response={
                    'error': 'Invalid verification response.'
                },
            )

            return Response(
                {'detail': 'Verification outcome is unknown.'},
                status=status.HTTP_202_ACCEPTED,
            )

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

        if verification_succeeded:
            success, result = finalize_successful_payment(
                payment_id=payment_id,
                gateway_response=gateway_response,
                verification_token=verification_token,
                allowed_statuses=['processing'],
            )

            if not success:
                return Response(
                    {'detail': 'Payment state changed during verification.'},
                    status=status.HTTP_409_CONFLICT,
                )

            if result == 'refund_required':
                return Response(
                    {
                        'detail': (
                            'Payment succeeded, but the order cannot '
                            'be fulfilled. A refund is required.'
                        ),
                        'transaction_id': str(ref_id),
                        'status': result,
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            return Response({
                'detail': 'Payment successfully verified.',
                'transaction_id': str(ref_id),
                'amount': str(payment_amount),
                'status': result,
            })

        updated = Payment.objects.filter(
            pk=payment_id,
            status='processing',
            verification_token=verification_token,
        ).update(
            status='failed',
            verification_token=None,
            gateway_response=gateway_response,
        )

        if not updated:
            return Response(
                {'detail': 'Payment state changed during verification.'},
                status=status.HTTP_409_CONFLICT,
            )

        failed_payment = Payment.objects.select_related(
            'order',
            'order__user',
        ).get(pk=payment_id)

        _notify_payment_event(
            failed_payment,
            title="Payment verification failed",
            message=(
                f"The payment for order {failed_payment.order.order_number} "
                "could not be verified. You can try again if the order "
                "is still awaiting payment."
            ),
            event="payment_verification_failed",
        )

        return Response(
            {'detail': 'Payment verification failed.'},
            status=status.HTTP_400_BAD_REQUEST,
        )


class PaymentHistoryView(generics.ListAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Payment.objects.filter(
            order__user=self.request.user,
        ).select_related('order')


class PaymentDetailView(generics.RetrieveAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = 'reference'

    def get_queryset(self):
        return Payment.objects.filter(
            order__user=self.request.user,
        ).select_related('order')
