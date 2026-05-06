from rest_framework import generics, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q
from .models import CaseType, Case, CaseParty, CaseStatus, CaseNote
from .serializers import (
    CaseTypeSerializer, CaseSerializer, CaseListSerializer,
    CasePartySerializer, CaseStatusSerializer, CaseNoteSerializer
)

class CaseTypeListCreateView(generics.ListCreateAPIView):
    queryset = CaseType.objects.filter(is_active=True)
    serializer_class = CaseTypeSerializer
    permission_classes = [permissions.IsAuthenticated]

class CaseListCreateView(generics.ListCreateAPIView):
    queryset = Case.objects.all()
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['status', 'priority', 'case_type', 'court', 'assigned_judge']
    search_fields = ['case_number', 'title']
    ordering_fields = ['filing_date', 'case_number']
    ordering = ['-filing_date']

    def get_serializer_class(self):
        if self.request.method == 'GET':
            return CaseListSerializer
        return CaseSerializer

    def get_queryset(self):
        queryset = Case.objects.all()
        user = self.request.user
        
        # Filter based on user type and permissions
        if user.user_type == 'judge':
            queryset = queryset.filter(assigned_judge=user)
        elif user.user_type == 'clerk':
            # Clerks can see all cases (they have administrative access)
            pass
        elif user.user_type == 'lawyer':
            # Lawyers can see cases where they are assigned as lawyers to parties
            queryset = queryset.filter(parties__lawyer=user).distinct()
        elif user.user_type == 'citizen':
            # Citizens can only see public cases
            queryset = queryset.filter(is_public=True)
        
        return queryset

class CaseDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Case.objects.all()
    serializer_class = CaseSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = Case.objects.all()
        user = self.request.user
        
        # Apply same filtering logic as list view
        if user.user_type == 'judge':
            queryset = queryset.filter(assigned_judge=user)
        elif user.user_type == 'clerk':
            # Clerks can see all cases (they have administrative access)
            pass
        elif user.user_type == 'lawyer':
            # Lawyers can see cases where they are assigned as lawyers to parties
            queryset = queryset.filter(parties__lawyer=user).distinct()
        elif user.user_type == 'citizen':
            queryset = queryset.filter(is_public=True)
        
        return queryset

@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def update_case_status(request, case_id):
    try:
        case = Case.objects.get(id=case_id)
        new_status = request.data.get('status')
        notes = request.data.get('notes', '')
        
        if new_status not in dict(Case.CASE_STATUS):
            return Response(
                {'error': 'Invalid status'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create status history entry
        CaseStatus.objects.create(
            case=case,
            status=new_status,
            notes=notes,
            changed_by=request.user
        )
        
        # Update case status
        case.status = new_status
        case.save()
        
        return Response({'message': 'Case status updated successfully'})
        
    except Case.DoesNotExist:
        return Response(
            {'error': 'Case not found'}, 
            status=status.HTTP_404_NOT_FOUND
        )

class CasePartyListCreateView(generics.ListCreateAPIView):
    serializer_class = CasePartySerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['case', 'party_type']

    def get_queryset(self):
        return CaseParty.objects.filter(case_id=self.kwargs.get('case_id'))

    def perform_create(self, serializer):
        serializer.save(case_id=self.kwargs.get('case_id'))

class CaseNoteListCreateView(generics.ListCreateAPIView):
    serializer_class = CaseNoteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = CaseNote.objects.filter(case_id=self.kwargs.get('case_id'))
        # Filter private notes based on user permissions
        if self.request.user.user_type == 'citizen':
            queryset = queryset.filter(is_private=False)
        return queryset

    def perform_create(self, serializer):
        serializer.save(
            case_id=self.kwargs.get('case_id'),
            created_by=self.request.user
        )

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def case_statistics(request):
    """Get case statistics for dashboard"""
    user = request.user
    
    if user.user_type == 'judge':
        cases = Case.objects.filter(assigned_judge=user)
    elif user.user_type == 'clerk':
        cases = Case.objects.filter(assigned_clerk=user)
    else:
        cases = Case.objects.all()
    
    stats = {
        'total_cases': cases.count(),
        'pending_cases': cases.filter(status='pending').count(),
        'in_progress_cases': cases.filter(status='in_progress').count(),
        'decided_cases': cases.filter(status='decided').count(),
        'high_priority_cases': cases.filter(priority='high').count(),
        'urgent_cases': cases.filter(priority='urgent').count(),
    }
    
    return Response(stats)
