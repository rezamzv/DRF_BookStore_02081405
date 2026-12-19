from django.conf import settings
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError

from .models import Refund
from .refund_serializers import (
    RefundCreateSerializer,
    RefundSerializer,
    RefundReviewSerializer,
)
from .refund_services import (
    create_refund_request,
    review_refund,
    mark_refund_simulated,
)


class RefundRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, payment_id):
        serializer = RefundCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        refund = create_refund_request(
            payment_id=payment_id,
            user=request.user,
            amount=serializer.validated_data['amount'],
            reason=serializer.validated_data['reason'],
            description=serializer.validated_data.get('description', ''),
        )

        return Response(
            RefundSerializer(refund).data,
            status=status.HTTP_201_CREATED,
        )


class MyRefundsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        refunds = (
            Refund.objects
            .filter(requested_by=request.user)
            .select_related('payment', 'requested_by', 'reviewed_by')
        )

        return Response(RefundSerializer(refunds, many=True).data)


class StaffRefundListView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        refunds = Refund.objects.select_related(
            'payment',
            'requested_by',
            'reviewed_by',
        )

        refund_status = request.query_params.get('status')

        if refund_status:
            refunds = refunds.filter(status=refund_status)

        return Response(RefundSerializer(refunds, many=True).data)


class StaffRefundReviewView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request, refund_id):
        refund = get_object_or_404(Refund, pk=refund_id)

        serializer = RefundReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        approve = request.data.get('approve')

        if not isinstance(approve, bool):
            return Response(
                {'approve': 'A boolean value is required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        refund = review_refund(
            refund_id=refund.id,
            staff_user=request.user,
            approve=approve,
            staff_note=serializer.validated_data.get('staff_note', ''),
        )

        return Response(RefundSerializer(refund).data)


class StaffRefundExecutionView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request, refund_id):
        if not settings.ZARINPAL_SANDBOX:
            return Response(
                {'detail': 'This project is configured for sandbox only.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        refund = get_object_or_404(Refund, pk=refund_id)

        try:
            refund = mark_refund_simulated(refund_id=refund.id)
        except ValidationError as exc:
            return Response(
                exc.detail,
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            RefundSerializer(refund).data,
            status=status.HTTP_200_OK,
        )