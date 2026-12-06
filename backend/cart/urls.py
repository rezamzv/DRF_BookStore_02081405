from django.urls import path

from .views import (
    CartView,
    AddCartItemView,
    CartItemDetailView,
    CartValidationView
)

urlpatterns = [
    path('', CartView.as_view(), name='cart'),
    path('add/', AddCartItemView.as_view(), name='cart-add'),
    path('items/<int:item_id>/', CartItemDetailView.as_view(), name='cart-item-detail'),
    path('validate/', CartValidationView.as_view(), name='cart-validate'
),
]