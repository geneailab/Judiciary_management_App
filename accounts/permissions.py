from rest_framework import permissions

class IsJudgeOrClerk(permissions.BasePermission):
    """
    Allow access only to judges and clerks
    """
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        user_type = getattr(request.user, 'user_type', None)
        return user_type in ['judge', 'clerk']

class IsAdminOrManager(permissions.BasePermission):
    """
    Allow access only to admins and managers
    """
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        user_type = getattr(request.user, 'user_type', None)
        return user_type in ['admin', 'registrar']

class IsJudge(permissions.BasePermission):
    """
    Allow access only to judges
    """
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        user_type = getattr(request.user, 'user_type', None)
        return user_type == 'judge'

class IsClerk(permissions.BasePermission):
    """
    Allow access only to clerks
    """
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        user_type = getattr(request.user, 'user_type', None)
        return user_type == 'clerk'

class IsLawyer(permissions.BasePermission):
    """
    Allow access only to lawyers
    """
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        user_type = getattr(request.user, 'user_type', None)
        return user_type == 'lawyer'

class IsCitizen(permissions.BasePermission):
    """
    Allow access only to citizens
    """
    
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        user_type = getattr(request.user, 'user_type', None)
        return user_type == 'citizen'


