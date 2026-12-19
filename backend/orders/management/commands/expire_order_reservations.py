
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from orders.models import Order
from orders.services import restore_order_stock


UNRESOLVED_PAYMENT_STATUSES = [
    'pending',
    'processing',
    'initiation_unknown',
    'verification_unknown',
]


class Command(BaseCommand):
    help = 'Expire unpaid orders and safely restore reserved inventory.'

    def handle(self, *args, **options):
        now = timezone.now()

        expired_order_ids = list(
            Order.objects.filter(
                status='pending',
                stock_deducted=True,
                reservation_expires_at__isnull=False,
                reservation_expires_at__lte=now,
            )
            .order_by('id')
            .values_list('id', flat=True)
        )

        expired_count = 0
        skipped_count = 0

        for order_id in expired_order_ids:
            with transaction.atomic():
                try:
                    order = (
                        Order.objects.select_for_update()
                        .get(pk=order_id)
                    )
                except Order.DoesNotExist:
                    continue

                now = timezone.now()

                if (
                    order.status != 'pending'
                    or not order.stock_deducted
                    or order.reservation_expires_at is None
                    or order.reservation_expires_at > now
                ):
                    continue

                payments = list(
                    order.payments.select_for_update()
                    .filter(
                        status__in=UNRESOLVED_PAYMENT_STATUSES,
                    )
                    .order_by('id')
                )

                if payments:
                    # A stale processing state is not proof of failure.
                    # Convert it into a state that reconciliation can inspect.
                    for payment in payments:
                        if payment.status == 'processing':
                            payment.status = (
                                'verification_unknown'
                                if payment.authority
                                else 'initiation_unknown'
                            )
                            payment.verification_token = None
                            payment.save(update_fields=[
                                'status',
                                'verification_token',
                                'updated_at',
                            ])

                    skipped_count += 1
                    continue

                restore_order_stock(order)

                order.status = 'cancelled'
                order.save(update_fields=[
                    'status',
                    'updated_at',
                ])

                expired_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Expired orders: {expired_count} | '
                f'Skipped unresolved payments: {skipped_count}'
            )
        )
