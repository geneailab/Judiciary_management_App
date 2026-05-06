from django.db import models
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from django.utils import timezone
import json

User = get_user_model()

class AIModel(models.Model):
    """AI model configurations and metadata"""
    MODEL_TYPES = [
        ('case_analysis', 'Case Analysis'),
        ('document_classification', 'Document Classification'),
        ('sentiment_analysis', 'Sentiment Analysis'),
        ('predictive_analytics', 'Predictive Analytics'),
        ('text_extraction', 'Text Extraction'),
        ('similarity_matching', 'Similarity Matching'),
        ('recommendation', 'Recommendation Engine'),
    ]
    
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('training', 'Training'),
        ('inactive', 'Inactive'),
        ('deprecated', 'Deprecated'),
    ]
    
    name = models.CharField(max_length=200)
    model_type = models.CharField(max_length=50, choices=MODEL_TYPES)
    version = models.CharField(max_length=50)
    description = models.TextField()
    model_path = models.CharField(max_length=500)  # Path to model file
    configuration = models.JSONField(default=dict)  # Model configuration
    performance_metrics = models.JSONField(default=dict)  # Accuracy, precision, recall, etc.
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='inactive')
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_trained = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'ai_models'
        unique_together = ['name', 'version']
        ordering = ['-created_at']

class CaseAnalysis(models.Model):
    """AI-powered case analysis results"""
    ANALYSIS_TYPES = [
        ('complexity_assessment', 'Complexity Assessment'),
        ('risk_evaluation', 'Risk Evaluation'),
        ('similar_case_finding', 'Similar Case Finding'),
        ('outcome_prediction', 'Outcome Prediction'),
        ('timeline_estimation', 'Timeline Estimation'),
        ('resource_requirements', 'Resource Requirements'),
    ]
    
    case = models.ForeignKey('cases.Case', on_delete=models.CASCADE)
    analysis_type = models.CharField(max_length=50, choices=ANALYSIS_TYPES)
    model_used = models.ForeignKey(AIModel, on_delete=models.CASCADE)
    input_data = models.JSONField(default=dict)  # Input data used for analysis
    results = models.JSONField(default=dict)  # Analysis results
    confidence_score = models.FloatField(default=0.0)  # Confidence in results (0-1)
    processing_time = models.FloatField(default=0.0)  # Time taken in seconds
    status = models.CharField(max_length=20, default='completed')  # completed, failed, processing
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'case_analyses'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['case', 'analysis_type']),
            models.Index(fields=['model_used', 'created_at']),
        ]

class DocumentAnalysis(models.Model):
    """AI-powered document analysis results"""
    ANALYSIS_TYPES = [
        ('classification', 'Document Classification'),
        ('extraction', 'Text Extraction'),
        ('summarization', 'Document Summarization'),
        ('sentiment', 'Sentiment Analysis'),
        ('key_phrases', 'Key Phrase Extraction'),
        ('entities', 'Named Entity Recognition'),
    ]
    
    document = models.ForeignKey('documents.Document', on_delete=models.CASCADE)
    analysis_type = models.CharField(max_length=50, choices=ANALYSIS_TYPES)
    model_used = models.ForeignKey(AIModel, on_delete=models.CASCADE)
    input_data = models.JSONField(default=dict)
    results = models.JSONField(default=dict)
    confidence_score = models.FloatField(default=0.0)
    processing_time = models.FloatField(default=0.0)
    status = models.CharField(max_length=20, default='completed')
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'document_analyses'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['document', 'analysis_type']),
            models.Index(fields=['model_used', 'created_at']),
        ]

class PredictiveModel(models.Model):
    """Predictive analytics models and results"""
    MODEL_TYPES = [
        ('case_outcome', 'Case Outcome Prediction'),
        ('case_duration', 'Case Duration Prediction'),
        ('resource_allocation', 'Resource Allocation Prediction'),
        ('workload_forecasting', 'Workload Forecasting'),
        ('risk_assessment', 'Risk Assessment'),
        ('performance_prediction', 'Performance Prediction'),
    ]
    
    name = models.CharField(max_length=200)
    model_type = models.CharField(max_length=50, choices=MODEL_TYPES)
    description = models.TextField()
    model_configuration = models.JSONField(default=dict)
    training_data_config = models.JSONField(default=dict)
    performance_metrics = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_trained = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'predictive_models'
        ordering = ['-created_at']

class Prediction(models.Model):
    """Individual predictions made by predictive models"""
    predictive_model = models.ForeignKey(PredictiveModel, on_delete=models.CASCADE)
    
    # Generic relation to any model
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    
    input_features = models.JSONField(default=dict)  # Input features used for prediction
    prediction_result = models.JSONField(default=dict)  # Prediction output
    confidence_score = models.FloatField(default=0.0)
    prediction_date = models.DateTimeField(auto_now_add=True)
    actual_outcome = models.JSONField(default=dict, blank=True)  # Actual outcome when available
    accuracy_verified = models.BooleanField(default=False)
    
    class Meta:
        db_table = 'predictions'
        ordering = ['-prediction_date']
        indexes = [
            models.Index(fields=['predictive_model', 'prediction_date']),
            models.Index(fields=['content_type', 'object_id']),
        ]

class AITrainingJob(models.Model):
    """AI model training jobs"""
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]
    
    model = models.ForeignKey(AIModel, on_delete=models.CASCADE)
    job_name = models.CharField(max_length=200)
    training_config = models.JSONField(default=dict)
    training_data = models.JSONField(default=dict)  # Training data configuration
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    progress = models.FloatField(default=0.0)  # Progress percentage
    start_time = models.DateTimeField(null=True, blank=True)
    end_time = models.DateTimeField(null=True, blank=True)
    results = models.JSONField(default=dict)  # Training results
    error_message = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ai_training_jobs'
        ordering = ['-created_at']

class AIRecommendation(models.Model):
    """AI-generated recommendations"""
    RECOMMENDATION_TYPES = [
        ('case_assignment', 'Case Assignment'),
        ('resource_allocation', 'Resource Allocation'),
        ('process_optimization', 'Process Optimization'),
        ('risk_mitigation', 'Risk Mitigation'),
        ('performance_improvement', 'Performance Improvement'),
        ('workflow_suggestion', 'Workflow Suggestion'),
    ]
    
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]
    
    recommendation_type = models.CharField(max_length=50, choices=RECOMMENDATION_TYPES)
    title = models.CharField(max_length=200)
    description = models.TextField()
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium')
    confidence_score = models.FloatField(default=0.0)
    
    # Generic relation to any model
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    
    recommendation_data = models.JSONField(default=dict)  # Detailed recommendation data
    reasoning = models.TextField()  # AI reasoning for the recommendation
    impact_assessment = models.JSONField(default=dict)  # Expected impact
    implementation_steps = models.JSONField(default=list)  # Steps to implement
    
    is_implemented = models.BooleanField(default=False)
    implemented_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    implemented_at = models.DateTimeField(null=True, blank=True)
    implementation_results = models.JSONField(default=dict)  # Results after implementation
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ai_recommendations'
        ordering = ['-priority', '-created_at']

class AIPerformanceMetrics(models.Model):
    """Performance metrics for AI models and services"""
    model = models.ForeignKey(AIModel, on_delete=models.CASCADE, null=True, blank=True)
    metric_name = models.CharField(max_length=100)
    metric_value = models.FloatField()
    metric_unit = models.CharField(max_length=50, blank=True)
    context = models.JSONField(default=dict)  # Additional context for the metric
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'ai_performance_metrics'
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['model', 'metric_name', 'timestamp']),
        ]

class AIServiceLog(models.Model):
    """Logs for AI service interactions"""
    SERVICE_TYPES = [
        ('case_analysis', 'Case Analysis'),
        ('document_analysis', 'Document Analysis'),
        ('prediction', 'Prediction'),
        ('recommendation', 'Recommendation'),
        ('training', 'Training'),
    ]
    
    service_type = models.CharField(max_length=50, choices=SERVICE_TYPES)
    model_used = models.ForeignKey(AIModel, on_delete=models.CASCADE, null=True, blank=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Request details
    request_data = models.JSONField(default=dict)
    request_timestamp = models.DateTimeField(auto_now_add=True)
    
    # Response details
    response_data = models.JSONField(default=dict)
    response_timestamp = models.DateTimeField(null=True, blank=True)
    
    # Performance metrics
    processing_time = models.FloatField(default=0.0)
    success = models.BooleanField(default=True)
    error_message = models.TextField(blank=True)
    
    # Additional metadata
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    
    class Meta:
        db_table = 'ai_service_logs'
        ordering = ['-request_timestamp']
        indexes = [
            models.Index(fields=['service_type', 'request_timestamp']),
            models.Index(fields=['model_used', 'request_timestamp']),
            models.Index(fields=['user', 'request_timestamp']),
        ]
