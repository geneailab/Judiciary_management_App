#!/usr/bin/env python
"""
Script to create sample data for testing the JMS system
Run with: python manage.py runscript create_sample_data
"""

import os
import sys
import django
from datetime import datetime, timedelta
from django.utils import timezone

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'jms.settings')
django.setup()

from accounts.models import User, UserProfile
from courts.models import Court, CourtRoom, JudgeAssignment
from cases.models import CaseType, Case, CaseParty

def create_sample_data():
    print("Creating sample data for JMS...")
    
    # Create users
    admin_user = User.objects.create_user(
        username='admin',
        email='admin@jms.gov.zm',
        password='admin123',
        user_type='admin',
        first_name='System',
        last_name='Administrator'
    )
    
    judge1 = User.objects.create_user(
        username='judge1',
        email='judge1@jms.gov.zm',
        password='judge123',
        user_type='judge',
        first_name='Justice',
        last_name='Mwanawasa',
        is_active_judge=True
    )
    
    clerk1 = User.objects.create_user(
        username='clerk1',
        email='clerk1@jms.gov.zm',
        password='clerk123',
        user_type='clerk',
        first_name='Mary',
        last_name='Banda',
        employee_id='CLK001'
    )
    
    lawyer1 = User.objects.create_user(
        username='lawyer1',
        email='lawyer1@example.com',
        password='lawyer123',
        user_type='lawyer',
        first_name='John',
        last_name='Phiri',
        bar_number='BAR001'
    )
    
    # Create courts
    high_court = Court.objects.create(
        name='High Court of Zambia - Lusaka',
        court_type='high',
        court_level='superior',
        location='Lusaka',
        address='Independence Avenue, Lusaka',
        phone_number='+260211123456',
        email='highcourt.lusaka@judiciary.gov.zm'
    )
    
    magistrate_court = Court.objects.create(
        name='Lusaka Magistrate Court',
        court_type='magistrate',
        court_level='subordinate',
        location='Lusaka',
        address='Cairo Road, Lusaka',
        phone_number='+260211654321',
        email='magistrate.lusaka@judiciary.gov.zm'
    )
    
    # Create courtrooms
    CourtRoom.objects.create(
        court=high_court,
        room_number='HC-01',
        capacity=100,
        facilities='Audio/Video recording, Air conditioning'
    )
    
    CourtRoom.objects.create(
        court=magistrate_court,
        room_number='MC-01',
        capacity=50,
        facilities='Basic audio system'
    )
    
    # Create judge assignment
    JudgeAssignment.objects.create(
        judge=judge1,
        court=high_court,
        start_date=timezone.now().date(),
        is_primary=True,
        specialization='Commercial Law'
    )
    
    # Create case types
    civil_case_type = CaseType.objects.create(
        name='Civil Case',
        code='CIV',
        description='Civil litigation matters'
    )
    
    criminal_case_type = CaseType.objects.create(
        name='Criminal Case',
        code='CRIM',
        description='Criminal prosecution matters'
    )
    
    # Create sample cases
    case1 = Case.objects.create(
        case_type=civil_case_type,
        court=high_court,
        title='Zambia National Commercial Bank vs John Mwale',
        description='Breach of loan agreement and recovery of debt',
        plaintiff='Zambia National Commercial Bank',
        defendant='John Mwale',
        plaintiff_lawyer=lawyer1,
        assigned_judge=judge1,
        assigned_clerk=clerk1,
        status='pending',
        priority='normal',
        filing_fee=500.00,
        fee_paid=True,
        created_by=clerk1,
        next_hearing_date=timezone.now() + timedelta(days=30)
    )
    
    case2 = Case.objects.create(
        case_type=criminal_case_type,
        court=magistrate_court,
        title='The People vs Peter Banda',
        description='Theft of motor vehicle',
        plaintiff='The People',
        defendant='Peter Banda',
        defendant_lawyer=lawyer1,
        assigned_judge=judge1,
        assigned_clerk=clerk1,
        status='in_progress',
        priority='high',
        filing_fee=0.00,
        fee_paid=True,
        created_by=clerk1,
        next_hearing_date=timezone.now() + timedelta(days=7)
    )
    
    # Create case parties
    CaseParty.objects.create(
        case=case1,
        party_type='plaintiff',
        name='Zambia National Commercial Bank',
        address='Cairo Road, Lusaka',
        phone_number='+260211111111',
        email='legal@zanaco.co.zm',
        lawyer=lawyer1
    )
    
    CaseParty.objects.create(
        case=case1,
        party_type='defendant',
        name='John Mwale',
        address='Kabulonga, Lusaka',
        phone_number='+260977123456',
        email='john.mwale@email.com',
        id_number='123456/78/1'
    )
    
    print("Sample data created successfully!")
    print(f"Admin user: admin / admin123")
    print(f"Judge user: judge1 / judge123")
    print(f"Clerk user: clerk1 / clerk123")
    print(f"Lawyer user: lawyer1 / lawyer123")
    print(f"Created {Case.objects.count()} cases")
    print(f"Created {Court.objects.count()} courts")

if __name__ == '__main__':
    create_sample_data()
