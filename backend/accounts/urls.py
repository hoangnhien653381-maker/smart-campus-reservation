from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView

from .views import CampusTokenObtainPairSerializer


class CampusTokenObtainPairView(TokenObtainPairView):
    serializer_class = CampusTokenObtainPairSerializer


urlpatterns = [path("login", CampusTokenObtainPairView.as_view(), name="token_obtain_pair")]
