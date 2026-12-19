from django.conf import settings

from zarinpal import ZarinPal
from zarinpal_utils.Config import Config


class ZarinPalRefundGateway:
    def __init__(self):
        if settings.ZARINPAL_SANDBOX:
            raise RuntimeError(
                'ZarinPal refunds are not available in sandbox mode.'
            )

        if not settings.ZARINPAL_ACCESS_TOKEN:
            raise RuntimeError('ZARINPAL_ACCESS_TOKEN is missing.')

        self.client = ZarinPal(
            Config(
                access_token=settings.ZARINPAL_ACCESS_TOKEN,
                merchant_id=settings.ZARINPAL_MERCHANT_ID,
                sandbox=False,
            )
        )

    def create_refund(self, *, session_id, amount, description):
        return self.client.refunds.create({
            'session_id': session_id,
            'amount': int(amount),
            'description': description,
            'reason': 'CUSTOMER_REQUEST',
        })