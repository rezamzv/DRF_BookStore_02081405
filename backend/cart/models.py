from django.conf import settings
from django.db import models

from coupons.models import Coupon

class Cart(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='cart'
    )

    coupon = models.ForeignKey(
    Coupon,
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name='carts',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.email}'s Cart"


class CartItem(models.Model):
    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name='items'
    )

    edition = models.ForeignKey(
        'books.BookEdition',
        on_delete=models.PROTECT,
        related_name='cart_items'
    )

    quantity = models.PositiveIntegerField(default=1)

    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-added_at']

        constraints = [
            models.UniqueConstraint(
                fields=['cart', 'edition'],
                name='unique_edition_in_cart'
            )
        ]

    def __str__(self):
        return f"{self.edition} x {self.quantity}"
