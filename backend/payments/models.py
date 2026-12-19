import uuid

from django.db import models
from django.conf import settings

from orders.models import Order


class Payment(models.Model):
    session_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        db_index=True,
    )

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('initiation_unknown', 'Initiation Outcome Unknown'),
        ('verification_unknown', 'Verification Outcome Unknown'),
        ('succeeded', 'Succeeded'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
        ('refund_required', 'Refund Required'),
        ('refunded', 'Refunded'),
        ('partially_refunded', 'Partially Refunded'),
        ('simulated', 'Simulated'),
    ]

    PROVIDER_CHOICES = [
        ('zarinpal', 'ZarinPal'),
    ]

    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name='payments',
    )

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    authority = models.CharField(
        max_length=36,
        unique=True,
        null=True,
        blank=True,
    )

    provider = models.CharField(
        max_length=20,
        choices=PROVIDER_CHOICES,
    )

    transaction_id = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True,
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default='pending',
    )

    verification_token = models.UUIDField(
        null=True,
        blank=True,
        editable=False,
    )

    gateway_response = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Payment {self.reference} - {self.status}'

class Refund(models.Model):
    STATUS_CHOICES = [
        ('requested', 'Requested'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('processing', 'Processing'),
        ('succeeded', 'Succeeded'),
        ('failed', 'Failed'),
        ('manual_review', 'Manual Review'),
    ]

    REASON_CHOICES = [
        ('customer_request', 'Customer Request'),
        ('damaged', 'Damaged Product'),
        ('wrong_item', 'Wrong Item'),
        ('late_delivery', 'Late Delivery'),
        ('other', 'Other'),
    ]

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )
    payment = models.ForeignKey(
        Payment,
        on_delete=models.PROTECT,
        related_name='refunds',
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='refund_requests',
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.CharField(max_length=30, choices=REASON_CHOICES)
    description = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='requested',
        db_index=True,
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='reviewed_refunds',
        null=True,
        blank=True,
    )
    staff_note = models.TextField(blank=True)

    provider_refund_id = models.CharField(
        max_length=255,
        blank=True,
    )
    gateway_response = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['payment', 'status']),
            models.Index(fields=['status', 'created_at']),
        ]

    def __str__(self):
        return f'Refund {self.reference} - {self.status}'