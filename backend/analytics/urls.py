from django.urls import path

from .views import (
    AnalyticsOverviewView,
    AnalyticsSalesView,
    AnalyticsOrdersView,
    AnalyticsProductsView,
    AnalyticsInventoryView,
    AnalyticsPaymentsView,
    AnalyticsCustomersView,
    AnalyticsCouponsView,
    AnalyticsReviewsView,
)


app_name = 'analytics'

urlpatterns = [
    path('overview/', AnalyticsOverviewView.as_view(), name='overview'),
    path('sales/', AnalyticsSalesView.as_view(), name='sales'),
    path('orders/', AnalyticsOrdersView.as_view(), name='orders'),
    path('products/', AnalyticsProductsView.as_view(), name='products'),
    path('inventory/', AnalyticsInventoryView.as_view(), name='inventory'),
    path('payments/', AnalyticsPaymentsView.as_view(), name='payments'),
    path('customers/', AnalyticsCustomersView.as_view(), name='customers'),
    path('coupons/', AnalyticsCouponsView.as_view(), name='coupons'),
    path('reviews/', AnalyticsReviewsView.as_view(), name='reviews'),
]