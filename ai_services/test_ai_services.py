from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
import logging

from .models import AIModel, CaseAnalysis, DocumentAnalysis, PredictiveModel, Prediction
from .case_analysis_service import CaseAnalysisService
from cases.models import Case, CaseType
from courts.models import Court, CourtRoom
from scheduling.models import Hearing, HearingType
from documents.models import Document

User = get_user_model()
logger = logging.getLogger(__name__)


class CaseAnalysisServiceTestCase(TestCase):
    """Test cases for CaseAnalysisService"""
    
    def setUp(self):
        """Set up test data"""
        # Create users
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123',
            first_name='Test',
            last_name='User'
        )
        
        # Create case type
        self.case_type = CaseType.objects.create(
            name='Civil Case',
            description='Civil litigation cases'
        )
        
        # Create court
        self.court = Court.objects.create(
            name='High Court',
            court_type='high',
            court_level='superior',
            location='Nairobi',
            phone_number='+254123456789',
            email='highcourt@judiciary.go.ke'
        )
        
        # Create courtroom
        self.courtroom = CourtRoom.objects.create(
            court=self.court,
            room_number='101',
            capacity=50,
            is_available=True
        )
        
        # Create hearing type
        self.hearing_type = HearingType.objects.create(
            name='Initial Hearing',
            description='First hearing in a case'
        )
        
        # Create cases
        self.case1 = Case.objects.create(
            case_number='HC/2024/001',
            title='Test Case 1',
            case_type=self.case_type,
            court=self.court,
            plaintiff='John Doe',
            defendant='Jane Smith',
            description='A complex civil litigation case involving multiple parties and confidential documents',
            status='active',
            created_by=self.user
        )
        
        self.case2 = Case.objects.create(
            case_number='HC/2024/002',
            title='Test Case 2',
            case_type=self.case_type,
            court=self.court,
            plaintiff='Alice Johnson',
            defendant='Bob Wilson',
            description='Simple civil case',
            status='completed',
            created_by=self.user
        )
        
        # Create documents
        self.doc1 = Document.objects.create(
            title='Plaintiff Statement',
            document_type='statement',
            case=self.case1,
            priority='high',
            confidentiality_level='confidential',
            uploaded_by=self.user
        )
        
        self.doc2 = Document.objects.create(
            title='Defendant Response',
            document_type='response',
            case=self.case1,
            priority='normal',
            confidentiality_level='public',
            uploaded_by=self.user
        )
        
        # Create hearings
        self.hearing1 = Hearing.objects.create(
            case=self.case1,
            hearing_type=self.hearing_type,
            courtroom=self.courtroom,
            scheduled_start_time=timezone.now() + timedelta(days=1),
            scheduled_end_time=timezone.now() + timedelta(days=1, hours=2),
            status='scheduled'
        )
        
        self.hearing2 = Hearing.objects.create(
            case=self.case1,
            hearing_type=self.hearing_type,
            courtroom=self.courtroom,
            scheduled_start_time=timezone.now() - timedelta(days=30),
            scheduled_end_time=timezone.now() - timedelta(days=30, hours=2),
            status='adjourned'
        )
        
        # Initialize service
        self.service = CaseAnalysisService()
    
    def test_analyze_case_complexity(self):
        """Test case complexity analysis"""
        result = self.service.analyze_case_complexity(self.case1.id)
        
        self.assertNotIn('error', result)
        self.assertIn('complexity_score', result)
        self.assertIn('complexity_level', result)
        self.assertIn('factors', result)
        self.assertIn('confidence', result)
        self.assertIn('processing_time', result)
        
        # Check that complexity score is reasonable
        self.assertGreaterEqual(result['complexity_score'], 0.0)
        self.assertLessEqual(result['complexity_score'], 1.0)
        
        # Check complexity level
        self.assertIn(result['complexity_level'], ['low', 'medium', 'high'])
        
        # Check factors
        self.assertIn('document_count', result['factors'])
        self.assertIn('hearing_count', result['factors'])
        self.assertIn('case_age', result['factors'])
        self.assertIn('party_history', result['factors'])
    
    def test_analyze_case_risk(self):
        """Test case risk analysis"""
        result = self.service.analyze_case_risk(self.case1.id)
        
        self.assertNotIn('error', result)
        self.assertIn('risk_score', result)
        self.assertIn('risk_level', result)
        self.assertIn('risk_factors', result)
        self.assertIn('mitigation_suggestions', result)
        self.assertIn('confidence', result)
        self.assertIn('processing_time', result)
        
        # Check that risk score is reasonable
        self.assertGreaterEqual(result['risk_score'], 0.0)
        self.assertLessEqual(result['risk_score'], 1.0)
        
        # Check risk level
        self.assertIn(result['risk_level'], ['low', 'medium', 'high'])
        
        # Check that risk factors is a list
        self.assertIsInstance(result['risk_factors'], list)
        
        # Check that mitigation suggestions is a list
        self.assertIsInstance(result['mitigation_suggestions'], list)
    
    def test_find_similar_cases(self):
        """Test similar case finding"""
        result = self.service.find_similar_cases(self.case1.id, limit=5)
        
        self.assertNotIn('error', result)
        self.assertIn('similar_cases', result)
        self.assertIn('total_found', result)
        self.assertIn('confidence', result)
        self.assertIn('processing_time', result)
        
        # Check that similar_cases is a list
        self.assertIsInstance(result['similar_cases'], list)
        
        # Check that total_found is an integer
        self.assertIsInstance(result['total_found'], int)
        
        # Check similar case structure if any found
        if result['similar_cases']:
            similar_case = result['similar_cases'][0]
            self.assertIn('case_id', similar_case)
            self.assertIn('case_number', similar_case)
            self.assertIn('title', similar_case)
            self.assertIn('similarity_score', similar_case)
            self.assertIn('outcome', similar_case)
    
    def test_predict_case_outcome(self):
        """Test case outcome prediction"""
        result = self.service.predict_case_outcome(self.case1.id)
        
        self.assertNotIn('error', result)
        self.assertIn('predicted_outcome', result)
        self.assertIn('confidence', result)
        self.assertIn('outcome_probabilities', result)
        self.assertIn('factors_influencing_outcome', result)
        self.assertIn('processing_time', result)
        
        # Check predicted outcome
        self.assertIn(result['predicted_outcome'], ['resolved', 'dismissed', 'appealed', 'settled'])
        
        # Check confidence
        self.assertGreaterEqual(result['confidence'], 0.0)
        self.assertLessEqual(result['confidence'], 1.0)
        
        # Check outcome probabilities
        self.assertIsInstance(result['outcome_probabilities'], dict)
        for outcome, probability in result['outcome_probabilities'].items():
            self.assertGreaterEqual(probability, 0.0)
            self.assertLessEqual(probability, 1.0)
        
        # Check factors influencing outcome
        self.assertIsInstance(result['factors_influencing_outcome'], list)
    
    def test_estimate_case_timeline(self):
        """Test case timeline estimation"""
        result = self.service.estimate_case_timeline(self.case1.id)
        
        self.assertNotIn('error', result)
        self.assertIn('estimated_duration_days', result)
        self.assertIn('estimated_completion_date', result)
        self.assertIn('confidence', result)
        self.assertIn('timeline_breakdown', result)
        self.assertIn('risk_factors', result)
        self.assertIn('processing_time', result)
        
        # Check estimated duration
        self.assertGreater(result['estimated_duration_days'], 0)
        
        # Check confidence
        self.assertGreaterEqual(result['confidence'], 0.0)
        self.assertLessEqual(result['confidence'], 1.0)
        
        # Check timeline breakdown
        self.assertIsInstance(result['timeline_breakdown'], dict)
        for component, days in result['timeline_breakdown'].items():
            self.assertGreaterEqual(days, 0)
        
        # Check risk factors
        self.assertIsInstance(result['risk_factors'], list)
    
    def test_generate_case_recommendations(self):
        """Test case recommendation generation"""
        result = self.service.generate_case_recommendations(self.case1.id)
        
        self.assertNotIn('error', result)
        self.assertIn('recommendations', result)
        self.assertIn('total_recommendations', result)
        self.assertIn('priority_distribution', result)
        
        # Check recommendations
        self.assertIsInstance(result['recommendations'], list)
        
        # Check total recommendations
        self.assertIsInstance(result['total_recommendations'], int)
        self.assertEqual(result['total_recommendations'], len(result['recommendations']))
        
        # Check priority distribution
        self.assertIsInstance(result['priority_distribution'], dict)
        
        # Check recommendation structure if any exist
        if result['recommendations']:
            recommendation = result['recommendations'][0]
            self.assertIn('type', recommendation)
            self.assertIn('title', recommendation)
            self.assertIn('description', recommendation)
            self.assertIn('priority', recommendation)
            self.assertIn('confidence', recommendation)
            self.assertIn('reasoning', recommendation)
    
    def test_case_not_found(self):
        """Test handling of non-existent case"""
        result = self.service.analyze_case_complexity(99999)
        
        self.assertIn('error', result)
        self.assertEqual(result['error'], 'Case not found')
    
    def test_complexity_analysis_factors(self):
        """Test complexity analysis factors calculation"""
        # Test with high complexity case
        result = self.service.analyze_case_complexity(self.case1.id)
        
        # Should have higher complexity due to confidential documents and complex description
        self.assertGreater(result['complexity_score'], 0.0)
        
        # Test with simple case
        result2 = self.service.analyze_case_complexity(self.case2.id)
        
        # Should have lower complexity
        self.assertLessEqual(result2['complexity_score'], result['complexity_score'])
    
    def test_risk_analysis_factors(self):
        """Test risk analysis factors calculation"""
        # Create an old case for risk testing
        old_case = Case.objects.create(
            case_number='HC/2020/001',
            title='Old Case',
            case_type=self.case_type,
            court=self.court,
            plaintiff='Old Plaintiff',
            defendant='Old Defendant',
            description='Very old case',
            status='active',
            created_by=self.user,
            created_at=timezone.now() - timedelta(days=800)  # More than 2 years old
        )
        
        result = self.service.analyze_case_risk(old_case.id)
        
        # Should have higher risk due to age
        self.assertGreater(result['risk_score'], 0.0)
        self.assertIn('Case age > 2 years', result['risk_factors'])
    
    def test_similarity_analysis_accuracy(self):
        """Test similarity analysis accuracy"""
        result = self.service.find_similar_cases(self.case1.id, limit=10)
        
        # Should find at least one similar case (case2)
        self.assertGreaterEqual(result['total_found'], 1)
        
        # Check that similar cases are from same case type and court
        for similar_case in result['similar_cases']:
            found_case = Case.objects.get(id=similar_case['case_id'])
            self.assertEqual(found_case.case_type, self.case1.case_type)
            self.assertEqual(found_case.court, self.case1.court)
    
    def test_outcome_prediction_probabilities(self):
        """Test outcome prediction probability distribution"""
        result = self.service.predict_case_outcome(self.case1.id)
        
        # Check that probabilities sum to approximately 1.0
        total_probability = sum(result['outcome_probabilities'].values())
        self.assertAlmostEqual(total_probability, 1.0, places=1)
        
        # Check that predicted outcome has highest probability
        predicted_outcome = result['predicted_outcome']
        predicted_prob = result['outcome_probabilities'][predicted_outcome]
        
        for outcome, prob in result['outcome_probabilities'].items():
            self.assertGreaterEqual(predicted_prob, prob)
    
    def test_timeline_estimation_components(self):
        """Test timeline estimation breakdown components"""
        result = self.service.estimate_case_timeline(self.case1.id)
        
        # Check that timeline breakdown components sum to total duration
        breakdown_sum = sum(result['timeline_breakdown'].values())
        self.assertAlmostEqual(breakdown_sum, result['estimated_duration_days'], places=0)
        
        # Check that estimated completion date is in the future
        from datetime import datetime
        completion_date = datetime.fromisoformat(result['estimated_completion_date'].replace('Z', '+00:00'))
        self.assertGreater(completion_date, timezone.now())
    
    def test_recommendation_priority_distribution(self):
        """Test recommendation priority distribution"""
        result = self.service.generate_case_recommendations(self.case1.id)
        
        # Check that priority distribution matches recommendations
        priority_counts = {}
        for rec in result['recommendations']:
            priority = rec['priority']
            priority_counts[priority] = priority_counts.get(priority, 0) + 1
        
        self.assertEqual(priority_counts, result['priority_distribution'])
    
    def test_service_caching(self):
        """Test that service results are cached"""
        # First call should create cache
        result1 = self.service.analyze_case_complexity(self.case1.id)
        
        # Second call should use cache
        result2 = self.service.analyze_case_complexity(self.case1.id)
        
        # Results should be identical
        self.assertEqual(result1, result2)
    
    def test_error_handling(self):
        """Test error handling in service methods"""
        # Test with invalid case ID
        result = self.service.analyze_case_complexity(99999)
        self.assertIn('error', result)
        
        # Test with invalid case ID for risk analysis
        result = self.service.analyze_case_risk(99999)
        self.assertIn('error', result)
        
        # Test with invalid case ID for outcome prediction
        result = self.service.predict_case_outcome(99999)
        self.assertIn('error', result)
    
    def test_ai_model_creation(self):
        """Test AI model creation and retrieval"""
        # Test that AI models are created when needed
        model = self.service._get_ai_model('case_analysis', 'complexity_assessment')
        
        self.assertIsInstance(model, AIModel)
        self.assertEqual(model.name, 'complexity_assessment_model')
        self.assertEqual(model.model_type, 'case_analysis')
        self.assertEqual(model.status, 'active')
        
        # Test that same model is returned for same parameters
        model2 = self.service._get_ai_model('case_analysis', 'complexity_assessment')
        self.assertEqual(model.id, model2.id)
    
    def test_input_data_preparation(self):
        """Test input data preparation methods"""
        # Test complexity input data
        complexity_data = self.service._prepare_complexity_input_data(self.case1)
        
        self.assertEqual(complexity_data['case_id'], self.case1.id)
        self.assertEqual(complexity_data['case_type'], self.case1.case_type.name)
        self.assertEqual(complexity_data['court'], self.case1.court.name)
        self.assertEqual(complexity_data['plaintiff'], self.case1.plaintiff)
        self.assertEqual(complexity_data['defendant'], self.case1.defendant)
        self.assertIn('document_count', complexity_data)
        self.assertIn('hearing_count', complexity_data)
        self.assertIn('case_age_days', complexity_data)
        
        # Test risk input data
        risk_data = self.service._prepare_risk_input_data(self.case1)
        
        self.assertEqual(risk_data['case_id'], self.case1.id)
        self.assertIn('has_urgent_documents', risk_data)
        self.assertIn('has_confidential_documents', risk_data)
        self.assertIn('hearing_delays', risk_data)
        self.assertIn('case_complexity_indicators', risk_data)
    
    def test_case_analysis_persistence(self):
        """Test that case analysis results are persisted"""
        # Perform analysis
        result = self.service.analyze_case_complexity(self.case1.id)
        
        # Check that analysis record was created
        analysis = CaseAnalysis.objects.filter(
            case=self.case1,
            analysis_type='complexity_assessment'
        ).first()
        
        self.assertIsNotNone(analysis)
        self.assertEqual(analysis.results, result)
        self.assertEqual(analysis.confidence_score, result['confidence'])
        self.assertEqual(analysis.processing_time, result['processing_time'])
    
    def test_complexity_score_calculation(self):
        """Test complexity score calculation logic"""
        # Test with simple case
        score1 = self.service._calculate_complexity_score(self.case2)
        
        # Test with complex case
        score2 = self.service._calculate_complexity_score(self.case1)
        
        # Complex case should have higher score
        self.assertGreaterEqual(score2, score1)
        
        # Scores should be between 0 and 1
        self.assertGreaterEqual(score1, 0.0)
        self.assertLessEqual(score1, 1.0)
        self.assertGreaterEqual(score2, 0.0)
        self.assertLessEqual(score2, 1.0)
    
    def test_court_workload_calculation(self):
        """Test court workload calculation"""
        workload = self.service._get_court_workload(self.court)
        
        self.assertIn('active_cases', workload)
        self.assertIn('pending_hearings', workload)
        self.assertIn('workload_level', workload)
        
        # Workload level should be one of the expected values
        self.assertIn(workload['workload_level'], ['low', 'medium', 'high'])
        
        # Counts should be non-negative
        self.assertGreaterEqual(workload['active_cases'], 0)
        self.assertGreaterEqual(workload['pending_hearings'], 0)
