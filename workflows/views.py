from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q, Count
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from datetime import timedelta

from .models import (
    WorkflowTemplate, WorkflowInstance, WorkflowStepInstance,
    AutomationRule, AutomationExecution, Task, Alert
)
from .serializers import (
    WorkflowTemplateSerializer, WorkflowInstanceSerializer,
    WorkflowStepInstanceSerializer, AutomationRuleSerializer,
    AutomationExecutionSerializer, TaskSerializer, AlertSerializer,
    TaskCreateSerializer
)
from .permissions import WorkflowPermission
from .utils import trigger_automation_rules, assign_judge_automatically

class WorkflowTemplateViewSet(viewsets.ModelViewSet):
    serializer_class = WorkflowTemplateSerializer
    permission_classes = [permissions.IsAuthenticated, WorkflowPermission]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['workflow_type', 'is_active', 'is_default']
    search_fields = ['name', 'description']
    ordering = ['name']
    
    def get_queryset(self):
        user = self.request.user
        if user.user_type in ['admin', 'registrar']:
            return WorkflowTemplate.objects.all()
        else:
            return WorkflowTemplate.objects.filter(is_active=True)

class WorkflowInstanceViewSet(viewsets.ModelViewSet):
    serializer_class = WorkflowInstanceSerializer
    permission_classes = [permissions.IsAuthenticated, WorkflowPermission]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['template', 'status', 'case', 'efiling']
    search_fields = ['template__name', 'case__case_number']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        queryset = WorkflowInstance.objects.all()
        
        if user.user_type == 'citizen':
            # Citizens can only see workflows for their cases
            queryset = queryset.filter(
                Q(case__parties__lawyer=user) | Q(efiling__created_by=user)
            )
        elif user.user_type == 'lawyer':
            # Lawyers can see workflows for their cases
            queryset = queryset.filter(
                Q(case__plaintiff_lawyer=user) | 
                Q(case__defendant_lawyer=user) |
                Q(case__parties__lawyer=user) |
                Q(efiling__lawyer=user)
            )
        elif user.user_type in ['judge', 'clerk']:
            # Court staff can see workflows for their assigned cases
            queryset = queryset.filter(
                Q(case__assigned_judge=user) | 
                Q(case__assigned_clerk=user) |
                Q(step_instances__assigned_to=user)
            )
        # Admins and registrars can see all workflows
        
        return queryset.distinct()
    
    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        """Start a workflow instance"""
        workflow = self.get_object()
        
        if workflow.status != 'pending':
            return Response(
                {'error': 'Only pending workflows can be started'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            workflow.start()
            serializer = self.get_serializer(workflow)
            return Response(serializer.data)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def pause(self, request, pk=None):
        """Pause a workflow instance"""
        workflow = self.get_object()
        
        if workflow.status != 'active':
            return Response(
                {'error': 'Only active workflows can be paused'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        workflow.status = 'paused'
        workflow.save()
        
        serializer = self.get_serializer(workflow)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def resume(self, request, pk=None):
        """Resume a paused workflow instance"""
        workflow = self.get_object()
        
        if workflow.status != 'paused':
            return Response(
                {'error': 'Only paused workflows can be resumed'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        workflow.status = 'active'
        workflow.save()
        
        # Start next available steps
        workflow._start_next_steps()
        
        serializer = self.get_serializer(workflow)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancel a workflow instance"""
        workflow = self.get_object()
        
        if workflow.status in ['completed', 'cancelled']:
            return Response(
                {'error': 'Workflow is already completed or cancelled'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        workflow.status = 'cancelled'
        workflow.save()
        
        # Cancel all pending steps
        workflow.step_instances.filter(status='pending').update(status='cancelled')
        
        serializer = self.get_serializer(workflow)
        return Response(serializer.data)

class WorkflowStepInstanceViewSet(viewsets.ModelViewSet):
    serializer_class = WorkflowStepInstanceSerializer
    permission_classes = [permissions.IsAuthenticated, WorkflowPermission]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['workflow_instance', 'status', 'assigned_to']
    ordering = ['step_template__order']
    
    def get_queryset(self):
        user = self.request.user
        # Filter based on workflow instance access
        accessible_workflows = WorkflowInstance.objects.filter(
            Q(created_by=user) | Q(step_instances__assigned_to=user)
        )
        return WorkflowStepInstance.objects.filter(
            workflow_instance__in=accessible_workflows
        ).distinct()
    
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Complete a workflow step"""
        step = self.get_object()
        
        if step.status != 'active':
            return Response(
                {'error': 'Only active steps can be completed'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        result_data = request.data.get('result_data', {})
        notes = request.data.get('notes', '')
        
        step.complete(result_data=result_data, notes=notes)
        
        serializer = self.get_serializer(step)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def skip(self, request, pk=None):
        """Skip a workflow step"""
        step = self.get_object()
        
        if not step.step_template.can_skip:
            return Response(
                {'error': 'This step cannot be skipped'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        step.status = 'skipped'
        step.notes = request.data.get('notes', 'Step skipped')
        step.save()
        
        # Update workflow progress
        step.workflow_instance._update_progress()
        step.workflow_instance._start_next_steps()
        
        serializer = self.get_serializer(step)
        return Response(serializer.data)

class AutomationRuleViewSet(viewsets.ModelViewSet):
    serializer_class = AutomationRuleSerializer
    permission_classes = [permissions.IsAuthenticated, WorkflowPermission]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['trigger_type', 'action_type', 'is_active']
    search_fields = ['name', 'description']
    ordering = ['priority', 'name']
    
    def get_queryset(self):
        user = self.request.user
        if user.user_type in ['admin', 'registrar']:
            return AutomationRule.objects.all()
        else:
            return AutomationRule.objects.filter(is_active=True)
    
    @action(detail=True, methods=['post'])
    def test_execution(self, request, pk=None):
        """Test automation rule execution"""
        rule = self.get_object()
        test_data = request.data.get('test_data', {})
        
        try:
            from .automation import execute_automation_rule
            result = execute_automation_rule(rule, test_data, dry_run=True)
            
            return Response({
                'success': True,
                'result': result,
                'message': 'Rule executed successfully in test mode'
            })
        except Exception as e:
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)

class TaskViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['task_type', 'priority', 'status', 'assigned_to', 'case']
    search_fields = ['title', 'description']
    ordering = ['-priority', 'due_date']
    
    def get_queryset(self):
        user = self.request.user
        queryset = Task.objects.all()
        
        if user.user_type == 'admin':
            return queryset
        else:
            # Users can see tasks assigned to them or created by them
            return queryset.filter(
                Q(assigned_to=user) | Q(assigned_by=user)
            )
    
    def get_serializer_class(self):
        if self.action == 'create':
            return TaskCreateSerializer
        return TaskSerializer
    
    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        """Start working on a task"""
        task = self.get_object()
        
        if task.status != 'pending':
            return Response(
                {'error': 'Only pending tasks can be started'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        task.status = 'in_progress'
        task.started_at = timezone.now()
        task.save()
        
        serializer = self.get_serializer(task)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Complete a task"""
        task = self.get_object()
        
        if task.status not in ['pending', 'in_progress']:
            return Response(
                {'error': 'Only pending or in-progress tasks can be completed'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        task.status = 'completed'
        task.completed_at = timezone.now()
        task.completion_notes = request.data.get('completion_notes', '')
        task.result_data = request.data.get('result_data', {})
        task.save()
        
        # Complete associated workflow step if exists
        if task.workflow_step:
            task.workflow_step.complete(
                result_data=task.result_data,
                notes=task.completion_notes
            )
        
        serializer = self.get_serializer(task)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def my_tasks(self, request):
        """Get current user's tasks"""
        user = request.user
        tasks = Task.objects.filter(assigned_to=user, status__in=['pending', 'in_progress'])
        
        # Categorize tasks
        overdue_tasks = [t for t in tasks if t.is_overdue()]
        due_today = tasks.filter(due_date__date=timezone.now().date())
        due_this_week = tasks.filter(
            due_date__date__range=[
                timezone.now().date(),
                timezone.now().date() + timedelta(days=7)
            ]
        )
        
        return Response({
            'overdue_count': len(overdue_tasks),
            'due_today_count': due_today.count(),
            'due_this_week_count': due_this_week.count(),
            'total_pending': tasks.filter(status='pending').count(),
            'total_in_progress': tasks.filter(status='in_progress').count(),
        })
    
    @action(detail=False, methods=['post'])
    def bulk_assign(self, request):
        """Bulk assign tasks"""
        task_ids = request.data.get('task_ids', [])
        assigned_to_id = request.data.get('assigned_to')
        
        if not task_ids or not assigned_to_id:
            return Response(
                {'error': 'task_ids and assigned_to are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        tasks = Task.objects.filter(id__in=task_ids)
        updated_count = tasks.update(assigned_to_id=assigned_to_id)
        
        return Response({
            'message': f'{updated_count} tasks assigned successfully'
        })

class AlertViewSet(viewsets.ModelViewSet):
    serializer_class = AlertSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['alert_type', 'severity', 'is_read', 'is_dismissed']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        return Alert.objects.filter(recipient=user)
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """Mark alert as read"""
        alert = self.get_object()
        alert.mark_read()
        
        serializer = self.get_serializer(alert)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def dismiss(self, request, pk=None):
        """Dismiss alert"""
        alert = self.get_object()
        alert.is_dismissed = True
        alert.save()
        
        serializer = self.get_serializer(alert)
        return Response(serializer.data)
    
    @action(detail=False, methods=['post'])
    def mark_all_read(self, request):
        """Mark all alerts as read"""
        user = request.user
        updated_count = Alert.objects.filter(
            recipient=user, is_read=False
        ).update(is_read=True, read_at=timezone.now())
        
        return Response({
            'message': f'{updated_count} alerts marked as read'
        })
    
    @action(detail=False, methods=['get'])
    def summary(self, request):
        """Get alert summary"""
        user = request.user
        alerts = Alert.objects.filter(recipient=user)
        
        summary = {
            'total_alerts': alerts.count(),
            'unread_alerts': alerts.filter(is_read=False).count(),
            'critical_alerts': alerts.filter(severity='critical', is_read=False).count(),
            'error_alerts': alerts.filter(severity='error', is_read=False).count(),
            'warning_alerts': alerts.filter(severity='warning', is_read=False).count(),
        }
        
        return Response(summary)
