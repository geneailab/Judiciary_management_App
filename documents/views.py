from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.http import HttpResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter

from .models import (
    DocumentType, Document, DocumentVersion, DocumentAccess,
    DocumentShare, DigitalSignature
)
from .serializers import (
    DocumentTypeSerializer, DocumentSerializer, DocumentVersionSerializer,
    DocumentAccessSerializer, DocumentShareSerializer, DigitalSignatureSerializer,
    DocumentUploadSerializer
)
from .permissions import DocumentPermission
from .utils import log_document_access

class DocumentTypeViewSet(viewsets.ModelViewSet):
    queryset = DocumentType.objects.filter(is_active=True)
    serializer_class = DocumentTypeSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'created_at']
    ordering = ['name']

class DocumentViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentSerializer
    permission_classes = [permissions.IsAuthenticated, DocumentPermission]
    parser_classes = [MultiPartParser, FormParser]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['document_type', 'case', 'status', 'confidentiality_level', 'uploaded_by']
    search_fields = ['title', 'description', 'tags']
    ordering_fields = ['created_at', 'updated_at', 'title']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        queryset = Document.objects.all()
        
        # Filter based on user permissions
        if user.user_type == 'citizen':
            # Citizens can only see public documents of their cases
            queryset = queryset.filter(
                Q(case__plaintiff_lawyer=user) | 
                Q(case__defendant_lawyer=user) |
                Q(case__parties__lawyer=user),
                confidentiality_level='public'
            )
        elif user.user_type == 'lawyer':
            # Lawyers can see documents of their cases
            queryset = queryset.filter(
                Q(case__plaintiff_lawyer=user) | 
                Q(case__defendant_lawyer=user) |
                Q(case__parties__lawyer=user) |
                Q(uploaded_by=user)
            )
        elif user.user_type in ['judge', 'clerk', 'registrar']:
            # Court staff can see documents of assigned cases
            if user.user_type == 'judge':
                queryset = queryset.filter(
                    Q(case__assigned_judge=user) | Q(uploaded_by=user)
                )
            else:
                queryset = queryset.filter(
                    Q(case__court__in=user.courts.all()) | Q(uploaded_by=user)
                )
        # Admins can see all documents
        
        return queryset.distinct()
    
    def get_serializer_class(self):
        if self.action == 'create':
            return DocumentUploadSerializer
        return DocumentSerializer
    
    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        """Download document file"""
        document = self.get_object()
        
        # Log access
        log_document_access(
            document=document,
            user=request.user,
            access_type='download',
            ip_address=request.META.get('REMOTE_ADDR'),
            user_agent=request.META.get('HTTP_USER_AGENT', '')
        )
        
        try:
            response = HttpResponse(document.file.read(), content_type='application/octet-stream')
            response['Content-Disposition'] = f'attachment; filename="{document.title}"'
            return response
        except FileNotFoundError:
            raise Http404("File not found")
    
    @action(detail=True, methods=['post'])
    def create_version(self, request, pk=None):
        """Create a new version of the document"""
        document = self.get_object()
        
        if 'file' not in request.FILES:
            return Response({'error': 'File is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        # Get the next version number
        last_version = document.versions.first()
        version_number = (last_version.version_number + 1) if last_version else 1
        
        version_data = {
            'document': document.id,
            'version_number': version_number,
            'file': request.FILES['file'],
            'changes_description': request.data.get('changes_description', ''),
            'created_by': request.user.id
        }
        
        serializer = DocumentVersionSerializer(data=version_data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def sign(self, request, pk=None):
        """Add digital signature to document"""
        document = self.get_object()
        
        signature_data = {
            'document': document.id,
            'signer': request.user.id,
            'signature_type': request.data.get('signature_type', 'electronic'),
            'signature_data': request.data.get('signature_data', {}),
            'ip_address': request.META.get('REMOTE_ADDR'),
            'device_info': {
                'user_agent': request.META.get('HTTP_USER_AGENT', ''),
                'platform': request.data.get('platform', '')
            }
        }
        
        serializer = DigitalSignatureSerializer(data=signature_data)
        if serializer.is_valid():
            signature = serializer.save()
            
            # Update document signature status
            document.is_signed = True
            document.signed_by = request.user
            document.signed_at = timezone.now()
            document.save()
            
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def share(self, request, pk=None):
        """Share document with another user"""
        document = self.get_object()
        
        share_data = request.data.copy()
        share_data['document'] = document.id
        
        serializer = DocumentShareSerializer(data=share_data, context={'request': request})
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['patch'])
    def review(self, request, pk=None):
        """Review and approve/reject document"""
        document = self.get_object()
        
        new_status = request.data.get('status')
        if new_status not in ['approved', 'rejected']:
            return Response({'error': 'Status must be approved or rejected'}, 
                          status=status.HTTP_400_BAD_REQUEST)
        
        document.status = new_status
        document.reviewed_by = request.user
        document.reviewed_at = timezone.now()
        document.save()
        
        serializer = self.get_serializer(document)
        return Response(serializer.data)

class DocumentAccessViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DocumentAccessSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['document', 'user', 'access_type']
    ordering = ['-accessed_at']
    
    def get_queryset(self):
        user = self.request.user
        if user.user_type == 'admin':
            return DocumentAccess.objects.all()
        else:
            # Users can only see access logs for documents they have access to
            return DocumentAccess.objects.filter(
                document__in=Document.objects.filter(
                    Q(uploaded_by=user) | Q(case__assigned_judge=user) |
                    Q(case__plaintiff_lawyer=user) | Q(case__defendant_lawyer=user)
                )
            )

class DocumentShareViewSet(viewsets.ModelViewSet):
    serializer_class = DocumentShareSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['document', 'shared_with', 'is_active']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        return DocumentShare.objects.filter(
            Q(shared_by=user) | Q(shared_with=user)
        )
