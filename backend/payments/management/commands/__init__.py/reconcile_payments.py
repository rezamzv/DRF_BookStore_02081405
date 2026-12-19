
from django.core.management.base import BaseCommand
from django.db import transaction

from payments.models import Payment
from payments.services import finalize_successful_payment
from payments.zarinpal import ZarinPalGateway


class Command(BaseCommand):
    help = 'Reconcile payments with unknown gateway outcomes.'

    def handle(self, *args, **options):
        payment_ids = list(
            Payment.objects.filter(
                status__in=[
                    'initiation_unknown',
                    'verification_unknown',
                ],
                authority__isnull=False,
            )
            .order_by('created_at')
            .values_list('id', flat=True)
        )

        gateway = ZarinPalGateway()

        reconciled = 0
        unresolved = 0
        errors = 0

        for payment_id in payment_ids:
            snapshot = Payment.objects.filter(
                pk=payment_id,
                status__in=[
                    'initiation_unknown',
                    'verification_unknown',
                ],
                authority__isnull=False,
            ).values(
                'authority',
                'amount',
                'status',
            ).first()

            if not snapshot:
                continue

            try:
                inquiry_response = gateway.inquire_payment(
                    snapshot['authority'],
                )

                if not isinstance(inquiry_response, dict):
                    unresolved += 1
                    continue

                inquiry_data = inquiry_response.get('data') or {}

                # Do not assume that a non-successful inquiry means
                # the transaction is permanently failed.
                if inquiry_data.get('code') != 100:
                    Payment.objects.filter(
                        pk=payment_id,
                        status=snapshot['status'],
                    ).update(
                        gateway_response={
                            'inquiry': inquiry_response,
                        }
                    )
                    unresolved += 1
                    continue

                # Inquiry confirms success. Verify to obtain ref_id.
                verification_response = gateway.verify_payment(
                    amount=snapshot['amount'],
                    authority=snapshot['authority'],
                )

                if not isinstance(verification_response, dict):
                    unresolved += 1
                    continue

                verification_data = (
                    verification_response.get('data') or {}
                )

                code = verification_data.get('code')
                ref_id = verification_data.get('ref_id')
                gateway_amount = verification_data.get('amount')

                verified = code in [100, 101] and ref_id is not None

                if gateway_amount is not None:
                    try:
                        verified = (
                            verified
                            and int(gateway_amount)
                            == int(snapshot['amount'])
                        )
                    except (TypeError, ValueError):
                        verified = False

                if not verified:
                    Payment.objects.filter(
                        pk=payment_id,
                        status=snapshot['status'],
                    ).update(
                        gateway_response={
                            'inquiry': inquiry_response,
                            'verification': verification_response,
                        }
                    )
                    unresolved += 1
                    continue

                success, result = finalize_successful_payment(
                    payment_id=payment_id,
                    gateway_response=verification_response,
                    allowed_statuses=[
                        'initiation_unknown',
                        'verification_unknown',
                    ],
                )

                if success:
                    reconciled += 1
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'Payment {payment_id}: {result}'
                        )
                    )
                else:
                    unresolved += 1

            except Exception as exc:
                errors += 1
                self.stderr.write(
                    self.style.ERROR(
                        f'Payment {payment_id}: {exc}'
                    )
                )

        self.stdout.write(
            self.style.SUCCESS(
                'Reconciliation finished. '
                f'Reconciled: {reconciled} | '
                f'Unresolved: {unresolved} | '
                f'Errors: {errors}'
            )
        )
