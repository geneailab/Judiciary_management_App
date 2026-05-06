from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import FilingType, EFiling
from cases.models import Case, CaseType
from courts.models import Court

User = get_user_model()

class EFilingTestCase(TestCase):
    """Basic test cases for E-Filing system"""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            user_type='citizen'
        )
        
        self.court = Court.objects.create(
            name='Test Court',
            court_type='civil',
            address='123 Test Street'
        )
        
        self.case_type = CaseType.objects.create(
            name='Civil Case',
            code='CIVIL',
            description='Civil case type'
        )
        
        self.filing_type = FilingType.objects.create(
            name='Civil Case Filing',
            code='CIVIL_001',
            base_fee=100.00,
            requires_payment=True
        )
        
        self.case = Case.objects.create(
            case_number='CASE-2024-001',
            title='Test Case',
            case_type=self.case_type,
            court=self.court,
            plaintiff='John Doe',
            defendant='Jane Smith',
            created_by=self.user
        )
    
    def test_filing_type_creation(self):
        """Test filing type creation"""
        self.assertEqual(self.filing_type.name, 'Civil Case Filing')
        self.assertEqual(self.filing_type.code, 'CIVIL_001')
        self.assertEqual(self.filing_type.base_fee, 100.00)
        self.assertTrue(self.filing_type.requires_payment)
    
    def test_efiling_creation(self):
        """Test e-filing creation"""
        efiling = EFiling.objects.create(
            filing_type=self.filing_type,
            case=self.case,
            court=self.court,
            title='Test Filing',
            description='Test filing description',
            filer_name='John Doe',
            filer_email='john@example.com',
            filer_phone='1234567890',
            filer_address='123 Test Street',
            created_by=self.user,
            total_fee=100.00
        )
        
        self.assertEqual(efiling.title, 'Test Filing')
        self.assertEqual(efiling.status, 'draft')
        self.assertEqual(efiling.filer_name, 'John Doe')
        self.assertEqual(efiling.total_fee, 100.00)
        self.assertFalse(efiling.fee_paid)
    
    def test_efiling_submission(self):
        """Test e-filing submission"""
        efiling = EFiling.objects.create(
            filing_type=self.filing_type,
            case=self.case,
            court=self.court,
            title='Test Filing',
            description='Test filing description',
            filer_name='John Doe',
            filer_email='john@example.com',
            filer_phone='1234567890',
            filer_address='123 Test Street',
            created_by=self.user,
            total_fee=100.00
        )
        
        efiling.status = 'submitted'
        efiling.submission_date = timezone.now()
        efiling.save()
        
        self.assertEqual(efiling.status, 'submitted')
        self.assertIsNotNone(efiling.submission_date)
