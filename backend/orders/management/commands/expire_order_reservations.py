
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from orders.models import Order
from orders.services import restore_order_stock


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

                # Recheck after acquiring the lock.
                if (
                    order.status != 'pending'
                    or not order.stock_deducted
                    or order.reservation_expires_at is None
                    or order.reservation_expires_at > timezone.now()
                ):
                    continue

                # Never release stock while a payment is active.
                active_payment = order.payments.filter(
                    status__in=['pending', 'processing'],
                    authority__isnull=False,
                ).exists()

                if active_payment:
                    skipped_count += 1
                    continue

                # Close unfinished payment records without an authority.
                order.payments.filter(
                    status__in=['pending', 'processing'],
                    authority__isnull=True,
                ).update(
                    status='cancelled',
                    updated_at=timezone.now(),
                )

                restore_order_stock(order)

                order.status = 'cancelled'
                order.save(update_fields=['status', 'updated_at'])

                expired_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Expired orders: {expired_count} | '
                f'Skipped active payments: {skipped_count}'
            )
        )
