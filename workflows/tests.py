from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import datetime, timedelta
from .models import (
    WorkflowTemplate, WorkflowStep, WorkflowInstance, WorkflowStepInstance,
    AutomationRule, AutomationExecution, Task, Alert
)
from cases.models import Case, CaseType
from courts.models import Court
from efiling.models import FilingType, EFiling

User = get_user_model()

class WorkflowTestCase(TestCase):
    """Basic test cases for Workflow Automation system"""
    
    def setUp(self):
        # Create users
        self.judge = User.objects.create_user(
            username='judge1',
            email='judge1@example.com',
            password='testpass123',
            user_type='judge',
            first_name='Judge',
            last_name='Smith'
        )
        
        self.clerk = User.objects.create_user(
            username='clerk1',
            email='clerk1@example.com',
            password='testpass123',
            user_type='clerk'
        )
        
        self.lawyer = User.objects.create_user(
            username='lawyer1',
            email='lawyer1@example.com',
            password='testpass123',
            user_type='lawyer',
            first_name='Attorney',
            last_name='Johnson'
        )
        
        # Create court
        self.court = Court.objects.create(
            name='Test Court',
            court_type='high',
            court_level='superior',
            location='Test City',
            address='123 Test Street',
            phone_number='1234567890',
            email='test@court.com'
        )
        
        # Create case type and case
        self.case_type = CaseType.objects.create(
            name='Civil Case',
            code='CIVIL',
            description='Civil case type'
        )
        
        self.case = Case.objects.create(
            case_number='CASE-2024-001',
            title='Test Case',
            case_type=self.case_type,
            court=self.court,
            plaintiff='John Doe',
            defendant='Jane Smith',
            created_by=self.clerk
        )
        
        # Create filing type
        self.filing_type = FilingType.objects.create(
            name='Civil Case Filing',
            code='CIVIL_001',
            base_fee=100.00,
            requires_payment=True
        )
        
        # Create e-filing
        self.efiling = EFiling.objects.create(
            filing_type=self.filing_type,
            court=self.court,
            title='Test Filing',
            description='Test filing description',
            filer_name='John Doe',
            filer_email='john@example.com',
            filer_phone='1234567890',
            filer_address='123 Test Street',
            created_by=self.lawyer,
            total_fee=100.00
        )
    
    def test_workflow_template_creation(self):
        """Test workflow template creation"""
        template = WorkflowTemplate.objects.create(
            name='Case Lifecycle Workflow',
            workflow_type='case_lifecycle',
            description='Standard workflow for case lifecycle management',
            version='1.0',
            court_types=['high', 'supreme'],
            case_types=['civil', 'criminal'],
            is_active=True,
            is_default=True,
            auto_start=True,
            estimated_duration_days=30,
            max_duration_days=90,
            created_by=self.clerk
        )
        
        self.assertEqual(template.name, 'Case Lifecycle Workflow')
        self.assertEqual(template.workflow_type, 'case_lifecycle')
        self.assertEqual(template.version, '1.0')
        self.assertTrue(template.is_active)
        self.assertTrue(template.is_default)
        self.assertTrue(template.auto_start)
        self.assertEqual(template.estimated_duration_days, 30)
        self.assertEqual(template.max_duration_days, 90)
        self.assertEqual(template.created_by, self.clerk)
    
    def test_workflow_instance_creation(self):
        """Test workflow instance creation"""
        template = WorkflowTemplate.objects.create(
            name='Case Lifecycle Workflow',
            workflow_type='case_lifecycle',
            description='Standard workflow for case lifecycle management',
            version='1.0',
            is_active=True,
            created_by=self.clerk
        )
        
        instance = WorkflowInstance.objects.create(
            template=template,
            case=self.case,
            status='pending',
            created_by=self.clerk
        )
        
        self.assertEqual(instance.template, template)
        self.assertEqual(instance.case, self.case)
        self.assertEqual(instance.status, 'pending')
        self.assertEqual(instance.created_by, self.clerk)
        self.assertIsNone(instance.started_at)
        self.assertIsNone(instance.completed_at)
    
    def test_workflow_step_instance_creation(self):
        """Test workflow step instance creation"""
        template = WorkflowTemplate.objects.create(
            name='Case Lifecycle Workflow',
            workflow_type='case_lifecycle',
            description='Standard workflow for case lifecycle management',
            version='1.0',
            is_active=True,
            created_by=self.clerk
        )
        
        instance = WorkflowInstance.objects.create(
            template=template,
            case=self.case,
            status='pending',
            created_by=self.clerk
        )
        
        # Create a step template first
        step_template = WorkflowStep.objects.create(
            template=template,
            name='Document Review',
            step_type='manual',
            order=1,
            description='Review case documents',
            assigned_role='clerk',
            estimated_duration_hours=24
        )
        
        step_instance = WorkflowStepInstance.objects.create(
            workflow_instance=instance,
            step_template=step_template,
            status='pending',
            assigned_to=self.clerk,
            due_date=timezone.now() + timedelta(days=5)
        )
        
        self.assertEqual(step_instance.workflow_instance, instance)
        self.assertEqual(step_instance.step_template.name, 'Document Review')
        self.assertEqual(step_instance.step_template.order, 1)
        self.assertEqual(step_instance.status, 'pending')
        self.assertEqual(step_instance.assigned_to, self.clerk)
        self.assertIsNotNone(step_instance.due_date)
    
    def test_workflow_status_transitions(self):
        """Test workflow status transitions"""
        template = WorkflowTemplate.objects.create(
            name='Case Lifecycle Workflow',
            workflow_type='case_lifecycle',
            description='Standard workflow for case lifecycle management',
            version='1.0',
            is_active=True,
            created_by=self.clerk
        )
        
        instance = WorkflowInstance.objects.create(
            template=template,
            case=self.case,
            status='pending',
            created_by=self.clerk
        )
        
        # Test starting workflow
        instance.status = 'in_progress'
        instance.started_at = timezone.now()
        instance.save()
        
        self.assertEqual(instance.status, 'in_progress')
        self.assertIsNotNone(instance.started_at)
        
        # Test completing workflow
        instance.status = 'completed'
        instance.completed_at = timezone.now()
        instance.save()
        
        self.assertEqual(instance.status, 'completed')
        self.assertIsNotNone(instance.completed_at)
    
    def test_automation_rule_creation(self):
        """Test automation rule creation"""
        rule = AutomationRule.objects.create(
            name='Auto Assign Judge',
            description='Automatically assign judge to civil cases',
            trigger_type='case_created',
            trigger_conditions={
                'case_type': 'civil',
                'court_type': 'high'
            },
            action_type='assign_judge',
            action_configuration={
                'judge_type': 'civil_judge',
                'priority': 'normal'
            },
            is_active=True,
            priority=1,
            created_by=self.clerk
        )
        
        self.assertEqual(rule.name, 'Auto Assign Judge')
        self.assertEqual(rule.trigger_type, 'case_created')
        self.assertEqual(rule.action_type, 'assign_judge')
        self.assertTrue(rule.is_active)
        self.assertEqual(rule.priority, 1)
        self.assertEqual(rule.created_by, self.clerk)
    
    def test_task_creation(self):
        """Test task creation"""
        task = Task.objects.create(
            title='Review Case Documents',
            description='Review all submitted documents for case CASE-2024-001',
            task_type='review',
            priority='high',
            assigned_to=self.clerk,
            assigned_by=self.judge,
            due_date=timezone.now() + timedelta(days=3),
            status='pending'
        )
        
        self.assertEqual(task.title, 'Review Case Documents')
        self.assertEqual(task.task_type, 'review')
        self.assertEqual(task.priority, 'high')
        self.assertEqual(task.assigned_to, self.clerk)
        self.assertEqual(task.assigned_by, self.judge)
        self.assertEqual(task.status, 'pending')
        self.assertIsNotNone(task.due_date)
    
    def test_alert_creation(self):
        """Test alert creation"""
        alert = Alert.objects.create(
            title='Overdue Task Alert',
            message='Task "Review Case Documents" is overdue',
            alert_type='overdue',
            severity='error',
            recipient=self.clerk
        )
        
        self.assertEqual(alert.title, 'Overdue Task Alert')
        self.assertEqual(alert.alert_type, 'overdue')
        self.assertEqual(alert.severity, 'error')
        self.assertEqual(alert.recipient, self.clerk)
        self.assertFalse(alert.is_read)
    
    def test_workflow_with_efiling(self):
        """Test workflow with e-filing integration"""
        template = WorkflowTemplate.objects.create(
            name='E-Filing Process Workflow',
            workflow_type='efiling_process',
            description='Workflow for e-filing processing',
            version='1.0',
            is_active=True,
            created_by=self.clerk
        )
        
        instance = WorkflowInstance.objects.create(
            template=template,
            efiling=self.efiling,
            status='pending',
            created_by=self.clerk
        )
        
        self.assertEqual(instance.template, template)
        self.assertEqual(instance.efiling, self.efiling)
        self.assertEqual(instance.status, 'pending')
        self.assertEqual(instance.created_by, self.clerk)
    
    def test_automation_execution(self):
        """Test automation execution"""
        rule = AutomationRule.objects.create(
            name='Auto Assign Judge',
            description='Automatically assign judge to civil cases',
            trigger_type='case_created',
            trigger_conditions={
                'case_type': 'civil',
                'court_type': 'high'
            },
            action_type='assign_judge',
            action_configuration={
                'judge_type': 'civil_judge',
                'priority': 'normal'
            },
            is_active=True,
            created_by=self.clerk
        )
        
        execution = AutomationExecution.objects.create(
            rule=rule,
            context_object_type='case',
            context_object_id=self.case.id,
            status='completed',
            started_at=timezone.now(),
            completed_at=timezone.now(),
            result_data={
                'judge_assigned': self.judge.id,
                'assignment_date': timezone.now().isoformat()
            },
            error_message=''
        )
        
        self.assertEqual(execution.rule, rule)
        self.assertEqual(execution.context_object_type, 'case')
        self.assertEqual(execution.context_object_id, self.case.id)
        self.assertEqual(execution.status, 'completed')
        self.assertIsNotNone(execution.started_at)
        self.assertIn('judge_assigned', execution.result_data)
        self.assertEqual(execution.error_message, '')
