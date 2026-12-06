
from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import generics

from orders.models import Order

from .models import Payment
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

        existing_payment = order.payments.filter(
            provider=provider,
            status__in=['pending', 'processing']
        ).first()

        if existing_payment:
            return Response(
                PaymentSerializer(existing_payment).data,
                status=status.HTTP_200_OK
            )

        payment = Payment.objects.create(
            order=order,
            provider=provider,
            amount=order.total,
            status='pending'
        )

        return Response(
            PaymentSerializer(payment).data,
            status=status.HTTP_201_CREATED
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