from rest_framework import permissions
from django.db.models import Q

class DocumentPermission(permissions.BasePermission):
    """
    Custom permission for document access based on user type and case involvement
    """
    
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        user = request.user
        
        # Admin can do everything
        if user.user_type == 'admin':
            return True
        
        # Document owner can do everything
        if obj.uploaded_by == user:
            return True
        
        # Check confidentiality level
        if obj.confidentiality_level in ['confidential', 'secret']:
            # Only judges, admins, and document owner can access
            if user.user_type not in ['judge', 'admin'] and obj.uploaded_by != user:
                return False
        
        # Check case involvement
        case = obj.case
        
        # Judges assigned to the case
        if user.user_type == 'judge' and case.assigned_judge == user:
            return True
        
        # Clerks assigned to the case
        if user.user_type == 'clerk' and case.assigned_clerk == user:
            return True
        
        # Lawyers involved in the case
        if user.user_type == 'lawyer':
            if (case.plaintiff_lawyer == user or 
                case.defendant_lawyer == user or
                case.parties.filter(lawyer=user).exists()):
                return True
        
        # Citizens can only view public documents of their cases
        if user.user_type == 'citizen':
            if (obj.confidentiality_level == 'public' and
                case.parties.filter(lawyer=user).exists()):
                return request.method in permissions.SAFE_METHODS
        
        # Check if document is shared with user
        if obj.shares.filter(shared_with=user, is_active=True).exists():
            share = obj.shares.get(shared_with=user, is_active=True)
            if share.is_expired():
                return False
            
            if request.method in permissions.SAFE_METHODS:
                return share.can_view
            elif request.method in ['PUT', 'PATCH']:
                return share.can_edit
            elif view.action == 'download':
                return share.can_download
        
        return False
