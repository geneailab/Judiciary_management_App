from rest_framework import permissions

class SchedulingPermission(permissions.BasePermission):
    """
    Custom permission class for scheduling operations
    """
    
    def has_permission(self, request, view):
        """
        Check if user has permission to access scheduling endpoints
        """
        # Allow authenticated users to access scheduling
        if not request.user.is_authenticated:
            return False
        
        # Check user type permissions
        user_type = getattr(request.user, 'user_type', None)
        
        if user_type in ['admin', 'judge', 'clerk', 'registrar', 'lawyer']:
            return True
        
        return False
    
    def has_object_permission(self, request, view, obj):
        """
        Check if user has permission to access specific scheduling object
        """
        user = request.user
        user_type = getattr(user, 'user_type', None)
        
        # Admins can access all scheduling objects
        if user_type == 'admin':
            return True
        
        # Judges can access their own availability and hearings
        if user_type == 'judge':
            if hasattr(obj, 'judge'):
                return obj.judge == user
            elif hasattr(obj, 'assigned_judge'):
                return obj.assigned_judge == user
        
        # Clerks and registrars can access scheduling in their courts
        if user_type in ['clerk', 'registrar']:
            if hasattr(obj, 'court'):
                return obj.court in user.courts.all()
            elif hasattr(obj, 'courtroom'):
                return obj.courtroom.court in user.courts.all()
        
        # Lawyers can access hearings for their cases
        if user_type == 'lawyer':
            if hasattr(obj, 'case'):
                return (obj.case.plaintiff_lawyer == user or 
                       obj.case.defendant_lawyer == user)
        
        return False
