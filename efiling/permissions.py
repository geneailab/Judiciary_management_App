from rest_framework import permissions

class EFilingPermission(permissions.BasePermission):
    """
    Custom permission class for e-filing operations
    """
    
    def has_permission(self, request, view):
        """
        Check if user has permission to access e-filing endpoints
        """
        # Allow authenticated users to access e-filing
        if not request.user.is_authenticated:
            return False
        
        # Check user type permissions
        user_type = getattr(request.user, 'user_type', None)
        
        if user_type in ['admin', 'citizen', 'lawyer', 'clerk', 'judge', 'registrar']:
            return True
        
        return False
    
    def has_object_permission(self, request, view, obj):
        """
        Check if user has permission to access specific e-filing object
        """
        user = request.user
        user_type = getattr(user, 'user_type', None)
        
        # Admins can access all e-filings
        if user_type == 'admin':
            return True
        
        # Citizens can only access their own e-filings
        if user_type == 'citizen':
            return obj.created_by == user
        
        # Lawyers can access their own e-filings and those they represent
        if user_type == 'lawyer':
            return obj.created_by == user or obj.lawyer == user
        
        # Clerks can access e-filings assigned to them or in their courts
        if user_type == 'clerk':
            return (obj.assigned_clerk == user or 
                   obj.court in user.courts.all())
        
        # Judges and registrars can access e-filings in their courts
        if user_type in ['judge', 'registrar']:
            return obj.court in user.courts.all()
        
        return False
