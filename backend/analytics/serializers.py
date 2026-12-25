from rest_framework import serializers


class DateRangeSerializer(serializers.Serializer):
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)

    def validate(self, attrs):
        start_date = attrs.get('start_date')
        end_date = attrs.get('end_date')

        if start_date and end_date and start_date > end_date:
            raise serializers.ValidationError(
                'start_date cannot be later than end_date.'
            )

        return attrs


class OverviewSerializer(serializers.Serializer):
    total_revenue = serializers.DecimalField(
        max_digits=16, decimal_places=2
    )
    total_orders = serializers.IntegerField()
    paid_orders = serializers.IntegerField()
    cancelled_orders = serializers.IntegerField()
    total_customers = serializers.IntegerField()
    new_customers = serializers.IntegerField()
    average_order_value = serializers.DecimalField(
        max_digits=16, decimal_places=2
    )
    total_products = serializers.IntegerField()
    total_editions = serializers.IntegerField()
    total_reviews = serializers.IntegerField()


class SalesSerializer(serializers.Serializer):
    date = serializers.DateField()
    payment_revenue = serializers.DecimalField(
        max_digits=16, decimal_places=2
    )
    refunds = serializers.DecimalField(
        max_digits=16, decimal_places=2
    )
    net_revenue = serializers.DecimalField(
        max_digits=16, decimal_places=2
    )


class OrderStatusSerializer(serializers.Serializer):
    status = serializers.CharField()
    count = serializers.IntegerField()
    total_amount = serializers.DecimalField(
        max_digits=16, decimal_places=2
    )


class ProductPerformanceSerializer(serializers.Serializer):
    book_title = serializers.CharField()
    units_sold = serializers.IntegerField()
    gross_sales = serializers.DecimalField(
        max_digits=16, decimal_places=2
    )


class InventorySerializer(serializers.Serializer):
    book_title = serializers.CharField()
    edition_format = serializers.CharField()
    stock_quantity = serializers.IntegerField()
    is_available = serializers.BooleanField()
    price = serializers.DecimalField(
        max_digits=12, decimal_places=2
    )


class PaymentStatusSerializer(serializers.Serializer):
    status = serializers.CharField()
    count = serializers.IntegerField()
    total_amount = serializers.DecimalField(
        max_digits=16, decimal_places=2
    )


class RefundStatusSerializer(serializers.Serializer):
    status = serializers.CharField()
    count = serializers.IntegerField()
    total_amount = serializers.DecimalField(
        max_digits=16, decimal_places=2
    )


class CustomerRegistrationSerializer(serializers.Serializer):
    date = serializers.DateField()
    registrations = serializers.IntegerField()


class TopCustomerSerializer(serializers.Serializer):
    email = serializers.EmailField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    order_count = serializers.IntegerField()


class CouponPerformanceSerializer(serializers.Serializer):
    code = serializers.CharField()
    discount_type = serializers.CharField()
    discount_value = serializers.DecimalField(
        max_digits=12, decimal_places=2
    )
    reserved_usage = serializers.IntegerField()
    redeemed_usage = serializers.IntegerField()
    released_usage = serializers.IntegerField()
    total_discount = serializers.DecimalField(
        max_digits=16, decimal_places=2
    )


class ReviewAnalyticsSerializer(serializers.Serializer):
    status = serializers.CharField()
    count = serializers.IntegerField()
    average_rating = serializers.FloatField(allow_null=True)

class InventoryReportSerializer(serializers.Serializer):
    total_editions = serializers.IntegerField()
    total_stock = serializers.IntegerField()
    low_stock_threshold = serializers.IntegerField()
    low_stock_count = serializers.IntegerField()
    out_of_stock_count = serializers.IntegerField()
    unavailable_count = serializers.IntegerField()
    items = InventorySerializer(many=True)


class PaymentReportSerializer(serializers.Serializer):
    payments = PaymentStatusSerializer(many=True)
    refunds = RefundStatusSerializer(many=True)
    successful_revenue = serializers.DictField()


class CustomerReportSerializer(serializers.Serializer):
    total_customers = serializers.IntegerField()
    new_customers = serializers.IntegerField()
    registrations = CustomerRegistrationSerializer(many=True)
    top_customers = TopCustomerSerializer(many=True)