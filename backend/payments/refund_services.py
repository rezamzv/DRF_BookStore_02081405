from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from django.core.exceptions import ObjectDoesNotExist

from rest_framework.exceptions import ValidationError, NotFound


from .models import Payment, Refund


RESERVED_REFUND_STATUSES = [
    'requested',
    'approved',
    'processing',
    'manual_review',
    'simulated',
    'succeeded',
]


@transaction.atomic
def create_refund_request(
    *,
    payment_id,
    user,
    amount,
    reason,
    description='',
):
    payment = (
        Payment.objects
        .select_for_update()
        .select_related('order')
        .filter(pk=payment_id, order__user=user)
        .first()
    )

    if payment is None:
        raise NotFound('Payment not found.')
    
    if payment.status not in ['succeeded', 'partially_refunded']:
        raise ValidationError({
            'payment': 'This payment is not eligible for a refund.'
        })

    amount = Decimal(str(amount))

    if not amount.is_finite() or amount <= 0:
        raise ValidationError({
            'amount': 'Refund amount must be greater than zero.'
        })

    if amount != amount.to_integral_value():
        raise ValidationError({
            'amount': 'Refund amount must be a whole number of Rials.'
        })

    reserved_amount = (
        Refund.objects
        .filter(
            payment=payment,
            status__in=RESERVED_REFUND_STATUSES + ['succeeded'],
        )
        .aggregate(total=Sum('amount'))['total']
        or Decimal('0')
    )

    remaining = payment.amount - reserved_amount

    if amount > remaining:
        raise ValidationError({
            'amount': f'Maximum refundable amount is {remaining} Rials.'
        })

    return Refund.objects.create(
        payment=payment,
        requested_by=user,
        amount=amount,
        reason=reason,
        description=description,
    )


@transaction.atomic
def review_refund(*, refund_id, staff_user, approve, staff_note=''):
    refund_snapshot = Refund.objects.only(
        'id',
        'payment_id',
    ).get(pk=refund_id)

    payment = Payment.objects.select_for_update().get(
        pk=refund_snapshot.payment_id
    )
    refund = Refund.objects.select_for_update().get(pk=refund_id)

    if refund.status != 'requested':
        raise ValidationError({
            'status': 'Only requested refunds can be reviewed.'
        })

    refund.reviewed_by = staff_user
    refund.staff_note = staff_note

    if approve:
        refund.status = 'approved'
    else:
        refund.status = 'rejected'

    refund.save(update_fields=[
        'status',
        'reviewed_by',
        'staff_note',
        'updated_at',
    ])

    return refund


@transaction.atomic
def mark_refund_succeeded(*, refund_id, gateway_response):
    refund_snapshot = Refund.objects.only(
        'id',
        'payment_id',
    ).get(pk=refund_id)

    payment = Payment.objects.select_for_update().get(
        pk=refund_snapshot.payment_id
    )
    refund = Refund.objects.select_for_update().get(pk=refund_id)

    if refund.status == 'succeeded':
        return refund

    if refund.status != 'processing':
        raise ValidationError({
            'status': 'Refund is not processing.'
        })

    refund.status = 'succeeded'
    refund.gateway_response = gateway_response
    refund.processed_at = timezone.now()
    refund.save(update_fields=[
        'status',
        'gateway_response',
        'processed_at',
        'updated_at',
    ])

    refunded_total = (
        Refund.objects
        .filter(payment=payment, status='succeeded')
        .aggregate(total=Sum('amount'))['total']
        or Decimal('0')
    )

    if refunded_total >= payment.amount:
        payment.status = 'refunded'
    elif refunded_total > 0:
        payment.status = 'partially_refunded'

    payment.save(update_fields=['status', 'updated_at'])

    return refund

@transaction.atomic
def mark_refund_simulated(*, refund_id):
    refund_snapshot = Refund.objects.only(
        'id',
        'payment_id',
    ).get(pk=refund_id)

    Payment.objects.select_for_update().get(
        pk=refund_snapshot.payment_id
    )

    refund = Refund.objects.select_for_update().get(pk=refund_id)

    if refund.status == 'simulated':
        return refund

    if refund.status != 'approved':
        raise ValidationError({
            'status': 'Only approved refunds can be simulated.'
        })

    refund.status = 'simulated'
    refund.gateway_response = {
        'mode': 'sandbox',
        'simulated': True,
        'message': (
            'Refund simulation completed. '
            'No money was transferred.'
        ),
    }
    refund.processed_at = timezone.now()

    refund.save(update_fields=[
        'status',
        'gateway_response',
        'processed_at',
        'updated_at',
    ])

    return refund