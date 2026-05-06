from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from .advanced_api_views import (
    DynamicWorkflowTemplateViewSet, WorkflowInstanceViewSet as AdvancedWorkflowInstanceViewSet,
    WorkflowStepInstanceViewSet as AdvancedWorkflowStepInstanceViewSet, AutomationRuleViewSet as AdvancedAutomationRuleViewSet,
    WorkflowEventTriggerView, WorkflowAnalyticsView
)

# Original router for basic workflow functionality
router = DefaultRouter()
router.register(r'workflow-templates', views.WorkflowTemplateViewSet, basename='workflow-template')
router.register(r'workflow-instances', views.WorkflowInstanceViewSet, basename='workflow-instance')
router.register(r'workflow-step-instances', views.WorkflowStepInstanceViewSet, basename='workflow-step-instance')
router.register(r'automation-rules', views.AutomationRuleViewSet, basename='automation-rule')
router.register(r'tasks', views.TaskViewSet, basename='task')
router.register(r'alerts', views.AlertViewSet, basename='alert')

# Advanced router for Phase 3.2 functionality
advanced_router = DefaultRouter()
advanced_router.register(r'dynamic-templates', DynamicWorkflowTemplateViewSet, basename='dynamic-workflow-template')
advanced_router.register(r'advanced-instances', AdvancedWorkflowInstanceViewSet, basename='advanced-workflow-instance')
advanced_router.register(r'advanced-steps', AdvancedWorkflowStepInstanceViewSet, basename='advanced-workflow-step')
advanced_router.register(r'advanced-rules', AdvancedAutomationRuleViewSet, basename='advanced-automation-rule')

urlpatterns = [
    # Basic workflow APIs
    path('api/workflows/', include(router.urls)),
    
    # Advanced workflow APIs (Phase 3.2)
    path('api/workflows/advanced/', include(advanced_router.urls)),
    
    # Additional advanced endpoints
    path('api/workflows/advanced/events/trigger/', WorkflowEventTriggerView.as_view(), name='workflow-event-trigger'),
    path('api/workflows/advanced/analytics/', WorkflowAnalyticsView.as_view(), name='workflow-analytics'),
]


