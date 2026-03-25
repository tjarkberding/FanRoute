from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views.journeys import JourneySearchView
from .views.trips import TripViewSet

router = DefaultRouter()
router.register(r"trips", TripViewSet, basename="trip")

urlpatterns = [
    path("journeys/search/", JourneySearchView.as_view(), name="journey-search"),
    path("", include(router.urls)),
]
