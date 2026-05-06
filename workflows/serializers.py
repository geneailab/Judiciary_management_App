from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import (
    WorkflowTemplate, WorkflowStep, WorkflowInstance, WorkflowStepInstance,
    AutomationRule, AutomationExecution, Task, Alert
)

User = get_user_model()

class WorkflowStepSerializer(serializers.ModelSerializer):
    assigned_user_name = serializers.CharField(source='assigned_user.get_full_name', read_only=True)
    
    class Meta:
        model = WorkflowStep
        fields = [
            'id', 'name', 'step_type', 'action_type', 'order', 'depends_on',
            'description', 'instructions', 'configuration', 'assigned_role',
            'assigned_user', 'assigned_user_name', 'auto_assign',
            'estimated_duration_hours', 'max_duration_hours', 'reminder_hours',
            'start_condition', 'completion_condition', 'is_required',
            'can_skip', 'is_parallel', 'created_at', 'updated_at'
        ]

class WorkflowTemplateSerializer(serializers.ModelSerializer):
    steps = WorkflowStepSerializer(many=True, read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    class Meta:
        model = WorkflowTemplate
        fields = [
            'id', 'name', 'workflow_type', 'description', 'version',
            'court_types', 'case_types', 'is_active', 'is_default',
            'auto_start', 'estimated_duration_days', 'max_duration_days',
            'created_by', 'created_by_name', 'created_at', 'updated_at', 'steps'
        ]
        read_only_fields = ['created_by', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)

class WorkflowStepInstanceSerializer(serializers.ModelSerializer):
    step_name = serializers.CharField(source='step_template.name', read_only=True)
    step_type = serializers.CharField(source='step_template.step_type', read_only=True)
    assigned_to_name = serializers.CharField(source='assigned_to.get_full_name', read_only=True)
    
    class Meta:
        model = WorkflowStepInstance
        fields = [
            'id', 'step_template', 'step_name', 'step_type', 'status',
            'assigned_to', 'assigned_to_name', 'started_at', 'completed_at',
            'due_date', 'result_data', 'notes', 'error_message',
            'reminder_sent', 'overdue_notification_sent', 'created_at', 'updated_at'
        ]

class WorkflowInstanceSerializer(serializers.ModelSerializer):
    template_name = serializers.CharField(source='template.name', read_only=True)
    case_number = serializers.CharField(source='case.case_number', read_only=True)
    efiling_number = serializers.CharField(source='efiling.filing_number', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    current_step_name = serializers.CharField(source='current_step.step_template.name', read_only=True)
    
    step_instances = WorkflowStepInstanceSerializer(many=True, read_only=True)
    
    class Meta:
        model = WorkflowInstance
        fields = [
            'id', 'instance_id', 'template', 'template_name', 'case', 'case_number',
            'efiling', 'efiling_number', 'hearing', 'status', 'current_step',
            'current_step_name', 'progress_percentage', 'started_at', 'completed_at',
            'due_date', 'context_data', 'created_by', 'created_by_name',
            'created_at', 'updated_at', 'step_instances'
        ]
        read_only_fields = ['instance_id', 'created_by', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)

class AutomationRuleSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    
    class Meta:
        model = AutomationRule
        fields = [
            'id', 'name', 'description', 'trigger_type', 'trigger_conditions',
            'action_type', 'action_configuration', 'court_types', 'case_types',
            'is_active', 'priority', 'delay_minutes', 'execution_count',
            'last_executed', 'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
        read_only_fields = ['execution_count', 'last_executed', 'created_by', 'created_at', 'updated_at']
    
    def create(self, validated_data):
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)

class AutomationExecutionSerializer(serializers.ModelSerializer):
    rule_name = serializers.CharField(source='rule.name', read_only=True)
    
    class Meta:
        model = AutomationExecution
        fields = [
            'id', 'rule', 'rule_name', 'execution_id', 'trigger_data',
            'context_object_type', 'context_object_id', 'status',
            'started_at', 'completed_at', 'result_data', 'error_message', 'created_at'
        ]

class TaskSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(source='assigned_to.get_full_name', read_only=True)
    assigned_by_name = serializers.CharField(source='assigned_by.get_full_name', read_only=True)
    case_number = serializers.CharField(source='case.case_number', read_only=True)
    efiling_number = serializers.CharField(source='efiling.filing_number', read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = Task
        fields = [
            'id', 'title', 'description', 'task_type', 'priority',
            'assigned_to', 'assigned_to_name', 'assigned_by', 'assigned_by_name',
            'case', 'case_number', 'efiling', 'efiling_number', 'hearing',
            'workflow_step', 'status', 'due_date', 'started_at', 'completed_at',
            'reminder_sent', 'escalation_sent', 'escalation_level',
            'completion_notes', 'result_data', 'is_overdue',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['assigned_by', 'created_at', 'updated_at', 'is_overdue']
    
    def create(self, validated_data):
        validated_data['assigned_by'] = self.context['request'].user
        return super().create(validated_data)

class AlertSerializer(serializers.ModelSerializer):
    recipient_name = serializers.CharField(source='recipient.get_full_name', read_only=True)
    case_number = serializers.CharField(source='case.case_number', read_only=True)
    task_title = serializers.CharField(source='task.title', read_only=True)
    
    class Meta:
        model = Alert
        fields = [
            'id', 'title', 'message', 'alert_type', 'severity',
            'recipient', 'recipient_name', 'case', 'case_number',
            'task', 'task_title', 'workflow_instance', 'is_read',
            'is_dismissed', 'read_at', 'metadata', 'created_at'
        ]
        read_only_fields = ['created_at']

class TaskCreateSerializer(serializers.ModelSerializer):
    """Simplified serializer for creating tasks"""
    class Meta:
        model = Task
        fields = [
            'title', 'description', 'task_type', 'priority', 'assigned_to',
            'case', 'efiling', 'hearing', 'due_date'
        ]
    
    def create(self, validated_data):
        validated_data['assigned_by'] = self.context['request'].user
        return super().create(validated_data)


# Advanced Workflow Serializers for Phase 3.2

class DynamicWorkflowTemplateSerializer(serializers.Serializer):
    """Serializer for dynamic workflow templates"""
    template_id = serializers.CharField(max_length=100)
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True)
    category = serializers.CharField(max_length=100, default='general')
    version = serializers.CharField(max_length=20, default='1.0')
    auto_start = serializers.BooleanField(default=False)
    priority = serializers.IntegerField(default=1)
    max_duration_hours = serializers.IntegerField(required=False, allow_null=True)
    steps = serializers.ListField(child=serializers.DictField(), required=False)
    global_conditions = serializers.ListField(child=serializers.DictField(), required=False)
    global_actions = serializers.ListField(child=serializers.DictField(), required=False)
    metadata = serializers.DictField(required=False)


class WorkflowConditionSerializer(serializers.Serializer):
    """Serializer for workflow conditions"""
    field = serializers.CharField(max_length=200)
    operator = serializers.ChoiceField(choices=[
        ('eq', 'Equals'),
        ('ne', 'Not Equals'),
        ('gt', 'Greater Than'),
        ('lt', 'Less Than'),
        ('gte', 'Greater Equal'),
        ('lte', 'Less Equal'),
        ('contains', 'Contains'),
        ('not_contains', 'Not Contains'),
        ('in', 'In'),
        ('not_in', 'Not In'),
        ('is_null', 'Is Null'),
        ('is_not_null', 'Is Not Null'),
        ('regex', 'Regex Match'),
    ])
    value = serializers.JSONField()
    case_sensitive = serializers.BooleanField(default=True)


class WorkflowActionSerializer(serializers.Serializer):
    """Serializer for workflow actions"""
    action_type = serializers.CharField(max_length=100)
    parameters = serializers.DictField()
    delay_seconds = serializers.IntegerField(required=False, allow_null=True)
    retry_count = serializers.IntegerField(default=0)
    retry_delay = serializers.IntegerField(default=300)


class WorkflowStepDefinitionSerializer(serializers.Serializer):
    """Serializer for workflow step definitions"""
    step_id = serializers.CharField(max_length=100)
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True)
    step_type = serializers.CharField(max_length=50)
    required = serializers.BooleanField(default=True)
    auto_complete = serializers.BooleanField(default=False)
    conditions = WorkflowConditionSerializer(many=True, required=False)
    actions = WorkflowActionSerializer(many=True, required=False)
    approval_required = serializers.BooleanField(default=False)
    approvers = serializers.ListField(child=serializers.CharField(), required=False)
    approval_threshold = serializers.IntegerField(default=1)
    deadline_hours = serializers.IntegerField(required=False, allow_null=True)
    dependencies = serializers.ListField(child=serializers.CharField(), required=False)
    parallel_execution = serializers.BooleanField(default=False)
    metadata = serializers.DictField(required=False)


class RuleTriggerSerializer(serializers.Serializer):
    """Serializer for rule triggers"""
    trigger_type = serializers.ChoiceField(choices=[
        ('event_based', 'Event Based'),
        ('scheduled', 'Scheduled'),
        ('condition_based', 'Condition Based'),
        ('manual', 'Manual'),
    ])
    event_types = serializers.ListField(child=serializers.CharField(), required=False)
    schedule_expression = serializers.CharField(required=False, allow_blank=True)
    conditions = WorkflowConditionSerializer(many=True, required=False)
    delay_seconds = serializers.IntegerField(required=False, allow_null=True)
    metadata = serializers.DictField(required=False)


class RuleActionSerializer(serializers.Serializer):
    """Serializer for rule actions"""
    action_type = serializers.CharField(max_length=100)
    parameters = serializers.DictField()
    execution_mode = serializers.ChoiceField(choices=[
        ('immediate', 'Immediate'),
        ('queued', 'Queued'),
        ('delayed', 'Delayed'),
        ('batch', 'Batch'),
    ], default='immediate')
    delay_seconds = serializers.IntegerField(required=False, allow_null=True)
    retry_count = serializers.IntegerField(default=0)
    retry_delay = serializers.IntegerField(default=300)
    depends_on = serializers.ListField(child=serializers.CharField(), required=False)
    parallel_execution = serializers.BooleanField(default=True)
    timeout_seconds = serializers.IntegerField(default=300)
    metadata = serializers.DictField(required=False)


class AutomationRuleDefinitionSerializer(serializers.Serializer):
    """Serializer for automation rule definitions"""
    rule_id = serializers.CharField(max_length=100)
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True)
    category = serializers.CharField(max_length=100, default='general')
    priority = serializers.IntegerField(default=1)
    is_enabled = serializers.BooleanField(default=True)
    triggers = RuleTriggerSerializer(many=True)
    conditions = WorkflowConditionSerializer(many=True, required=False)
    actions = RuleActionSerializer(many=True)
    execution_limit = serializers.IntegerField(required=False, allow_null=True)
    execution_window_hours = serializers.IntegerField(default=24)
    valid_from = serializers.DateTimeField(required=False, allow_null=True)
    valid_until = serializers.DateTimeField(required=False, allow_null=True)
    metadata = serializers.DictField(required=False)


class WorkflowInstanceCreateSerializer(serializers.Serializer):
    """Serializer for creating workflow instances"""
    template_id = serializers.CharField(max_length=100)
    context = serializers.DictField(required=False)
    case_id = serializers.IntegerField(required=False, allow_null=True)


class WorkflowStepCompletionSerializer(serializers.Serializer):
    """Serializer for workflow step completion"""
    completion_data = serializers.DictField(required=False)


class WorkflowStepApprovalSerializer(serializers.Serializer):
    """Serializer for workflow step approval"""
    approval_data = serializers.DictField(required=False)


class WorkflowStepDenialSerializer(serializers.Serializer):
    """Serializer for workflow step denial"""
    denial_reason = serializers.CharField(max_length=500)


class WorkflowCancellationSerializer(serializers.Serializer):
    """Serializer for workflow cancellation"""
    reason = serializers.CharField(max_length=500)


class EventTriggerSerializer(serializers.Serializer):
    """Serializer for triggering workflow events"""
    event_type = serializers.CharField(max_length=100)
    event_data = serializers.DictField(required=False)


class WorkflowAnalyticsSerializer(serializers.Serializer):
    """Serializer for workflow analytics"""
    days = serializers.IntegerField(default=30, min_value=1, max_value=365)


class RuleExecutionSerializer(serializers.Serializer):
    """Serializer for rule execution"""
    context = serializers.DictField(required=False)
