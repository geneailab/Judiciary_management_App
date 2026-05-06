from django.utils import timezone
from django.core.cache import cache
from django.db.models import Count, Q
from datetime import datetime, timedelta
import json

def log_public_access(request, resource_type, resource_id=None):
    """
    Log public access to resources for analytics
    """
    from .models import PublicAccessLog
    
    try:
        PublicAccessLog.objects.create(
            ip_address=request.META.get('REMOTE_ADDR', ''),
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
            resource_type=resource_type,
            resource_id=resource_id,
            accessed_at=timezone.now()
        )
    except Exception as e:
        # Log error but don't fail the request
        print(f"Error logging public access: {e}")

def check_rate_limit(request, limit_type, max_requests=100, window_minutes=60):
    """
    Check rate limiting for public API access
    """
    ip_address = request.META.get('REMOTE_ADDR', '')
    cache_key = f"rate_limit:{limit_type}:{ip_address}"
    
    # Get current request count
    current_count = cache.get(cache_key, 0)
    
    if current_count >= max_requests:
        return False, f"Rate limit exceeded. Maximum {max_requests} requests per {window_minutes} minutes."
    
    # Increment counter
    cache.set(cache_key, current_count + 1, window_minutes * 60)
    
    return True, f"Requests remaining: {max_requests - current_count - 1}"

def generate_public_statistics():
    """
    Generate public statistics for the portal
    """
    from cases.models import Case
    from scheduling.models import Hearing
    from documents.models import Document
    from accounts.models import User
    
    # Cache statistics for 1 hour
    cache_key = "public_statistics"
    cached_stats = cache.get(cache_key)
    
    if cached_stats:
        return cached_stats
    
    try:
        # Calculate statistics
        stats = {
            'total_cases': Case.objects.filter(is_public=True).count(),
            'active_cases': Case.objects.filter(
                is_public=True,
                status__in=['filed', 'in_progress']
            ).count(),
            'completed_cases': Case.objects.filter(
                is_public=True,
                status='closed'
            ).count(),
            'total_hearings': Hearing.objects.filter(
                case__is_public=True
            ).count(),
            'upcoming_hearings': Hearing.objects.filter(
                case__is_public=True,
                scheduled_date__gte=timezone.now(),
                status='scheduled'
            ).count(),
            'total_documents': Document.objects.filter(
                case__is_public=True,
                is_public=True
            ).count(),
            'active_judges': User.objects.filter(
                user_type='judge',
                is_active=True
            ).count(),
            'total_courts': Case.objects.filter(
                is_public=True
            ).values('court').distinct().count(),
        }
        
        # Cache the statistics
        cache.set(cache_key, stats, 3600)  # 1 hour
        
        return stats
        
    except Exception as e:
        # Return basic stats if there's an error
        return {
            'total_cases': 0,
            'active_cases': 0,
            'completed_cases': 0,
            'total_hearings': 0,
            'upcoming_hearings': 0,
            'total_documents': 0,
            'active_judges': 0,
            'total_courts': 0,
            'error': str(e)
        }

def get_public_case_summary(case):
    """
    Generate a public summary of a case
    """
    if not case.is_public:
        return None
    
    return {
        'case_number': case.case_number,
        'title': case.title,
        'case_type': case.case_type,
        'status': case.status,
        'filing_date': case.filing_date,
        'court_name': case.court.name if case.court else None,
        'parties': [
            {
                'name': party.name,
                'party_type': party.party_type,
                'lawyer_name': party.lawyer.get_full_name() if party.lawyer else None
            }
            for party in case.parties.all()
        ],
        'next_hearing': None  # Will be populated if there's a public hearing
    }

def get_public_hearing_summary(hearing):
    """
    Generate a public summary of a hearing
    """
    if not hearing.case or not hearing.case.is_public:
        return None
    
    return {
        'hearing_id': hearing.id,
        'case_number': hearing.case.case_number,
        'case_title': hearing.case.title,
        'hearing_type': hearing.hearing_type.name,
        'scheduled_date': hearing.scheduled_date,
        'start_time': hearing.start_time,
        'end_time': hearing.end_time,
        'status': hearing.status,
        'courtroom': hearing.courtroom.name if hearing.courtroom else None,
        'court_name': hearing.courtroom.court.name if hearing.courtroom else None,
        'is_public': hearing.is_public
    }

def validate_public_access(request, resource_type, resource_id):
    """
    Validate if a resource can be accessed publicly
    """
    # Check if the resource is marked as public
    if resource_type == 'case':
        from cases.models import Case
        try:
            case = Case.objects.get(id=resource_id)
            return case.is_public
        except Case.DoesNotExist:
            return False
    
    elif resource_type == 'hearing':
        from scheduling.models import Hearing
        try:
            hearing = Hearing.objects.get(id=resource_id)
            return hearing.is_public and hearing.case.is_public
        except Hearing.DoesNotExist:
            return False
    
    elif resource_type == 'document':
        from documents.models import Document
        try:
            document = Document.objects.get(id=resource_id)
            return document.is_public and document.case.is_public
        except Document.DoesNotExist:
            return False
    
    return False





