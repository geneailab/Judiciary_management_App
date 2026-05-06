from django.contrib import admin
from django import forms
from .models import CaseType, Case, CaseParty, CaseStatus, CaseNote

@admin.register(CaseType)
class CaseTypeAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'code')

class CaseAdminForm(forms.ModelForm):
    class Meta:
        model = Case
        fields = '__all__'
    
    def clean(self):
        cleaned_data = super().clean()
        # Ensure CaseType objects are properly handled
        case_type = cleaned_data.get('case_type')
        if case_type and hasattr(case_type, 'to_json'):
            # Convert to JSON-serializable format if needed
            cleaned_data['case_type'] = case_type
        return cleaned_data

@admin.register(Case)
class CaseAdmin(admin.ModelAdmin):
    form = CaseAdminForm
    list_display = ('case_number', 'title', 'status', 'priority', 'assigned_judge', 'filing_date')
    list_filter = ('status', 'priority', 'case_type', 'court', 'filing_date')
    search_fields = ('case_number', 'title')
    readonly_fields = ('case_number', 'created_at', 'updated_at')

@admin.register(CaseParty)
class CasePartyAdmin(admin.ModelAdmin):
    list_display = ('name', 'party_type', 'case', 'lawyer')
    list_filter = ('party_type',)
    search_fields = ('name', 'case__case_number')

@admin.register(CaseStatus)
class CaseStatusAdmin(admin.ModelAdmin):
    list_display = ('case', 'status', 'changed_by', 'changed_at')
    list_filter = ('status', 'changed_at')
    readonly_fields = ('changed_at',)

@admin.register(CaseNote)
class CaseNoteAdmin(admin.ModelAdmin):
    list_display = ('case', 'created_by', 'is_private', 'created_at')
    list_filter = ('is_private', 'created_at')
    readonly_fields = ('created_at',)
