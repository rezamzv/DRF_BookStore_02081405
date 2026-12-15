from django.urls import path

from .views import (
    InitiatePaymentView,
    ZarinPalCallbackView,
    PaymentHistoryView,
    PaymentDetailView,
)

urlpatterns = [
    path(
        'initiate/',
        InitiatePaymentView.as_view(),
        name='payment-initiate'
    ),
    path(
        'callback/',
        ZarinPalCallbackView.as_view(),
        name='payment-callback'
    ),
    path(
        'history/',
        PaymentHistoryView.as_view(),
        name='payment-history'
    ),
    path(
        '<uuid:reference>/',
        PaymentDetailView.as_view(),
        name='payment-detail'
    ),
]