from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .permissions import IsStaffUser
from .serializers import (
    DateRangeSerializer,
    OverviewSerializer,
    SalesSerializer,
    OrderStatusSerializer,
    ProductPerformanceSerializer,
    InventoryReportSerializer,
    PaymentReportSerializer,
    CustomerReportSerializer,
    CouponPerformanceSerializer,
    ReviewAnalyticsSerializer,
)
from . import services


class AnalyticsBaseView(APIView):
    permission_classes = [IsStaffUser]
    http_method_names = ['get', 'head', 'options']

    def get_date_range(self, request):
        serializer = DateRangeSerializer(
            data=request.query_params
        )

        serializer.is_valid(raise_exception=True)

        return services.get_date_range(
            start_date=serializer.validated_data.get('start_date'),
            end_date=serializer.validated_data.get('end_date'),
        )

    def get_limit(self, request, default=10, maximum=100):
        raw_limit = request.query_params.get('limit', default)

        try:
            limit = int(raw_limit)
        except (TypeError, ValueError):
            return None

        if not 1 <= limit <= maximum:
            return None

        return limit

    def get_date_error_response(self, request):
        try:
            self.get_date_range(request)
        except Exception as exc:
            return Response(
                {'detail': str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return None


class AnalyticsOverviewView(AnalyticsBaseView):
    def get(self, request):
        start_date, end_date = self.get_date_range(request)

        data = services.get_overview(
            start_date,
            end_date,
        )

        serializer = OverviewSerializer(data)

        return Response(serializer.data)


class AnalyticsSalesView(AnalyticsBaseView):
    def get(self, request):
        start_date, end_date = self.get_date_range(request)

        data = services.get_sales_report(
            start_date,
            end_date,
        )

        serializer = SalesSerializer(data, many=True)

        return Response({
            'start_date': start_date,
            'end_date': end_date,
            'results': serializer.data,
        })


class AnalyticsOrdersView(AnalyticsBaseView):
    def get(self, request):
        start_date, end_date = self.get_date_range(request)

        data = services.get_order_report(
            start_date,
            end_date,
        )

        serializer = OrderStatusSerializer(
            data,
            many=True,
        )

        return Response(serializer.data)


class AnalyticsProductsView(AnalyticsBaseView):
    def get(self, request):
        start_date, end_date = self.get_date_range(request)

        limit = self.get_limit(request)

        if limit is None:
            return Response(
                {'detail': 'limit must be between 1 and 100.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = services.get_product_report(
            start_date,
            end_date,
            limit,
        )

        serializer = ProductPerformanceSerializer(
            data,
            many=True,
        )

        return Response(serializer.data)


class AnalyticsInventoryView(AnalyticsBaseView):
    def get(self, request):
        raw_threshold = request.query_params.get(
            'low_stock_threshold',
            5,
        )

        try:
            threshold = int(raw_threshold)
        except (TypeError, ValueError):
            return Response(
                {'detail': 'low_stock_threshold must be an integer.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if threshold < 0:
            return Response(
                {'detail': 'low_stock_threshold cannot be negative.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = services.get_inventory_report(threshold)

        serializer = InventoryReportSerializer(data)

        return Response(serializer.data)


class AnalyticsPaymentsView(AnalyticsBaseView):
    def get(self, request):
        start_date, end_date = self.get_date_range(request)

        data = services.get_payment_report(
            start_date,
            end_date,
        )

        serializer = PaymentReportSerializer(data)

        return Response(serializer.data)


class AnalyticsCustomersView(AnalyticsBaseView):
    def get(self, request):
        start_date, end_date = self.get_date_range(request)

        limit = self.get_limit(request)

        if limit is None:
            return Response(
                {'detail': 'limit must be between 1 and 100.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data = services.get_customer_report(
            start_date,
            end_date,
            limit,
        )

        serializer = CustomerReportSerializer(data)

        return Response(serializer.data)


class AnalyticsCouponsView(AnalyticsBaseView):
    def get(self, request):
        start_date, end_date = self.get_date_range(request)

        data = services.get_coupon_report(
            start_date,
            end_date,
        )

        serializer = CouponPerformanceSerializer(
            data,
            many=True,
        )

        return Response(serializer.data)


class AnalyticsReviewsView(AnalyticsBaseView):
    def get(self, request):
        start_date, end_date = self.get_date_range(request)

        data = services.get_review_report(
            start_date,
            end_date,
        )

        serializer = ReviewAnalyticsSerializer(
            data,
            many=True,
        )

        return Response(serializer.data)