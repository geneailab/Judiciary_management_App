from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'hearing-types', views.HearingTypeViewSet, basename='hearing-type')
router.register(r'judge-availability', views.JudgeAvailabilityViewSet, basename='judge-availability')
router.register(r'courtroom-bookings', views.CourtRoomBookingViewSet, basename='courtroom-booking')
router.register(r'hearings', views.HearingViewSet, basename='hearing')

router.register(r'calendar-events', views.CalendarEventViewSet, basename='calendar-event')
router.register(r'scheduling-conflicts', views.SchedulingConflictViewSet, basename='scheduling-conflict')

urlpatterns = [
    path('api/scheduling/', include(router.urls)),
]
