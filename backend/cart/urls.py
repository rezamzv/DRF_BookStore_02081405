
from django.urls import path

from .views import (
    CartView,
    AddCartItemView,
    CartItemDetailView,
    CartValidationView,
    ApplyCouponView,
    RemoveCouponView,
)


urlpatterns = [
    path('', CartView.as_view(), name='cart'),
    path('add/', AddCartItemView.as_view(), name='cart-add'),
    path(
        'items/<int:item_id>/',
        CartItemDetailView.as_view(),
        name='cart-item-detail',
    ),
    path('validate/', CartValidationView.as_view(), name='cart-validate'),
    path('coupon/apply/', ApplyCouponView.as_view(), name='cart-coupon-apply'),
    path('coupon/remove/', RemoveCouponView.as_view(), name='cart-coupon-remove'),
]
