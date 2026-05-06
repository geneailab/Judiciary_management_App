from rest_framework import status, viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import json
import logging

from .models import IntegrationProvider, PaymentTransaction, IntegrationRequest
from .serializers import (
    IntegrationProviderSerializer, PaymentTransactionSerializer, 
    IntegrationRequestSerializer
)
from .services import IntegrationManager

# Create integration manager instance
integration_manager = IntegrationManager()

logger = logging.getLogger(__name__)


class IntegrationProviderViewSet(viewsets.ModelViewSet):
    """API viewset for managing integration providers"""
    
    queryset = IntegrationProvider.objects.all()
    serializer_class = IntegrationProviderSerializer
    permission_classes = [permissions.IsAdminUser]
    
    @action(detail=True, methods=['post'])
    def test_connection(self, request, pk=None):
        """Test connection to integration provider"""
        provider = self.get_object()
        
        try:
            # Get appropriate service based on provider type
            if provider.provider_type == 'payment_gateway':
                service = integration_manager.get_payment_service(provider.name)
            elif provider.provider_type == 'document_management':
                service = integration_manager.get_document_service(provider.name)
            elif provider.provider_type in ['email_service', 'sms_service']:
                service = integration_manager.get_communication_service(provider.name)
            elif provider.provider_type == 'government_api':
                service = integration_manager.get_government_service(provider.name)
            else:
                return Response({
                    'success': False,
                    'error': 'Unknown provider type'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            if not service:
                return Response({
                    'success': False,
                    'error': 'Service not available'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Test connection with a simple health check
            result = service._make_request('GET', 'health')
            
            # Update provider health status
            provider.last_health_check = timezone.now()
            provider.health_status = 'healthy' if result['success'] else 'unhealthy'
            provider.save()
            
            return Response({
                'success': result['success'],
                'response_time': result.get('processing_time_ms', 0),
                'error': result.get('error'),
                'health_status': provider.health_status
            })
            
        except Exception as e:
            logger.error(f"Error testing connection to {provider.name}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        """Activate integration provider"""
        provider = self.get_object()
        provider.status = 'active'
        provider.save()
        
        # Reload integration manager
        integration_manager._load_providers()
        
        return Response({
            'success': True,
            'message': f'{provider.name} activated successfully'
        })
    
    @action(detail=True, methods=['post'])
    def deactivate(self, request, pk=None):
        """Deactivate integration provider"""
        provider = self.get_object()
        provider.status = 'inactive'
        provider.save()
        
        # Reload integration manager
        integration_manager._load_providers()
        
        return Response({
            'success': True,
            'message': f'{provider.name} deactivated successfully'
        })


class PaymentTransactionViewSet(viewsets.ModelViewSet):
    """API viewset for payment transactions"""
    
    queryset = PaymentTransaction.objects.all()
    serializer_class = PaymentTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        """Filter queryset based on user permissions"""
        user = self.request.user
        
        if user.is_staff:
            return PaymentTransaction.objects.all()
        else:
            return PaymentTransaction.objects.filter(created_by=user)
    
    @action(detail=True, methods=['post'])
    def verify_payment(self, request, pk=None):
        """Verify payment status with provider"""
        transaction = self.get_object()
        
        try:
            payment_service = integration_manager.get_payment_service(transaction.provider.name)
            if not payment_service:
                return Response({
                    'success': False,
                    'error': 'Payment service not available'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            result = payment_service.verify_payment(str(transaction.transaction_id))
            
            return Response(result)
            
        except Exception as e:
            logger.error(f"Error verifying payment {transaction.transaction_id}: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    @action(detail=False, methods=['post'])
    def create_payment(self, request):
        """Create a new payment transaction"""
        try:
            # Get payment service
            provider_name = request.data.get('provider_name')
            payment_service = integration_manager.get_payment_service(provider_name)
            
            if not payment_service:
                return Response({
                    'success': False,
                    'error': 'No payment service available'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Create payment
            result = payment_service.create_payment(
                amount=request.data.get('amount'),
                currency=request.data.get('currency', 'ZMW'),
                description=request.data.get('description'),
                payer_name=request.data.get('payer_name'),
                payer_email=request.data.get('payer_email'),
                payer_phone=request.data.get('payer_phone'),
                payer_id_number=request.data.get('payer_id_number'),
                payment_type=request.data.get('payment_type', 'filing_fee'),
                case_id=request.data.get('case_id'),
                efiling_id=request.data.get('efiling_id'),
                user=request.user
            )
            
            return Response(result)
            
        except Exception as e:
            logger.error(f"Error creating payment: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class IntegrationRequestViewSet(viewsets.ReadOnlyModelViewSet):
    """API viewset for integration request logs"""
    
    queryset = IntegrationRequest.objects.all()
    serializer_class = IntegrationRequestSerializer
    permission_classes = [permissions.IsAdminUser]
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get integration request statistics"""
        from django.db.models import Count, Avg
        from django.utils import timezone
        from datetime import timedelta
        
        # Get date range
        days = int(request.query_params.get('days', 7))
        start_date = timezone.now() - timedelta(days=days)
        
        # Get statistics
        stats = IntegrationRequest.objects.filter(
            created_at__gte=start_date
        ).aggregate(
            total_requests=Count('id'),
            successful_requests=Count('id', filter=models.Q(status='completed')),
            failed_requests=Count('id', filter=models.Q(status='failed')),
            avg_response_time=Avg('processing_time_ms')
        )
        
        # Get requests by provider
        provider_stats = IntegrationRequest.objects.filter(
            created_at__gte=start_date
        ).values('provider__name').annotate(
            total=Count('id'),
            successful=Count('id', filter=models.Q(status='completed')),
            failed=Count('id', filter=models.Q(status='failed'))
        )
        
        return Response({
            'overall': stats,
            'by_provider': list(provider_stats)
        })


@method_decorator(csrf_exempt, name='dispatch')
class PaymentCallbackView(APIView):
    """Handle payment gateway callbacks"""
    
    permission_classes = []
    
    def post(self, request, provider_name):
        """Handle payment callback from provider"""
        try:
            # Get payment service
            payment_service = integration_manager.get_payment_service(provider_name)
            if not payment_service:
                return JsonResponse({
                    'success': False,
                    'error': 'Payment service not found'
                }, status=400)
            
            # Get transaction reference from callback data
            callback_data = request.data
            
            if 'paystack' in provider_name.lower():
                reference = callback_data.get('reference')
            elif 'flutterwave' in provider_name.lower():
                reference = callback_data.get('tx_ref')
            elif 'stripe' in provider_name.lower():
                reference = callback_data.get('payment_intent', {}).get('id')
            else:
                reference = callback_data.get('reference')
            
            if not reference:
                return JsonResponse({
                    'success': False,
                    'error': 'No transaction reference found'
                }, status=400)
            
            # Find transaction
            try:
                transaction = PaymentTransaction.objects.get(
                    external_transaction_id=reference
                )
            except PaymentTransaction.DoesNotExist:
                return JsonResponse({
                    'success': False,
                    'error': 'Transaction not found'
                }, status=404)
            
            # Verify payment
            result = payment_service.verify_payment(str(transaction.transaction_id))
            
            if result['success']:
                return JsonResponse({'success': True})
            else:
                return JsonResponse({
                    'success': False,
                    'error': result.get('error', 'Payment verification failed')
                }, status=400)
                
        except Exception as e:
            logger.error(f"Error processing payment callback: {str(e)}")
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)


class IntegrationHealthCheckView(APIView):
    """Health check for all integration providers"""
    
    permission_classes = [permissions.IsAdminUser]
    
    def get(self, request):
        """Get health status of all providers"""
        try:
            health_results = integration_manager.health_check_all()
            
            return Response({
                'success': True,
                'providers': health_results,
                'timestamp': timezone.now()
            })
            
        except Exception as e:
            logger.error(f"Error performing health check: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DocumentUploadView(APIView):
    """Handle document upload to external DMS"""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        """Upload document to external DMS"""
        try:
            # Get document service
            provider_name = request.data.get('provider_name')
            document_service = integration_manager.get_document_service(provider_name)
            
            if not document_service:
                return Response({
                    'success': False,
                    'error': 'Document service not available'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Get document object
            document_id = request.data.get('document_id')
            try:
                from documents.models import Document
                document = Document.objects.get(id=document_id)
            except Document.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Document not found'
                }, status=status.HTTP_404_NOT_FOUND)
            
            # Upload document
            result = document_service.upload_document(document, request.user)
            
            return Response(result)
            
        except Exception as e:
            logger.error(f"Error uploading document: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class CommunicationView(APIView):
    """Handle communication through external services"""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        """Send communication through external service"""
        try:
            # Get communication service
            provider_name = request.data.get('provider_name')
            communication_service = integration_manager.get_communication_service(provider_name)
            
            if not communication_service:
                return Response({
                    'success': False,
                    'error': 'Communication service not available'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            communication_type = request.data.get('type')  # 'email' or 'sms'
            
            if communication_type == 'email':
                result = communication_service.send_email(
                    to_email=request.data.get('to_email'),
                    subject=request.data.get('subject'),
                    message=request.data.get('message'),
                    html_content=request.data.get('html_content'),
                    from_email=request.data.get('from_email'),
                    user=request.user
                )
            elif communication_type == 'sms':
                result = communication_service.send_sms(
                    to_phone=request.data.get('to_phone'),
                    message=request.data.get('message'),
                    user=request.user
                )
            else:
                return Response({
                    'success': False,
                    'error': 'Invalid communication type'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            return Response(result)
            
        except Exception as e:
            logger.error(f"Error sending communication: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class GovernmentAPIView(APIView):
    """Handle government API requests"""
    
    permission_classes = [permissions.IsAuthenticated]
    
    def post(self, request):
        """Make government API request"""
        try:
            # Get government service
            provider_name = request.data.get('provider_name')
            government_service = integration_manager.get_government_service(provider_name)
            
            if not government_service:
                return Response({
                    'success': False,
                    'error': 'Government API service not available'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            request_type = request.data.get('type')
            
            if request_type == 'verify_identity':
                result = government_service.verify_identity(
                    id_number=request.data.get('id_number'),
                    full_name=request.data.get('full_name'),
                    date_of_birth=request.data.get('date_of_birth'),
                    user=request.user
                )
            elif request_type == 'criminal_record':
                result = government_service.get_criminal_record(
                    id_number=request.data.get('id_number'),
                    user=request.user
                )
            elif request_type == 'business_verification':
                result = government_service.verify_business_registration(
                    business_number=request.data.get('business_number'),
                    user=request.user
                )
            else:
                return Response({
                    'success': False,
                    'error': 'Invalid request type'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            return Response(result)
            
        except Exception as e:
            logger.error(f"Error making government API request: {str(e)}")
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
