from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q, Count
from django.core.cache import cache
from django.http import HttpResponse, Http404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from datetime import datetime, timedelta
import logging

from cases.models import Case, CaseType
from courts.models import Court
from scheduling.models import Hearing, HearingType
from documents.models import Document
from .models import (
    PublicNotice, PublicFAQ, PublicForm, PublicStatistics,
    PublicFeedback, PublicAccessLog
)
from .serializers import (
    PublicCaseSearchSerializer, PublicCaseDetailSerializer,
    PublicHearingSerializer, PublicNoticeSerializer,
    CourtStatisticsSerializer, SearchSuggestionSerializer,
    PublicPortalHealthSerializer
)
from .permissions import PublicAccessPermission
from .utils import log_public_access, check_rate_limit, generate_public_statistics

logger = logging.getLogger(__name__)

class PublicPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100

class PublicCaseViewSet(viewsets.ReadOnlyModelViewSet):
    """Public access to case information"""
    serializer_class = PublicCaseSearchSerializer
    permission_classes = [PublicAccessPermission]
    pagination_class = PublicPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['case_type', 'court', 'status']
    search_fields = ['case_number', 'title']
    ordering = ['-filing_date']
    
    def get_queryset(self):
        """Return only public, non-sensitive cases"""
        return Case.objects.filter(
            is_public=True,
            is_sensitive=False
        ).select_related('case_type', 'court')
    
    def list(self, request, *args, **kwargs):
        """List cases with rate limiting and logging"""
        # Check rate limit
        if not check_rate_limit(request, 'case_search', limit=100, window=3600):
            return Response(
                {'error': 'Rate limit exceeded. Please try again later.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        
        # Log access
        log_public_access(
            request=request,
            access_type='case_search',
            resource_type='case',
            search_query=request.GET.get('search', ''),
            filters_applied=dict(request.GET)
        )
        
        return super().list(request, *args, **kwargs)
    
    def retrieve(self, request, *args, **kwargs):
        """Retrieve specific case with logging"""
        # Check rate limit
        if not check_rate_limit(request, 'case_view', limit=200, window=3600):
            return Response(
                {'error': 'Rate limit exceeded. Please try again later.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        
        instance = self.get_object()
        
        # Log access
        log_public_access(
            request=request,
            access_type='case_view',
            resource_type='case',
            resource_id=instance.case_number
        )
        
        return super().retrieve(request, *args, **kwargs)
    
    @action(detail=False, methods=['post'])
    def search(self, request):
        """Advanced case search"""
        serializer = PublicCaseSearchSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        # Check rate limit
        if not check_rate_limit(request, 'case_search', limit=50, window=3600):
            return Response(
                {'error': 'Rate limit exceeded. Please try again later.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        
        data = serializer.validated_data
        queryset = self.get_queryset()
        
        # Apply filters
        if data.get('query'):
            queryset = queryset.filter(
                Q(case_number__icontains=data['query']) |
                Q(title__icontains=data['query'])
            )
        
        if data.get('case_number'):
            queryset = queryset.filter(case_number__iexact=data['case_number'])
        
        if data.get('case_type'):
            queryset = queryset.filter(case_type__name__icontains=data['case_type'])
        
        if data.get('court'):
            queryset = queryset.filter(
                Q(court__name__icontains=data['court']) |
                Q(court__id=data['court']) if data['court'].isdigit() else Q()
            )
        
        if data.get('status'):
            queryset = queryset.filter(status=data['status'])
        
        if data.get('filing_date_from'):
            queryset = queryset.filter(filing_date__gte=data['filing_date_from'])
        
        if data.get('filing_date_to'):
            queryset = queryset.filter(filing_date__lte=data['filing_date_to'])
        
        # Pagination
        page = data.get('page', 1)
        page_size = data.get('page_size', 20)
        
        paginator = PublicPagination()
        paginator.page_size = page_size
        result_page = paginator.paginate_queryset(queryset, request)
        
        # Log search
        log_public_access(
            request=request,
            access_type='case_search',
            resource_type='case',
            search_query=data.get('query', ''),
            filters_applied=data,
            results_count=queryset.count()
        )
        
        serializer = self.get_serializer(result_page, many=True)
        return paginator.get_paginated_response(serializer.data)

class PublicHearingViewSet(viewsets.ReadOnlyModelViewSet):
    """Public access to hearing schedules"""
    serializer_class = PublicHearingSerializer
    permission_classes = [PublicAccessPermission]
    pagination_class = PublicPagination
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['courtroom__court', 'hearing_type', 'status']
    ordering = ['scheduled_date', 'scheduled_start_time']
    
    def get_queryset(self):
        """Return only public hearings"""
        return Hearing.objects.filter(
            is_public=True,
            case__is_public=True,
            case__is_sensitive=False
        ).select_related('case', 'hearing_type', 'courtroom', 'judge')
    
    @action(detail=False, methods=['get'])
    def calendar(self, request):
        """Get hearing calendar for public display"""
        # Check rate limit
        if not check_rate_limit(request, 'hearing_calendar', limit=100, window=3600):
            return Response(
                {'error': 'Rate limit exceeded. Please try again later.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        
        # Get date range
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')
        
        if not date_from:
            date_from = timezone.now().date()
        else:
            date_from = datetime.strptime(date_from, '%Y-%m-%d').date()
        
        if not date_to:
            date_to = date_from + timedelta(days=30)  # Default 30 days
        else:
            date_to = datetime.strptime(date_to, '%Y-%m-%d').date()
        
        # Limit date range to prevent abuse
        if (date_to - date_from).days > 90:
            return Response(
                {'error': 'Date range cannot exceed 90 days'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        queryset = self.get_queryset().filter(
            scheduled_date__range=[date_from, date_to]
        )
        
        # Group by date
        calendar_data = {}
        for hearing in queryset:
            date_str = hearing.scheduled_date.strftime('%Y-%m-%d')
            if date_str not in calendar_data:
                calendar_data[date_str] = []
            
            calendar_data[date_str].append({
                'case_number': hearing.case.case_number,
                'case_title': hearing.case.title if not hearing.case.is_sensitive else 'Sensitive Case',
                'hearing_type': hearing.hearing_type.name,
                'start_time': hearing.scheduled_start_time.strftime('%H:%M'),
                'end_time': hearing.scheduled_end_time.strftime('%H:%M'),
                'courtroom': str(hearing.courtroom),
                'status': hearing.status
            })
        
        # Log access
        log_public_access(
            request=request,
            access_type='hearing_view',
            resource_type='hearing_calendar',
            filters_applied={'date_from': str(date_from), 'date_to': str(date_to)},
            results_count=queryset.count()
        )
        
        return Response({
            'date_from': date_from,
            'date_to': date_to,
            'calendar': calendar_data,
            'total_hearings': queryset.count()
        })

# PublicDocumentViewSet removed - serializer not available
# class PublicDocumentViewSet(viewsets.ReadOnlyModelViewSet):
#     """Public access to documents"""
#     serializer_class = PublicDocumentSerializer
#     permission_classes = [PublicAccessPermission]
#     pagination_class = PublicPagination
#     filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
#     filterset_fields = ['document_type', 'case']
#     search_fields = ['title', 'case__case_number']
#     ordering = ['-created_at']
#     
#     def get_queryset(self):
#         """Return only public documents"""
#         return Document.objects.filter(
#             confidentiality_level='public',
#             case__is_public=True,
#             case__is_sensitive=False,
#             status='approved'
#         ).select_related('case', 'document_type')
#     
#     @action(detail=True, methods=['get'])
#     def download(self, request, pk=None):
#         """Download public document"""
#         # Check rate limit
#         if not check_rate_limit(request, 'document_download', limit=50, window=3600):
#             return Response(
#                 {'error': 'Rate limit exceeded. Please try again later.'},
#                 status=status.HTTP_429_TOO_MANY_REQUESTS
#             )
#         
#         document = self.get_object()
#         
#         # Log access
#         log_public_access(
#             request=request,
#             access_type='document_view',
#             resource_type='document',
#             resource_id=str(document.id)
#         )
#         
#         try:
#             response = HttpResponse(document.file.read(), content_type='application/octet-stream')
#             response['Content-Disposition'] = f'attachment; filename="{document.title}"'
#             return response
#         except FileNotFoundError:
#             raise Http404("Document file not found")

class PublicNoticeViewSet(viewsets.ReadOnlyModelViewSet):
    """Public notices and announcements"""
    serializer_class = PublicNoticeSerializer
    permission_classes = [PublicAccessPermission]
    pagination_class = PublicPagination
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['notice_type', 'priority']
    ordering = ['-priority', '-effective_date']
    
    def get_queryset(self):
        """Return current active notices"""
        now = timezone.now()
        return PublicNotice.objects.filter(
            is_active=True,
            effective_date__lte=now
        ).filter(
            Q(expiry_date__isnull=True) | Q(expiry_date__gt=now)
        )
    
    @action(detail=False, methods=['get'])
    def homepage(self, request):
        """Get notices for homepage display"""
        notices = self.get_queryset().filter(show_on_homepage=True)[:5]
        serializer = self.get_serializer(notices, many=True)
        return Response(serializer.data)

# PublicFAQViewSet removed - serializer not available
# class PublicFAQViewSet(viewsets.ReadOnlyModelViewSet):
#     """Public FAQ system"""
#     serializer_class = PublicFAQSerializer
#     permission_classes = [PublicAccessPermission]
#     pagination_class = PublicPagination
#     filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
#     filterset_fields = ['category', 'is_featured']
#     search_fields = ['question', 'answer']
#     ordering = ['category', 'order']
#     
#     def get_queryset(self):
#         return PublicFAQ.objects.filter(is_active=True)
#     
#     def retrieve(self, request, *args, **kwargs):
#         """Increment view count when FAQ is accessed"""
#         instance = self.get_object()
#         instance.view_count += 1
#         instance.save(update_fields=['view_count'])
#         return super().retrieve(request, *args, **kwargs)
#     
#     @action(detail=True, methods=['post'])
#     def vote_helpful(self, request, pk=None):
#         """Vote if FAQ was helpful"""
#         faq = self.get_object()
#         vote_type = request.data.get('helpful', True)
#         
#         if vote_type:
#             faq.helpful_votes += 1
#         else:
#             faq.not_helpful_votes += 1
#         
#         faq.save()
#         
#         return Response({
#             'helpful_votes': faq.helpful_votes,
#             'not_helpful_votes': faq.not_helpful_votes,
#             'helpfulness_ratio': faq.helpfulness_ratio()
#         })

# PublicFormViewSet removed - serializer not available
# class PublicFormViewSet(viewsets.ReadOnlyModelViewSet):
#     """Public forms and documents"""
#     serializer_class = PublicFormSerializer
#     permission_classes = [PublicAccessPermission]
#     pagination_class = PublicPagination
#     filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
#     filterset_fields = ['category']
#     search_fields = ['title', 'description']
#     ordering = ['category', 'title']
#     
#     def get_queryset(self):
#         return PublicForm.objects.filter(is_active=True)
#     
#     @action(detail=True, methods=['get'])
#     def download(self, request, pk=None):
#         """Download form"""
#         # Check rate limit
#         if not check_rate_limit(request, 'form_download', limit=100, window=3600):
#             return Response(
#                 {'error': 'Rate limit exceeded. Please try again later.'},
#                 status=status.HTTP_429_TOO_MANY_REQUESTS
#             )
#         
#         form = self.get_object()
#         
#         # Increment download count
#         form.download_count += 1
#         form.save(update_fields=['download_count'])
#         
#         # Log access
#         log_public_access(
#             request=request,
#             access_type='document_view',
#             resource_type='form',
#             resource_id=str(form.id)
#         )
#         
#         try:
#             response = HttpResponse(form.form_file.read(), content_type='application/octet-stream')
#             response['Content-Disposition'] = f'attachment; filename="{form.title}.pdf"'
#             return response
#         except FileNotFoundError:
#             raise Http404("Form file not found")

# PublicStatisticsViewSet removed - serializer not available
# class PublicStatisticsViewSet(viewsets.ReadOnlyModelViewSet):
#     """Public statistics and reports"""
#     serializer_class = PublicStatisticsSerializer
#     permission_classes = [PublicAccessPermission]
#     filter_backends = [DjangoFilterBackend, OrderingFilter]
#     filterset_fields = ['stat_type']
#     ordering = ['-period_start']
#     
#     def get_queryset(self):
#         """Return non-expired statistics"""
#         return PublicStatistics.objects.filter(
#             expires_at__gt=timezone.now()
#         )
#     
#     @action(detail=False, methods=['get'])
#     def dashboard(self, request):
#         """Get dashboard statistics"""
#         # Check cache first
#         cache_key = 'public_dashboard_stats'
#         cached_stats = cache.get(cache_key)
#         
#         if cached_stats:
#             return Response(cached_stats)
#         
#         # Generate fresh statistics
#         stats = generate_public_statistics()
#         
#         # Cache for 1 hour
#         cache.set(cache_key, stats, 3600)
#         
#         # Log access
#         log_public_access(
#             request=request,
#             access_type='statistics_view',
#             resource_type='dashboard'
#         )
#         
#         return Response(stats)

# PublicFeedbackViewSet removed - serializer not available
# class PublicFeedbackViewSet(viewsets.ModelViewSet):
#     """Public feedback submission"""
#     queryset = PublicFeedback.objects.all()
#     serializer_class = PublicFeedbackSerializer
#     permission_classes = [PublicAccessPermission]
#     
#     def create(self, request, *args, **kwargs):
#         """Submit feedback with rate limiting"""
#         # Check rate limit
#         if not check_rate_limit(request, 'feedback_submit', limit=10, window=3600):
#             return Response(
#                 {'error': 'Rate limit exceeded. Please try again later.'},
#                 status=status.HTTP_429_TOO_MANY_REQUESTS
#             )
#         
#         return super().create(request, *args, **kwargs)

@api_view(['GET'])
@permission_classes([PublicAccessPermission])
def public_search(request):
    """Global public search across cases, hearings, and documents"""
    query = request.GET.get('q', '').strip()
    if not query or len(query) < 3:
        return Response(
            {'error': 'Search query must be at least 3 characters long'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    # Check rate limit
    if not check_rate_limit(request, 'global_search', limit=50, window=3600):
        return Response(
            {'error': 'Rate limit exceeded. Please try again later.'},
            status=status.HTTP_429_TOO_MANY_REQUESTS
        )
    
    results = {
        'cases': [],
        'hearings': [],
        'documents': [],
        'total_results': 0
    }
    
    # Search cases
    cases = Case.objects.filter(
        Q(case_number__icontains=query) | Q(title__icontains=query),
        is_public=True,
        is_sensitive=False
    )[:10]
    
    results['cases'] = PublicCaseSearchSerializer(cases, many=True).data
    
    # Search hearings
    hearings = Hearing.objects.filter(
        Q(case__case_number__icontains=query) | Q(case__title__icontains=query),
        case__is_public=True,
        case__is_sensitive=False
    )[:10]
    
    results['hearings'] = PublicHearingSerializer(hearings, many=True).data
    
    # Search documents
    documents = Document.objects.filter(
        Q(title__icontains=query) | Q(case__case_number__icontains=query),
        confidentiality_level='public',
        case__is_public=True,
        case__is_sensitive=False,
        status='approved'
    )[:10]
    
    # results['documents'] = PublicDocumentSerializer(documents, many=True).data  # Serializer not available
    results['documents'] = []  # Placeholder - no document serializer available
    
    results['total_results'] = len(results['cases']) + len(results['hearings']) + len(results['documents'])
    
    # Log search
    log_public_access(
        request=request,
        access_type='case_search',
        resource_type='global_search',
        search_query=query,
        results_count=results['total_results']
    )
    
    return Response(results)

@api_view(['GET'])
@permission_classes([PublicAccessPermission])
def court_directory(request):
    """Public court directory"""
    courts = Court.objects.filter(is_active=True).order_by('court_level', 'name')
    
    directory = []
    for court in courts:
        directory.append({
            'id': court.id,
            'name': court.name,
            'court_type': court.get_court_type_display(),
            'court_level': court.get_court_level_display(),
            'location': court.location,
            'address': court.address,
            'phone_number': court.phone_number,
            'email': court.email
        })
    
    return Response({
        'courts': directory,
        'total_courts': len(directory)
    })
