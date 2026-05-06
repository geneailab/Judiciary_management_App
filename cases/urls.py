from django.urls import path
from . import views

urlpatterns = [
    path('types/', views.CaseTypeListCreateView.as_view(), name='case_type_list_create'),
    path('', views.CaseListCreateView.as_view(), name='case_list_create'),
    path('<int:pk>/', views.CaseDetailView.as_view(), name='case_detail'),
    path('<int:case_id>/status/', views.update_case_status, name='update_case_status'),
    path('<int:case_id>/parties/', views.CasePartyListCreateView.as_view(), name='case_party_list_create'),
    path('<int:case_id>/notes/', views.CaseNoteListCreateView.as_view(), name='case_note_list_create'),
    path('statistics/', views.case_statistics, name='case_statistics'),
]
