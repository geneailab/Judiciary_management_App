from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
import json
import uuid

def validate_efiling(efiling):
    """
    Validate e-filing requirements and return validation results
    """
    errors = []
    
    # Check required fields
    if not efiling.title:
        errors.append("Title is required")
    
    if not efiling.filer_name:
        errors.append("Filer name is required")
    
    if not efiling.filer_email:
        errors.append("Filer email is required")
    
    # Check filing type requirements
    if efiling.filing_type:
        required_docs = efiling.filing_type.required_documents
        uploaded_docs = efiling.documents.filter(is_required=True)
        
        if len(uploaded_docs) < len(required_docs):
            errors.append(f"Missing required documents. Expected: {len(required_docs)}, Uploaded: {len(uploaded_docs)}")
    
    return {
        'valid': len(errors) == 0,
        'errors': errors
    }

def create_workflow_steps(efiling):
    """
    Create workflow steps for e-filing processing
    """
    from .models import EFilingWorkflow
    
    # Define workflow steps based on filing type
    workflow_steps = [
        {
            'step_name': 'Document Validation',
            'step_order': 1,
            'description': 'Validate uploaded documents',
            'assigned_to': None  # Will be assigned to available clerk
        },
        {
            'step_name': 'Payment Processing',
            'step_order': 2,
            'description': 'Process filing fees',
            'assigned_to': None
        },
        {
            'step_name': 'Legal Review',
            'step_order': 3,
            'description': 'Review filing for legal compliance',
            'assigned_to': None  # Will be assigned to judge/registrar
        },
        {
            'step_name': 'Final Approval',
            'step_order': 4,
            'description': 'Final approval and filing',
            'assigned_to': None
        }
    ]
    
    # Create workflow steps
    for step_data in workflow_steps:
        EFilingWorkflow.objects.create(
            efiling=efiling,
            **step_data
        )

def send_efiling_notification(efiling, notification_type):
    """
    Send notification for e-filing events
    """
    from .models import EFilingNotification
    
    notification_templates = {
        'submission_received': {
            'subject': 'E-Filing Submission Received',
            'message': f'Your e-filing "{efiling.title}" has been received and is being processed.'
        },
        'payment_required': {
            'subject': 'Payment Required for E-Filing',
            'message': f'Payment of {efiling.total_fee} is required for your e-filing "{efiling.title}".'
        },
        'payment_confirmed': {
            'subject': 'Payment Confirmed',
            'message': f'Payment for your e-filing "{efiling.title}" has been confirmed.'
        },
        'under_review': {
            'subject': 'E-Filing Under Review',
            'message': f'Your e-filing "{efiling.title}" is now under review.'
        },
        'approved': {
            'subject': 'E-Filing Approved',
            'message': f'Your e-filing "{efiling.title}" has been approved.'
        },
        'rejected': {
            'subject': 'E-Filing Rejected',
            'message': f'Your e-filing "{efiling.title}" has been rejected. Please review the feedback.'
        }
    }
    
    template = notification_templates.get(notification_type, {})
    
    if template:
        # Create notification record
        notification = EFilingNotification.objects.create(
            efiling=efiling,
            recipient=efiling.created_by,
            notification_type=notification_type,
            delivery_method='email',
            subject=template['subject'],
            message=template['message']
        )
        
        # Send email (in production, this would be queued)
        try:
            send_mail(
                subject=template['subject'],
                message=template['message'],
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[efiling.filer_email],
                fail_silently=True
            )
            notification.status = 'sent'
            notification.sent_at = timezone.now()
            notification.save()
        except Exception as e:
            notification.status = 'failed'
            notification.error_message = str(e)
            notification.save()

def process_payment(payment, payment_data):
    """
    Process payment for e-filing (mock implementation)
    In production, this would integrate with a payment gateway
    """
    # Mock payment processing
    payment_method = payment_data.get('payment_method', 'card')
    
    # Simulate payment processing
    if payment_method in ['card', 'bank_transfer', 'mobile_money']:
        return {
            'success': True,
            'transaction_id': f'TXN{uuid.uuid4().hex[:12].upper()}',
            'gateway_response': {
                'status': 'success',
                'message': 'Payment processed successfully'
            }
        }
    else:
        return {
            'success': False,
            'error': 'Invalid payment method',
            'gateway_response': {
                'status': 'failed',
                'message': 'Payment method not supported'
            }
        }

def generate_receipt(payment):
    """
    Generate receipt for payment
    """
    # Mock receipt generation
    receipt_number = f"RCPT{payment.payment_reference[:8]}"
    
    payment.receipt_number = receipt_number
    payment.receipt_generated = True
    payment.save()
    
    return receipt_number
