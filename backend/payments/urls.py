from django.urls import path

from .views import (
    InitiatePaymentView,
    ZarinPalCallbackView,
    PaymentHistoryView,
    PaymentDetailView,
)
from .refund_views import (
    RefundRequestView,
    MyRefundsView,
    StaffRefundListView,
    StaffRefundReviewView,
    StaffRefundExecutionView,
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
    path(
    'refunds/payment/<int:payment_id>/',
    RefundRequestView.as_view(),
    name='refund-request',
    ),
    path(
        'refunds/my/',
        MyRefundsView.as_view(),
        name='my-refunds',
    ),
    path(
        'refunds/staff/',
        StaffRefundListView.as_view(),
        name='staff-refunds',
    ),
    path(
        'refunds/staff/<int:refund_id>/review/',
        StaffRefundReviewView.as_view(),
        name='staff-refund-review',
    ),
    path(
        'refunds/staff/<int:refund_id>/execute/',
        StaffRefundExecutionView.as_view(),
        name='staff-refund-execute',
    ),
    ]