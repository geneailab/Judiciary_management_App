from django.contrib import admin
from .models import (
    AIModel, CaseAnalysis, DocumentAnalysis, PredictiveModel, 
    Prediction, AITrainingJob, AIRecommendation, AIPerformanceMetrics, AIServiceLog
)

@admin.register(AIModel)
class AIModelAdmin(admin.ModelAdmin):
    list_display = ['name', 'model_type', 'version', 'status', 'created_by', 'created_at']
    list_filter = ['model_type', 'status', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['created_at', 'updated_at', 'last_trained']
    filter_horizontal = []
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'model_type', 'version', 'description')
        }),
        ('Model Configuration', {
            'fields': ('model_path', 'configuration', 'performance_metrics')
        }),
        ('Status & Training', {
            'fields': ('status', 'last_trained')
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

@admin.register(CaseAnalysis)
class CaseAnalysisAdmin(admin.ModelAdmin):
    list_display = ['case', 'analysis_type', 'confidence_score', 'processing_time', 'created_at']
    list_filter = ['analysis_type', 'confidence_score', 'created_at']
    search_fields = ['case__case_number', 'case__title']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Analysis Details', {
            'fields': ('case', 'analysis_type', 'model_used')
        }),
        ('Results', {
            'fields': ('input_data', 'results', 'confidence_score', 'processing_time')
        }),
        ('Metadata', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        })
    )

@admin.register(DocumentAnalysis)
class DocumentAnalysisAdmin(admin.ModelAdmin):
    list_display = ['document', 'analysis_type', 'confidence_score', 'processing_time', 'created_at']
    list_filter = ['analysis_type', 'confidence_score', 'created_at']
    search_fields = ['document__title', 'document__case__case_number']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Analysis Details', {
            'fields': ('document', 'analysis_type', 'model_used')
        }),
        ('Results', {
            'fields': ('input_data', 'results', 'confidence_score', 'processing_time')
        }),
        ('Metadata', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        })
    )

@admin.register(PredictiveModel)
class PredictiveModelAdmin(admin.ModelAdmin):
    list_display = ['name', 'model_type', 'target_variable', 'accuracy', 'status', 'created_at']
    list_filter = ['model_type', 'status', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['created_at', 'updated_at', 'last_trained']
    
    fieldsets = (
        ('Model Information', {
            'fields': ('name', 'model_type', 'description', 'target_variable')
        }),
        ('Configuration', {
            'fields': ('model_path', 'configuration', 'hyperparameters')
        }),
        ('Performance', {
            'fields': ('accuracy', 'precision', 'recall', 'f1_score', 'performance_metrics')
        }),
        ('Status & Training', {
            'fields': ('status', 'last_trained')
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )

@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = ['model', 'content_type', 'object_id', 'predicted_value', 'confidence', 'created_at']
    list_filter = ['model', 'confidence', 'created_at']
    search_fields = ['model__name']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Prediction Details', {
            'fields': ('model', 'content_type', 'object_id')
        }),
        ('Results', {
            'fields': ('input_data', 'predicted_value', 'confidence', 'prediction_metadata')
        }),
        ('Metadata', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        })
    )

@admin.register(AITrainingJob)
class AITrainingJobAdmin(admin.ModelAdmin):
    list_display = ['job_name', 'model', 'status', 'progress', 'started_at', 'completed_at']
    list_filter = ['status', 'started_at', 'completed_at']
    search_fields = ['job_name', 'model__name']
    readonly_fields = ['started_at', 'completed_at', 'created_at']
    date_hierarchy = 'started_at'
    
    fieldsets = (
        ('Job Information', {
            'fields': ('job_name', 'model', 'description')
        }),
        ('Configuration', {
            'fields': ('training_config', 'hyperparameters', 'dataset_info')
        }),
        ('Status & Progress', {
            'fields': ('status', 'progress', 'current_epoch', 'total_epochs')
        }),
        ('Timing', {
            'fields': ('started_at', 'completed_at', 'estimated_completion')
        }),
        ('Results', {
            'fields': ('training_metrics', 'validation_metrics', 'error_log'),
            'classes': ('collapse',)
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at'),
            'classes': ('collapse',)
        })
    )

@admin.register(AIRecommendation)
class AIRecommendationAdmin(admin.ModelAdmin):
    list_display = ['recommendation_type', 'content_type', 'object_id', 'priority', 'is_implemented', 'created_at']
    list_filter = ['recommendation_type', 'priority', 'is_implemented', 'created_at']
    search_fields = ['recommendation_type', 'title']
    readonly_fields = ['created_at']
    date_hierarchy = 'created_at'
    
    fieldsets = (
        ('Recommendation Details', {
            'fields': ('recommendation_type', 'content_type', 'object_id', 'title')
        }),
        ('Content', {
            'fields': ('description', 'reasoning', 'expected_impact')
        }),
        ('Implementation', {
            'fields': ('priority', 'is_implemented', 'implementation_notes')
        }),
        ('Metadata', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        })
    )

@admin.register(AIPerformanceMetrics)
class AIPerformanceMetricsAdmin(admin.ModelAdmin):
    list_display = ['model', 'metric_type', 'value', 'timestamp']
    list_filter = ['model', 'metric_type', 'timestamp']
    search_fields = ['model__name']
    readonly_fields = ['timestamp']
    date_hierarchy = 'timestamp'
    
    fieldsets = (
        ('Metrics Information', {
            'fields': ('model', 'metric_type', 'value')
        }),
        ('Context', {
            'fields': ('context_data', 'metadata')
        }),
        ('Timing', {
            'fields': ('timestamp',),
            'classes': ('collapse',)
        })
    )

@admin.register(AIServiceLog)
class AIServiceLogAdmin(admin.ModelAdmin):
    list_display = ['service_name', 'operation', 'status', 'response_time', 'timestamp']
    list_filter = ['service_name', 'operation', 'status', 'timestamp']
    search_fields = ['service_name', 'operation', 'error_message']
    readonly_fields = ['timestamp']
    date_hierarchy = 'timestamp'
    
    fieldsets = (
        ('Service Information', {
            'fields': ('service_name', 'operation', 'status')
        }),
        ('Performance', {
            'fields': ('response_time', 'processing_time')
        }),
        ('Details', {
            'fields': ('request_data', 'response_data', 'error_message')
        }),
        ('Metadata', {
            'fields': ('timestamp',),
            'classes': ('collapse',)
        })
    )
