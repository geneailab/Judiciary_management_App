from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter

from .models import (
    FilingType, EFiling, EFilingDocument, EFilingWorkflow,
    EFilingPayment, EFilingNotification, EFilingAudit
)
from .serializers import (
    FilingTypeSerializer, EFilingSerializer, EFilingCreateSerializer,
    EFilingSubmissionSerializer, EFilingDocumentSerializer,
    EFilingWorkflowSerializer, EFilingPaymentSerializer,
    EFilingNotificationSerializer, EFilingAuditSerializer
)
from .utils import (
    validate_efiling, create_workflow_steps, send_efiling_notification,
    process_payment, generate_receipt
)
from .permissions import EFilingPermission
from documents.models import Document, DocumentType

class FilingTypeViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = FilingType.objects.filter(is_active=True)
    serializer_class = FilingTypeSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'description']
    ordering = ['name']
    
    def get_queryset(self):
        user = self.request.user
        queryset = super().get_queryset()
        
        # Filter by user type permissions
        if user.user_type != 'admin':
            queryset = queryset.filter(
                Q(allowed_user_types__contains=[user.user_type]) |
                Q(allowed_user_types=[])  # Empty list means all user types
            )
        
        return queryset

class EFilingViewSet(viewsets.ModelViewSet):
    serializer_class = EFilingSerializer
    permission_classes = [permissions.IsAuthenticated, EFilingPermission]
    parser_classes = [MultiPartParser, FormParser]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['filing_type', 'court', 'status', 'priority', 'fee_paid']
    search_fields = ['title', 'description', 'filing_number', 'filer_name']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        queryset = EFiling.objects.all()
        
        if user.user_type == 'citizen':
            # Citizens can only see their own filings
            queryset = queryset.filter(created_by=user)
        elif user.user_type == 'lawyer':
            # Lawyers can see their filings and those they represent
            queryset = queryset.filter(
                Q(created_by=user) | Q(lawyer=user)
            )
        elif user.user_type == 'clerk':
            # Clerks can see filings assigned to them or in their court
            queryset = queryset.filter(
                Q(assigned_clerk=user) | Q(court__in=user.courts.all())
            )
        elif user.user_type in ['judge', 'registrar']:
            # Judges and registrars can see filings in their courts
            queryset = queryset.filter(court__in=user.courts.all())
        # Admins can see all filings
        
        return queryset.distinct()
    
    def get_serializer_class(self):
        if self.action == 'create':
            return EFilingCreateSerializer
        elif self.action == 'submit':
            return EFilingSubmissionSerializer
        return EFilingSerializer
    
    @action(detail=True, methods=['post'])
    def submit(self, request, pk=None):
        """Submit e-filing with documents"""
        efiling = self.get_object()
        
        if efiling.status != 'draft':
            return Response(
                {'error': 'Only draft filings can be submitted'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = EFilingSubmissionSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        # Upload documents
        documents = serializer.validated_data['documents']
        document_types = serializer.validated_data['document_types']
        
        for i, (doc_file, doc_type) in enumerate(zip(documents, document_types)):
            # Create document
            document = Document.objects.create(
                title=f"{doc_type} - {efiling.title}",
                document_type=DocumentType.objects.get_or_create(name=doc_type)[0],
                case=efiling.case,
                file=doc_file,
                uploaded_by=request.user,
                status='submitted'
            )
            
            # Link to e-filing
            EFilingDocument.objects.create(
                efiling=efiling,
                document=document,
                document_type=doc_type,
                order=i + 1
            )
        
        # Update e-filing status
        efiling.status = 'submitted'
        efiling.submission_date = timezone.now()
        efiling.save()
        
        # Create workflow steps
        create_workflow_steps(efiling)
        
        # Send notification
        send_efiling_notification(efiling, 'submission_received')
        
        # Log audit
        EFilingAudit.objects.create(
            efiling=efiling,
            user=request.user,
            action='submitted',
            description=f'E-filing submitted with {len(documents)} documents',
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT', '')
        )
        
        serializer = self.get_serializer(efiling)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def validate_filing(self, request, pk=None):
        """Validate e-filing documents and requirements"""
        efiling = self.get_object()
        
        if efiling.status not in ['submitted', 'under_review']:
            return Response(
                {'error': 'Filing must be submitted or under review to validate'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Run validation
        validation_result = validate_efiling(efiling)
        
        if validation_result['is_valid']:
            efiling.status = 'validated'
            efiling.validation_errors = []
            
            # Auto-approve if configured
            if efiling.filing_type.auto_approve:
                efiling.status = 'approved'
                efiling.reviewed_by = request.user
                efiling.reviewed_at = timezone.now()
        else:
            efiling.status = 'under_review'
            efiling.validation_errors = validation_result['errors']
        
        efiling.save()
        
        # Log audit
        EFilingAudit.objects.create(
            efiling=efiling,
            user=request.user,
            action='validated',
            description=f'Validation {"passed" if validation_result["is_valid"] else "failed"}',
            new_values={'validation_errors': validation_result['errors']},
            ip_address=request.META.get('REMOTE_ADDR')
        )
        
        return Response({
            'status': efiling.status,
            'validation_result': validation_result
        })
    
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        """Approve e-filing"""
        efiling = self.get_object()
        
        if efiling.status not in ['validated', 'under_review']:
            return Response(
                {'error': 'Filing must be validated or under review to approve'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        efiling.status = 'approved'
        efiling.reviewed_by = request.user
        efiling.reviewed_at = timezone.now()
        efiling.save()
        
        # Send notification
        send_efiling_notification(efiling, 'approved')
        
        # Log audit
        EFilingAudit.objects.create(
            efiling=efiling,
            user=request.user,
            action='approved',
            description='E-filing approved',
            ip_address=request.META.get('REMOTE_ADDR')
        )
        
        serializer = self.get_serializer(efiling)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        """Reject e-filing"""
        efiling = self.get_object()
        
        rejection_reason = request.data.get('rejection_reason', '')
        if not rejection_reason:
            return Response(
                {'error': 'Rejection reason is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        efiling.status = 'rejected'
        efiling.rejection_reason = rejection_reason
        efiling.reviewed_by = request.user
        efiling.reviewed_at = timezone.now()
        efiling.save()
        
        # Send notification
        send_efiling_notification(efiling, 'rejected')
        
        # Log audit
        EFilingAudit.objects.create(
            efiling=efiling,
            user=request.user,
            action='rejected',
            description=f'E-filing rejected: {rejection_reason}',
            ip_address=request.META.get('REMOTE_ADDR')
        )
        
        serializer = self.get_serializer(efiling)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def process_payment(self, request, pk=None):
        """Process payment for e-filing"""
        efiling = self.get_object()
        
        if not efiling.filing_type.requires_payment:
            return Response(
                {'error': 'This filing type does not require payment'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        if efiling.fee_paid:
            return Response(
                {'error': 'Payment already completed'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        payment_method = request.data.get('payment_method')
        if not payment_method:
            return Response(
                {'error': 'Payment method is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Create payment record
        payment = EFilingPayment.objects.create(
            efiling=efiling,
            amount=efiling.total_fee,
            payment_method=payment_method,
            created_by=request.user
        )
        
        # Process payment (integrate with payment gateway)
        payment_result = process_payment(payment, request.data)
        
        if payment_result['success']:
            payment.status = 'completed'
            payment.transaction_id = payment_result.get('transaction_id')
            payment.completed_at = timezone.now()
            payment.save()
            
            # Update e-filing
            efiling.fee_paid = True
            efiling.payment_reference = payment.payment_reference
            efiling.payment_date = timezone.now()
            efiling.save()
            
            # Generate receipt
            generate_receipt(payment)
            
            # Send notification
            send_efiling_notification(efiling, 'payment_confirmed')
        else:
            payment.status = 'failed'
            payment.gateway_response = payment_result
            payment.save()
            
            return Response(
                {'error': 'Payment failed', 'details': payment_result},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        return Response({
            'message': 'Payment processed successfully',
            'payment_reference': payment.payment_reference
        })
    
    @action(detail=False, methods=['get'])
    def dashboard(self, request):
        """Get e-filing dashboard statistics"""
        user = request.user
        queryset = self.get_queryset()
        
        stats = {
            'total_filings': queryset.count(),
            'draft_filings': queryset.filter(status='draft').count(),
            'submitted_filings': queryset.filter(status='submitted').count(),
            'under_review': queryset.filter(status='under_review').count(),
            'approved_filings': queryset.filter(status='approved').count(),
            'rejected_filings': queryset.filter(status='rejected').count(),
            'payment_pending': queryset.filter(status='payment_pending').count(),
        }
        
        # Recent filings
        recent_filings = queryset.order_by('-created_at')[:5]
        recent_serializer = self.get_serializer(recent_filings, many=True)
        
        return Response({
            'statistics': stats,
            'recent_filings': recent_serializer.data
        })

class EFilingDocumentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EFilingDocumentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['efiling', 'document_type', 'status', 'is_required']
    ordering = ['order', 'created_at']
    
    def get_queryset(self):
        user = self.request.user
        # Filter based on e-filing access permissions
        accessible_efilings = EFiling.objects.filter(
            Q(created_by=user) | Q(lawyer=user) | Q(assigned_clerk=user)
        )
        return EFilingDocument.objects.filter(efiling__in=accessible_efilings)

class EFilingAuditViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EFilingAuditSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['efiling', 'user', 'action']
    ordering = ['-timestamp']
    
    def get_queryset(self):
        user = self.request.user
        if user.user_type == 'admin':
            return EFilingAudit.objects.all()
        else:
            # Users can only see audit logs for their accessible e-filings
            accessible_efilings = EFiling.objects.filter(
                Q(created_by=user) | Q(lawyer=user) | Q(assigned_clerk=user)
            )
            return EFilingAudit.objects.filter(efiling__in=accessible_efilings)
