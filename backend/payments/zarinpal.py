import requests

from decimal import Decimal, InvalidOperation

from django.conf import settings


class ZarinPalGateway:
    SANDBOX_URL = 'https://sandbox.zarinpal.com/pg/v4/payment'
    PRODUCTION_URL = 'https://api.zarinpal.com/pg/v4/payment'

    def __init__(self):
        self.base_url = (
            self.SANDBOX_URL
            if settings.ZARINPAL_SANDBOX
            else self.PRODUCTION_URL
        )
        self.merchant_id = settings.ZARINPAL_MERCHANT_ID

    @staticmethod
    def _amount_in_rials(amount):
        try:
            amount = Decimal(str(amount))
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError('Invalid payment amount.')

        if (
            not amount.is_finite()
            or amount <= 0
            or amount != amount.to_integral_value()
        ):
            raise ValueError(
                'Payment amount must be a positive whole number of Rials.'
            )

        return int(amount)

    def request_payment(
        self,
        amount,
        description,
        callback_url,
        mobile=None,
        email=None,
    ):
        url = f'{self.base_url}/request.json'

        payload = {
            'merchant_id': self.merchant_id,
            'amount': self._amount_in_rials(amount),
            'currency': 'IRR',
            'callback_url': callback_url,
            'description': description,
            'metadata': {
                'mobile': mobile,
                'email': email,
            },
        }

        response = requests.post(url, json=payload, timeout=20)
        response.raise_for_status()

        return response.json()

    def verify_payment(self, amount, authority):
        url = f'{self.base_url}/verify.json'

        payload = {
            'merchant_id': self.merchant_id,
            'amount': self._amount_in_rials(amount),
            'authority': authority,
        }

        response = requests.post(url, json=payload, timeout=20)
        response.raise_for_status()

        return response.json()

    def get_payment_url(self, authority):
        if settings.ZARINPAL_SANDBOX:
            return (
                f'https://sandbox.zarinpal.com/pg/StartPay/{authority}'
            )

        return f'https://www.zarinpal.com/pg/StartPay/{authority}'