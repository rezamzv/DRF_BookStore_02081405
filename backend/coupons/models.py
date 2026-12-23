
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone



class Coupon(models.Model):
    def clean(self):
        if self.discount_type == 'percentage' and self.discount_value > 100:
            raise ValidationError({
                'discount_value': 'Percentage discount cannot exceed 100.'
            })
        if self.discount_type == 'percentage' and self.discount_value > 100:
            raise ValidationError({
                'coupon': 'Invalid percentage discount configuration.'
            })
        if self.expires_at <= self.starts_at:
            raise ValidationError({
                'expires_at': 'Expiry must be later than the start date.'
            })
    DISCOUNT_TYPES = [
        ('percentage', 'Percentage'),
        ('fixed', 'Fixed Amount'),
    ]

    code = models.CharField(max_length=50, unique=True)

    discount_type = models.CharField(
        max_length=20,
        choices=DISCOUNT_TYPES,
    )

    discount_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )

    min_order_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )

    max_discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0.01)],
    )

    starts_at = models.DateTimeField()
    expires_at = models.DateTimeField()

    usage_limit = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    per_user_limit = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(expires_at__gt=models.F('starts_at')),
                name='coupon_expiry_after_start',
            ),
        ]

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.code


class CouponUsage(models.Model):
    STATUS_CHOICES = [
        ('reserved', 'Reserved'),
        ('redeemed', 'Redeemed'),
        ('released', 'Released'),
    ]

    coupon = models.ForeignKey(
        Coupon,
        on_delete=models.PROTECT,
        related_name='usages',
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='coupon_usages',
    )

    order = models.OneToOneField(
        'orders.Order',
        on_delete=models.PROTECT,
        related_name='coupon_usage',
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='reserved',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['coupon', 'user', 'status']),
            models.Index(fields=['coupon', 'status']),
        ]

    def __str__(self):
        return f'{self.coupon.code} - {self.order.order_number}'
