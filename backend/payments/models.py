
import uuid

from django.db import models

from orders.models import Order


class Payment(models.Model):

    STATUS_CHOICES = [
    ('pending', 'Pending'),
    ('processing', 'Processing'),
    ('succeeded', 'Succeeded'),
    ('failed', 'Failed'),
    ('cancelled', 'Cancelled'),
    ('refund_required', 'Refund Required'),
    ('refunded', 'Refunded'),
    ('partially_refunded', 'Partially Refunded'),
    ]

    PROVIDER_CHOICES = [
        ('zarinpal', 'ZarinPal'),
    ]

    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name='payments'
    )

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    authority = models.CharField(
        max_length=36,
        unique=True,
        null=True,
        blank=True,
    )


    provider = models.CharField(
        max_length=20,
        choices=PROVIDER_CHOICES
    )

    transaction_id = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    status = models.CharField(
        max_length=25,
        choices=STATUS_CHOICES,
        default='pending'
    )

    gateway_response = models.JSONField(
        default=dict,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Payment {self.reference} - {self.status}'
