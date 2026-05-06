from .models import DocumentAccess

def log_document_access(document, user, access_type, ip_address=None, user_agent=''):
    """Log document access for audit trail"""
    DocumentAccess.objects.create(
        document=document,
        user=user,
        access_type=access_type,
        ip_address=ip_address,
        user_agent=user_agent
    )
