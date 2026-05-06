"""
Advanced Workflow Engine for the Judiciary Management System

This module provides a dynamic workflow engine that supports:
- Configurable workflow templates
- Rule-based automation
- Conditional step execution
- Multi-step approval workflows
- Event-driven processing
- Integration with external systems
"""

import json
import logging
from typing import Dict, List, Any, Optional, Callable, Union
from datetime import datetime, timedelta
from enum import Enum
from dataclasses import dataclass, asdict
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db import transaction
from django.core.exceptions import ValidationError

from .models import (
    WorkflowTemplate, WorkflowInstance, WorkflowStepInstance,
    AutomationRule, Task, Alert
)
from cases.models import Case
from notifications.services import NotificationService

User = get_user_model()
logger = logging.getLogger(__name__)


class WorkflowEventType(Enum):
    """Types of workflow events"""
    STEP_STARTED = "step_started"
    STEP_COMPLETED = "step_completed"
    STEP_FAILED = "step_failed"
    STEP_SKIPPED = "step_skipped"
    WORKFLOW_STARTED = "workflow_started"
    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_CANCELLED = "workflow_cancelled"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVAL_GRANTED = "approval_granted"
    APPROVAL_DENIED = "approval_denied"
    DEADLINE_APPROACHING = "deadline_approaching"
    DEADLINE_EXCEEDED = "deadline_exceeded"


class ConditionOperator(Enum):
    """Operators for workflow conditions"""
    EQUALS = "eq"
    NOT_EQUALS = "ne"
    GREATER_THAN = "gt"
    LESS_THAN = "lt"
    GREATER_EQUAL = "gte"
    LESS_EQUAL = "lte"
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"
    IN = "in"
    NOT_IN = "not_in"
    IS_NULL = "is_null"
    IS_NOT_NULL = "is_not_null"
    REGEX_MATCH = "regex"


@dataclass
class WorkflowCondition:
    """Represents a workflow condition"""
    field: str
    operator: ConditionOperator
    value: Any
    case_sensitive: bool = True


@dataclass
class WorkflowAction:
    """Represents a workflow action"""
    action_type: str
    parameters: Dict[str, Any]
    delay_seconds: Optional[int] = None
    retry_count: int = 0
    retry_delay: int = 300  # 5 minutes


@dataclass
class WorkflowStep:
    """Represents a dynamic workflow step"""
    step_id: str
    name: str
    description: str
    step_type: str
    required: bool = True
    auto_complete: bool = False
    conditions: List[WorkflowCondition] = None
    actions: List[WorkflowAction] = None
    approval_required: bool = False
    approvers: List[str] = None  # User IDs or role names
    approval_threshold: int = 1  # Number of approvals needed
    deadline_hours: Optional[int] = None
    dependencies: List[str] = None  # Step IDs that must complete first
    parallel_execution: bool = False
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.conditions is None:
            self.conditions = []
        if self.actions is None:
            self.actions = []
        if self.approvers is None:
            self.approvers = []
        if self.dependencies is None:
            self.dependencies = []
        if self.metadata is None:
            self.metadata = {}


@dataclass
class DynamicWorkflowTemplate:
    """Represents a dynamic workflow template"""
    template_id: str
    name: str
    description: str
    category: str
    version: str = "1.0"
    steps: List[WorkflowStep] = None
    global_conditions: List[WorkflowCondition] = None
    global_actions: List[WorkflowAction] = None
    auto_start: bool = False
    priority: int = 1
    max_duration_hours: Optional[int] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.steps is None:
            self.steps = []
        if self.global_conditions is None:
            self.global_conditions = []
        if self.global_actions is None:
            self.global_actions = []
        if self.metadata is None:
            self.metadata = {}


class WorkflowConditionEvaluator:
    """Evaluates workflow conditions"""
    
    def __init__(self):
        self.operators = {
            ConditionOperator.EQUALS: self._equals,
            ConditionOperator.NOT_EQUALS: self._not_equals,
            ConditionOperator.GREATER_THAN: self._greater_than,
            ConditionOperator.LESS_THAN: self._less_than,
            ConditionOperator.GREATER_EQUAL: self._greater_equal,
            ConditionOperator.LESS_EQUAL: self._less_equal,
            ConditionOperator.CONTAINS: self._contains,
            ConditionOperator.NOT_CONTAINS: self._not_contains,
            ConditionOperator.IN: self._in,
            ConditionOperator.NOT_IN: self._not_in,
            ConditionOperator.IS_NULL: self._is_null,
            ConditionOperator.IS_NOT_NULL: self._is_not_null,
            ConditionOperator.REGEX_MATCH: self._regex_match,
        }
    
    def evaluate_condition(self, condition: WorkflowCondition, context: Dict[str, Any]) -> bool:
        """Evaluate a single condition against the context"""
        try:
            field_value = self._get_field_value(condition.field, context)
            operator_func = self.operators.get(condition.operator)
            
            if not operator_func:
                logger.error(f"Unknown operator: {condition.operator}")
                return False
            
            return operator_func(field_value, condition.value, condition.case_sensitive)
        except Exception as e:
            logger.error(f"Error evaluating condition {condition.field} {condition.operator} {condition.value}: {str(e)}")
            return False
    
    def evaluate_conditions(self, conditions: List[WorkflowCondition], context: Dict[str, Any]) -> bool:
        """Evaluate all conditions (AND logic)"""
        if not conditions:
            return True
        
        return all(self.evaluate_condition(condition, context) for condition in conditions)
    
    def _get_field_value(self, field_path: str, context: Dict[str, Any]) -> Any:
        """Get nested field value using dot notation"""
        keys = field_path.split('.')
        value = context
        
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            elif hasattr(value, key):
                value = getattr(value, key)
            else:
                return None
        
        return value
    
    def _equals(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        if isinstance(field_value, str) and isinstance(condition_value, str) and not case_sensitive:
            return field_value.lower() == condition_value.lower()
        return field_value == condition_value
    
    def _not_equals(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        return not self._equals(field_value, condition_value, case_sensitive)
    
    def _greater_than(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        try:
            return field_value > condition_value
        except TypeError:
            return False
    
    def _less_than(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        try:
            return field_value < condition_value
        except TypeError:
            return False
    
    def _greater_equal(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        try:
            return field_value >= condition_value
        except TypeError:
            return False
    
    def _less_equal(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        try:
            return field_value <= condition_value
        except TypeError:
            return False
    
    def _contains(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        if field_value is None:
            return False
        
        field_str = str(field_value)
        condition_str = str(condition_value)
        
        if not case_sensitive:
            field_str = field_str.lower()
            condition_str = condition_str.lower()
        
        return condition_str in field_str
    
    def _not_contains(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        return not self._contains(field_value, condition_value, case_sensitive)
    
    def _in(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        if not isinstance(condition_value, (list, tuple)):
            return False
        
        if isinstance(field_value, str) and not case_sensitive:
            return field_value.lower() in [str(v).lower() for v in condition_value]
        
        return field_value in condition_value
    
    def _not_in(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        return not self._in(field_value, condition_value, case_sensitive)
    
    def _is_null(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        return field_value is None
    
    def _is_not_null(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        return field_value is not None
    
    def _regex_match(self, field_value: Any, condition_value: Any, case_sensitive: bool) -> bool:
        import re
        if field_value is None:
            return False
        
        flags = 0 if case_sensitive else re.IGNORECASE
        try:
            return bool(re.search(str(condition_value), str(field_value), flags))
        except re.error:
            logger.error(f"Invalid regex pattern: {condition_value}")
            return False


class WorkflowActionExecutor:
    """Executes workflow actions"""
    
    def __init__(self):
        self.action_handlers = {
            'send_notification': self._send_notification,
            'create_task': self._create_task,
            'update_case_status': self._update_case_status,
            'assign_case': self._assign_case,
            'schedule_hearing': self._schedule_hearing,
            'generate_document': self._generate_document,
            'send_email': self._send_email,
            'create_alert': self._create_alert,
            'webhook_call': self._webhook_call,
            'delay_workflow': self._delay_workflow,
        }
    
    def execute_action(self, action: WorkflowAction, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single action"""
        handler = self.action_handlers.get(action.action_type)
        if not handler:
            logger.error(f"Unknown action type: {action.action_type}")
            return {'success': False, 'error': f'Unknown action type: {action.action_type}'}
        
        try:
            result = handler(action.parameters, context)
            return {'success': True, 'result': result}
        except Exception as e:
            logger.error(f"Error executing action {action.action_type}: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def execute_actions(self, actions: List[WorkflowAction], context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Execute multiple actions"""
        results = []
        for action in actions:
            result = self.execute_action(action, context)
            results.append(result)
            
            # Stop if action failed and no retry
            if not result['success'] and action.retry_count == 0:
                break
        
        return results
    
    def _send_notification(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Send notification action"""
        notification_service = NotificationService()
        
        result = notification_service.send_notification(
            notification_type=parameters.get('type', 'workflow_update'),
            recipient_id=parameters.get('recipient_id'),
            title=parameters.get('title', 'Workflow Update'),
            message=parameters.get('message', ''),
            data=parameters.get('data', {}),
            channels=parameters.get('channels', ['in_app'])
        )
        
        return {'notification_id': result.id if result else None}
    
    def _create_task(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Create task action"""
        task = Task.objects.create(
            title=parameters.get('title', 'Workflow Task'),
            description=parameters.get('description', ''),
            assigned_to_id=parameters.get('assigned_to_id'),
            priority=parameters.get('priority', 'medium'),
            due_date=timezone.now() + timedelta(hours=parameters.get('due_hours', 24)),
            task_type=parameters.get('task_type', 'workflow'),
            case_id=context.get('case_id'),
            workflow_instance_id=context.get('workflow_instance_id')
        )
        
        return {'task_id': task.id}
    
    def _update_case_status(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Update case status action"""
        case_id = context.get('case_id')
        if not case_id:
            raise ValueError("Case ID not found in context")
        
        case = Case.objects.get(id=case_id)
        case.status = parameters.get('status')
        case.save()
        
        return {'case_id': case.id, 'new_status': case.status}
    
    def _assign_case(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Assign case action"""
        case_id = context.get('case_id')
        if not case_id:
            raise ValueError("Case ID not found in context")
        
        case = Case.objects.get(id=case_id)
        case.assigned_judge_id = parameters.get('judge_id')
        case.save()
        
        return {'case_id': case.id, 'assigned_judge_id': case.assigned_judge_id}
    
    def _schedule_hearing(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Schedule hearing action"""
        from scheduling.models import Hearing, HearingType
        
        hearing_type = HearingType.objects.get(name=parameters.get('hearing_type', 'Case Hearing'))
        
        hearing = Hearing.objects.create(
            case_id=context.get('case_id'),
            hearing_type=hearing_type,
            scheduled_date=timezone.now() + timedelta(days=parameters.get('days_ahead', 7)),
            duration_minutes=parameters.get('duration_minutes', 60),
            location=parameters.get('location', 'Main Courtroom'),
            created_by_id=context.get('user_id')
        )
        
        return {'hearing_id': hearing.id}
    
    def _generate_document(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Generate document action"""
        from documents.models import Document, DocumentType
        
        doc_type = DocumentType.objects.get(name=parameters.get('document_type', 'Workflow Document'))
        
        document = Document.objects.create(
            title=parameters.get('title', 'Generated Document'),
            document_type=doc_type,
            case_id=context.get('case_id'),
            created_by_id=context.get('user_id'),
            file_size=0,  # Will be updated when file is actually generated
            file_hash='pending_generation'
        )
        
        return {'document_id': document.id}
    
    def _send_email(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Send email action"""
        # This would integrate with the communication service
        return {
            'email_sent': True,
            'recipient': parameters.get('recipient'),
            'subject': parameters.get('subject')
        }
    
    def _create_alert(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Create alert action"""
        alert = Alert.objects.create(
            title=parameters.get('title', 'Workflow Alert'),
            message=parameters.get('message', ''),
            alert_type=parameters.get('alert_type', 'info'),
            target_user_id=parameters.get('target_user_id'),
            case_id=context.get('case_id'),
            workflow_instance_id=context.get('workflow_instance_id')
        )
        
        return {'alert_id': alert.id}
    
    def _webhook_call(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Webhook call action"""
        import requests
        
        response = requests.post(
            parameters.get('url'),
            json=parameters.get('payload', {}),
            headers=parameters.get('headers', {}),
            timeout=parameters.get('timeout', 30)
        )
        
        return {
            'status_code': response.status_code,
            'response_data': response.json() if response.headers.get('content-type', '').startswith('application/json') else response.text
        }
    
    def _delay_workflow(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Delay workflow action"""
        delay_seconds = parameters.get('delay_seconds', 3600)  # Default 1 hour
        return {'delayed_until': timezone.now() + timedelta(seconds=delay_seconds)}


class AdvancedWorkflowEngine:
    """Advanced workflow engine with dynamic templates and rule-based automation"""
    
    def __init__(self):
        self.condition_evaluator = WorkflowConditionEvaluator()
        self.action_executor = WorkflowActionExecutor()
        self.event_handlers = {}
        self.templates = {}
        
        # Register default event handlers
        self._register_default_event_handlers()
    
    def register_template(self, template: DynamicWorkflowTemplate):
        """Register a dynamic workflow template"""
        self.templates[template.template_id] = template
        logger.info(f"Registered workflow template: {template.name}")
    
    def get_template(self, template_id: str) -> Optional[DynamicWorkflowTemplate]:
        """Get a workflow template by ID"""
        return self.templates.get(template_id)
    
    def list_templates(self) -> List[DynamicWorkflowTemplate]:
        """List all registered templates"""
        return list(self.templates.values())
    
    def create_workflow_instance(
        self,
        template_id: str,
        context: Dict[str, Any],
        user: User,
        case: Optional[Case] = None
    ) -> WorkflowInstance:
        """Create a new workflow instance from a template"""
        template = self.get_template(template_id)
        if not template:
            raise ValueError(f"Template not found: {template_id}")
        
        # Check global conditions
        if not self.condition_evaluator.evaluate_conditions(template.global_conditions, context):
            raise ValidationError("Global workflow conditions not met")
        
        # Create workflow instance
        with transaction.atomic():
            # Get or create WorkflowTemplate model
            workflow_template, created = WorkflowTemplate.objects.get_or_create(
                name=template.name,
                defaults={
                    'description': template.description,
                    'category': template.category,
                    'steps': json.dumps([asdict(step) for step in template.steps]),
                    'created_by': user
                }
            )
            
            workflow_instance = WorkflowInstance.objects.create(
                template=workflow_template,
                case=case,
                status='active',
                context_data=context,
                created_by=user
            )
            
            # Create step instances
            for step in template.steps:
                step_instance = WorkflowStepInstance.objects.create(
                    workflow_instance=workflow_instance,
                    step_name=step.name,
                    step_type=step.step_type,
                    status='pending',
                    is_required=step.required,
                    step_order=len(template.steps),
                    configuration=asdict(step)
                )
                
                # Set deadline if specified
                if step.deadline_hours:
                    step_instance.due_date = timezone.now() + timedelta(hours=step.deadline_hours)
                    step_instance.save()
        
        # Execute global actions
        if template.global_actions:
            context['workflow_instance_id'] = workflow_instance.id
            self.action_executor.execute_actions(template.global_actions, context)
        
        # Trigger workflow started event
        self._trigger_event(WorkflowEventType.WORKFLOW_STARTED, workflow_instance, context)
        
        # Auto-start if configured
        if template.auto_start:
            self.start_workflow(workflow_instance.id, user)
        
        return workflow_instance
    
    def start_workflow(self, workflow_instance_id: int, user: User) -> bool:
        """Start workflow execution"""
        try:
            workflow_instance = WorkflowInstance.objects.get(id=workflow_instance_id)
            
            if workflow_instance.status != 'active':
                raise ValidationError("Workflow is not in active status")
            
            # Start first eligible steps
            self._process_next_steps(workflow_instance, user)
            
            return True
        except Exception as e:
            logger.error(f"Error starting workflow {workflow_instance_id}: {str(e)}")
            return False
    
    def complete_step(
        self,
        step_instance_id: int,
        user: User,
        completion_data: Dict[str, Any] = None
    ) -> bool:
        """Complete a workflow step"""
        try:
            step_instance = WorkflowStepInstance.objects.get(id=step_instance_id)
            workflow_instance = step_instance.workflow_instance
            
            if step_instance.status != 'in_progress':
                raise ValidationError("Step is not in progress")
            
            # Update step status
            step_instance.status = 'completed'
            step_instance.completed_by = user
            step_instance.completed_at = timezone.now()
            step_instance.completion_data = completion_data or {}
            step_instance.save()
            
            # Update context with completion data
            context = workflow_instance.context_data.copy()
            context.update(completion_data or {})
            workflow_instance.context_data = context
            workflow_instance.save()
            
            # Trigger step completed event
            self._trigger_event(WorkflowEventType.STEP_COMPLETED, workflow_instance, context, step_instance)
            
            # Execute step actions
            step_config = step_instance.configuration
            if step_config.get('actions'):
                actions = [WorkflowAction(**action) for action in step_config['actions']]
                self.action_executor.execute_actions(actions, context)
            
            # Process next steps
            self._process_next_steps(workflow_instance, user)
            
            return True
        except Exception as e:
            logger.error(f"Error completing step {step_instance_id}: {str(e)}")
            return False
    
    def _process_next_steps(self, workflow_instance: WorkflowInstance, user: User):
        """Process next eligible steps in the workflow"""
        pending_steps = workflow_instance.steps.filter(status='pending')
        context = workflow_instance.context_data
        
        for step_instance in pending_steps:
            step_config = step_instance.configuration
            
            # Check dependencies
            if step_config.get('dependencies'):
                dependencies_met = self._check_dependencies(
                    step_config['dependencies'], 
                    workflow_instance
                )
                if not dependencies_met:
                    continue
            
            # Check conditions
            if step_config.get('conditions'):
                conditions = [WorkflowCondition(**cond) for cond in step_config['conditions']]
                if not self.condition_evaluator.evaluate_conditions(conditions, context):
                    step_instance.status = 'skipped'
                    step_instance.save()
                    self._trigger_event(WorkflowEventType.STEP_SKIPPED, workflow_instance, context, step_instance)
                    continue
            
            # Start the step
            self._start_step(step_instance, user, context)
    
    def _start_step(self, step_instance: WorkflowStepInstance, user: User, context: Dict[str, Any]):
        """Start a workflow step"""
        step_instance.status = 'in_progress'
        step_instance.started_at = timezone.now()
        step_instance.save()
        
        step_config = step_instance.configuration
        
        # Trigger step started event
        self._trigger_event(WorkflowEventType.STEP_STARTED, step_instance.workflow_instance, context, step_instance)
        
        # Handle approval required steps
        if step_config.get('approval_required'):
            self._request_approval(step_instance, context)
        
        # Auto-complete if configured
        elif step_config.get('auto_complete'):
            self.complete_step(step_instance.id, user, {})
    
    def _check_dependencies(self, dependency_step_ids: List[str], workflow_instance: WorkflowInstance) -> bool:
        """Check if step dependencies are met"""
        for dep_step_id in dependency_step_ids:
            dep_step = workflow_instance.steps.filter(
                configuration__step_id=dep_step_id
            ).first()
            
            if not dep_step or dep_step.status != 'completed':
                return False
        
        return True
    
    def _request_approval(self, step_instance: WorkflowStepInstance, context: Dict[str, Any]):
        """Request approval for a step"""
        step_config = step_instance.configuration
        approvers = step_config.get('approvers', [])
        
        # Create approval tasks
        for approver_id in approvers:
            Task.objects.create(
                title=f"Approval Required: {step_instance.step_name}",
                description=f"Please review and approve workflow step: {step_instance.step_name}",
                assigned_to_id=approver_id,
                priority='high',
                due_date=step_instance.due_date,
                task_type='approval',
                workflow_step_instance=step_instance
            )
        
        # Trigger approval requested event
        self._trigger_event(
            WorkflowEventType.APPROVAL_REQUESTED, 
            step_instance.workflow_instance, 
            context, 
            step_instance
        )
    
    def approve_step(self, step_instance_id: int, user: User, approval_data: Dict[str, Any] = None) -> bool:
        """Approve a workflow step"""
        try:
            step_instance = WorkflowStepInstance.objects.get(id=step_instance_id)
            step_config = step_instance.configuration
            
            # Record approval
            approvals = step_instance.approval_data.get('approvals', [])
            approvals.append({
                'user_id': user.id,
                'user_name': user.get_full_name(),
                'approved_at': timezone.now().isoformat(),
                'approval_data': approval_data or {}
            })
            
            step_instance.approval_data = {'approvals': approvals}
            step_instance.save()
            
            # Check if threshold met
            threshold = step_config.get('approval_threshold', 1)
            if len(approvals) >= threshold:
                return self.complete_step(step_instance_id, user, approval_data)
            
            return True
        except Exception as e:
            logger.error(f"Error approving step {step_instance_id}: {str(e)}")
            return False
    
    def deny_step(self, step_instance_id: int, user: User, denial_reason: str) -> bool:
        """Deny a workflow step"""
        try:
            step_instance = WorkflowStepInstance.objects.get(id=step_instance_id)
            
            step_instance.status = 'failed'
            step_instance.completion_data = {
                'denied_by': user.id,
                'denial_reason': denial_reason,
                'denied_at': timezone.now().isoformat()
            }
            step_instance.save()
            
            # Trigger denial event
            self._trigger_event(
                WorkflowEventType.APPROVAL_DENIED, 
                step_instance.workflow_instance, 
                {}, 
                step_instance
            )
            
            return True
        except Exception as e:
            logger.error(f"Error denying step {step_instance_id}: {str(e)}")
            return False
    
    def cancel_workflow(self, workflow_instance_id: int, user: User, reason: str) -> bool:
        """Cancel a workflow instance"""
        try:
            workflow_instance = WorkflowInstance.objects.get(id=workflow_instance_id)
            
            workflow_instance.status = 'cancelled'
            workflow_instance.completed_at = timezone.now()
            workflow_instance.completion_data = {
                'cancelled_by': user.id,
                'cancellation_reason': reason
            }
            workflow_instance.save()
            
            # Cancel all pending/in-progress steps
            workflow_instance.steps.filter(
                status__in=['pending', 'in_progress']
            ).update(status='cancelled')
            
            # Trigger cancellation event
            self._trigger_event(WorkflowEventType.WORKFLOW_CANCELLED, workflow_instance, {})
            
            return True
        except Exception as e:
            logger.error(f"Error cancelling workflow {workflow_instance_id}: {str(e)}")
            return False
    
    def register_event_handler(self, event_type: WorkflowEventType, handler: Callable):
        """Register an event handler"""
        if event_type not in self.event_handlers:
            self.event_handlers[event_type] = []
        self.event_handlers[event_type].append(handler)
    
    def _trigger_event(
        self, 
        event_type: WorkflowEventType, 
        workflow_instance: WorkflowInstance,
        context: Dict[str, Any],
        step_instance: Optional[WorkflowStepInstance] = None
    ):
        """Trigger workflow event"""
        handlers = self.event_handlers.get(event_type, [])
        
        event_data = {
            'event_type': event_type.value,
            'workflow_instance': workflow_instance,
            'step_instance': step_instance,
            'context': context,
            'timestamp': timezone.now()
        }
        
        for handler in handlers:
            try:
                handler(event_data)
            except Exception as e:
                logger.error(f"Error in event handler for {event_type.value}: {str(e)}")
    
    def _register_default_event_handlers(self):
        """Register default event handlers"""
        self.register_event_handler(WorkflowEventType.WORKFLOW_STARTED, self._handle_workflow_started)
        self.register_event_handler(WorkflowEventType.WORKFLOW_COMPLETED, self._handle_workflow_completed)
        self.register_event_handler(WorkflowEventType.DEADLINE_APPROACHING, self._handle_deadline_approaching)
        self.register_event_handler(WorkflowEventType.DEADLINE_EXCEEDED, self._handle_deadline_exceeded)
    
    def _handle_workflow_started(self, event_data: Dict[str, Any]):
        """Handle workflow started event"""
        workflow_instance = event_data['workflow_instance']
        logger.info(f"Workflow started: {workflow_instance.template.name} (ID: {workflow_instance.id})")
    
    def _handle_workflow_completed(self, event_data: Dict[str, Any]):
        """Handle workflow completed event"""
        workflow_instance = event_data['workflow_instance']
        logger.info(f"Workflow completed: {workflow_instance.template.name} (ID: {workflow_instance.id})")
    
    def _handle_deadline_approaching(self, event_data: Dict[str, Any]):
        """Handle deadline approaching event"""
        step_instance = event_data['step_instance']
        # Send notification to assigned users
        notification_service = NotificationService()
        notification_service.send_notification(
            notification_type='deadline_warning',
            title='Workflow Deadline Approaching',
            message=f'Step "{step_instance.step_name}" deadline is approaching',
            data={'step_instance_id': step_instance.id}
        )
    
    def _handle_deadline_exceeded(self, event_data: Dict[str, Any]):
        """Handle deadline exceeded event"""
        step_instance = event_data['step_instance']
        # Create alert for deadline exceeded
        Alert.objects.create(
            title='Workflow Deadline Exceeded',
            message=f'Step "{step_instance.step_name}" has exceeded its deadline',
            alert_type='error',
            workflow_instance=step_instance.workflow_instance
        )


# Global workflow engine instance
workflow_engine = AdvancedWorkflowEngine()
