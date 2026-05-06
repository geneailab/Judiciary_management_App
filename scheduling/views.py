from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from datetime import datetime, timedelta

from .models import (
    HearingType, JudgeAvailability, CourtRoomBooking, Hearing,
    HearingAttendee, HearingDocument, CalendarEvent, SchedulingConflict
)
from .serializers import (
    HearingTypeSerializer, JudgeAvailabilitySerializer, CourtRoomBookingSerializer,
    HearingSerializer, HearingAttendeeSerializer, HearingDocumentSerializer,
    CalendarEventSerializer, SchedulingConflictSerializer, HearingCreateSerializer
)
from .utils import detect_scheduling_conflicts, send_hearing_notifications
from .permissions import SchedulingPermission

class HearingTypeViewSet(viewsets.ModelViewSet):
    queryset = HearingType.objects.filter(is_active=True)
    serializer_class = HearingTypeSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'description']
    ordering = ['name']

class JudgeAvailabilityViewSet(viewsets.ModelViewSet):
    serializer_class = JudgeAvailabilitySerializer
    permission_classes = [permissions.IsAuthenticated, SchedulingPermission]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['judge', 'date', 'status']
    ordering = ['date', 'start_time']
    
    def get_queryset(self):
        user = self.request.user
        if user.user_type == 'judge':
            return JudgeAvailability.objects.filter(judge=user)
        elif user.user_type in ['admin', 'clerk', 'registrar']:
            return JudgeAvailability.objects.all()
        else:
            # Lawyers and others can only view availability
            return JudgeAvailability.objects.filter(status='available')
    
    @action(detail=False, methods=['get'])
    def judge_schedule(self, request):
        """Get judge's schedule for a specific date range"""
        judge_id = request.query_params.get('judge_id')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        if not all([judge_id, start_date, end_date]):
            return Response(
                {'error': 'judge_id, start_date, and end_date are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        except ValueError:
            return Response(
                {'error': 'Invalid date format. Use YYYY-MM-DD'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        availability = self.get_queryset().filter(
            judge_id=judge_id,
            date__range=[start_date, end_date]
        )
        
        serializer = self.get_serializer(availability, many=True)
        return Response(serializer.data)

class CourtRoomBookingViewSet(viewsets.ModelViewSet):
    serializer_class = CourtRoomBookingSerializer
    permission_classes = [permissions.IsAuthenticated, SchedulingPermission]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['courtroom', 'date', 'status']
    ordering = ['date', 'start_time']
    
    def get_queryset(self):
        user = self.request.user
        if user.user_type in ['admin', 'clerk', 'registrar']:
            return CourtRoomBooking.objects.all()
        else:
            return CourtRoomBooking.objects.filter(booked_by=user)
    
    @action(detail=False, methods=['get'])
    def availability(self, request):
        """Check courtroom availability for a specific date"""
        courtroom_id = request.query_params.get('courtroom_id')
        date = request.query_params.get('date')
        
        if not all([courtroom_id, date]):
            return Response(
                {'error': 'courtroom_id and date are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            date = datetime.strptime(date, '%Y-%m-%d').date()
        except ValueError:
            return Response(
                {'error': 'Invalid date format. Use YYYY-MM-DD'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        bookings = CourtRoomBooking.objects.filter(
            courtroom_id=courtroom_id,
            date=date,
            status__in=['tentative', 'confirmed']
        ).order_by('start_time')
        
        serializer = self.get_serializer(bookings, many=True)
        return Response({
            'date': date,
            'courtroom_id': courtroom_id,
            'bookings': serializer.data
        })

class HearingViewSet(viewsets.ModelViewSet):
    serializer_class = HearingSerializer
    permission_classes = [permissions.IsAuthenticated, SchedulingPermission]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['case', 'judge', 'courtroom', 'status', 'priority', 'scheduled_date']
    search_fields = ['case__case_number', 'case__title', 'agenda']
    ordering = ['scheduled_date', 'scheduled_start_time']
    
    def get_queryset(self):
        user = self.request.user
        queryset = Hearing.objects.all()
        
        if user.user_type == 'judge':
            queryset = queryset.filter(judge=user)
        elif user.user_type == 'clerk':
            queryset = queryset.filter(
                Q(clerk=user) | Q(courtroom__court__in=user.courts.all())
            )
        elif user.user_type == 'lawyer':
            queryset = queryset.filter(
                Q(case__plaintiff_lawyer=user) | 
                Q(case__defendant_lawyer=user) |
                Q(case__parties__lawyer=user)
            )
        elif user.user_type == 'citizen':
            queryset = queryset.filter(
                case__parties__lawyer=user,
                is_public=True
            )
        
        return queryset.distinct()
    
    def get_serializer_class(self):
        if self.action == 'create':
            return HearingCreateSerializer
        return HearingSerializer
    
    def perform_create(self, serializer):
        hearing = serializer.save()
        
        # Detect scheduling conflicts
        conflicts = detect_scheduling_conflicts(hearing)
        if conflicts:
            # Log conflicts but don't prevent creation
            for conflict in conflicts:
                SchedulingConflict.objects.create(**conflict)
    
    @action(detail=True, methods=['post'])
    def add_attendee(self, request, pk=None):
        """Add attendee to hearing"""
        hearing = self.get_object()
        
        attendee_data = request.data.copy()
        attendee_data['hearing'] = hearing.id
        
        serializer = HearingAttendeeSerializer(data=attendee_data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def update_status(self, request, pk=None):
        """Update hearing status"""
        hearing = self.get_object()
        new_status = request.data.get('status')
        
        if new_status not in dict(Hearing.HEARING_STATUS):
            return Response(
                {'error': 'Invalid status'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        hearing.status = new_status
        
        # Handle specific status changes
        if new_status == 'in_progress':
            hearing.actual_start_time = timezone.now().time()
        elif new_status == 'completed':
            hearing.actual_end_time = timezone.now().time()
        elif new_status == 'adjourned':
            hearing.adjournment_reason = request.data.get('adjournment_reason', '')
            hearing.next_hearing_date = request.data.get('next_hearing_date')
        
        hearing.save()
        
        serializer = self.get_serializer(hearing)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def send_notifications(self, request, pk=None):
        """Send notifications to hearing attendees"""
        hearing = self.get_object()
        
        try:
            send_hearing_notifications(hearing)
            hearing.notifications_sent = True
            hearing.save()
            
            return Response({'message': 'Notifications sent successfully'})
        except Exception as e:
            return Response(
                {'error': f'Failed to send notifications: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    @action(detail=False, methods=['get'])
    def calendar(self, request):
        """Get calendar view of hearings"""
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        if not all([start_date, end_date]):
            return Response(
                {'error': 'start_date and end_date are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        except ValueError:
            return Response(
                {'error': 'Invalid date format. Use YYYY-MM-DD'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        hearings = self.get_queryset().filter(
            scheduled_date__range=[start_date, end_date]
        )
        
        serializer = self.get_serializer(hearings, many=True)
        return Response(serializer.data)

class CalendarEventViewSet(viewsets.ModelViewSet):
    serializer_class = CalendarEventSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['user', 'event_type', 'is_all_day']
    ordering = ['start_datetime']
    
    def get_queryset(self):
        user = self.request.user
        if user.user_type == 'admin':
            return CalendarEvent.objects.all()
        else:
            return CalendarEvent.objects.filter(user=user)

class SchedulingConflictViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SchedulingConflictSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['conflict_type', 'status']
    ordering = ['-detected_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.user_type in ['admin', 'clerk', 'registrar']:
            return SchedulingConflict.objects.all()
        else:
            return SchedulingConflict.objects.filter(
                Q(hearing1__judge=user) | Q(hearing2__judge=user) |
                Q(hearing1__case__plaintiff_lawyer=user) | 
                Q(hearing1__case__defendant_lawyer=user)
            )
    
    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        """Mark conflict as resolved"""
        conflict = self.get_object()
        
        conflict.status = 'resolved'
        conflict.resolution_notes = request.data.get('resolution_notes', '')
        conflict.resolved_by = request.user
        conflict.resolved_at = timezone.now()
        conflict.save()
        
        serializer = self.get_serializer(conflict)
        return Response(serializer.data)
