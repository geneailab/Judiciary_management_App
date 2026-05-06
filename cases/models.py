from django.db import models
from django.utils import timezone
from accounts.models import User
from courts.models import Court
import uuid

class CaseType(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.code} - {self.name}"
    
    def to_json(self):
        """Return JSON-serializable representation of the CaseType"""
        return {
            'id': self.id,
            'name': self.name,
            'code': self.code,
            'description': self.description,
            'is_active': self.is_active
        }

# Case model choices
CASE_STATUS_CHOICES = (
    ('filed', 'Filed'),
    ('pending', 'Pending'),
    ('in_progress', 'In Progress'),
    ('adjourned', 'Adjourned'),
    ('judgment_reserved', 'Judgment Reserved'),
    ('decided', 'Decided'),
    ('appealed', 'Appealed'),
    ('closed', 'Closed'),
    ('dismissed', 'Dismissed'),
)

CASE_PRIORITY_CHOICES = (
    ('low', 'Low'),
    ('normal', 'Normal'),
    ('high', 'High'),
    ('urgent', 'Urgent'),
)

class Case(models.Model):
    """Case model for managing legal cases"""
    
    case_number = models.CharField(max_length=50, unique=True)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    case_type = models.ForeignKey(CaseType, on_delete=models.CASCADE, related_name='cases')
    court = models.ForeignKey(Court, on_delete=models.CASCADE, related_name='cases')
    filing_date = models.DateField()
    status = models.CharField(max_length=20, choices=CASE_STATUS_CHOICES, default='pending')
    priority = models.CharField(max_length=20, choices=CASE_PRIORITY_CHOICES, default='normal')
    is_public = models.BooleanField(default=False)
    is_sensitive = models.BooleanField(default=False)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_cases')
    assigned_judge = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_cases')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'cases'
        ordering = ['-filing_date']
        indexes = [
            models.Index(fields=['case_number']),
            models.Index(fields=['status']),
            models.Index(fields=['filing_date']),
            models.Index(fields=['is_public']),
            models.Index(fields=['assigned_judge']),
            models.Index(fields=['case_type', 'status']),
            models.Index(fields=['court', 'status']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"{self.case_number} - {self.title}"

    def save(self, *args, **kwargs):
        if not self.case_number:
            self.case_number = self.generate_case_number()
        super().save(*args, **kwargs)

    def generate_case_number(self):
        year = timezone.now().year
        court_code = self.court.court_type.upper()[:3]
        case_type_code = self.case_type.code
        
        # Get the last case number for this year and court
        last_case = Case.objects.filter(
            case_number__startswith=f"{case_type_code}/{court_code}/{year}"
        ).order_by('-case_number').first()
        
        if last_case:
            last_number = int(last_case.case_number.split('/')[-1])
            new_number = last_number + 1
        else:
            new_number = 1
            
        return f"{case_type_code}/{court_code}/{year}/{new_number:04d}"

class CaseParty(models.Model):
    PARTY_TYPES = (
        ('plaintiff', 'Plaintiff'),
        ('defendant', 'Defendant'),
        ('witness', 'Witness'),
        ('intervener', 'Intervener'),
        ('third_party', 'Third Party'),
    )
    
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='parties')
    party_type = models.CharField(max_length=20, choices=PARTY_TYPES)
    name = models.CharField(max_length=200)
    address = models.TextField()
    phone_number = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)
    id_number = models.CharField(max_length=50, blank=True)
    lawyer = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        limit_choices_to={'user_type': 'lawyer'}
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.get_party_type_display()}) - {self.case.case_number}"

class CaseStatus(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='status_history')
    status = models.CharField(max_length=20, choices=CASE_STATUS_CHOICES)
    notes = models.TextField(blank=True)
    changed_by = models.ForeignKey(User, on_delete=models.CASCADE)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-changed_at']

    def __str__(self):
        return f"{self.case.case_number} - {self.get_status_display()}"

class CaseNote(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name='notes')
    note = models.TextField()
    is_private = models.BooleanField(default=False)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Note for {self.case.case_number}"
