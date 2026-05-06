from django.db import models
from accounts.models import User

class Court(models.Model):
    COURT_TYPES = (
        ('magistrate', 'Magistrate Court'),
        ('high', 'High Court'),
        ('supreme', 'Supreme Court'),
        ('constitutional', 'Constitutional Court'),
        ('industrial', 'Industrial Relations Court'),
    )
    
    COURT_LEVELS = (
        ('subordinate', 'Subordinate Court'),
        ('superior', 'Superior Court'),
    )
    
    name = models.CharField(max_length=200)
    court_type = models.CharField(max_length=20, choices=COURT_TYPES)
    court_level = models.CharField(max_length=20, choices=COURT_LEVELS)
    location = models.CharField(max_length=200)
    address = models.TextField()
    phone_number = models.CharField(max_length=15)
    email = models.EmailField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.location}"
    
    def to_json(self):
        """Return JSON-serializable representation of the Court"""
        return {
            'id': self.id,
            'name': self.name,
            'court_type': self.court_type,
            'court_level': self.court_level,
            'location': self.location,
            'address': self.address,
            'phone_number': self.phone_number,
            'email': self.email,
            'is_active': self.is_active
        }

class CourtRoom(models.Model):
    court = models.ForeignKey(Court, on_delete=models.CASCADE, related_name='courtrooms')
    room_number = models.CharField(max_length=50)
    capacity = models.PositiveIntegerField()
    facilities = models.TextField(blank=True)  # JSON field for equipment, accessibility, etc.
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['court', 'room_number']

    def __str__(self):
        return f"{self.court.name} - Room {self.room_number}"

class JudgeAssignment(models.Model):
    judge = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'user_type': 'judge'})
    court = models.ForeignKey(Court, on_delete=models.CASCADE)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_primary = models.BooleanField(default=False)  # Primary judge for the court
    specialization = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ['judge', 'court', 'start_date']

    def __str__(self):
        return f"{self.judge.get_full_name()} - {self.court.name}"

class CourtRegistry(models.Model):
    court = models.OneToOneField(Court, on_delete=models.CASCADE, related_name='registry')
    registrar = models.ForeignKey(User, on_delete=models.CASCADE, limit_choices_to={'user_type': 'registrar'})
    deputy_registrar = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='deputy_registrar_courts',
        limit_choices_to={'user_type': 'registrar'}
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.court.name} Registry"
