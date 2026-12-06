from django.urls import path

from .views import (
    CheckoutView,
    OrderHistoryView,
    OrderDetailView,
    CancelOrderView,
    UpdateOrderStatusView
)


urlpatterns = [
    path('checkout/', CheckoutView.as_view(), name='checkout'),
    path('history/', OrderHistoryView.as_view(), name='order-history'),
    path(
        '<uuid:order_number>/',
        OrderDetailView.as_view(),
        name='order-detail'
    ),
    path(
        '<uuid:order_number>/cancel/',
        CancelOrderView.as_view(),
        name='order-cancel'
    ),

    path(
        '<uuid:order_number>/status/',
        UpdateOrderStatusView.as_view(),
        name='order-status-update'
    ),
]