"""
Pre-built Workflow Templates Library

This module provides a collection of pre-built workflow templates for common
judiciary processes including case processing, approval workflows, and administrative tasks.
"""

from typing import List, Dict, Any
from .workflow_engine import (
    DynamicWorkflowTemplate, WorkflowStep, WorkflowCondition, WorkflowAction,
    ConditionOperator, workflow_engine
)


def create_case_filing_workflow() -> DynamicWorkflowTemplate:
    """Create a comprehensive case filing workflow"""
    
    steps = [
        WorkflowStep(
            step_id="initial_review",
            name="Initial Case Review",
            description="Initial review of filed case documents",
            step_type="manual",
            required=True,
            approval_required=True,
            approvers=["clerk"],
            deadline_hours=24,
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Review Case Filing",
                        "description": "Review submitted case documents for completeness",
                        "assigned_to_role": "clerk",
                        "priority": "high",
                        "due_hours": 24
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="document_verification",
            name="Document Verification",
            description="Verify all required documents are present and valid",
            step_type="manual",
            required=True,
            dependencies=["initial_review"],
            deadline_hours=48,
            conditions=[
                WorkflowCondition(
                    field="initial_review.approved",
                    operator=ConditionOperator.EQUALS,
                    value=True
                )
            ],
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Verify Case Documents",
                        "description": "Verify all required documents are present and properly formatted",
                        "assigned_to_role": "registrar",
                        "priority": "medium",
                        "due_hours": 48
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="fee_verification",
            name="Fee Verification",
            description="Verify payment of required filing fees",
            step_type="automatic",
            required=True,
            auto_complete=True,
            dependencies=["document_verification"],
            conditions=[
                WorkflowCondition(
                    field="payment.status",
                    operator=ConditionOperator.EQUALS,
                    value="completed"
                )
            ],
            actions=[
                WorkflowAction(
                    action_type="send_notification",
                    parameters={
                        "type": "fee_verification",
                        "title": "Filing Fee Verified",
                        "message": "Filing fee has been verified and processed",
                        "channels": ["email", "in_app"]
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="case_assignment",
            name="Case Assignment",
            description="Assign case to appropriate judge",
            step_type="automatic",
            required=True,
            dependencies=["fee_verification"],
            actions=[
                WorkflowAction(
                    action_type="assign_case",
                    parameters={
                        "assignment_method": "auto_balance",
                        "court_type": "{{ case.court_type }}",
                        "case_type": "{{ case.case_type }}"
                    }
                ),
                WorkflowAction(
                    action_type="send_notification",
                    parameters={
                        "type": "case_assignment",
                        "title": "Case Assigned",
                        "message": "Case has been assigned to Judge {{ assigned_judge.name }}",
                        "recipient_id": "{{ assigned_judge.id }}",
                        "channels": ["email", "in_app"]
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="initial_hearing_scheduling",
            name="Schedule Initial Hearing",
            description="Schedule the initial hearing for the case",
            step_type="automatic",
            required=True,
            dependencies=["case_assignment"],
            actions=[
                WorkflowAction(
                    action_type="schedule_hearing",
                    parameters={
                        "hearing_type": "Initial Hearing",
                        "days_ahead": 14,
                        "duration_minutes": 60,
                        "location": "{{ assigned_judge.courtroom }}"
                    }
                ),
                WorkflowAction(
                    action_type="send_notification",
                    parameters={
                        "type": "hearing_scheduled",
                        "title": "Initial Hearing Scheduled",
                        "message": "Initial hearing scheduled for {{ hearing.scheduled_date }}",
                        "channels": ["email", "sms", "in_app"]
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="case_activation",
            name="Activate Case",
            description="Activate the case in the system",
            step_type="automatic",
            required=True,
            auto_complete=True,
            dependencies=["initial_hearing_scheduling"],
            actions=[
                WorkflowAction(
                    action_type="update_case_status",
                    parameters={
                        "status": "active"
                    }
                ),
                WorkflowAction(
                    action_type="create_alert",
                    parameters={
                        "title": "Case Activated",
                        "message": "Case {{ case.case_number }} has been successfully activated",
                        "alert_type": "success",
                        "target_user_id": "{{ case.plaintiff.lawyer.id }}"
                    }
                )
            ]
        )
    ]
    
    global_conditions = [
        WorkflowCondition(
            field="case.status",
            operator=ConditionOperator.EQUALS,
            value="filed"
        )
    ]
    
    global_actions = [
        WorkflowAction(
            action_type="send_notification",
            parameters={
                "type": "workflow_started",
                "title": "Case Filing Workflow Started",
                "message": "Case filing workflow has been initiated for case {{ case.case_number }}",
                "channels": ["in_app"]
            }
        )
    ]
    
    return DynamicWorkflowTemplate(
        template_id="case_filing_workflow",
        name="Case Filing Workflow",
        description="Comprehensive workflow for processing new case filings",
        category="case_management",
        version="2.0",
        steps=steps,
        global_conditions=global_conditions,
        global_actions=global_actions,
        auto_start=True,
        priority=1,
        max_duration_hours=168,  # 7 days
        metadata={
            "applies_to": ["civil", "criminal", "commercial"],
            "estimated_duration": "3-7 days",
            "complexity": "medium"
        }
    )


def create_multi_level_approval_workflow() -> DynamicWorkflowTemplate:
    """Create a multi-level approval workflow for sensitive decisions"""
    
    steps = [
        WorkflowStep(
            step_id="supervisor_approval",
            name="Supervisor Approval",
            description="First level approval by immediate supervisor",
            step_type="manual",
            required=True,
            approval_required=True,
            approvers=["supervisor"],
            approval_threshold=1,
            deadline_hours=24,
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Supervisor Approval Required",
                        "description": "Please review and approve: {{ approval.subject }}",
                        "assigned_to_role": "supervisor",
                        "priority": "high",
                        "due_hours": 24
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="manager_approval",
            name="Manager Approval",
            description="Second level approval by department manager",
            step_type="manual",
            required=True,
            approval_required=True,
            approvers=["manager"],
            approval_threshold=1,
            dependencies=["supervisor_approval"],
            deadline_hours=48,
            conditions=[
                WorkflowCondition(
                    field="supervisor_approval.status",
                    operator=ConditionOperator.EQUALS,
                    value="approved"
                )
            ],
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Manager Approval Required",
                        "description": "Second level approval needed for: {{ approval.subject }}",
                        "assigned_to_role": "manager",
                        "priority": "high",
                        "due_hours": 48
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="chief_approval",
            name="Chief Justice Approval",
            description="Final approval by Chief Justice for high-value decisions",
            step_type="manual",
            required=False,  # Only required for high-value items
            approval_required=True,
            approvers=["chief_justice"],
            approval_threshold=1,
            dependencies=["manager_approval"],
            deadline_hours=72,
            conditions=[
                WorkflowCondition(
                    field="manager_approval.status",
                    operator=ConditionOperator.EQUALS,
                    value="approved"
                ),
                WorkflowCondition(
                    field="approval.value",
                    operator=ConditionOperator.GREATER_THAN,
                    value=100000  # High value threshold
                )
            ],
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Chief Justice Approval Required",
                        "description": "Final approval required for high-value decision: {{ approval.subject }}",
                        "assigned_to_role": "chief_justice",
                        "priority": "urgent",
                        "due_hours": 72
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="final_processing",
            name="Final Processing",
            description="Process the approved decision",
            step_type="automatic",
            required=True,
            auto_complete=True,
            dependencies=["manager_approval", "chief_approval"],
            actions=[
                WorkflowAction(
                    action_type="send_notification",
                    parameters={
                        "type": "approval_completed",
                        "title": "Approval Process Completed",
                        "message": "{{ approval.subject }} has been fully approved and processed",
                        "channels": ["email", "in_app"]
                    }
                ),
                WorkflowAction(
                    action_type="create_alert",
                    parameters={
                        "title": "Decision Approved",
                        "message": "Decision has been approved through all required levels",
                        "alert_type": "success"
                    }
                )
            ]
        )
    ]
    
    return DynamicWorkflowTemplate(
        template_id="multi_level_approval",
        name="Multi-Level Approval Workflow",
        description="Comprehensive multi-level approval process for sensitive decisions",
        category="approval",
        version="1.0",
        steps=steps,
        auto_start=False,
        priority=2,
        max_duration_hours=168,  # 7 days
        metadata={
            "approval_levels": ["supervisor", "manager", "chief_justice"],
            "escalation_supported": True,
            "bypass_conditions": ["emergency", "court_order"]
        }
    )


def create_document_review_workflow() -> DynamicWorkflowTemplate:
    """Create a document review and approval workflow"""
    
    steps = [
        WorkflowStep(
            step_id="initial_review",
            name="Initial Document Review",
            description="Initial review of submitted document",
            step_type="manual",
            required=True,
            deadline_hours=24,
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Review Document",
                        "description": "Review document: {{ document.title }}",
                        "assigned_to_role": "reviewer",
                        "priority": "medium",
                        "due_hours": 24
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="legal_compliance_check",
            name="Legal Compliance Check",
            description="Check document for legal compliance",
            step_type="manual",
            required=True,
            dependencies=["initial_review"],
            deadline_hours=48,
            conditions=[
                WorkflowCondition(
                    field="initial_review.result",
                    operator=ConditionOperator.EQUALS,
                    value="passed"
                )
            ],
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Legal Compliance Review",
                        "description": "Check legal compliance for: {{ document.title }}",
                        "assigned_to_role": "legal_officer",
                        "priority": "high",
                        "due_hours": 48
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="final_approval",
            name="Final Document Approval",
            description="Final approval of the document",
            step_type="manual",
            required=True,
            approval_required=True,
            approvers=["senior_legal_officer"],
            dependencies=["legal_compliance_check"],
            deadline_hours=24,
            conditions=[
                WorkflowCondition(
                    field="legal_compliance_check.result",
                    operator=ConditionOperator.EQUALS,
                    value="compliant"
                )
            ],
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Final Document Approval",
                        "description": "Provide final approval for: {{ document.title }}",
                        "assigned_to_role": "senior_legal_officer",
                        "priority": "high",
                        "due_hours": 24
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="publication",
            name="Document Publication",
            description="Publish the approved document",
            step_type="automatic",
            required=True,
            auto_complete=True,
            dependencies=["final_approval"],
            conditions=[
                WorkflowCondition(
                    field="final_approval.status",
                    operator=ConditionOperator.EQUALS,
                    value="approved"
                )
            ],
            actions=[
                WorkflowAction(
                    action_type="update_case_status",
                    parameters={
                        "status": "published"
                    }
                ),
                WorkflowAction(
                    action_type="send_notification",
                    parameters={
                        "type": "document_published",
                        "title": "Document Published",
                        "message": "Document {{ document.title }} has been published",
                        "channels": ["email", "in_app"]
                    }
                )
            ]
        )
    ]
    
    return DynamicWorkflowTemplate(
        template_id="document_review_workflow",
        name="Document Review Workflow",
        description="Comprehensive workflow for reviewing and approving legal documents",
        category="document_management",
        version="1.0",
        steps=steps,
        auto_start=False,
        priority=1,
        max_duration_hours=120,  # 5 days
        metadata={
            "document_types": ["legal_brief", "court_order", "judgment"],
            "review_stages": ["initial", "compliance", "approval", "publication"]
        }
    )


def create_hearing_preparation_workflow() -> DynamicWorkflowTemplate:
    """Create a hearing preparation workflow"""
    
    steps = [
        WorkflowStep(
            step_id="case_file_preparation",
            name="Case File Preparation",
            description="Prepare complete case file for hearing",
            step_type="manual",
            required=True,
            deadline_hours=72,
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Prepare Case File",
                        "description": "Prepare complete case file for hearing on {{ hearing.date }}",
                        "assigned_to_role": "case_clerk",
                        "priority": "high",
                        "due_hours": 72
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="witness_notification",
            name="Witness Notification",
            description="Notify witnesses of hearing date",
            step_type="automatic",
            required=True,
            auto_complete=True,
            dependencies=["case_file_preparation"],
            actions=[
                WorkflowAction(
                    action_type="send_email",
                    parameters={
                        "recipient": "{{ witness.email }}",
                        "subject": "Court Hearing Notification",
                        "message": "You are required to appear as a witness on {{ hearing.date }}"
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="courtroom_preparation",
            name="Courtroom Preparation",
            description="Prepare courtroom for hearing",
            step_type="manual",
            required=True,
            deadline_hours=24,
            dependencies=["case_file_preparation"],
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Prepare Courtroom",
                        "description": "Set up courtroom {{ hearing.courtroom }} for hearing",
                        "assigned_to_role": "court_officer",
                        "priority": "medium",
                        "due_hours": 24
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="final_preparation_check",
            name="Final Preparation Check",
            description="Final check that all preparations are complete",
            step_type="manual",
            required=True,
            approval_required=True,
            approvers=["court_registrar"],
            dependencies=["witness_notification", "courtroom_preparation"],
            deadline_hours=12,
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Final Hearing Preparation Check",
                        "description": "Verify all hearing preparations are complete",
                        "assigned_to_role": "court_registrar",
                        "priority": "urgent",
                        "due_hours": 12
                    }
                )
            ]
        )
    ]
    
    return DynamicWorkflowTemplate(
        template_id="hearing_preparation_workflow",
        name="Hearing Preparation Workflow",
        description="Comprehensive workflow for preparing court hearings",
        category="hearing_management",
        version="1.0",
        steps=steps,
        auto_start=True,
        priority=2,
        max_duration_hours=168,  # 7 days
        metadata={
            "preparation_tasks": ["file_prep", "witness_notify", "courtroom_setup"],
            "automated_notifications": True,
            "deadline_critical": True
        }
    )


def create_emergency_response_workflow() -> DynamicWorkflowTemplate:
    """Create an emergency response workflow for urgent matters"""
    
    steps = [
        WorkflowStep(
            step_id="immediate_assessment",
            name="Immediate Assessment",
            description="Immediate assessment of emergency situation",
            step_type="manual",
            required=True,
            deadline_hours=2,
            actions=[
                WorkflowAction(
                    action_type="create_alert",
                    parameters={
                        "title": "Emergency Response Required",
                        "message": "Emergency situation requires immediate attention",
                        "alert_type": "emergency",
                        "target_user_role": "duty_officer"
                    }
                ),
                WorkflowAction(
                    action_type="send_notification",
                    parameters={
                        "type": "emergency_alert",
                        "title": "Emergency Response",
                        "message": "Emergency response workflow activated",
                        "channels": ["sms", "email", "in_app"],
                        "priority": "urgent"
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="senior_notification",
            name="Senior Official Notification",
            description="Notify senior officials of emergency",
            step_type="automatic",
            required=True,
            auto_complete=True,
            dependencies=["immediate_assessment"],
            actions=[
                WorkflowAction(
                    action_type="send_notification",
                    parameters={
                        "type": "emergency_escalation",
                        "title": "Emergency Escalation",
                        "message": "Emergency situation escalated to senior management",
                        "recipient_role": "senior_management",
                        "channels": ["sms", "phone_call"]
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="emergency_hearing_scheduling",
            name="Emergency Hearing Scheduling",
            description="Schedule emergency hearing if required",
            step_type="manual",
            required=False,
            deadline_hours=6,
            dependencies=["senior_notification"],
            conditions=[
                WorkflowCondition(
                    field="assessment.requires_hearing",
                    operator=ConditionOperator.EQUALS,
                    value=True
                )
            ],
            actions=[
                WorkflowAction(
                    action_type="schedule_hearing",
                    parameters={
                        "hearing_type": "Emergency Hearing",
                        "days_ahead": 0,
                        "duration_minutes": 30,
                        "priority": "urgent"
                    }
                )
            ]
        ),
        WorkflowStep(
            step_id="resolution_tracking",
            name="Resolution Tracking",
            description="Track resolution of emergency situation",
            step_type="manual",
            required=True,
            dependencies=["emergency_hearing_scheduling"],
            actions=[
                WorkflowAction(
                    action_type="create_task",
                    parameters={
                        "title": "Track Emergency Resolution",
                        "description": "Monitor and track resolution of emergency situation",
                        "assigned_to_role": "case_manager",
                        "priority": "urgent"
                    }
                )
            ]
        )
    ]
    
    return DynamicWorkflowTemplate(
        template_id="emergency_response_workflow",
        name="Emergency Response Workflow",
        description="Rapid response workflow for emergency legal situations",
        category="emergency",
        version="1.0",
        steps=steps,
        auto_start=True,
        priority=5,  # Highest priority
        max_duration_hours=24,  # 1 day
        metadata={
            "response_time": "immediate",
            "escalation_levels": ["duty_officer", "senior_management", "chief_justice"],
            "emergency_types": ["urgent_injunction", "bail_application", "habeas_corpus"]
        }
    )


class WorkflowTemplateLibrary:
    """Library of pre-built workflow templates"""
    
    def __init__(self):
        self.templates = {}
        self.load_default_templates()
    
    def load_default_templates(self):
        """Load all default workflow templates"""
        templates = [
            create_case_filing_workflow(),
            create_multi_level_approval_workflow(),
            create_document_review_workflow(),
            create_hearing_preparation_workflow(),
            create_emergency_response_workflow()
        ]
        
        for template in templates:
            self.register_template(template)
    
    def register_template(self, template: DynamicWorkflowTemplate):
        """Register a workflow template"""
        self.templates[template.template_id] = template
        # Also register with the workflow engine
        workflow_engine.register_template(template)
    
    def get_template(self, template_id: str) -> DynamicWorkflowTemplate:
        """Get a template by ID"""
        return self.templates.get(template_id)
    
    def list_templates(self) -> List[DynamicWorkflowTemplate]:
        """List all available templates"""
        return list(self.templates.values())
    
    def get_templates_by_category(self, category: str) -> List[DynamicWorkflowTemplate]:
        """Get templates by category"""
        return [
            template for template in self.templates.values()
            if template.category == category
        ]
    
    def search_templates(self, query: str) -> List[DynamicWorkflowTemplate]:
        """Search templates by name or description"""
        query_lower = query.lower()
        return [
            template for template in self.templates.values()
            if query_lower in template.name.lower() or query_lower in template.description.lower()
        ]


# Global template library instance
template_library = WorkflowTemplateLibrary()
