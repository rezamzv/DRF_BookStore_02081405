from rest_framework import generics
from rest_framework.permissions import AllowAny

from .models import ShippingMethod
from .serializers import ShippingMethodSerializer


class ShippingMethodListView(generics.ListAPIView):
    serializer_class = ShippingMethodSerializer
    permission_classes = [AllowAny]

    queryset = ShippingMethod.objects.filter(
        is_active=True
    ).order_by('cost')