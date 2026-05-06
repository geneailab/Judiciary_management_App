from django.contrib import admin
from .models import Court, CourtRoom, JudgeAssignment, CourtRegistry

@admin.register(Court)
class CourtAdmin(admin.ModelAdmin):
    list_display = ('name', 'court_type', 'court_level', 'location', 'is_active')
    list_filter = ('court_type', 'court_level', 'is_active')
    search_fields = ('name', 'location')

@admin.register(CourtRoom)
class CourtRoomAdmin(admin.ModelAdmin):
    list_display = ('court', 'room_number', 'capacity', 'is_available')
    list_filter = ('court', 'is_available')
    search_fields = ('court__name', 'room_number')

@admin.register(JudgeAssignment)
class JudgeAssignmentAdmin(admin.ModelAdmin):
    list_display = ('judge', 'court', 'start_date', 'end_date', 'is_primary')
    list_filter = ('court', 'is_primary', 'start_date')
    search_fields = ('judge__username', 'court__name')

@admin.register(CourtRegistry)
class CourtRegistryAdmin(admin.ModelAdmin):
    list_display = ('court', 'registrar', 'deputy_registrar')
    search_fields = ('court__name', 'registrar__username')
