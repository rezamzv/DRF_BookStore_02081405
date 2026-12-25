from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db.models import (
    Avg,
    Count,
    DecimalField,
    F,
    Q,
    Sum,
    Subquery,
    Value,
)
from django.db.models.functions import TruncDate
from django.utils import timezone

from books.models import Book, BookEdition
from coupons.models import Coupon
from orders.models import Order, OrderItem
from payments.models import Payment, Refund
from reviews.models import Review


User = get_user_model()

MONEY_FIELD = DecimalField(max_digits=16, decimal_places=2)

REAL_PAYMENT_STATUSES = [
    'succeeded',
    'partially_refunded',
]


def get_date_range(start_date=None, end_date=None):
    today = timezone.localdate()

    if end_date is None:
        end_date = today

    if start_date is None:
        start_date = end_date - timedelta(days=29)

    return start_date, end_date


def filter_by_date(queryset, field, start_date, end_date):
    return queryset.filter(
        **{
            f'{field}__date__gte': start_date,
            f'{field}__date__lte': end_date,
        }
    )


def get_paid_order_queryset(start_date, end_date):
    payment_orders = filter_by_date(
        Payment.objects.filter(
            status__in=REAL_PAYMENT_STATUSES,
            provider='zarinpal',
        ),
        'created_at',
        start_date,
        end_date,
    ).values('order_id')

    return Order.objects.filter(
        pk__in=Subquery(payment_orders)
    )


def get_revenue(start_date, end_date):
    payments = filter_by_date(
        Payment.objects.filter(
            status__in=REAL_PAYMENT_STATUSES,
            provider='zarinpal',
        ),
        'created_at',
        start_date,
        end_date,
    )

    refunds = filter_by_date(
        Refund.objects.filter(
            status='succeeded',
            payment__provider='zarinpal',
        ),
        'processed_at',
        start_date,
        end_date,
    )

    payment_total = payments.aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0.00')

    refund_total = refunds.aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0.00')

    return {
        'payment_revenue': payment_total,
        'refunds': refund_total,
        'net_revenue': payment_total - refund_total,
    }


def get_overview(start_date, end_date):
    revenue = get_revenue(start_date, end_date)

    orders = filter_by_date(
        Order.objects.all(),
        'created_at',
        start_date,
        end_date,
    )

    paid_orders = get_paid_order_queryset(
        start_date,
        end_date,
    )

    paid_order_stats = paid_orders.aggregate(
        count=Count('id'),
        total=Sum('total'),
    )

    paid_order_count = paid_order_stats['count'] or 0
    paid_order_total = paid_order_stats['total'] or Decimal('0.00')

    average_order_value = (
        paid_order_total / paid_order_count
        if paid_order_count
        else Decimal('0.00')
    )

    customers = filter_by_date(
        User.objects.all(),
        'date_joined',
        start_date,
        end_date,
    )

    return {
        'total_revenue': revenue['net_revenue'],
        'total_orders': orders.count(),
        'paid_orders': paid_order_count,
        'cancelled_orders': orders.filter(
            status='cancelled'
        ).count(),
        'total_customers': User.objects.count(),
        'new_customers': customers.count(),
        'average_order_value': average_order_value,
        'total_products': Book.objects.count(),
        'total_editions': BookEdition.objects.count(),
        'total_reviews': filter_by_date(
            Review.objects.all(),
            'created_at',
            start_date,
            end_date,
        ).count(),
    }


def get_sales_report(start_date, end_date):
    payments = filter_by_date(
        Payment.objects.filter(
            status__in=REAL_PAYMENT_STATUSES,
            provider='zarinpal',
        ),
        'created_at',
        start_date,
        end_date,
    )

    payment_rows = (
        payments
        .annotate(date=TruncDate('created_at'))
        .values('date')
        .annotate(
            total=Sum('amount')
        )
        .order_by('date')
    )

    refunds = filter_by_date(
        Refund.objects.filter(
            status='succeeded',
            payment__provider='zarinpal',
        ),
        'processed_at',
        start_date,
        end_date,
    )

    refund_rows = (
        refunds
        .annotate(date=TruncDate('processed_at'))
        .values('date')
        .annotate(
            total=Sum('amount')
        )
        .order_by('date')
    )

    payment_map = {
        row['date']: row['total']
        for row in payment_rows
    }

    refund_map = {
        row['date']: row['total']
        for row in refund_rows
    }

    results = []

    current_date = start_date

    while current_date <= end_date:
        payment_total = payment_map.get(
            current_date,
            Decimal('0.00'),
        )

        refund_total = refund_map.get(
            current_date,
            Decimal('0.00'),
        )

        results.append({
            'date': current_date,
            'payment_revenue': payment_total,
            'refunds': refund_total,
            'net_revenue': payment_total - refund_total,
        })

        current_date += timedelta(days=1)

    return results


def get_order_report(start_date, end_date):
    orders = filter_by_date(
        Order.objects.all(),
        'created_at',
        start_date,
        end_date,
    )

    return list(
        orders
        .values('status')
        .annotate(
            count=Count('id'),
            total_amount=Sum('total'),
        )
        .order_by('status')
    )


def get_product_report(start_date, end_date, limit=10):
    paid_order_ids = get_paid_order_queryset(
        start_date,
        end_date,
    ).values('id')

    items = filter_by_date(
        OrderItem.objects.filter(
            order_id__in=Subquery(paid_order_ids),
        ),
        'order__created_at',
        start_date,
        end_date,
    )

    return list(
        items
        .values('book_title')
        .annotate(
            units_sold=Sum('quantity'),
            gross_sales=Sum(
                F('quantity') * F('unit_price'),
                output_field=MONEY_FIELD,
            ),
        )
        .order_by('-units_sold', '-gross_sales')[:limit]
    )


def get_inventory_report(low_stock_threshold=5):
    editions = BookEdition.objects.select_related(
        'book'
    ).order_by(
        'stock_quantity',
        'book__title',
    )

    items_queryset = editions.filter(
        Q(stock_quantity__lte=low_stock_threshold)
        | Q(is_available=False)
    )

    items = [
        {
            'book_title': edition.book.title,
            'edition_format': edition.format,
            'stock_quantity': edition.stock_quantity,
            'is_available': edition.is_available,
            'price': edition.price,
        }
        for edition in items_queryset
    ]

    return {
        'total_editions': editions.count(),

        'total_stock': editions.aggregate(
            total=Sum('stock_quantity')
        )['total'] or 0,

        'low_stock_threshold': low_stock_threshold,

        'low_stock_count': editions.filter(
            stock_quantity__lte=low_stock_threshold,
            is_available=True,
        ).count(),

        'out_of_stock_count': editions.filter(
            stock_quantity=0,
        ).count(),

        'unavailable_count': editions.filter(
            is_available=False,
        ).count(),

        'items': items,
    }


def get_payment_report(start_date, end_date):
    payments = filter_by_date(
        Payment.objects.filter(provider='zarinpal'),
        'created_at',
        start_date,
        end_date,
    )

    payment_stats = list(
        payments
        .values('status')
        .annotate(
            count=Count('id'),
            total_amount=Sum('amount'),
        )
        .order_by('status')
    )

    refunds = filter_by_date(
        Refund.objects.all(),
        'created_at',
        start_date,
        end_date,
    )

    refund_stats = list(
        refunds
        .values('status')
        .annotate(
            count=Count('id'),
            total_amount=Sum('amount'),
        )
        .order_by('status')
    )

    return {
        'payments': payment_stats,
        'refunds': refund_stats,
        'successful_revenue': get_revenue(
            start_date,
            end_date,
        ),
    }


def get_customer_report(start_date, end_date, limit=10):
    registrations = filter_by_date(
        User.objects.all(),
        'date_joined',
        start_date,
        end_date,
    )

    registration_rows = (
        registrations
        .annotate(date=TruncDate('date_joined'))
        .values('date')
        .annotate(registrations=Count('id'))
        .order_by('date')
    )

    top_customers = (
        User.objects
        .annotate(
            order_count=Count(
                'orders',
                filter=Q(
                    orders__created_at__date__gte=start_date,
                    orders__created_at__date__lte=end_date,
                ),
                distinct=True,
            )
        )
        .filter(order_count__gt=0)
        .order_by('-order_count', 'email')
        .values(
            'email',
            'first_name',
            'last_name',
            'order_count',
        )[:limit]
    )

    return {
        'total_customers': User.objects.count(),
        'new_customers': registrations.count(),
        'registrations': list(registration_rows),
        'top_customers': list(top_customers),
    }


def get_coupon_report(start_date, end_date):
    coupons = Coupon.objects.all().order_by('code')

    results = []

    for coupon in coupons:
        usages = filter_by_date(
            coupon.usages.all(),
            'created_at',
            start_date,
            end_date,
        )

        usage_stats = usages.aggregate(
            reserved=Count(
                'id',
                filter=Q(status='reserved'),
            ),
            redeemed=Count(
                'id',
                filter=Q(status='redeemed'),
            ),
            released=Count(
                'id',
                filter=Q(status='released'),
            ),
            total_discount=Sum(
                'order__discount_amount',
                filter=Q(status='redeemed'),
            ),
        )

        results.append({
            'code': coupon.code,
            'discount_type': coupon.discount_type,
            'discount_value': coupon.discount_value,
            'reserved_usage': usage_stats['reserved'] or 0,
            'redeemed_usage': usage_stats['redeemed'] or 0,
            'released_usage': usage_stats['released'] or 0,
            'total_discount': (
                usage_stats['total_discount']
                or Decimal('0.00')
            ),
        })

    return results


def get_review_report(start_date, end_date):
    reviews = filter_by_date(
        Review.objects.all(),
        'created_at',
        start_date,
        end_date,
    )

    return list(
        reviews
        .values('status')
        .annotate(
            count=Count('id'),
            average_rating=Avg('rating'),
        )
        .order_by('status')
    )