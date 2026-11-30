from django.urls import path

from .views import AvailableRoomsView, HardwareResourceListView


urlpatterns = [
    path("available", AvailableRoomsView.as_view(), name="available-rooms"),
    path("resources", HardwareResourceListView.as_view(), name="hardware-resources"),
    path("resources/<int:resource_id>", HardwareResourceListView.as_view(), name="hardware-resource-update"),
]
