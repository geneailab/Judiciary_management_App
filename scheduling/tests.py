from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import datetime, timedelta
from .models import HearingType, JudgeAvailability, CourtRoomBooking, Hearing
from cases.models import Case, CaseType
from courts.models import Court, CourtRoom

User = get_user_model()

class SchedulingTestCase(TestCase):
    """Basic test cases for Court Scheduling system"""
    
    def setUp(self):
        # Create users
        self.judge = User.objects.create_user(
            username='judge1',
            email='judge1@example.com',
            password='testpass123',
            user_type='judge',
            first_name='Judge',
            last_name='Smith'
        )
        
        self.clerk = User.objects.create_user(
            username='clerk1',
            email='clerk1@example.com',
            password='testpass123',
            user_type='clerk'
        )
        
        # Create court and courtroom
        self.court = Court.objects.create(
            name='Test Court',
            court_type='high',
            court_level='superior',
            location='Test City',
            address='123 Test Street',
            phone_number='1234567890',
            email='test@court.com'
        )
        
        self.courtroom = CourtRoom.objects.create(
            room_number='1A',
            court=self.court,
            capacity=50,
            is_available=True
        )
        
        # Create case type and case
        self.case_type = CaseType.objects.create(
            name='Civil Case',
            code='CIVIL',
            description='Civil case type'
        )
        
        self.case = Case.objects.create(
            case_number='CASE-2024-001',
            title='Test Case',
            case_type=self.case_type,
            court=self.court,
            plaintiff='John Doe',
            defendant='Jane Smith',
            created_by=self.clerk
        )
        
        # Create hearing type
        self.hearing_type = HearingType.objects.create(
            name='Initial Hearing',
            code='INITIAL',
            description='Initial case hearing',
            estimated_duration=timedelta(hours=1)
        )
    
    def test_hearing_type_creation(self):
        """Test hearing type creation"""
        self.assertEqual(self.hearing_type.name, 'Initial Hearing')
        self.assertEqual(self.hearing_type.code, 'INITIAL')
        self.assertEqual(self.hearing_type.estimated_duration, timedelta(hours=1))
        self.assertFalse(self.hearing_type.requires_jury)
        self.assertTrue(self.hearing_type.is_active)
    
    def test_judge_availability_creation(self):
        """Test judge availability creation"""
        availability = JudgeAvailability.objects.create(
            judge=self.judge,
            date=timezone.now().date(),
            start_time=datetime.strptime('09:00', '%H:%M').time(),
            end_time=datetime.strptime('17:00', '%H:%M').time(),
            status='available',
            notes='Regular court hours',
            created_by=self.clerk
        )
        
        self.assertEqual(availability.judge, self.judge)
        self.assertEqual(availability.status, 'available')
        self.assertEqual(availability.start_time, datetime.strptime('09:00', '%H:%M').time())
        self.assertEqual(availability.end_time, datetime.strptime('17:00', '%H:%M').time())
    
    def test_courtroom_booking_creation(self):
        """Test courtroom booking creation"""
        booking = CourtRoomBooking.objects.create(
            courtroom=self.courtroom,
            date=timezone.now().date(),
            start_time=datetime.strptime('10:00', '%H:%M').time(),
            end_time=datetime.strptime('12:00', '%H:%M').time(),
            status='confirmed',
            purpose='Hearing',
            booked_by=self.clerk
        )
        
        self.assertEqual(booking.courtroom, self.courtroom)
        self.assertEqual(booking.status, 'confirmed')
        self.assertEqual(booking.purpose, 'Hearing')
        self.assertEqual(booking.booked_by, self.clerk)
    
    def test_hearing_creation(self):
        """Test hearing creation"""
        hearing = Hearing.objects.create(
            case=self.case,
            hearing_type=self.hearing_type,
            courtroom=self.courtroom,
            scheduled_date=timezone.now().date(),
            scheduled_start_time=datetime.strptime('10:00', '%H:%M').time(),
            scheduled_end_time=datetime.strptime('11:00', '%H:%M').time(),
            status='scheduled',
            judge=self.judge,
            created_by=self.clerk
        )
        
        self.assertEqual(hearing.case, self.case)
        self.assertEqual(hearing.hearing_type, self.hearing_type)
        self.assertEqual(hearing.courtroom, self.courtroom)
        self.assertEqual(hearing.status, 'scheduled')
        self.assertEqual(hearing.judge, self.judge)
        self.assertEqual(hearing.created_by, self.clerk)
    
    def test_hearing_status_transitions(self):
        """Test hearing status transitions"""
        hearing = Hearing.objects.create(
            case=self.case,
            hearing_type=self.hearing_type,
            courtroom=self.courtroom,
            scheduled_date=timezone.now().date(),
            scheduled_start_time=datetime.strptime('10:00', '%H:%M').time(),
            scheduled_end_time=datetime.strptime('11:00', '%H:%M').time(),
            status='scheduled',
            judge=self.judge,
            created_by=self.clerk
        )
        
        # Test starting hearing
        hearing.status = 'in_progress'
        hearing.actual_start_time = datetime.strptime('10:00', '%H:%M').time()
        hearing.save()
        
        self.assertEqual(hearing.status, 'in_progress')
        self.assertIsNotNone(hearing.actual_start_time)
        
        # Test completing hearing
        hearing.status = 'completed'
        hearing.actual_end_time = datetime.strptime('11:00', '%H:%M').time()
        hearing.save()
        
        self.assertEqual(hearing.status, 'completed')
        self.assertIsNotNone(hearing.actual_end_time)
