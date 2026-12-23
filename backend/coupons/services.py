
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Q
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from .models import CouponUsage


CENT = Decimal('0.01')


def calculate_coupon_discount(coupon, user, subtotal):
    now = timezone.now()

    if not coupon.is_active:
        raise ValidationError({'coupon': 'This coupon is inactive.'})

    if now < coupon.starts_at:
        raise ValidationError({'coupon': 'This coupon is not active yet.'})

    if now >= coupon.expires_at:
        raise ValidationError({'coupon': 'This coupon has expired.'})

    if subtotal < coupon.min_order_amount:
        raise ValidationError({
            'coupon': (
                f'Minimum order subtotal is {coupon.min_order_amount}.'
            )
        })

    valid_usage = (
        Q(status='redeemed')
        | Q(
            status='reserved',
            order__status__in=['processing', 'shipped', 'delivered'],
        )
        | Q(
            status='reserved',
            order__status='pending',
            order__reservation_expires_at__gt=now,
        )
    )

    usages = CouponUsage.objects.filter(
        coupon=coupon,
    ).filter(valid_usage)

    if coupon.usage_limit is not None:
        if usages.count() >= coupon.usage_limit:
            raise ValidationError({
                'coupon': 'This coupon has reached its usage limit.'
            })

    user_usage_count = usages.filter(user=user).count()

    if user_usage_count >= coupon.per_user_limit:
        raise ValidationError({
            'coupon': 'You have already used this coupon the maximum number of times.'
        })

    if coupon.discount_type == 'percentage':
        discount = (
            subtotal * coupon.discount_value / Decimal('100')
        )
    else:
        discount = coupon.discount_value

    if coupon.max_discount_amount is not None:
        discount = min(discount, coupon.max_discount_amount)

    discount = min(discount, subtotal)

    return discount.quantize(CENT, rounding=ROUND_HALF_UP)


def release_order_coupon_usage(order):
    try:
        usage = order.coupon_usage
    except CouponUsage.DoesNotExist:
        return

    if usage.status == 'reserved':
        usage.status = 'released'
        usage.save(update_fields=['status', 'updated_at'])


def redeem_order_coupon_usage(order):
    try:
        usage = order.coupon_usage
    except CouponUsage.DoesNotExist:
        return

    if usage.status == 'reserved':
        usage.status = 'redeemed'
        usage.save(update_fields=['status', 'updated_at'])
