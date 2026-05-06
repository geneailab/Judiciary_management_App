"""
Comprehensive Test Suite for Advanced Workflow Automation (Phase 3.2)

This module tests all advanced workflow functionality including:
- Dynamic workflow engine
- Rule-based automation
- Multi-step approval workflows
- Event-driven processing
- Performance and reliability
"""

from django.test import TestCase, TransactionTestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from unittest.mock import patch, MagicMock
from datetime import timedelta
import json

from .models import WorkflowTemplate, WorkflowInstance, WorkflowStepInstance, AutomationRule, Task, Alert
from .workflow_engine import (
    AdvancedWorkflowEngine, DynamicWorkflowTemplate, WorkflowStep,
    WorkflowCondition, WorkflowAction, ConditionOperator, WorkflowEventType
)
from .rule_engine import (
    AdvancedRuleEngine, AutomationRuleDefinition, RuleTrigger, RuleAction,
    RuleEventType, RuleTriggerType, RuleExecutionMode
)
from .templates_library import WorkflowTemplateLibrary, create_case_filing_workflow
from cases.models import Case, CaseType
from courts.models import Court

User = get_user_model()


class WorkflowEngineTestCase(TestCase):
    """Test cases for the advanced workflow engine"""
    
    def setUp(self):
        """Set up test data"""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            first_name='Test',
            last_name='User'
        )
        
        self.judge = User.objects.create_user(
            username='judge',
            email='judge@example.com',
            password='judgepass123',
            first_name='Judge',
            last_name='Smith'
        )
        
        # Create court and case type
        self.court = Court.objects.create(
            name='Test Court',
            court_type='high',
            court_level='superior',
            location='Test City',
            address='123 Test Street',
            phone_number='123-456-7890',
            email='test@court.gov'
        )
        
        case_type = CaseType.objects.create(name='Civil Case', code='CIV')
        self.case = Case.objects.create(
            case_number='TEST-2024-001',
            case_type=case_type,
            court=self.court,
            title='Test Case',
            description='Test case description',
            filing_date=timezone.now().date(),
            status='filed',
            created_by=self.user
        )
        
        self.workflow_engine = AdvancedWorkflowEngine()
    
    def test_workflow_template_registration(self):
        """Test workflow template registration"""
        template = create_case_filing_workflow()
        
        # Register template
        self.workflow_engine.register_template(template)
        
        # Verify registration
        retrieved_template = self.workflow_engine.get_template(template.template_id)
        self.assertIsNotNone(retrieved_template)
        self.assertEqual(retrieved_template.name, template.name)
        self.assertEqual(len(retrieved_template.steps), len(template.steps))
    
    def test_workflow_instance_creation(self):
        """Test workflow instance creation"""
        template = create_case_filing_workflow()
        self.workflow_engine.register_template(template)
        
        context = {
            'case_id': self.case.id,
            'case': self.case,
            'user_id': self.user.id
        }
        
        # Create workflow instance
        workflow_instance = self.workflow_engine.create_workflow_instance(
            template_id=template.template_id,
            context=context,
            user=self.user,
            case=self.case
        )
        
        self.assertIsNotNone(workflow_instance)
        self.assertEqual(workflow_instance.case, self.case)
        self.assertEqual(workflow_instance.created_by, self.user)
        self.assertEqual(workflow_instance.status, 'active')
        
        # Check step instances were created
        step_instances = workflow_instance.steps.all()
        self.assertEqual(step_instances.count(), len(template.steps))
    
    def test_workflow_step_completion(self):
        """Test workflow step completion"""
        template = create_case_filing_workflow()
        self.workflow_engine.register_template(template)
        
        context = {'case_id': self.case.id, 'user_id': self.user.id}
        workflow_instance = self.workflow_engine.create_workflow_instance(
            template_id=template.template_id,
            context=context,
            user=self.user,
            case=self.case
        )
        
        # Start workflow
        self.workflow_engine.start_workflow(workflow_instance.id, self.user)
        
        # Get first step
        first_step = workflow_instance.steps.filter(status='in_progress').first()
        self.assertIsNotNone(first_step)
        
        # Complete step
        completion_data = {'approved': True, 'notes': 'Test completion'}
        success = self.workflow_engine.complete_step(
            first_step.id,
            self.user,
            completion_data
        )
        
        self.assertTrue(success)
        
        # Verify step completion
        first_step.refresh_from_db()
        self.assertEqual(first_step.status, 'completed')
        self.assertEqual(first_step.completed_by, self.user)
        self.assertEqual(first_step.completion_data, completion_data)
    
    def test_workflow_conditions(self):
        """Test workflow condition evaluation"""
        from .workflow_engine import WorkflowConditionEvaluator
        
        evaluator = WorkflowConditionEvaluator()
        
        # Test different operators
        context = {'case': {'status': 'active', 'amount': 1000, 'tags': ['urgent', 'civil']}}
        
        # Equals condition
        condition = WorkflowCondition(
            field='case.status',
            operator=ConditionOperator.EQUALS,
            value='active'
        )
        self.assertTrue(evaluator.evaluate_condition(condition, context))
        
        # Greater than condition
        condition = WorkflowCondition(
            field='case.amount',
            operator=ConditionOperator.GREATER_THAN,
            value=500
        )
        self.assertTrue(evaluator.evaluate_condition(condition, context))
        
        # In condition
        condition = WorkflowCondition(
            field='case.tags',
            operator=ConditionOperator.CONTAINS,
            value='urgent'
        )
        self.assertTrue(evaluator.evaluate_condition(condition, context))
    
    def test_workflow_actions(self):
        """Test workflow action execution"""
        from .workflow_engine import WorkflowActionExecutor
        
        executor = WorkflowActionExecutor()
        context = {
            'case_id': self.case.id,
            'user_id': self.user.id,
            'workflow_instance_id': 1
        }
        
        # Test create task action
        action = WorkflowAction(
            action_type='create_task',
            parameters={
                'title': 'Test Task',
                'description': 'Test task description',
                'assigned_to_id': self.user.id,
                'priority': 'medium',
                'due_hours': 24
            }
        )
        
        result = executor.execute_action(action, context)
        self.assertTrue(result['success'])
        
        # Verify task was created
        task = Task.objects.filter(title='Test Task').first()
        self.assertIsNotNone(task)
        self.assertEqual(task.assigned_to, self.user)
    
    def test_workflow_approval_process(self):
        """Test workflow approval process"""
        template = create_case_filing_workflow()
        self.workflow_engine.register_template(template)
        
        context = {'case_id': self.case.id, 'user_id': self.user.id}
        workflow_instance = self.workflow_engine.create_workflow_instance(
            template_id=template.template_id,
            context=context,
            user=self.user,
            case=self.case
        )
        
        # Start workflow
        self.workflow_engine.start_workflow(workflow_instance.id, self.user)
        
        # Find approval step
        approval_step = workflow_instance.steps.filter(
            configuration__approval_required=True
        ).first()
        
        if approval_step:
            # Approve step
            approval_data = {'approved': True, 'comments': 'Approved for testing'}
            success = self.workflow_engine.approve_step(
                approval_step.id,
                self.judge,
                approval_data
            )
            
            self.assertTrue(success)
            
            # Check approval was recorded
            approval_step.refresh_from_db()
            approvals = approval_step.approval_data.get('approvals', [])
            self.assertGreater(len(approvals), 0)
    
    def test_workflow_cancellation(self):
        """Test workflow cancellation"""
        template = create_case_filing_workflow()
        self.workflow_engine.register_template(template)
        
        context = {'case_id': self.case.id}
        workflow_instance = self.workflow_engine.create_workflow_instance(
            template_id=template.template_id,
            context=context,
            user=self.user,
            case=self.case
        )
        
        # Cancel workflow
        success = self.workflow_engine.cancel_workflow(
            workflow_instance.id,
            self.user,
            'Test cancellation'
        )
        
        self.assertTrue(success)
        
        # Verify cancellation
        workflow_instance.refresh_from_db()
        self.assertEqual(workflow_instance.status, 'cancelled')


class RuleEngineTestCase(TestCase):
    """Test cases for the rule-based automation engine"""
    
    def setUp(self):
        """Set up test data"""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        self.rule_engine = AdvancedRuleEngine()
    
    def test_rule_registration(self):
        """Test automation rule registration"""
        rule_definition = AutomationRuleDefinition(
            rule_id='test_rule_001',
            name='Test Rule',
            description='Test automation rule',
            category='testing',
            triggers=[
                RuleTrigger(
                    trigger_type=RuleTriggerType.EVENT_BASED,
                    event_types=[RuleEventType.CASE_CREATED]
                )
            ],
            actions=[
                RuleAction(
                    action_type='send_notification',
                    parameters={
                        'title': 'Case Created',
                        'message': 'New case has been created'
                    }
                )
            ]
        )
        
        # Register rule
        success = self.rule_engine.register_rule(rule_definition)
        self.assertTrue(success)
        
        # Verify registration
        self.assertIn('test_rule_001', self.rule_engine.rules)
    
    def test_event_triggered_rule_execution(self):
        """Test event-triggered rule execution"""
        rule_definition = AutomationRuleDefinition(
            rule_id='case_created_rule',
            name='Case Created Notification',
            description='Send notification when case is created',
            category='notifications',
            triggers=[
                RuleTrigger(
                    trigger_type=RuleTriggerType.EVENT_BASED,
                    event_types=[RuleEventType.CASE_CREATED]
                )
            ],
            actions=[
                RuleAction(
                    action_type='create_alert',
                    parameters={
                        'title': 'New Case Alert',
                        'message': 'A new case has been created in the system',
                        'alert_type': 'info'
                    }
                )
            ]
        )
        
        self.rule_engine.register_rule(rule_definition)
        
        # Trigger event
        event_data = {
            'case_id': 123,
            'case_number': 'TEST-2024-001',
            'created_by': self.user.id
        }
        
        results = self.rule_engine.trigger_event(RuleEventType.CASE_CREATED, event_data)
        
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['rule_id'], 'case_created_rule')
        self.assertTrue(results[0]['result']['success'])
    
    def test_rule_conditions(self):
        """Test rule condition evaluation"""
        rule_definition = AutomationRuleDefinition(
            rule_id='conditional_rule',
            name='Conditional Rule',
            description='Rule with conditions',
            category='testing',
            triggers=[
                RuleTrigger(
                    trigger_type=RuleTriggerType.EVENT_BASED,
                    event_types=[RuleEventType.CASE_UPDATED]
                )
            ],
            conditions=[
                WorkflowCondition(
                    field='case.status',
                    operator=ConditionOperator.EQUALS,
                    value='active'
                )
            ],
            actions=[
                RuleAction(
                    action_type='create_task',
                    parameters={
                        'title': 'Process Active Case',
                        'description': 'Process newly activated case'
                    }
                )
            ]
        )
        
        self.rule_engine.register_rule(rule_definition)
        
        # Test with matching condition
        event_data = {
            'case': {'status': 'active', 'id': 123}
        }
        
        results = self.rule_engine.trigger_event(RuleEventType.CASE_UPDATED, event_data)
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0]['result']['success'])
        
        # Test with non-matching condition
        event_data = {
            'case': {'status': 'pending', 'id': 123}
        }
        
        results = self.rule_engine.trigger_event(RuleEventType.CASE_UPDATED, event_data)
        self.assertEqual(len(results), 1)
        # Rule should execute but not perform actions due to unmet conditions
        self.assertEqual(results[0]['result']['actions_executed'], 0)
    
    def test_rule_execution_tracking(self):
        """Test rule execution tracking and metrics"""
        rule_definition = AutomationRuleDefinition(
            rule_id='tracked_rule',
            name='Tracked Rule',
            description='Rule for testing execution tracking',
            category='testing',
            triggers=[
                RuleTrigger(
                    trigger_type=RuleTriggerType.MANUAL
                )
            ],
            actions=[
                RuleAction(
                    action_type='create_alert',
                    parameters={
                        'title': 'Manual Rule Executed',
                        'message': 'Manual rule has been executed'
                    }
                )
            ]
        )
        
        self.rule_engine.register_rule(rule_definition)
        
        # Execute rule multiple times
        for i in range(3):
            result = self.rule_engine.execute_rule_manually('tracked_rule', {})
            self.assertTrue(result['success'])
        
        # Check metrics
        metrics = self.rule_engine.get_rule_status('tracked_rule')
        self.assertIn('metrics', metrics)
        self.assertEqual(metrics['metrics']['total_executions'], 3)
        self.assertEqual(metrics['metrics']['successful_executions'], 3)


class WorkflowTemplateLibraryTestCase(TestCase):
    """Test cases for the workflow template library"""
    
    def setUp(self):
        """Set up test data"""
        self.library = WorkflowTemplateLibrary()
    
    def test_default_templates_loaded(self):
        """Test that default templates are loaded"""
        templates = self.library.list_templates()
        self.assertGreater(len(templates), 0)
        
        # Check specific templates
        case_filing_template = self.library.get_template('case_filing_workflow')
        self.assertIsNotNone(case_filing_template)
        self.assertEqual(case_filing_template.name, 'Case Filing Workflow')
        
        approval_template = self.library.get_template('multi_level_approval')
        self.assertIsNotNone(approval_template)
        self.assertEqual(approval_template.name, 'Multi-Level Approval Workflow')
    
    def test_template_search(self):
        """Test template search functionality"""
        # Search by name
        results = self.library.search_templates('filing')
        self.assertGreater(len(results), 0)
        
        # Search by description
        results = self.library.search_templates('approval')
        self.assertGreater(len(results), 0)
    
    def test_templates_by_category(self):
        """Test getting templates by category"""
        case_templates = self.library.get_templates_by_category('case_management')
        self.assertGreater(len(case_templates), 0)
        
        approval_templates = self.library.get_templates_by_category('approval')
        self.assertGreater(len(approval_templates), 0)


class WorkflowAPITestCase(APITestCase):
    """Test cases for advanced workflow API endpoints"""
    
    def setUp(self):
        """Set up test data"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        
        self.admin_user = User.objects.create_user(
            username='admin',
            email='admin@example.com',
            password='adminpass123',
            is_staff=True,
            is_superuser=True
        )
        
        # Create test case
        court = Court.objects.create(
            name='Test Court',
            court_type='high',
            court_level='superior',
            location='Test City',
            address='123 Test Street',
            phone_number='123-456-7890',
            email='test@court.gov'
        )
        
        case_type = CaseType.objects.create(name='Civil Case', code='CIV')
        self.case = Case.objects.create(
            case_number='TEST-2024-001',
            case_type=case_type,
            court=court,
            title='Test Case',
            description='Test case description',
            filing_date=timezone.now().date(),
            status='filed',
            created_by=self.user
        )
    
    def test_dynamic_template_creation(self):
        """Test creating dynamic workflow templates via API"""
        self.client.force_authenticate(user=self.admin_user)
        
        template_data = {
            'template_id': 'api_test_template',
            'name': 'API Test Template',
            'description': 'Template created via API',
            'category': 'testing',
            'steps': [
                {
                    'step_id': 'step1',
                    'name': 'First Step',
                    'description': 'First step description',
                    'step_type': 'manual',
                    'required': True,
                    'conditions': [],
                    'actions': []
                }
            ]
        }
        
        url = '/api/workflows/advanced/dynamic-templates/'
        response = self.client.post(url, template_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['success'])
    
    def test_workflow_instance_creation_via_api(self):
        """Test creating workflow instances via API"""
        self.client.force_authenticate(user=self.user)
        
        # First create a template
        template_data = {
            'template_id': 'api_instance_template',
            'name': 'API Instance Template',
            'description': 'Template for testing instance creation',
            'category': 'testing',
            'steps': [
                {
                    'step_id': 'step1',
                    'name': 'Test Step',
                    'description': 'Test step',
                    'step_type': 'manual',
                    'required': True,
                    'conditions': [],
                    'actions': []
                }
            ]
        }
        
        # Create template (need admin for this)
        self.client.force_authenticate(user=self.admin_user)
        template_url = '/api/workflows/advanced/dynamic-templates/'
        template_response = self.client.post(template_url, template_data, format='json')
        self.assertEqual(template_response.status_code, status.HTTP_201_CREATED)
        
        # Now create instance (can be done by regular user)
        self.client.force_authenticate(user=self.user)
        instance_data = {
            'context': {
                'case_id': self.case.id,
                'test_data': 'test_value'
            },
            'case_id': self.case.id
        }
        
        instance_url = f'/api/workflows/advanced/dynamic-templates/{template_data["template_id"]}/create_instance/'
        instance_response = self.client.post(instance_url, instance_data, format='json')
        
        self.assertEqual(instance_response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(instance_response.data['success'])
    
    def test_automation_rule_creation_via_api(self):
        """Test creating automation rules via API"""
        self.client.force_authenticate(user=self.admin_user)
        
        rule_data = {
            'rule_id': 'api_test_rule',
            'name': 'API Test Rule',
            'description': 'Rule created via API',
            'category': 'testing',
            'triggers': [
                {
                    'trigger_type': 'event_based',
                    'event_types': ['case_created'],
                    'conditions': []
                }
            ],
            'conditions': [],
            'actions': [
                {
                    'action_type': 'send_notification',
                    'parameters': {
                        'title': 'API Rule Triggered',
                        'message': 'API rule has been triggered'
                    }
                }
            ]
        }
        
        url = '/api/workflows/advanced/advanced-rules/create_dynamic_rule/'
        response = self.client.post(url, rule_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['success'])
    
    def test_event_trigger_via_api(self):
        """Test triggering events via API"""
        self.client.force_authenticate(user=self.user)
        
        event_data = {
            'event_type': 'case_created',
            'event_data': {
                'case_id': self.case.id,
                'case_number': self.case.case_number
            }
        }
        
        url = '/api/workflows/advanced/events/trigger/'
        response = self.client.post(url, event_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
    
    def test_workflow_analytics_api(self):
        """Test workflow analytics API"""
        self.client.force_authenticate(user=self.user)
        
        url = '/api/workflows/advanced/analytics/?days=7'
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        self.assertIn('analytics', response.data)


class WorkflowPerformanceTestCase(TransactionTestCase):
    """Performance tests for workflow system"""
    
    def setUp(self):
        """Set up test data"""
        self.user = User.objects.create_user(
            username='perfuser',
            email='perf@example.com',
            password='perfpass123'
        )
        
        self.workflow_engine = AdvancedWorkflowEngine()
    
    def test_bulk_workflow_creation_performance(self):
        """Test performance of creating multiple workflows"""
        import time
        
        template = create_case_filing_workflow()
        self.workflow_engine.register_template(template)
        
        start_time = time.time()
        
        # Create multiple workflow instances
        instances = []
        for i in range(10):
            context = {'test_id': i, 'user_id': self.user.id}
            instance = self.workflow_engine.create_workflow_instance(
                template_id=template.template_id,
                context=context,
                user=self.user
            )
            instances.append(instance)
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        # Should complete within reasonable time (adjust threshold as needed)
        self.assertLess(execution_time, 5.0)  # 5 seconds
        self.assertEqual(len(instances), 10)
    
    def test_concurrent_rule_execution_performance(self):
        """Test performance of concurrent rule execution"""
        import time
        from concurrent.futures import ThreadPoolExecutor
        
        rule_engine = AdvancedRuleEngine()
        
        # Create a simple rule
        rule_definition = AutomationRuleDefinition(
            rule_id='perf_test_rule',
            name='Performance Test Rule',
            description='Rule for performance testing',
            category='testing',
            triggers=[
                RuleTrigger(
                    trigger_type=RuleTriggerType.MANUAL
                )
            ],
            actions=[
                RuleAction(
                    action_type='create_alert',
                    parameters={
                        'title': 'Performance Test',
                        'message': 'Performance test execution'
                    }
                )
            ]
        )
        
        rule_engine.register_rule(rule_definition)
        
        def execute_rule():
            return rule_engine.execute_rule_manually('perf_test_rule', {})
        
        start_time = time.time()
        
        # Execute rule concurrently
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(execute_rule) for _ in range(20)]
            results = [future.result() for future in futures]
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        # All executions should succeed
        self.assertTrue(all(result['success'] for result in results))
        
        # Should complete within reasonable time
        self.assertLess(execution_time, 10.0)  # 10 seconds


class WorkflowReliabilityTestCase(TestCase):
    """Reliability and error handling tests"""
    
    def setUp(self):
        """Set up test data"""
        self.user = User.objects.create_user(
            username='reliabilityuser',
            email='reliability@example.com',
            password='reliabilitypass123'
        )
        
        self.workflow_engine = AdvancedWorkflowEngine()
    
    def test_invalid_template_handling(self):
        """Test handling of invalid workflow templates"""
        # Template with missing required fields
        with self.assertRaises(Exception):
            invalid_template = DynamicWorkflowTemplate(
                template_id='',  # Empty template ID
                name='Invalid Template',
                description='Invalid template for testing',
                category='testing'
            )
            self.workflow_engine.register_template(invalid_template)
    
    def test_workflow_error_recovery(self):
        """Test workflow error recovery mechanisms"""
        template = create_case_filing_workflow()
        self.workflow_engine.register_template(template)
        
        # Create workflow with invalid context
        context = {'invalid_data': 'test'}
        
        try:
            workflow_instance = self.workflow_engine.create_workflow_instance(
                template_id=template.template_id,
                context=context,
                user=self.user
            )
            
            # Try to start workflow - should handle gracefully
            success = self.workflow_engine.start_workflow(workflow_instance.id, self.user)
            
            # Should not crash, even with invalid data
            self.assertIsInstance(success, bool)
            
        except Exception as e:
            # If it does throw an exception, it should be a validation error
            self.assertIn('validation', str(e).lower())
    
    def test_rule_execution_error_handling(self):
        """Test rule execution error handling"""
        rule_engine = AdvancedRuleEngine()
        
        # Rule with invalid action
        rule_definition = AutomationRuleDefinition(
            rule_id='error_test_rule',
            name='Error Test Rule',
            description='Rule for testing error handling',
            category='testing',
            triggers=[
                RuleTrigger(
                    trigger_type=RuleTriggerType.MANUAL
                )
            ],
            actions=[
                RuleAction(
                    action_type='invalid_action_type',  # Invalid action
                    parameters={}
                )
            ]
        )
        
        rule_engine.register_rule(rule_definition)
        
        # Execute rule - should handle error gracefully
        result = rule_engine.execute_rule_manually('error_test_rule', {})
        
        # Should return error but not crash
        self.assertFalse(result['success'])
        self.assertIn('error', result)
