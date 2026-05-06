"""
Database routers for separating data by domain
This enables microservice-like database separation while maintaining Django's ORM
"""

class CaseManagementRouter:
    """
    Router for case management related models
    """
    
    def db_for_read(self, model, **hints):
        """Route read operations for case management models"""
        if model._meta.app_label in ['cases', 'courts']:
            return 'case_management'
        return None
    
    def db_for_write(self, model, **hints):
        """Route write operations for case management models"""
        if model._meta.app_label in ['cases', 'courts']:
            return 'case_management'
        return None
    
    def allow_relation(self, obj1, obj2, **hints):
        """Allow relations between case management models"""
        if (obj1._meta.app_label in ['cases', 'courts'] and 
            obj2._meta.app_label in ['cases', 'courts']):
            return True
        return None
    
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """Allow migrations for case management models"""
        if app_label in ['cases', 'courts']:
            return db == 'case_management'
        return None

class DocumentManagementRouter:
    """
    Router for document management related models
    """
    
    def db_for_read(self, model, **hints):
        """Route read operations for document management models"""
        if model._meta.app_label == 'documents':
            return 'document_management'
        return None
    
    def db_for_write(self, model, **hints):
        """Route write operations for document management models"""
        if model._meta.app_label == 'documents':
            return 'document_management'
        return None
    
    def allow_relation(self, obj1, obj2, **hints):
        """Allow relations between document management models"""
        if (obj1._meta.app_label == 'documents' and 
            obj2._meta.app_label == 'documents'):
            return True
        return None
    
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """Allow migrations for document management models"""
        if app_label == 'documents':
            return db == 'document_management'
        return None

class EFilingRouter:
    """
    Router for e-filing related models
    """
    
    def db_for_read(self, model, **hints):
        """Route read operations for e-filing models"""
        if model._meta.app_label == 'efiling':
            return 'efiling'
        return None
    
    def db_for_write(self, model, **hints):
        """Route write operations for e-filing models"""
        if model._meta.app_label == 'efiling':
            return 'efiling'
        return None
    
    def allow_relation(self, obj1, obj2, **hints):
        """Allow relations between e-filing models"""
        if (obj1._meta.app_label == 'efiling' and 
            obj2._meta.app_label == 'efiling'):
            return True
        return None
    
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """Allow migrations for e-filing models"""
        if app_label == 'efiling':
            return db == 'efiling'
        return None

class SchedulingRouter:
    """
    Router for scheduling related models
    """
    
    def db_for_read(self, model, **hints):
        """Route read operations for scheduling models"""
        if model._meta.app_label == 'scheduling':
            return 'scheduling'
        return None
    
    def db_for_write(self, model, **hints):
        """Route write operations for scheduling models"""
        if model._meta.app_label == 'scheduling':
            return 'scheduling'
        return None
    
    def allow_relation(self, obj1, obj2, **hints):
        """Allow relations between scheduling models"""
        if (obj1._meta.app_label == 'scheduling' and 
            obj2._meta.app_label == 'scheduling'):
            return True
        return None
    
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """Allow migrations for scheduling models"""
        if app_label == 'scheduling':
            return db == 'scheduling'
        return None

class WorkflowRouter:
    """
    Router for workflow related models
    """
    
    def db_for_read(self, model, **hints):
        """Route read operations for workflow models"""
        if model._meta.app_label == 'workflows':
            return 'workflows'
        return None
    
    def db_for_write(self, model, **hints):
        """Route write operations for workflow models"""
        if model._meta.app_label == 'workflows':
            return 'workflows'
        return None
    
    def allow_relation(self, obj1, obj2, **hints):
        """Allow relations between workflow models"""
        if (obj1._meta.app_label == 'workflows' and 
            obj2._meta.app_label == 'workflows'):
            return True
        return None
    
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """Allow migrations for workflow models"""
        if app_label == 'workflows':
            return db == 'workflows'
        return None

class AnalyticsRouter:
    """
    Router for analytics and reporting related models
    """
    
    def db_for_read(self, model, **hints):
        """Route read operations for analytics models"""
        if model._meta.app_label in ['reporting', 'analytics']:
            return 'analytics'
        return None
    
    def db_for_write(self, model, **hints):
        """Route write operations for analytics models"""
        if model._meta.app_label in ['reporting', 'analytics']:
            return 'analytics'
        return None
    
    def allow_relation(self, obj1, obj2, **hints):
        """Allow relations between analytics models"""
        if (obj1._meta.app_label in ['reporting', 'analytics'] and 
            obj2._meta.app_label in ['reporting', 'analytics']):
            return True
        return None
    
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """Allow migrations for analytics models"""
        if app_label in ['reporting', 'analytics']:
            return db == 'analytics'
        return None

class AuditRouter:
    """
    Router for audit and logging related models
    """
    
    def db_for_read(self, model, **hints):
        """Route read operations for audit models"""
        if model._meta.app_label in ['accounts'] and 'AuditLog' in model.__name__:
            return 'audit'
        return None
    
    def db_for_write(self, model, **hints):
        """Route write operations for audit models"""
        if model._meta.app_label in ['accounts'] and 'AuditLog' in model.__name__:
            return 'audit'
        return None
    
    def allow_relation(self, obj1, obj2, **hints):
        """Allow relations between audit models"""
        if (obj1._meta.app_label in ['accounts'] and 'AuditLog' in obj1.__class__.__name__ and
            obj2._meta.app_label in ['accounts'] and 'AuditLog' in obj2.__class__.__name__):
            return True
        return None
    
    def allow_migrate(self, db, app_label, model_name=None, **hints):
        """Allow migrations for audit models"""
        if app_label in ['accounts'] and model_name == 'AuditLog':
            return db == 'audit'
        return None
