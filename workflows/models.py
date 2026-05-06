from django.db import models
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from datetime import timedelta
import uuid
import json

User = get_user_model()

class WorkflowTemplate(models.Model):
    WORKFLOW_TYPES = [
        ('case_lifecycle', 'Case Lifecycle'),
        ('document_review', 'Document Review'),
        ('hearing_preparation', 'Hearing Preparation'),
        ('efiling_process', 'E-Filing Process'),
        ('appeal_process', 'Appeal Process'),
        ('judgment_execution', 'Judgment Execution'),
        ('custom', 'Custom Workflow'),
    ]
    
    name = models.CharField(max_length=200, unique=True)
    workflow_type = models.CharField(max_length=30, choices=WORKFLOW_TYPES)
    description = models.TextField(blank=True)
    version = models.CharField(max_length=20, default='1.0')
    
    # Applicability
    court_types = models.JSONField(default=list, blank=True)  # Applicable court types
    case_types = models.JSONField(default=list, blank=True)   # Applicable case types
    
    # Configuration
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    auto_start = models.BooleanField(default=False)  # Auto-start when conditions are met
    
    # Timing
    estimated_duration_days = models.PositiveIntegerField(default=30)
    max_duration_days = models.PositiveIntegerField(default=90)
    
    # Metadata
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_workflows')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name} v{self.version}"

class WorkflowStep(models.Model):
    STEP_TYPES = [
        ('manual', 'Manual Task'),
        ('automated', 'Automated Task'),
        ('approval', 'Approval Required'),
        ('notification', 'Send Notification'),
        ('delay', 'Wait/Delay'),
        ('condition', 'Conditional Branch'),
        ('parallel', 'Parallel Execution'),
        ('integration', 'External Integration'),
    ]
    
    ACTION_TYPES = [
        ('assign_judge', 'Assign Judge'),
        ('schedule_hearing', 'Schedule Hearing'),
        ('send_notification', 'Send Notification'),
        ('update_status', 'Update Status'),
        ('create_document', 'Create Document'),
        ('validate_documents', 'Validate Documents'),
        ('calculate_fees', 'Calculate Fees'),
        ('generate_report', 'Generate Report'),
        ('custom_script', 'Run Custom Script'),
    ]
    
    template = models.ForeignKey(WorkflowTemplate, on_delete=models.CASCADE, related_name='steps')
    name = models.CharField(max_length=200)
    step_type = models.CharField(max_length=20, choices=STEP_TYPES)
    action_type = models.CharField(max_length=30, choices=ACTION_TYPES, blank=True)
    
    # Ordering and dependencies
    order = models.PositiveIntegerField()
    depends_on = models.ManyToManyField('self', blank=True, symmetrical=False, related_name='dependents')
    
    # Configuration
    description = models.TextField(blank=True)
    instructions = models.TextField(blank=True)
    configuration = models.JSONField(default=dict, blank=True)  # Step-specific config
    
    # Assignment
    assigned_role = models.CharField(max_length=50, blank=True)  # Role to assign to
    assigned_user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    auto_assign = models.BooleanField(default=False)
    
    # Timing
    estimated_duration_hours = models.PositiveIntegerField(default=24)
    max_duration_hours = models.PositiveIntegerField(default=72)
    reminder_hours = models.PositiveIntegerField(default=24)  # Hours before due date to send reminder
    
    # Conditions
    start_condition = models.JSONField(default=dict, blank=True)  # Conditions to start this step
    completion_condition = models.JSONField(default=dict, blank=True)  # Conditions to complete
    
    # Flags
    is_required = models.BooleanField(default=True)
    can_skip = models.BooleanField(default=False)
    is_parallel = models.BooleanField(default=False)  # Can run in parallel with other steps
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['order']
        unique_together = ['template', 'order']
    
    def __str__(self):
        return f"{self.template.name} - {self.name}"

class WorkflowInstance(models.Model):
    WORKFLOW_STATUS = [
        ('pending', 'Pending'),
        ('active', 'Active'),
        ('paused', 'Paused'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
        ('failed', 'Failed'),
    ]
    
    instance_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    template = models.ForeignKey(WorkflowTemplate, on_delete=models.CASCADE, related_name='instances')
    
    # Associated objects
    case = models.ForeignKey('cases.Case', on_delete=models.CASCADE, related_name='workflows', null=True, blank=True)
    efiling = models.ForeignKey('efiling.EFiling', on_delete=models.CASCADE, related_name='workflows', null=True, blank=True)
    hearing = models.ForeignKey('scheduling.Hearing', on_delete=models.CASCADE, related_name='workflows', null=True, blank=True)
    
    # Status and progress
    status = models.CharField(max_length=20, choices=WORKFLOW_STATUS, default='pending')
    current_step = models.ForeignKey('WorkflowStepInstance', on_delete=models.SET_NULL, null=True, blank=True, related_name='current_workflows')
    progress_percentage = models.PositiveIntegerField(default=0)
    
    # Timing
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    due_date = models.DateTimeField(null=True, blank=True)
    
    # Context data
    context_data = models.JSONField(default=dict, blank=True)  # Runtime data for the workflow
    
    # Tracking
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='initiated_workflows')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.template.name} - {self.instance_id}"
    
    def start(self):
        """Start the workflow execution"""
        if self.status != 'pending':
            raise ValidationError("Only pending workflows can be started")
        
        self.status = 'active'
        self.started_at = timezone.now()
        self.due_date = timezone.now() + timedelta(days=self.template.estimated_duration_days)
        self.save()
        
        # Create step instances
        self._create_step_instances()
        
        # Start first step(s)
        self._start_next_steps()
    
    def _create_step_instances(self):
        """Create instances for all workflow steps"""
        for step in self.template.steps.all():
            WorkflowStepInstance.objects.create(
                workflow_instance=self,
                step_template=step,
                status='pending'
            )
    
    def _start_next_steps(self):
        """Start the next available steps"""
        from .tasks import start_workflow_step
        
        # Find steps that can be started
        pending_steps = self.step_instances.filter(status='pending')
        
        for step_instance in pending_steps:
            if step_instance.can_start():
                start_workflow_step.delay(step_instance.id)

class WorkflowStepInstance(models.Model):
    STEP_STATUS = [
        ('pending', 'Pending'),
        ('active', 'Active'),
        ('completed', 'Completed'),
        ('skipped', 'Skipped'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]
    
    workflow_instance = models.ForeignKey(WorkflowInstance, on_delete=models.CASCADE, related_name='step_instances')
    step_template = models.ForeignKey(WorkflowStep, on_delete=models.CASCADE)
    
    # Status and assignment
    status = models.CharField(max_length=20, choices=STEP_STATUS, default='pending')
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Timing
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    due_date = models.DateTimeField(null=True, blank=True)
    
    # Results
    result_data = models.JSONField(default=dict, blank=True)
    notes = models.TextField(blank=True)
    error_message = models.TextField(blank=True)
    
    # Reminders
    reminder_sent = models.BooleanField(default=False)
    overdue_notification_sent = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['step_template__order']
    
    def __str__(self):
        return f"{self.workflow_instance} - {self.step_template.name}"
    
    def can_start(self):
        """Check if this step can be started"""
        # Check dependencies
        for dependency in self.step_template.depends_on.all():
            dependency_instance = self.workflow_instance.step_instances.get(step_template=dependency)
            if dependency_instance.status not in ['completed', 'skipped']:
                return False
        
        # Check start conditions
        if self.step_template.start_condition:
            return self._evaluate_condition(self.step_template.start_condition)
        
        return True
    
    def _evaluate_condition(self, condition):
        """Evaluate a condition against the workflow context"""
        # Simple condition evaluation - can be extended
        context = self.workflow_instance.context_data
        
        for key, expected_value in condition.items():
            if key not in context or context[key] != expected_value:
                return False
        
        return True
    
    def start(self):
        """Start this step"""
        if self.status != 'pending':
            raise ValidationError("Only pending steps can be started")
        
        self.status = 'active'
        self.started_at = timezone.now()
        self.due_date = timezone.now() + timedelta(hours=self.step_template.estimated_duration_hours)
        
        # Auto-assign if configured
        if self.step_template.auto_assign and self.step_template.assigned_role:
            self.assigned_to = self._auto_assign_user()
        
        self.save()
        
        # Execute automated steps immediately
        if self.step_template.step_type == 'automated':
            self._execute_automated_step()
    
    def _auto_assign_user(self):
        """Auto-assign user based on role and workload"""
        from .utils import get_best_assignee
        return get_best_assignee(
            role=self.step_template.assigned_role,
            workflow_instance=self.workflow_instance
        )
    
    def _execute_automated_step(self):
        """Execute automated step logic"""
        from .automation import execute_automated_action
        
        try:
            result = execute_automated_action(
                action_type=self.step_template.action_type,
                configuration=self.step_template.configuration,
                workflow_instance=self.workflow_instance
            )
            
            self.result_data = result
            self.complete()
        except Exception as e:
            self.fail(str(e))
    
    def complete(self, result_data=None, notes=''):
        """Mark step as completed"""
        self.status = 'completed'
        self.completed_at = timezone.now()
        
        if result_data:
            self.result_data.update(result_data)
        
        if notes:
            self.notes = notes
        
        self.save()
        
        # Update workflow progress
        self.workflow_instance._update_progress()
        
        # Start next steps
        self.workflow_instance._start_next_steps()
    
    def fail(self, error_message):
        """Mark step as failed"""
        self.status = 'failed'
        self.error_message = error_message
        self.save()
        
        # Handle failure based on step configuration
        if self.step_template.is_required:
            self.workflow_instance.status = 'failed'
            self.workflow_instance.save()

class AutomationRule(models.Model):
    TRIGGER_TYPES = [
        ('case_created', 'Case Created'),
        ('case_status_changed', 'Case Status Changed'),
        ('hearing_scheduled', 'Hearing Scheduled'),
        ('document_uploaded', 'Document Uploaded'),
        ('efiling_submitted', 'E-Filing Submitted'),
        ('payment_received', 'Payment Received'),
        ('deadline_approaching', 'Deadline Approaching'),
        ('time_based', 'Time-Based Trigger'),
    ]
    
    ACTION_TYPES = [
        ('start_workflow', 'Start Workflow'),
        ('assign_judge', 'Assign Judge'),
        ('send_notification', 'Send Notification'),
        ('update_status', 'Update Status'),
        ('schedule_hearing', 'Schedule Hearing'),
        ('create_task', 'Create Task'),
        ('escalate', 'Escalate Issue'),
    ]
    
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    
    # Trigger configuration
    trigger_type = models.CharField(max_length=30, choices=TRIGGER_TYPES)
    trigger_conditions = models.JSONField(default=dict, blank=True)
    
    # Action configuration
    action_type = models.CharField(max_length=30, choices=ACTION_TYPES)
    action_configuration = models.JSONField(default=dict, blank=True)
    
    # Applicability
    court_types = models.JSONField(default=list, blank=True)
    case_types = models.JSONField(default=list, blank=True)
    
    # Control
    is_active = models.BooleanField(default=True)
    priority = models.PositiveIntegerField(default=100)  # Lower number = higher priority
    
    # Timing
    delay_minutes = models.PositiveIntegerField(default=0)  # Delay before execution
    
    # Tracking
    execution_count = models.PositiveIntegerField(default=0)
    last_executed = models.DateTimeField(null=True, blank=True)
    
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['priority', 'name']
    
    def __str__(self):
        return self.name

class AutomationExecution(models.Model):
    EXECUTION_STATUS = [
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]
    
    rule = models.ForeignKey(AutomationRule, on_delete=models.CASCADE, related_name='executions')
    execution_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    
    # Context
    trigger_data = models.JSONField(default=dict, blank=True)
    context_object_type = models.CharField(max_length=50, blank=True)  # 'case', 'efiling', etc.
    context_object_id = models.PositiveIntegerField(null=True, blank=True)
    
    # Execution details
    status = models.CharField(max_length=20, choices=EXECUTION_STATUS, default='pending')
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Results
    result_data = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.rule.name} - {self.execution_id}"

class Task(models.Model):
    TASK_TYPES = [
        ('manual', 'Manual Task'),
        ('review', 'Review Required'),
        ('approval', 'Approval Needed'),
        ('follow_up', 'Follow Up'),
        ('reminder', 'Reminder'),
        ('escalation', 'Escalation'),
    ]
    
    TASK_STATUS = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
        ('overdue', 'Overdue'),
    ]
    
    PRIORITY_LEVELS = [
        ('low', 'Low'),
        ('normal', 'Normal'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
        ('critical', 'Critical'),
    ]
    
    title = models.CharField(max_length=255)
    description = models.TextField()
    task_type = models.CharField(max_length=20, choices=TASK_TYPES)
    priority = models.CharField(max_length=20, choices=PRIORITY_LEVELS, default='normal')
    
    # Assignment
    assigned_to = models.ForeignKey(User, on_delete=models.CASCADE, related_name='assigned_tasks')
    assigned_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_tasks')
    
    # Associated objects
    case = models.ForeignKey('cases.Case', on_delete=models.CASCADE, related_name='tasks', null=True, blank=True)
    efiling = models.ForeignKey('efiling.EFiling', on_delete=models.CASCADE, related_name='tasks', null=True, blank=True)
    hearing = models.ForeignKey('scheduling.Hearing', on_delete=models.CASCADE, related_name='tasks', null=True, blank=True)
    workflow_step = models.ForeignKey(WorkflowStepInstance, on_delete=models.CASCADE, related_name='tasks', null=True, blank=True)
    
    # Status and timing
    status = models.CharField(max_length=20, choices=TASK_STATUS, default='pending')
    due_date = models.DateTimeField()
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Reminders and escalation
    reminder_sent = models.BooleanField(default=False)
    escalation_sent = models.BooleanField(default=False)
    escalation_level = models.PositiveIntegerField(default=0)
    
    # Results
    completion_notes = models.TextField(blank=True)
    result_data = models.JSONField(default=dict, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-priority', 'due_date']
        indexes = [
            models.Index(fields=['assigned_to', 'status']),
            models.Index(fields=['due_date', 'status']),
            models.Index(fields=['case', 'status']),
        ]
    
    def __str__(self):
        return f"{self.title} - {self.assigned_to.username}"
    
    def is_overdue(self):
        """Check if task is overdue"""
        return timezone.now() > self.due_date and self.status not in ['completed', 'cancelled']
    
    def mark_overdue(self):
        """Mark task as overdue"""
        if self.is_overdue():
            self.status = 'overdue'
            self.save()

class Alert(models.Model):
    ALERT_TYPES = [
        ('deadline', 'Deadline Alert'),
        ('overdue', 'Overdue Alert'),
        ('escalation', 'Escalation Alert'),
        ('system', 'System Alert'),
        ('workflow', 'Workflow Alert'),
        ('error', 'Error Alert'),
    ]
    
    ALERT_SEVERITY = [
        ('info', 'Information'),
        ('warning', 'Warning'),
        ('error', 'Error'),
        ('critical', 'Critical'),
    ]
    
    title = models.CharField(max_length=255)
    message = models.TextField()
    alert_type = models.CharField(max_length=20, choices=ALERT_TYPES)
    severity = models.CharField(max_length=20, choices=ALERT_SEVERITY)
    
    # Recipients
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='alerts')
    
    # Associated objects
    case = models.ForeignKey('cases.Case', on_delete=models.CASCADE, related_name='alerts', null=True, blank=True)
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='alerts', null=True, blank=True)
    workflow_instance = models.ForeignKey(WorkflowInstance, on_delete=models.CASCADE, related_name='alerts', null=True, blank=True)
    
    # Status
    is_read = models.BooleanField(default=False)
    is_dismissed = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    
    # Metadata
    metadata = models.JSONField(default=dict, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read']),
            models.Index(fields=['alert_type', 'severity']),
        ]
    
    def __str__(self):
        return f"{self.title} - {self.recipient.username}"
    
    def mark_read(self):
        """Mark alert as read"""
        self.is_read = True
        self.read_at = timezone.now()
        self.save()
