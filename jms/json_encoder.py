import json
from django.db import models

class DjangoModelJSONEncoder(json.JSONEncoder):
    """
    Custom JSON encoder that handles Django model instances
    """
    def default(self, obj):
        if isinstance(obj, models.Model):
            # If the model has a to_json method, use it
            if hasattr(obj, 'to_json'):
                return obj.to_json()
            # Otherwise, return a basic representation
            return {
                'id': obj.id,
                'model': obj._meta.model_name,
                'app_label': obj._meta.app_label
            }
        return super().default(obj)
