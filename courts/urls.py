from django.urls import path
from . import views

urlpatterns = [
    path('', views.CourtListCreateView.as_view(), name='court_list_create'),
    path('<int:pk>/', views.CourtDetailView.as_view(), name='court_detail'),
    path('rooms/', views.CourtRoomListCreateView.as_view(), name='courtroom_list_create'),
    path('rooms/<int:pk>/', views.CourtRoomDetailView.as_view(), name='courtroom_detail'),
    path('judge-assignments/', views.JudgeAssignmentListCreateView.as_view(), name='judge_assignment_list_create'),
    path('judge-assignments/<int:pk>/', views.JudgeAssignmentDetailView.as_view(), name='judge_assignment_detail'),
    path('registries/', views.CourtRegistryListCreateView.as_view(), name='court_registry_list_create'),
    path('registries/<int:pk>/', views.CourtRegistryDetailView.as_view(), name='court_registry_detail'),
]
