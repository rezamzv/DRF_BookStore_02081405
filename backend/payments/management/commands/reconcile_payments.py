
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from payments.models import Payment
from payments.services import finalize_successful_payment
from payments.zarinpal import ZarinPalGateway


RECONCILIATION_DELAY = timedelta(minutes=2)


def save_reconciliation_response(payment, payload):
    response = payment.gateway_response

    if not isinstance(response, dict):
        response = {}

    response['reconciliation'] = payload

    payment.gateway_response = response
    payment.updated_at = timezone.now()

    payment.save(
        update_fields=[
            'gateway_response',
            'updated_at',
        ]
    )


class Command(BaseCommand):
    help = 'Reconcile payments with unknown gateway outcomes.'

    def handle(self, *args, **options):
        cutoff = timezone.now() - RECONCILIATION_DELAY

        payments = Payment.objects.filter(
            authority__isnull=False,
            status__in=[
                'pending',
                'initiation_unknown',
                'verification_unknown',
            ],
            updated_at__lte=cutoff,
        ).order_by('updated_at')

        gateway = ZarinPalGateway()

        reconciled = 0
        unresolved = 0
        errors = 0

        for payment in payments.iterator():
            try:
                inquiry_response = gateway.inquire_payment(
                    payment.authority
                )

                inquiry_data = inquiry_response.get('data') or {}

                if inquiry_data.get('code') != 100:
                    save_reconciliation_response(
                        payment,
                        {
                            'inquiry': inquiry_response,
                            'result': 'unresolved',
                        },
                    )
                    unresolved += 1
                    continue

                verification_response = gateway.verify_payment(
                    payment.amount,
                    payment.authority,
                )

                verification_data = (
                    verification_response.get('data') or {}
                )

                ref_id = verification_data.get('ref_id')
                verification_code = verification_data.get('code')

                if verification_code not in [100, 101] or not ref_id:
                    save_reconciliation_response(
                        payment,
                        {
                            'inquiry': inquiry_response,
                            'verification': verification_response,
                            'result': 'unresolved',
                        },
                    )
                    unresolved += 1
                    continue

                verified_amount = verification_data.get('amount')

                if (
                    verified_amount is not None
                    and int(verified_amount) != int(payment.amount)
                ):
                    save_reconciliation_response(
                        payment,
                        {
                            'inquiry': inquiry_response,
                            'verification': verification_response,
                            'result': 'amount_mismatch',
                        },
                    )
                    unresolved += 1
                    continue

                success, result = finalize_successful_payment(
                    payment_id=payment.id,
                    gateway_response=verification_response,
                    allowed_statuses=[
                        'pending',
                        'initiation_unknown',
                        'verification_unknown',
                    ],
                )

                if success and result in [
                    'succeeded',
                    'refund_required',
                ]:
                    reconciled += 1
                else:
                    unresolved += 1

            except Exception as exc:
                errors += 1
                self.stderr.write(
                    self.style.ERROR(
                        f'Payment {payment.id}: {exc}'
                    )
                )

        self.stdout.write(
            self.style.SUCCESS(
                'Reconciliation completed. '
                f'Reconciled: {reconciled}, '
                f'Unresolved: {unresolved}, '
                f'Errors: {errors}.'
            )
        )
