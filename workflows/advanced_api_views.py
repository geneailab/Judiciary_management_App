"""
Advanced API Views for Workflow Automation System

This module provides comprehensive REST API endpoints for:
- Dynamic workflow management
- Rule-based automation
- Multi-step approval workflows
- Workflow monitoring and analytics
- Template management
"""

from rest_framework import status, viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q, Count, Avg
from datetime import timedelta
import json
import logging

from .models import (
    WorkflowTemplate, WorkflowInstance, WorkflowStepInstance,
    AutomationRule, Task, Alert
)
from .serializers import (
    WorkflowTemplateSerializer, WorkflowInstanceSerializer,
    WorkflowStepInstanceSerializer, AutomationRuleSerializer,
    TaskSerializer, AlertSerializer
)
from .workflow_engine import (
    workflow_engine, DynamicWorkflowTemplate, WorkflowStep,
    WorkflowCondition, WorkflowAction, ConditionOperator
)
from .rule_engine import (
    rule_engine, AutomationRuleDefinition, RuleTrigger, RuleAction,
    RuleEventType, RuleTriggerType, RuleExecutionMode
)
from cases.models import Case

logger = logging.getLogger(__name__)


class DynamicWorkflowTemplateViewSet(viewsets.ViewSet):
    """API viewset for managing dynamic workflow templates"""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def list(self, request):
        """List all dynamic workflow templates"""
        try:
            templates = workflow_engine.list_templates()
            template_data = []
            
            for template in templates:
                template_data.append({
                    'template_id': template.template_id,
                    'name': template.name,
                    'description': template.description,
                    'category': template.category,
                    'version': template.version,
                    'auto_start': template.auto_start,
                    'priority': template.priority,
                    'step_count': len(template.steps),
                    'condition_count': len(template.global_conditions),
                    'action_count': len(template.global_actions)
                })
            
            return Response({
                'success': True,
                'templates': template_data,
                'count': len(template_data)
            })
        except Exception as e:
            logger.error(f"Error listing workflow templates: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def retrieve(self, request, pk=None):
        """Get a specific workflow template"""
        try:
            template = workflow_engine.get_template(pk)
            if not template:
                return Response({
                    'success': False,
                    'error': 'Template not found'
                }, status=status.HTTP_404_NOT_FOUND)
            
            # Convert to serializable format
            template_data = {
                'template_id': template.template_id,
                'name': template.name,
                'description': template.description,
                'category': template.category,
                'version': template.version,
                'auto_start': template.auto_start,
                'priority': template.priority,
                'max_duration_hours': template.max_duration_hours,
                'steps': [self._serialize_step(step) for step in template.steps],
                'global_conditions': [self._serialize_condition(cond) for cond in template.global_conditions],
                'global_actions': [self._serialize_action(action) for action in template.global_actions],
                'metadata': template.metadata
            }
            
            return Response({
                'success': True,
                'template': template_data
            })
        except Exception as e:
            logger.error(f"Error retrieving workflow template {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def create(self, request):
        """Create a new dynamic workflow template"""
        try:
            data = request.data
            
            # Create workflow steps
            steps = []
            for step_data in data.get('steps', []):
                conditions = [
                    WorkflowCondition(**cond) for cond in step_data.get('conditions', [])
                ]
                actions = [
                    WorkflowAction(**action) for action in step_data.get('actions', [])
                ]
                
                step = WorkflowStep(
                    step_id=step_data['step_id'],
                    name=step_data['name'],
                    description=step_data.get('description', ''),
                    step_type=step_data.get('step_type', 'manual'),
                    required=step_data.get('required', True),
                    auto_complete=step_data.get('auto_complete', False),
                    conditions=conditions,
                    actions=actions,
                    approval_required=step_data.get('approval_required', False),
                    approvers=step_data.get('approvers', []),
                    approval_threshold=step_data.get('approval_threshold', 1),
                    deadline_hours=step_data.get('deadline_hours'),
                    dependencies=step_data.get('dependencies', []),
                    parallel_execution=step_data.get('parallel_execution', False),
                    metadata=step_data.get('metadata', {})
                )
                steps.append(step)
            
            # Create global conditions and actions
            global_conditions = [
                WorkflowCondition(**cond) for cond in data.get('global_conditions', [])
            ]
            global_actions = [
                WorkflowAction(**action) for action in data.get('global_actions', [])
            ]
            
            # Create template
            template = DynamicWorkflowTemplate(
                template_id=data['template_id'],
                name=data['name'],
                description=data.get('description', ''),
                category=data.get('category', 'general'),
                version=data.get('version', '1.0'),
                steps=steps,
                global_conditions=global_conditions,
                global_actions=global_actions,
                auto_start=data.get('auto_start', False),
                priority=data.get('priority', 1),
                max_duration_hours=data.get('max_duration_hours'),
                metadata=data.get('metadata', {})
            )
            
            # Register template
            workflow_engine.register_template(template)
            
            return Response({
                'success': True,
                'message': f'Workflow template {template.name} created successfully',
                'template_id': template.template_id
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            logger.error(f"Error creating workflow template: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def create_instance(self, request, pk=None):
        """Create a workflow instance from template"""
        try:
            template = workflow_engine.get_template(pk)
            if not template:
                return Response({
                    'success': False,
                    'error': 'Template not found'
                }, status=status.HTTP_404_NOT_FOUND)
            
            context = request.data.get('context', {})
            case_id = request.data.get('case_id')
            
            case = None
            if case_id:
                case = get_object_or_404(Case, id=case_id)
                context['case_id'] = case_id
                context['case'] = case
            
            # Create workflow instance
            workflow_instance = workflow_engine.create_workflow_instance(
                template_id=pk,
                context=context,
                user=request.user,
                case=case
            )
            
            return Response({
                'success': True,
                'message': 'Workflow instance created successfully',
                'workflow_instance_id': workflow_instance.id,
                'status': workflow_instance.status
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            logger.error(f"Error creating workflow instance: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
    
    def _serialize_step(self, step: WorkflowStep) -> dict:
        """Serialize a workflow step"""
        return {
            'step_id': step.step_id,
            'name': step.name,
            'description': step.description,
            'step_type': step.step_type,
            'required': step.required,
            'auto_complete': step.auto_complete,
            'conditions': [self._serialize_condition(cond) for cond in step.conditions],
            'actions': [self._serialize_action(action) for action in step.actions],
            'approval_required': step.approval_required,
            'approvers': step.approvers,
            'approval_threshold': step.approval_threshold,
            'deadline_hours': step.deadline_hours,
            'dependencies': step.dependencies,
            'parallel_execution': step.parallel_execution,
            'metadata': step.metadata
        }
    
    def _serialize_condition(self, condition: WorkflowCondition) -> dict:
        """Serialize a workflow condition"""
        return {
            'field': condition.field,
            'operator': condition.operator.value,
            'value': condition.value,
            'case_sensitive': condition.case_sensitive
        }
    
    def _serialize_action(self, action: WorkflowAction) -> dict:
        """Serialize a workflow action"""
        return {
            'action_type': action.action_type,
            'parameters': action.parameters,
            'delay_seconds': action.delay_seconds,
            'retry_count': action.retry_count,
            'retry_delay': action.retry_delay
        }


class WorkflowInstanceViewSet(viewsets.ModelViewSet):
    """API viewset for workflow instances"""
    
    queryset = WorkflowInstance.objects.all()
    serializer_class = WorkflowInstanceSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        """Filter queryset based on user permissions"""
        user = self.request.user
        
        if user.is_staff:
            return WorkflowInstance.objects.all()
        else:
            # Users can see workflows they created or are involved in
            return WorkflowInstance.objects.filter(
                Q(created_by=user) | 
                Q(steps__assigned_to=user)
            ).distinct()
    
    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        """Start workflow execution"""
        try:
            workflow_instance = self.get_object()
            
            success = workflow_engine.start_workflow(workflow_instance.id, request.user)
            
            if success:
                return Response({
                    'success': True,
                    'message': 'Workflow started successfully'
                })
            else:
                return Response({
                    'success': False,
                    'error': 'Failed to start workflow'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            logger.error(f"Error starting workflow {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancel workflow execution"""
        try:
            workflow_instance = self.get_object()
            reason = request.data.get('reason', 'Cancelled by user')
            
            success = workflow_engine.cancel_workflow(
                workflow_instance.id, 
                request.user, 
                reason
            )
            
            if success:
                return Response({
                    'success': True,
                    'message': 'Workflow cancelled successfully'
                })
            else:
                return Response({
                    'success': False,
                    'error': 'Failed to cancel workflow'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            logger.error(f"Error cancelling workflow {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def steps(self, request, pk=None):
        """Get workflow steps"""
        try:
            workflow_instance = self.get_object()
            steps = workflow_instance.steps.all().order_by('step_order', 'created_at')
            
            serializer = WorkflowStepInstanceSerializer(steps, many=True)
            
            return Response({
                'success': True,
                'steps': serializer.data,
                'count': steps.count()
            })
            
        except Exception as e:
            logger.error(f"Error getting workflow steps {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def analytics(self, request, pk=None):
        """Get workflow analytics"""
        try:
            workflow_instance = self.get_object()
            steps = workflow_instance.steps.all()
            
            analytics = {
                'total_steps': steps.count(),
                'completed_steps': steps.filter(status='completed').count(),
                'pending_steps': steps.filter(status='pending').count(),
                'in_progress_steps': steps.filter(status='in_progress').count(),
                'failed_steps': steps.filter(status='failed').count(),
                'skipped_steps': steps.filter(status='skipped').count(),
                'approval_pending': steps.filter(
                    status='in_progress',
                    configuration__approval_required=True
                ).count(),
                'overdue_steps': steps.filter(
                    due_date__lt=timezone.now(),
                    status__in=['pending', 'in_progress']
                ).count(),
                'average_completion_time': steps.filter(
                    status='completed',
                    completed_at__isnull=False,
                    started_at__isnull=False
                ).aggregate(
                    avg_time=Avg('completed_at') - Avg('started_at')
                )['avg_time']
            }
            
            return Response({
                'success': True,
                'analytics': analytics
            })
            
        except Exception as e:
            logger.error(f"Error getting workflow analytics {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class WorkflowStepInstanceViewSet(viewsets.ModelViewSet):
    """API viewset for workflow step instances"""
    
    queryset = WorkflowStepInstance.objects.all()
    serializer_class = WorkflowStepInstanceSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        """Filter queryset based on user permissions"""
        user = self.request.user
        
        if user.is_staff:
            return WorkflowStepInstance.objects.all()
        else:
            return WorkflowStepInstance.objects.filter(
                Q(workflow_instance__created_by=user) |
                Q(assigned_to=user) |
                Q(completed_by=user)
            ).distinct()
    
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Complete a workflow step"""
        try:
            step_instance = self.get_object()
            completion_data = request.data.get('completion_data', {})
            
            success = workflow_engine.complete_step(
                step_instance.id,
                request.user,
                completion_data
            )
            
            if success:
                return Response({
                    'success': True,
                    'message': 'Step completed successfully'
                })
            else:
                return Response({
                    'success': False,
                    'error': 'Failed to complete step'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            logger.error(f"Error completing step {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve a workflow step"""
        try:
            step_instance = self.get_object()
            approval_data = request.data.get('approval_data', {})
            
            success = workflow_engine.approve_step(
                step_instance.id,
                request.user,
                approval_data
            )
            
            if success:
                return Response({
                    'success': True,
                    'message': 'Step approved successfully'
                })
            else:
                return Response({
                    'success': False,
                    'error': 'Failed to approve step'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            logger.error(f"Error approving step {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def deny(self, request, pk=None):
        """Deny a workflow step"""
        try:
            step_instance = self.get_object()
            denial_reason = request.data.get('denial_reason', 'No reason provided')
            
            success = workflow_engine.deny_step(
                step_instance.id,
                request.user,
                denial_reason
            )
            
            if success:
                return Response({
                    'success': True,
                    'message': 'Step denied successfully'
                })
            else:
                return Response({
                    'success': False,
                    'error': 'Failed to deny step'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            logger.error(f"Error denying step {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class AutomationRuleViewSet(viewsets.ModelViewSet):
    """API viewset for automation rules"""
    
    queryset = AutomationRule.objects.all()
    serializer_class = AutomationRuleSerializer
    permission_classes = [permissions.IsAdminUser]
    
    @action(detail=False, methods=['post'])
    def create_dynamic_rule(self, request):
        """Create a dynamic automation rule"""
        try:
            data = request.data
            
            # Create triggers
            triggers = []
            for trigger_data in data.get('triggers', []):
                event_types = [
                    RuleEventType(event) for event in trigger_data.get('event_types', [])
                ]
                conditions = [
                    WorkflowCondition(**cond) for cond in trigger_data.get('conditions', [])
                ]
                
                trigger = RuleTrigger(
                    trigger_type=RuleTriggerType(trigger_data.get('trigger_type', 'event_based')),
                    event_types=event_types,
                    schedule_expression=trigger_data.get('schedule_expression'),
                    conditions=conditions,
                    delay_seconds=trigger_data.get('delay_seconds'),
                    metadata=trigger_data.get('metadata', {})
                )
                triggers.append(trigger)
            
            # Create actions
            actions = []
            for action_data in data.get('actions', []):
                action = RuleAction(
                    action_type=action_data['action_type'],
                    parameters=action_data.get('parameters', {}),
                    execution_mode=RuleExecutionMode(action_data.get('execution_mode', 'immediate')),
                    delay_seconds=action_data.get('delay_seconds'),
                    retry_count=action_data.get('retry_count', 0),
                    retry_delay=action_data.get('retry_delay', 300),
                    depends_on=action_data.get('depends_on', []),
                    parallel_execution=action_data.get('parallel_execution', True),
                    timeout_seconds=action_data.get('timeout_seconds', 300),
                    metadata=action_data.get('metadata', {})
                )
                actions.append(action)
            
            # Create conditions
            conditions = [
                WorkflowCondition(**cond) for cond in data.get('conditions', [])
            ]
            
            # Create rule definition
            rule_definition = AutomationRuleDefinition(
                rule_id=data['rule_id'],
                name=data['name'],
                description=data.get('description', ''),
                category=data.get('category', 'general'),
                priority=data.get('priority', 1),
                is_enabled=data.get('is_enabled', True),
                triggers=triggers,
                conditions=conditions,
                actions=actions,
                execution_limit=data.get('execution_limit'),
                execution_window_hours=data.get('execution_window_hours', 24),
                valid_from=data.get('valid_from'),
                valid_until=data.get('valid_until'),
                metadata=data.get('metadata', {})
            )
            
            # Register rule
            success = rule_engine.register_rule(rule_definition)
            
            if success:
                return Response({
                    'success': True,
                    'message': f'Automation rule {rule_definition.name} created successfully',
                    'rule_id': rule_definition.rule_id
                }, status=status.HTTP_201_CREATED)
            else:
                return Response({
                    'success': False,
                    'error': 'Failed to register rule'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            logger.error(f"Error creating automation rule: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def execute(self, request, pk=None):
        """Manually execute an automation rule"""
        try:
            rule = self.get_object()
            context = request.data.get('context', {})
            
            result = rule_engine.execute_rule_manually(rule.rule_id, context)
            
            return Response({
                'success': True,
                'execution_result': result
            })
            
        except Exception as e:
            logger.error(f"Error executing rule {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['get'])
    def status(self, request, pk=None):
        """Get rule status and metrics"""
        try:
            rule = self.get_object()
            status_info = rule_engine.get_rule_status(rule.rule_id)
            
            return Response({
                'success': True,
                'status': status_info
            })
            
        except Exception as e:
            logger.error(f"Error getting rule status {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def enable(self, request, pk=None):
        """Enable an automation rule"""
        try:
            rule = self.get_object()
            rule.is_enabled = True
            rule.save()
            
            return Response({
                'success': True,
                'message': 'Rule enabled successfully'
            })
            
        except Exception as e:
            logger.error(f"Error enabling rule {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def disable(self, request, pk=None):
        """Disable an automation rule"""
        try:
            rule = self.get_object()
            rule.is_enabled = False
            rule.save()
            
            # Unregister from rule engine
            rule_engine.unregister_rule(rule.rule_id)
            
            return Response({
                'success': True,
                'message': 'Rule disabled successfully'
            })
            
        except Exception as e:
            logger.error(f"Error disabling rule {pk}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class WorkflowEventTriggerView(APIView):
    """API view for triggering workflow events"""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        """Trigger a workflow event"""
        try:
            event_type_str = request.data.get('event_type')
            event_data = request.data.get('event_data', {})
            
            if not event_type_str:
                return Response({
                    'success': False,
                    'error': 'event_type is required'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            try:
                event_type = RuleEventType(event_type_str)
            except ValueError:
                return Response({
                    'success': False,
                    'error': f'Invalid event type: {event_type_str}'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Add user context
            event_data['triggered_by'] = request.user.id
            event_data['triggered_at'] = timezone.now()
            
            # Trigger event
            results = rule_engine.trigger_event(event_type, event_data)
            
            return Response({
                'success': True,
                'message': f'Event {event_type_str} triggered successfully',
                'triggered_rules': len(results),
                'results': results
            })
            
        except Exception as e:
            logger.error(f"Error triggering workflow event: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class WorkflowAnalyticsView(APIView):
    """API view for workflow analytics and reporting"""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def get(self, request):
        """Get workflow analytics"""
        try:
            # Date range
            days = int(request.query_params.get('days', 30))
            start_date = timezone.now() - timedelta(days=days)
            
            # Workflow instance analytics
            workflow_stats = WorkflowInstance.objects.filter(
                created_at__gte=start_date
            ).aggregate(
                total_workflows=Count('id'),
                active_workflows=Count('id', filter=Q(status='active')),
                completed_workflows=Count('id', filter=Q(status='completed')),
                cancelled_workflows=Count('id', filter=Q(status='cancelled')),
                avg_completion_time=Avg('completed_at') - Avg('created_at')
            )
            
            # Step analytics
            step_stats = WorkflowStepInstance.objects.filter(
                created_at__gte=start_date
            ).aggregate(
                total_steps=Count('id'),
                completed_steps=Count('id', filter=Q(status='completed')),
                pending_steps=Count('id', filter=Q(status='pending')),
                in_progress_steps=Count('id', filter=Q(status='in_progress')),
                failed_steps=Count('id', filter=Q(status='failed')),
                approval_pending=Count('id', filter=Q(
                    status='in_progress',
                    configuration__approval_required=True
                )),
                overdue_steps=Count('id', filter=Q(
                    due_date__lt=timezone.now(),
                    status__in=['pending', 'in_progress']
                ))
            )
            
            # Template usage
            template_usage = WorkflowInstance.objects.filter(
                created_at__gte=start_date
            ).values('template__name').annotate(
                usage_count=Count('id'),
                success_rate=Count('id', filter=Q(status='completed')) * 100.0 / Count('id')
            ).order_by('-usage_count')[:10]
            
            # Automation rule analytics
            rule_stats = AutomationRule.objects.aggregate(
                total_rules=Count('id'),
                enabled_rules=Count('id', filter=Q(is_enabled=True)),
                disabled_rules=Count('id', filter=Q(is_enabled=False))
            )
            
            return Response({
                'success': True,
                'analytics': {
                    'period_days': days,
                    'workflow_stats': workflow_stats,
                    'step_stats': step_stats,
                    'template_usage': list(template_usage),
                    'rule_stats': rule_stats
                }
            })
            
        except Exception as e:
            logger.error(f"Error getting workflow analytics: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
