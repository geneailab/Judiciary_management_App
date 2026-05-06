"""
Rule-Based Automation Engine for Workflow Management

This module provides advanced rule-based automation capabilities including:
- Dynamic rule creation and evaluation
- Event-driven rule execution
- Complex condition evaluation
- Action orchestration
- Rule scheduling and triggers
- Performance monitoring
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
from django.db.models import Q

from .models import AutomationRule, Task, Alert
from .workflow_engine import (
    WorkflowCondition, WorkflowAction, WorkflowConditionEvaluator,
    WorkflowActionExecutor, ConditionOperator
)
from cases.models import Case
from scheduling.models import Hearing

User = get_user_model()
logger = logging.getLogger(__name__)


class RuleEventType(Enum):
    """Types of events that can trigger rules"""
    CASE_CREATED = "case_created"
    CASE_UPDATED = "case_updated"
    CASE_STATUS_CHANGED = "case_status_changed"
    HEARING_SCHEDULED = "hearing_scheduled"
    HEARING_COMPLETED = "hearing_completed"
    DOCUMENT_UPLOADED = "document_uploaded"
    WORKFLOW_STARTED = "workflow_started"
    WORKFLOW_COMPLETED = "workflow_completed"
    DEADLINE_APPROACHING = "deadline_approaching"
    PAYMENT_RECEIVED = "payment_received"
    USER_LOGIN = "user_login"
    SCHEDULED_TIME = "scheduled_time"
    CUSTOM_EVENT = "custom_event"


class RuleTriggerType(Enum):
    """Types of rule triggers"""
    EVENT_BASED = "event_based"
    SCHEDULED = "scheduled"
    CONDITION_BASED = "condition_based"
    MANUAL = "manual"


class RuleExecutionMode(Enum):
    """Rule execution modes"""
    IMMEDIATE = "immediate"
    QUEUED = "queued"
    DELAYED = "delayed"
    BATCH = "batch"


@dataclass
class RuleTrigger:
    """Represents a rule trigger configuration"""
    trigger_type: RuleTriggerType
    event_types: List[RuleEventType] = None
    schedule_expression: Optional[str] = None  # Cron expression
    conditions: List[WorkflowCondition] = None
    delay_seconds: Optional[int] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.event_types is None:
            self.event_types = []
        if self.conditions is None:
            self.conditions = []
        if self.metadata is None:
            self.metadata = {}


@dataclass
class RuleAction:
    """Enhanced rule action with additional automation features"""
    action_type: str
    parameters: Dict[str, Any]
    execution_mode: RuleExecutionMode = RuleExecutionMode.IMMEDIATE
    delay_seconds: Optional[int] = None
    retry_count: int = 0
    retry_delay: int = 300
    depends_on: List[str] = None  # Action IDs this action depends on
    parallel_execution: bool = True
    timeout_seconds: int = 300
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.depends_on is None:
            self.depends_on = []
        if self.metadata is None:
            self.metadata = {}


@dataclass
class AutomationRuleDefinition:
    """Represents a complete automation rule definition"""
    rule_id: str
    name: str
    description: str
    category: str
    priority: int = 1
    is_enabled: bool = True
    triggers: List[RuleTrigger] = None
    conditions: List[WorkflowCondition] = None
    actions: List[RuleAction] = None
    execution_limit: Optional[int] = None  # Max executions per time period
    execution_window_hours: int = 24
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.triggers is None:
            self.triggers = []
        if self.conditions is None:
            self.conditions = []
        if self.actions is None:
            self.actions = []
        if self.metadata is None:
            self.metadata = {}


class RuleExecutionTracker:
    """Tracks rule execution history and performance"""
    
    def __init__(self):
        self.execution_history = {}
        self.performance_metrics = {}
    
    def record_execution(
        self,
        rule_id: str,
        event_data: Dict[str, Any],
        execution_result: Dict[str, Any],
        execution_time_ms: int
    ):
        """Record rule execution"""
        if rule_id not in self.execution_history:
            self.execution_history[rule_id] = []
        
        execution_record = {
            'timestamp': timezone.now(),
            'event_data': event_data,
            'result': execution_result,
            'execution_time_ms': execution_time_ms,
            'success': execution_result.get('success', False)
        }
        
        self.execution_history[rule_id].append(execution_record)
        
        # Keep only last 100 executions per rule
        if len(self.execution_history[rule_id]) > 100:
            self.execution_history[rule_id] = self.execution_history[rule_id][-100:]
        
        # Update performance metrics
        self._update_performance_metrics(rule_id, execution_record)
    
    def _update_performance_metrics(self, rule_id: str, execution_record: Dict[str, Any]):
        """Update performance metrics for a rule"""
        if rule_id not in self.performance_metrics:
            self.performance_metrics[rule_id] = {
                'total_executions': 0,
                'successful_executions': 0,
                'failed_executions': 0,
                'average_execution_time_ms': 0,
                'last_execution': None,
                'last_success': None,
                'last_failure': None
            }
        
        metrics = self.performance_metrics[rule_id]
        metrics['total_executions'] += 1
        metrics['last_execution'] = execution_record['timestamp']
        
        if execution_record['success']:
            metrics['successful_executions'] += 1
            metrics['last_success'] = execution_record['timestamp']
        else:
            metrics['failed_executions'] += 1
            metrics['last_failure'] = execution_record['timestamp']
        
        # Update average execution time
        current_avg = metrics['average_execution_time_ms']
        new_time = execution_record['execution_time_ms']
        total_execs = metrics['total_executions']
        
        metrics['average_execution_time_ms'] = (
            (current_avg * (total_execs - 1) + new_time) / total_execs
        )
    
    def get_rule_metrics(self, rule_id: str) -> Dict[str, Any]:
        """Get performance metrics for a rule"""
        return self.performance_metrics.get(rule_id, {})
    
    def get_recent_executions(self, rule_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent executions for a rule"""
        history = self.execution_history.get(rule_id, [])
        return history[-limit:] if history else []


class AdvancedRuleEngine:
    """Advanced rule-based automation engine"""
    
    def __init__(self):
        self.rules = {}
        self.condition_evaluator = WorkflowConditionEvaluator()
        self.action_executor = WorkflowActionExecutor()
        self.execution_tracker = RuleExecutionTracker()
        self.event_listeners = {}
        
        # Enhanced action handlers
        self._register_enhanced_action_handlers()
    
    def register_rule(self, rule: AutomationRuleDefinition) -> bool:
        """Register an automation rule"""
        try:
            # Validate rule
            self._validate_rule(rule)
            
            # Store rule
            self.rules[rule.rule_id] = rule
            
            # Register event listeners for event-based triggers
            for trigger in rule.triggers:
                if trigger.trigger_type == RuleTriggerType.EVENT_BASED:
                    for event_type in trigger.event_types:
                        if event_type not in self.event_listeners:
                            self.event_listeners[event_type] = []
                        self.event_listeners[event_type].append(rule.rule_id)
            
            # Create or update database record
            self._save_rule_to_db(rule)
            
            logger.info(f"Registered automation rule: {rule.name} (ID: {rule.rule_id})")
            return True
            
        except Exception as e:
            logger.error(f"Error registering rule {rule.rule_id}: {str(e)}")
            return False
    
    def unregister_rule(self, rule_id: str) -> bool:
        """Unregister an automation rule"""
        try:
            if rule_id in self.rules:
                rule = self.rules[rule_id]
                
                # Remove event listeners
                for trigger in rule.triggers:
                    if trigger.trigger_type == RuleTriggerType.EVENT_BASED:
                        for event_type in trigger.event_types:
                            if event_type in self.event_listeners:
                                self.event_listeners[event_type] = [
                                    rid for rid in self.event_listeners[event_type] 
                                    if rid != rule_id
                                ]
                
                # Remove from memory
                del self.rules[rule_id]
                
                # Update database
                AutomationRule.objects.filter(rule_id=rule_id).update(is_enabled=False)
                
                logger.info(f"Unregistered automation rule: {rule_id}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error unregistering rule {rule_id}: {str(e)}")
            return False
    
    def trigger_event(self, event_type: RuleEventType, event_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Trigger an event and execute matching rules"""
        results = []
        
        try:
            # Get rules listening for this event
            listening_rule_ids = self.event_listeners.get(event_type, [])
            
            for rule_id in listening_rule_ids:
                rule = self.rules.get(rule_id)
                if not rule or not rule.is_enabled:
                    continue
                
                # Check if rule is valid (time-based)
                if not self._is_rule_valid(rule):
                    continue
                
                # Check execution limits
                if not self._check_execution_limits(rule):
                    continue
                
                # Execute rule
                result = self._execute_rule(rule, event_type, event_data)
                results.append({
                    'rule_id': rule_id,
                    'rule_name': rule.name,
                    'result': result
                })
            
            return results
            
        except Exception as e:
            logger.error(f"Error triggering event {event_type.value}: {str(e)}")
            return []
    
    def execute_rule_manually(self, rule_id: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Manually execute a rule"""
        try:
            rule = self.rules.get(rule_id)
            if not rule:
                return {'success': False, 'error': 'Rule not found'}
            
            if not rule.is_enabled:
                return {'success': False, 'error': 'Rule is disabled'}
            
            # Check if manual execution is allowed
            manual_triggers = [t for t in rule.triggers if t.trigger_type == RuleTriggerType.MANUAL]
            if not manual_triggers:
                return {'success': False, 'error': 'Rule does not support manual execution'}
            
            # Execute rule
            return self._execute_rule(rule, RuleEventType.CUSTOM_EVENT, context or {})
            
        except Exception as e:
            logger.error(f"Error executing rule manually {rule_id}: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def evaluate_scheduled_rules(self) -> List[Dict[str, Any]]:
        """Evaluate and execute scheduled rules"""
        results = []
        current_time = timezone.now()
        
        for rule_id, rule in self.rules.items():
            if not rule.is_enabled:
                continue
            
            # Check for scheduled triggers
            for trigger in rule.triggers:
                if trigger.trigger_type == RuleTriggerType.SCHEDULED:
                    if self._should_execute_scheduled_rule(rule, trigger, current_time):
                        result = self._execute_rule(rule, RuleEventType.SCHEDULED_TIME, {
                            'scheduled_time': current_time,
                            'trigger': trigger
                        })
                        results.append({
                            'rule_id': rule_id,
                            'rule_name': rule.name,
                            'result': result
                        })
        
        return results
    
    def get_rule_status(self, rule_id: str) -> Dict[str, Any]:
        """Get comprehensive status information for a rule"""
        rule = self.rules.get(rule_id)
        if not rule:
            return {'error': 'Rule not found'}
        
        metrics = self.execution_tracker.get_rule_metrics(rule_id)
        recent_executions = self.execution_tracker.get_recent_executions(rule_id, 5)
        
        return {
            'rule': {
                'id': rule.rule_id,
                'name': rule.name,
                'description': rule.description,
                'category': rule.category,
                'priority': rule.priority,
                'is_enabled': rule.is_enabled,
                'triggers': len(rule.triggers),
                'conditions': len(rule.conditions),
                'actions': len(rule.actions)
            },
            'metrics': metrics,
            'recent_executions': recent_executions,
            'is_valid': self._is_rule_valid(rule),
            'next_scheduled_execution': self._get_next_scheduled_execution(rule)
        }
    
    def _execute_rule(
        self,
        rule: AutomationRuleDefinition,
        event_type: RuleEventType,
        event_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a single rule"""
        start_time = timezone.now()
        
        try:
            # Prepare context
            context = {
                'event_type': event_type.value,
                'event_data': event_data,
                'rule_id': rule.rule_id,
                'execution_time': start_time
            }
            context.update(event_data)
            
            # Evaluate conditions
            if rule.conditions:
                if not self.condition_evaluator.evaluate_conditions(rule.conditions, context):
                    return {
                        'success': True,
                        'message': 'Rule conditions not met',
                        'actions_executed': 0
                    }
            
            # Execute actions
            action_results = []
            actions_executed = 0
            
            # Sort actions by dependencies and priority
            sorted_actions = self._sort_actions_by_dependencies(rule.actions)
            
            for action in sorted_actions:
                action_result = self._execute_rule_action(action, context)
                action_results.append(action_result)
                
                if action_result['success']:
                    actions_executed += 1
                else:
                    # Stop execution if action failed and no retry
                    if action.retry_count == 0:
                        break
            
            execution_time_ms = int((timezone.now() - start_time).total_seconds() * 1000)
            
            result = {
                'success': True,
                'actions_executed': actions_executed,
                'action_results': action_results,
                'execution_time_ms': execution_time_ms
            }
            
            # Record execution
            self.execution_tracker.record_execution(
                rule.rule_id, event_data, result, execution_time_ms
            )
            
            return result
            
        except Exception as e:
            execution_time_ms = int((timezone.now() - start_time).total_seconds() * 1000)
            
            result = {
                'success': False,
                'error': str(e),
                'execution_time_ms': execution_time_ms
            }
            
            # Record failed execution
            self.execution_tracker.record_execution(
                rule.rule_id, event_data, result, execution_time_ms
            )
            
            logger.error(f"Error executing rule {rule.rule_id}: {str(e)}")
            return result
    
    def _execute_rule_action(self, action: RuleAction, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single rule action"""
        try:
            # Convert to WorkflowAction for execution
            workflow_action = WorkflowAction(
                action_type=action.action_type,
                parameters=action.parameters,
                delay_seconds=action.delay_seconds,
                retry_count=action.retry_count,
                retry_delay=action.retry_delay
            )
            
            # Execute action based on mode
            if action.execution_mode == RuleExecutionMode.DELAYED and action.delay_seconds:
                # Schedule for later execution
                return self._schedule_delayed_action(action, context)
            elif action.execution_mode == RuleExecutionMode.QUEUED:
                # Add to execution queue
                return self._queue_action(action, context)
            else:
                # Execute immediately
                return self.action_executor.execute_action(workflow_action, context)
                
        except Exception as e:
            logger.error(f"Error executing action {action.action_type}: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def _schedule_delayed_action(self, action: RuleAction, context: Dict[str, Any]) -> Dict[str, Any]:
        """Schedule an action for delayed execution"""
        # This would integrate with a task queue like Celery
        execution_time = timezone.now() + timedelta(seconds=action.delay_seconds)
        
        # Create a task for delayed execution
        Task.objects.create(
            title=f"Delayed Rule Action: {action.action_type}",
            description=f"Execute rule action {action.action_type} at {execution_time}",
            task_type='rule_action',
            priority='medium',
            due_date=execution_time,
            context_data={
                'action': asdict(action),
                'context': context
            }
        )
        
        return {
            'success': True,
            'message': f'Action scheduled for execution at {execution_time}',
            'scheduled_time': execution_time
        }
    
    def _queue_action(self, action: RuleAction, context: Dict[str, Any]) -> Dict[str, Any]:
        """Queue an action for batch execution"""
        # This would add the action to a processing queue
        Task.objects.create(
            title=f"Queued Rule Action: {action.action_type}",
            description=f"Queued rule action {action.action_type}",
            task_type='rule_action_queued',
            priority='low',
            context_data={
                'action': asdict(action),
                'context': context
            }
        )
        
        return {
            'success': True,
            'message': 'Action queued for batch execution'
        }
    
    def _sort_actions_by_dependencies(self, actions: List[RuleAction]) -> List[RuleAction]:
        """Sort actions by their dependencies"""
        # Simple topological sort for action dependencies
        sorted_actions = []
        remaining_actions = actions.copy()
        
        while remaining_actions:
            # Find actions with no unresolved dependencies
            ready_actions = []
            for action in remaining_actions:
                dependencies_met = all(
                    any(sa.metadata.get('action_id') == dep for sa in sorted_actions)
                    for dep in action.depends_on
                ) if action.depends_on else True
                
                if dependencies_met:
                    ready_actions.append(action)
            
            if not ready_actions:
                # Circular dependency or missing dependency
                logger.warning("Circular or missing dependency detected in rule actions")
                sorted_actions.extend(remaining_actions)
                break
            
            # Add ready actions to sorted list
            sorted_actions.extend(ready_actions)
            
            # Remove from remaining
            for action in ready_actions:
                remaining_actions.remove(action)
        
        return sorted_actions
    
    def _validate_rule(self, rule: AutomationRuleDefinition):
        """Validate a rule definition"""
        if not rule.rule_id:
            raise ValidationError("Rule ID is required")
        
        if not rule.name:
            raise ValidationError("Rule name is required")
        
        if not rule.triggers:
            raise ValidationError("At least one trigger is required")
        
        if not rule.actions:
            raise ValidationError("At least one action is required")
        
        # Validate triggers
        for trigger in rule.triggers:
            if trigger.trigger_type == RuleTriggerType.EVENT_BASED and not trigger.event_types:
                raise ValidationError("Event-based triggers must specify event types")
            
            if trigger.trigger_type == RuleTriggerType.SCHEDULED and not trigger.schedule_expression:
                raise ValidationError("Scheduled triggers must specify schedule expression")
    
    def _is_rule_valid(self, rule: AutomationRuleDefinition) -> bool:
        """Check if rule is valid for execution (time-based)"""
        current_time = timezone.now()
        
        if rule.valid_from and current_time < rule.valid_from:
            return False
        
        if rule.valid_until and current_time > rule.valid_until:
            return False
        
        return True
    
    def _check_execution_limits(self, rule: AutomationRuleDefinition) -> bool:
        """Check if rule execution limits are exceeded"""
        if not rule.execution_limit:
            return True
        
        # Count recent executions
        recent_executions = self.execution_tracker.get_recent_executions(rule.rule_id, 1000)
        window_start = timezone.now() - timedelta(hours=rule.execution_window_hours)
        
        recent_count = sum(
            1 for exec_record in recent_executions
            if exec_record['timestamp'] > window_start
        )
        
        return recent_count < rule.execution_limit
    
    def _should_execute_scheduled_rule(
        self,
        rule: AutomationRuleDefinition,
        trigger: RuleTrigger,
        current_time: datetime
    ) -> bool:
        """Check if a scheduled rule should be executed"""
        # This would implement cron expression evaluation
        # For now, return False as a placeholder
        return False
    
    def _get_next_scheduled_execution(self, rule: AutomationRuleDefinition) -> Optional[datetime]:
        """Get the next scheduled execution time for a rule"""
        # This would calculate the next execution time based on cron expressions
        # For now, return None as a placeholder
        return None
    
    def _save_rule_to_db(self, rule: AutomationRuleDefinition):
        """Save rule to database"""
        AutomationRule.objects.update_or_create(
            rule_id=rule.rule_id,
            defaults={
                'name': rule.name,
                'description': rule.description,
                'category': rule.category,
                'priority': rule.priority,
                'is_enabled': rule.is_enabled,
                'configuration': asdict(rule)
            }
        )
    
    def _register_enhanced_action_handlers(self):
        """Register enhanced action handlers"""
        # Add to existing action handlers
        enhanced_handlers = {
            'conditional_execution': self._conditional_execution_action,
            'batch_operation': self._batch_operation_action,
            'data_transformation': self._data_transformation_action,
            'external_api_call': self._external_api_call_action,
            'rule_chain': self._rule_chain_action,
        }
        
        self.action_executor.action_handlers.update(enhanced_handlers)
    
    def _conditional_execution_action(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute actions conditionally"""
        condition = WorkflowCondition(**parameters['condition'])
        
        if self.condition_evaluator.evaluate_condition(condition, context):
            # Execute true actions
            true_actions = parameters.get('true_actions', [])
            results = []
            for action_data in true_actions:
                action = WorkflowAction(**action_data)
                result = self.action_executor.execute_action(action, context)
                results.append(result)
            return {'branch': 'true', 'results': results}
        else:
            # Execute false actions
            false_actions = parameters.get('false_actions', [])
            results = []
            for action_data in false_actions:
                action = WorkflowAction(**action_data)
                result = self.action_executor.execute_action(action, context)
                results.append(result)
            return {'branch': 'false', 'results': results}
    
    def _batch_operation_action(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute batch operations on multiple objects"""
        operation_type = parameters.get('operation_type')
        target_model = parameters.get('target_model')
        filters = parameters.get('filters', {})
        batch_size = parameters.get('batch_size', 100)
        
        # This would implement batch operations
        return {
            'operation_type': operation_type,
            'target_model': target_model,
            'processed_count': 0,
            'batch_size': batch_size
        }
    
    def _data_transformation_action(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Transform data using specified rules"""
        transformation_rules = parameters.get('transformation_rules', [])
        source_data = context.get('data', {})
        
        transformed_data = source_data.copy()
        
        for rule in transformation_rules:
            field = rule.get('field')
            operation = rule.get('operation')
            value = rule.get('value')
            
            if operation == 'set':
                transformed_data[field] = value
            elif operation == 'append':
                if field in transformed_data:
                    transformed_data[field] += value
            elif operation == 'multiply':
                if field in transformed_data:
                    transformed_data[field] *= value
        
        return {'transformed_data': transformed_data}
    
    def _external_api_call_action(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Make external API calls"""
        import requests
        
        url = parameters.get('url')
        method = parameters.get('method', 'GET')
        headers = parameters.get('headers', {})
        payload = parameters.get('payload', {})
        timeout = parameters.get('timeout', 30)
        
        try:
            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                json=payload,
                timeout=timeout
            )
            
            return {
                'status_code': response.status_code,
                'response_data': response.json() if response.headers.get('content-type', '').startswith('application/json') else response.text,
                'success': response.status_code < 400
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def _rule_chain_action(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Chain execution of other rules"""
        rule_ids = parameters.get('rule_ids', [])
        chain_context = parameters.get('chain_context', {})
        
        results = []
        
        # Update context with chain context
        updated_context = context.copy()
        updated_context.update(chain_context)
        
        for rule_id in rule_ids:
            result = self.execute_rule_manually(rule_id, updated_context)
            results.append({
                'rule_id': rule_id,
                'result': result
            })
            
            # Stop chain if rule failed and stop_on_failure is True
            if not result.get('success') and parameters.get('stop_on_failure', False):
                break
        
        return {
            'chained_rules': len(rule_ids),
            'results': results
        }


# Global rule engine instance
rule_engine = AdvancedRuleEngine()
