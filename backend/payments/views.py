import requests

from django.utils import timezone
from django.db import transaction
from django.urls import reverse
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import generics
from rest_framework.permissions import AllowAny


from orders.models import Order
from .zarinpal import ZarinPalGateway
from .models import Payment
from .zarinpal import ZarinPalGateway
from .serializers import (
    InitiatePaymentSerializer,
    PaymentSerializer,
)



class InitiatePaymentView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        serializer = InitiatePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order_number = serializer.validated_data['order_number']
        provider = serializer.validated_data['provider']

        order = get_object_or_404(
            Order.objects.select_for_update(),
            order_number=order_number,
            user=request.user
        )

        if order.status == 'cancelled':
            return Response(
                {'detail': 'Cannot pay for a cancelled order.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if order.payments.filter(status='succeeded').exists():
            return Response(
                {'detail': 'This order has already been paid.'},
                status=status.HTTP_409_CONFLICT
            )

        payment = order.payments.filter(
            provider=provider,
            status__in=['pending', 'processing']
        ).first()

        if payment and payment.authority:
            gateway = ZarinPalGateway()

            return Response({
                **PaymentSerializer(payment).data,
                'authority': payment.authority,
                'payment_url': gateway.get_payment_url(
                    payment.authority
                ),
            }, status=status.HTTP_200_OK)

        if not payment:
            payment = Payment.objects.create(
                order=order,
                provider=provider,
                amount=order.total,
                status='pending'
            )

        gateway = ZarinPalGateway()

        callback_url = request.build_absolute_uri(
            reverse('payment-callback')
        )

        try:
            gateway_response = gateway.request_payment(
                amount=payment.amount,
                description=f"Bookstore order {order.order_number}",
                callback_url=callback_url,
                mobile=getattr(request.user, 'phone_number', None),
                email=request.user.email,
            )

        except requests.RequestException:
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
                status=status.HTTP_502_BAD_GATEWAY
            )

        data = gateway_response.get('data', {})
        authority = data.get('authority')
        code = data.get('code')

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
                status=status.HTTP_502_BAD_GATEWAY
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
            status=status.HTTP_201_CREATED
        )


class ZarinPalCallbackView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        authority = request.query_params.get('Authority')
        payment_status = request.query_params.get('Status')

        if not authority:
            return Response(
                {'detail': 'Missing payment authority.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        payment = get_object_or_404(
            Payment,
            authority=authority,
            provider='zarinpal',
        )

        if payment.status == 'succeeded':
            return Response({
                'detail': 'Payment already verified.',
                'transaction_id': payment.transaction_id,
            })

        if payment_status != 'OK':
            payment.status = 'cancelled'
            payment.save(update_fields=['status', 'updated_at'])

            return Response(
                {'detail': 'Payment was cancelled or unsuccessful.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        gateway = ZarinPalGateway()

        try:
            gateway_response = gateway.verify_payment(
                amount=payment.amount,
                authority=authority,
            )

        except requests.RequestException:
            return Response(
                {'detail': 'Could not verify payment with ZarinPal.'},
                status=status.HTTP_502_BAD_GATEWAY
            )

        data = gateway_response.get('data', {})
        code = data.get('code')

        if code in [100, 101]:
            payment.status = 'succeeded'
            payment.transaction_id = str(data['ref_id'])
            payment.paid_at = timezone.now()
            payment.gateway_response = gateway_response

            payment.save(update_fields=[
                'status',
                'transaction_id',
                'paid_at',
                'gateway_response',
                'updated_at',
            ])

            return Response({
                'detail': 'Payment successfully verified.',
                'transaction_id': payment.transaction_id,
                'amount': str(payment.amount),
                'status': payment.status,
            })

        payment.status = 'failed'
        payment.gateway_response = gateway_response

        payment.save(update_fields=[
            'status',
            'gateway_response',
            'updated_at',
        ])

        return Response(
            {
                'detail': 'Payment verification failed.',
                'gateway_response': gateway_response,
            },
            status=status.HTTP_400_BAD_REQUEST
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