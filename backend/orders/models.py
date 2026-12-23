import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

class Order(models.Model):

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='orders'
    )

    order_number = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    stock_deducted = models.BooleanField(default=False)
    
    reservation_expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
    )
    
    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    shipping_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0
    )

    shipping_address = models.ForeignKey(
    'addresses.Address',
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name='orders'
    )

    coupon = models.ForeignKey(
    'coupons.Coupon',
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name='orders',
    )

    coupon_code = models.CharField(
        max_length=50,
        blank=True,
    )

    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    shipping_full_name = models.CharField(max_length=150, blank=True)
    shipping_phone_number = models.CharField(max_length=20, blank=True)
    shipping_address_line_1 = models.CharField(max_length=255, blank=True)
    shipping_address_line_2 = models.CharField(max_length=255, blank=True)
    shipping_city = models.CharField(max_length=100, blank=True)
    shipping_state = models.CharField(max_length=100, blank=True)
    shipping_postal_code = models.CharField(max_length=20, blank=True)
    shipping_country = models.CharField(max_length=100, blank=True)

    shipping_method = models.ForeignKey(
        'shipping.ShippingMethod',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders'
    )

    shipping_method_name = models.CharField(
        max_length=100,
        blank=True
    )
    
    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Order {self.order_number}'


class OrderItem(models.Model):

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items'
    )

    edition = models.ForeignKey(
        'books.BookEdition',
        on_delete=models.PROTECT,
        related_name='order_items'
    )

    book_title = models.CharField(max_length=255)

    edition_format = models.CharField(max_length=20)

    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    quantity = models.PositiveIntegerField()

    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    def __str__(self):
        return f'{self.book_title} x {self.quantity}'
