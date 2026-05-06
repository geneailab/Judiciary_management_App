from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from unittest.mock import patch, MagicMock
import json
import uuid

from .models import IntegrationProvider, PaymentTransaction, IntegrationRequest
from .services import (
    BaseIntegrationService, PaymentGatewayService, DocumentManagementService,
    CommunicationService, GovernmentAPIService, IntegrationManager
)

User = get_user_model()


class IntegrationProviderTestCase(TestCase):
    """Test cases for IntegrationProvider model"""
    
    def setUp(self):
        """Set up test data"""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            first_name='Test',
            last_name='User'
        )
        
        self.provider = IntegrationProvider.objects.create(
            name='Test Payment Gateway',
            provider_type='payment_gateway',
            description='Test payment gateway for testing',
            base_url='https://api.testgateway.com',
            api_version='v1',
            api_key='test_api_key',
            api_secret='test_api_secret',
            auth_type='api_key',
            status='active',
            created_by=self.user
        )
    
    def test_provider_creation(self):
        """Test provider creation"""
        self.assertEqual(self.provider.name, 'Test Payment Gateway')
        self.assertEqual(self.provider.provider_type, 'payment_gateway')
        self.assertEqual(self.provider.status, 'active')
        self.assertEqual(self.provider.created_by, self.user)
    
    def test_provider_str_representation(self):
        """Test string representation"""
        expected = "Test Payment Gateway (Payment Gateway)"
        self.assertEqual(str(self.provider), expected)
    
    def test_provider_choices(self):
        """Test provider type choices"""
        choices = [choice[0] for choice in IntegrationProvider.PROVIDER_TYPES]
        self.assertIn('payment_gateway', choices)
        self.assertIn('document_management', choices)
        self.assertIn('email_service', choices)
        self.assertIn('government_api', choices)
    
    def test_status_choices(self):
        """Test status choices"""
        choices = [choice[0] for choice in IntegrationProvider.STATUS_CHOICES]
        self.assertIn('active', choices)
        self.assertIn('inactive', choices)
        self.assertIn('testing', choices)
        self.assertIn('maintenance', choices)


class PaymentTransactionTestCase(TestCase):
    """Test cases for PaymentTransaction model"""
    
    def setUp(self):
        """Set up test data"""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            first_name='Test',
            last_name='User'
        )
        
        self.provider = IntegrationProvider.objects.create(
            name='Test Payment Gateway',
            provider_type='payment_gateway',
            base_url='https://api.testgateway.com',
            api_key='test_api_key',
            created_by=self.user
        )
        
        self.transaction = PaymentTransaction.objects.create(
            payment_type='filing_fee',
            amount=100.00,
            currency='ZMW',
            description='Test filing fee payment',
            payer_name='John Doe',
            payer_email='john@example.com',
            payer_phone='+260123456789',
            provider=self.provider,
            created_by=self.user
        )
    
    def test_transaction_creation(self):
        """Test transaction creation"""
        self.assertEqual(self.transaction.payment_type, 'filing_fee')
        self.assertEqual(self.transaction.amount, 100.00)
        self.assertEqual(self.transaction.currency, 'ZMW')
        self.assertEqual(self.transaction.payer_name, 'John Doe')
        self.assertEqual(self.transaction.status, 'pending')
        self.assertIsNotNone(self.transaction.transaction_id)
    
    def test_transaction_str_representation(self):
        """Test string representation"""
        # The string representation should contain the transaction ID and payment details
        str_repr = str(self.transaction)
        self.assertIn(str(self.transaction.transaction_id), str_repr)
        self.assertIn('filing_fee', str_repr)
        self.assertIn('100.0', str_repr)
        self.assertIn('ZMW', str_repr)
    
    def test_payment_type_choices(self):
        """Test payment type choices"""
        choices = [choice[0] for choice in PaymentTransaction.PAYMENT_TYPES]
        self.assertIn('filing_fee', choices)
        self.assertIn('court_fee', choices)
        self.assertIn('service_fee', choices)
        self.assertIn('fine', choices)
        self.assertIn('bail', choices)
    
    def test_status_choices(self):
        """Test status choices"""
        choices = [choice[0] for choice in PaymentTransaction.STATUS_CHOICES]
        self.assertIn('pending', choices)
        self.assertIn('processing', choices)
        self.assertIn('completed', choices)
        self.assertIn('failed', choices)
        self.assertIn('cancelled', choices)
        self.assertIn('refunded', choices)


class IntegrationRequestTestCase(TestCase):
    """Test cases for IntegrationRequest model"""
    
    def setUp(self):
        """Set up test data"""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            first_name='Test',
            last_name='User'
        )
        
        self.provider = IntegrationProvider.objects.create(
            name='Test Provider',
            provider_type='payment_gateway',
            base_url='https://api.test.com',
            api_key='test_key',
            created_by=self.user
        )
        
        self.request = IntegrationRequest.objects.create(
            provider=self.provider,
            method='POST',
            url='https://api.test.com/payments',
            headers={'Content-Type': 'application/json'},
            request_data={'amount': 100},
            status='completed',
            response_status_code=200,
            response_data={'success': True},
            processing_time_ms=150,
            user=self.user
        )
    
    def test_request_creation(self):
        """Test request creation"""
        self.assertEqual(self.request.provider, self.provider)
        self.assertEqual(self.request.method, 'POST')
        self.assertEqual(self.request.url, 'https://api.test.com/payments')
        self.assertEqual(self.request.status, 'completed')
        self.assertEqual(self.request.response_status_code, 200)
        self.assertEqual(self.request.processing_time_ms, 150)
        self.assertIsNotNone(self.request.request_id)
    
    def test_request_str_representation(self):
        """Test string representation"""
        expected_start = f"{self.request.request_id} - Test Provider - completed"
        self.assertTrue(str(self.request).startswith(expected_start))
    
    def test_status_choices(self):
        """Test status choices"""
        choices = [choice[0] for choice in IntegrationRequest.STATUS_CHOICES]
        self.assertIn('pending', choices)
        self.assertIn('processing', choices)
        self.assertIn('completed', choices)
        self.assertIn('failed', choices)
        self.assertIn('timeout', choices)
        self.assertIn('cancelled', choices)
