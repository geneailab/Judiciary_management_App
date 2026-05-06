from rest_framework import permissions

class WorkflowPermission(permissions.BasePermission):
    """
    Custom permission for workflow operations
    """
    
    def has_permission(self, request, view):
        # Check if user is authenticated
        if not request.user.is_authenticated:
            return False
        
        # Allow admin users full access
        if request.user.user_type == 'admin':
            return True
        
        # Allow specific user types based on the action
        if view.action in ['list', 'retrieve']:
            # Read access for judges, clerks, lawyers, and citizens
            return request.user.user_type in ['judge', 'clerk', 'lawyer', 'citizen']
        
        elif view.action in ['create', 'update', 'partial_update']:
            # Write access for judges, clerks, and lawyers
            return request.user.user_type in ['judge', 'clerk', 'lawyer']
        
        elif view.action == 'destroy':
            # Delete access for admin and judges only
            return request.user.user_type in ['admin', 'judge']
        
        return False
    
    def has_object_permission(self, request, view, obj):
        # Check if user is authenticated
        if not request.user.is_authenticated:
            return False
        
        # Allow admin users full access
        if request.user.user_type == 'admin':
            return True
        
        # Allow judges to access all workflows
        if request.user.user_type == 'judge':
            return True
        
        # Allow clerks to access workflows in their assigned courts
        if request.user.user_type == 'clerk':
            # Check if clerk is assigned to the court related to this workflow
            if hasattr(obj, 'court') and obj.court:
                return obj.court in request.user.assigned_courts.all()
            return True
        
        # Allow lawyers to access workflows related to their cases
        if request.user.user_type == 'lawyer':
            # Check if lawyer is involved in the case related to this workflow
            if hasattr(obj, 'case') and obj.case:
                return obj.case.lawyers.filter(id=request.user.id).exists()
            return False
        
        # Allow citizens to access workflows related to their cases
        if request.user.user_type == 'citizen':
            # Check if citizen is a party in the case related to this workflow
            if hasattr(obj, 'case') and obj.case:
                return (obj.case.plaintiff == request.user.get_full_name() or 
                       obj.case.defendant == request.user.get_full_name())
            return False
        
        return False
