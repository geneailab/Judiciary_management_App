from rest_framework import permissions

class PublicAccessPermission(permissions.BasePermission):
    """
    Permission class for public portal access
    Allows read access to public data without authentication
    """
    
    def has_permission(self, request, view):
        """
        Allow read access to public data
        Require authentication only for create/update/delete operations
        """
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # For non-safe methods (POST, PUT, DELETE), require authentication
        return request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        """
        Allow read access to public objects
        Require authentication for modifications
        """
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # For non-safe methods, require authentication
        return request.user.is_authenticated





