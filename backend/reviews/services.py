
from orders.models import Order
from payments.models import Payment


def has_verified_purchase(user, book):
    return Order.objects.filter(
        user=user,
        status='delivered',
        items__edition__book=book,
        payments__status__in=[
            'succeeded',
            'partially_refunded',
        ],
    ).exists()
