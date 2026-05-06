from django.utils import timezone
from django.db.models import Q
from datetime import datetime, timedelta

def trigger_automation_rules(trigger_type, context_data):
    """
    Trigger automation rules based on the trigger type and context
    """
    from .models import AutomationRule, AutomationExecution
    
    # Get active automation rules for this trigger type
    rules = AutomationRule.objects.filter(
        trigger_type=trigger_type,
        is_active=True
    )
    
    executions = []
    
    for rule in rules:
        # Check if rule conditions are met
        if evaluate_rule_conditions(rule, context_data):
            # Execute the rule
            execution = AutomationExecution.objects.create(
                rule=rule,
                trigger_type=trigger_type,
                context_data=context_data,
                status='executing'
            )
            
            try:
                # Execute the rule action
                result = execute_rule_action(rule, context_data)
                
                execution.status = 'completed' if result['success'] else 'failed'
                execution.result_data = result
                execution.completed_at = timezone.now()
                execution.save()
                
                executions.append(execution)
                
            except Exception as e:
                execution.status = 'failed'
                execution.result_data = {'error': str(e)}
                execution.completed_at = timezone.now()
                execution.save()
                
                executions.append(execution)
    
    return executions

def evaluate_rule_conditions(rule, context_data):
    """
    Evaluate if automation rule conditions are met
    """
    conditions = rule.conditions
    
    if not conditions:
        return True
    
    # Simple condition evaluation (can be extended for complex logic)
    for condition in conditions:
        field = condition.get('field')
        operator = condition.get('operator')
        value = condition.get('value')
        
        if field not in context_data:
            return False
        
        context_value = context_data[field]
        
        if operator == 'equals':
            if context_value != value:
                return False
        elif operator == 'not_equals':
            if context_value == value:
                return False
        elif operator == 'contains':
            if value not in str(context_value):
                return False
        elif operator == 'greater_than':
            if not (isinstance(context_value, (int, float)) and context_value > value):
                return False
        elif operator == 'less_than':
            if not (isinstance(context_value, (int, float)) and context_value < value):
                return False
    
    return True

def execute_rule_action(rule, context_data):
    """
    Execute the action defined in the automation rule
    """
    action_type = rule.action_type
    action_data = rule.action_data
    
    if action_type == 'assign_judge':
        return assign_judge_automatically(context_data)
    elif action_type == 'create_task':
        return create_automated_task(action_data, context_data)
    elif action_type == 'send_notification':
        return send_automated_notification(action_data, context_data)
    elif action_type == 'update_status':
        return update_case_status(action_data, context_data)
    else:
        return {'success': False, 'error': f'Unknown action type: {action_type}'}

def assign_judge_automatically(context_data):
    """
    Automatically assign a judge to a case based on availability and workload
    """
    from accounts.models import User
    from cases.models import Case
    
    case_id = context_data.get('case_id')
    if not case_id:
        return {'success': False, 'error': 'Case ID not provided'}
    
    try:
        case = Case.objects.get(id=case_id)
        
        # Find available judges
        available_judges = User.objects.filter(
            user_type='judge',
            is_active=True,
            courts=case.court
        )
        
        if not available_judges.exists():
            return {'success': False, 'error': 'No available judges found'}
        
        # Find judge with lowest workload
        judge_workloads = []
        for judge in available_judges:
            active_cases = Case.objects.filter(
                assigned_judge=judge,
                status__in=['active', 'pending']
            ).count()
            judge_workloads.append((judge, active_cases))
        
        # Sort by workload and assign the judge with lowest workload
        judge_workloads.sort(key=lambda x: x[1])
        selected_judge = judge_workloads[0][0]
        
        case.assigned_judge = selected_judge
        case.save()
        
        return {
            'success': True,
            'assigned_judge': selected_judge.id,
            'judge_name': selected_judge.get_full_name()
        }
        
    except Case.DoesNotExist:
        return {'success': False, 'error': 'Case not found'}

def create_automated_task(action_data, context_data):
    """
    Create an automated task based on the action data
    """
    from .models import Task
    
    try:
        task = Task.objects.create(
            title=action_data.get('title', 'Automated Task'),
            description=action_data.get('description', ''),
            task_type=action_data.get('task_type', 'general'),
            priority=action_data.get('priority', 'medium'),
            due_date=timezone.now() + timedelta(days=action_data.get('due_days', 7)),
            assigned_to_id=action_data.get('assigned_to'),
            case_id=context_data.get('case_id'),
            created_by_id=context_data.get('created_by')
        )
        
        return {
            'success': True,
            'task_id': task.id,
            'task_title': task.title
        }
        
    except Exception as e:
        return {'success': False, 'error': str(e)}

def send_automated_notification(action_data, context_data):
    """
    Send automated notification based on the action data
    """
    from notifications.services import NotificationService
    from notifications.models import NotificationTemplate
    
    try:
        notification_service = NotificationService()
        
        template = NotificationTemplate.objects.filter(
            notification_type=action_data.get('notification_type'),
            is_active=True
        ).first()
        
        if not template:
            return {'success': False, 'error': 'Notification template not found'}
        
        recipient_id = action_data.get('recipient_id')
        if not recipient_id:
            return {'success': False, 'error': 'Recipient not specified'}
        
        notification_service.create_notification(
            template=template,
            recipient_id=recipient_id,
            context=context_data,
            content_object_id=context_data.get('case_id')
        )
        
        return {
            'success': True,
            'notification_sent': True
        }
        
    except Exception as e:
        return {'success': False, 'error': str(e)}

def update_case_status(action_data, context_data):
    """
    Update case status based on the action data
    """
    from cases.models import Case
    
    try:
        case_id = context_data.get('case_id')
        new_status = action_data.get('new_status')
        
        if not case_id or not new_status:
            return {'success': False, 'error': 'Case ID or new status not provided'}
        
        case = Case.objects.get(id=case_id)
        case.status = new_status
        case.save()
        
        return {
            'success': True,
            'case_id': case.id,
            'new_status': new_status
        }
        
    except Case.DoesNotExist:
        return {'success': False, 'error': 'Case not found'}
    except Exception as e:
        return {'success': False, 'error': str(e)}





