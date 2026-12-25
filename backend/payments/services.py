
from django.db import transaction
from django.utils import timezone

from notifications.models import Notification
from notifications.utils import notify_user
from orders.models import Order
from coupons.services import redeem_order_coupon_usage

from .models import Payment


def finalize_successful_payment(
    payment_id,
    gateway_response,
    verification_token=None,
    allowed_statuses=None,
):
    allowed_statuses = allowed_statuses or [
        'processing',
        'verification_unknown',
    ]

    data = gateway_response.get('data') or {}
    ref_id = data.get('ref_id')

    if ref_id is None:
        return False, 'missing_reference'

    with transaction.atomic():
        payment_snapshot = Payment.objects.only(
            'id',
            'order_id',
        ).get(pk=payment_id)

        order = Order.objects.select_for_update().get(
            pk=payment_snapshot.order_id,
        )

        payment = Payment.objects.select_for_update().get(
            pk=payment_id,
        )

        # Idempotency: don't notify again for an already-finalized payment.
        if payment.status in ['succeeded', 'refund_required']:
            return True, payment.status

        if payment.status not in allowed_statuses:
            return False, 'status_changed'

        if (
            verification_token is not None
            and payment.verification_token != verification_token
        ):
            return False, 'attempt_changed'

        payment.transaction_id = str(ref_id)
        payment.paid_at = timezone.now()
        payment.gateway_response = gateway_response
        payment.verification_token = None

        if order.status == 'cancelled' or not order.stock_deducted:
            payment.status = 'refund_required'

            payment.save(update_fields=[
                'status',
                'transaction_id',
                'paid_at',
                'gateway_response',
                'verification_token',
                'updated_at',
            ])

            notify_user(
                user=order.user,
                notification_type=Notification.NotificationType.REFUND,
                title="Refund required",
                message=(
                    f"Payment for order {order.order_number} was received, "
                    "but the order cannot be fulfilled. A refund is required."
                ),
                metadata={
                    'event': 'refund_required',
                    'order_number': order.order_number,
                    'payment_id': payment.pk,
                    'transaction_id': str(ref_id),
                },
            )

            return True, 'refund_required'

        payment.status = 'succeeded'

        payment.save(update_fields=[
            'status',
            'transaction_id',
            'paid_at',
            'gateway_response',
            'verification_token',
            'updated_at',
        ])

        if order.status == 'pending':
            order.status = 'processing'
            order.save(update_fields=['status', 'updated_at'])
            redeem_order_coupon_usage(order)

        notify_user(
            user=order.user,
            notification_type=Notification.NotificationType.PAYMENT,
            title="Payment successful",
            message=(
                f"Your payment for order {order.order_number} "
                "was successfully verified."
            ),
            metadata={
                'event': 'payment_succeeded',
                'order_number': order.order_number,
                'payment_id': payment.pk,
                'transaction_id': str(ref_id),
            },
        )

        return True, 'succeeded'
