from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from orders.models import Order
from orders.services import restore_order_stock


INITIATION_TIMEOUT = timedelta(minutes=2)
VERIFICATION_TIMEOUT = timedelta(minutes=10)
AUTHORITY_TIMEOUT = timedelta(minutes=30)


class Command(BaseCommand):
    help = 'Expire unpaid orders and restore reserved inventory.'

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
                        Order.objects
                        .select_for_update()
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

                active_payments = (
                    order.payments.select_for_update()
                    .filter(status__in=['pending', 'processing'])
                    .order_by('id')
                )

                payment_in_progress = False

                for payment in active_payments:
                    if payment.status == 'processing':
                        still_active = (
                            payment.updated_at
                            >= now - VERIFICATION_TIMEOUT
                        )

                    elif payment.authority:
                        still_active = (
                            payment.updated_at
                            >= now - AUTHORITY_TIMEOUT
                        )

                    else:
                        still_active = (
                            payment.updated_at
                            >= now - INITIATION_TIMEOUT
                        )

                    if still_active:
                        payment_in_progress = True
                        continue

                    payment.status = 'cancelled'
                    payment.save(update_fields=[
                        'status',
                        'updated_at',
                    ])

                if payment_in_progress:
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
                f'Skipped active payments: {skipped_count}'
            )
        )