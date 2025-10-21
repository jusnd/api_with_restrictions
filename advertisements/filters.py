# advertisements/filters.py
from django_filters import rest_framework as filters
from django_filters.filters import DateFromToRangeFilter
from .models import Advertisement


class AdvertisementFilter(filters.FilterSet):
    created_at = DateFromToRangeFilter(field_name='created_at')

    class Meta:
        model = Advertisement
        fields = ['created_at', 'status']


# advertisements/serializers.py
from rest_framework import serializers
from .models import Advertisement


class AdvertisementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Advertisement
        fields = '__all__'
        read_only_fields = ('creator',)

    def validate(self, data):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        status = data.get('status', None)
        is_creating = self.instance is None
        OPEN = 'OPEN'

        if user and user.is_authenticated:
            # Проверяем только если создаём новое объявление или меняем статус на OPEN
            will_be_open = (is_creating and status in (None, OPEN)) or (status == OPEN)
            if will_be_open:
                open_ads = Advertisement.objects.filter(creator=user, status=OPEN).count()
                if is_creating or (self.instance and self.instance.status != OPEN):
                    if open_ads >= 10:
                        raise serializers.ValidationError('Нельзя иметь более 10 открытых объявлений.')
        return data

    def create(self, validated_data):
        request = self.context.get('request')
        if request and request.user and request.user.is_authenticated:
            validated_data['creator'] = request.user
        return super().create(validated_data)


# advertisements/permissions.py
from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsAuthorOrReadOnly(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.creator == request.user or request.user.is_staff


# advertisements/views.py
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from django_filters.rest_framework import DjangoFilterBackend
from .models import Advertisement
from .serializers import AdvertisementSerializer
from .filters import AdvertisementFilter
from .permissions import IsAuthorOrReadOnly


class AdvertisementViewSet(viewsets.ModelViewSet):
    queryset = Advertisement.objects.all()
    serializer_class = AdvertisementSerializer
    filter_backends = (DjangoFilterBackend,)
    filterset_class = AdvertisementFilter

    def get_permissions(self):
        if self.action == 'create':
            permission_classes = [IsAuthenticated]
        elif self.action in ['update', 'partial_update', 'destroy']:
            permission_classes = [IsAuthenticated, IsAuthorOrReadOnly]
        else:
            permission_classes = [IsAuthenticatedOrReadOnly]
        return [permission() for permission in permission_classes]

    def perform_create(self, serializer):
        serializer.save(creator=self.request.user)


# api_with_restrictions/settings.py (добавляем/дополняем секцию REST_FRAMEWORK)

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
    ],
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
    ],
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '10/min',
        'user': '20/min',
    }
}
