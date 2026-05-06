import logging
from typing import Dict, List, Any, Optional
from django.template import Template, Context
from django.template.defaultfilters import date, time, floatformat
from django.utils import timezone
from django.conf import settings
from .models import NotificationTemplate
from .security import NotificationSecurityService

logger = logging.getLogger(__name__)

class EnhancedTemplateEngine:
    """Enhanced template engine for notification templates with advanced features"""
    
    def __init__(self):
        self.security_service = NotificationSecurityService()
        self.custom_filters = self._register_custom_filters()
    
    def render_template(
        self,
        template: NotificationTemplate,
        context: Dict[str, Any],
        channel: str = None
    ) -> Dict[str, str]:
        """Render notification template with enhanced features"""
        
        # Sanitize context data
        sanitized_context = self._sanitize_context(context)
        
        # Add default context variables
        enhanced_context = self._build_enhanced_context(sanitized_context, template)
        
        # Choose template based on channel
        template_content = self._get_channel_template(template, channel)
        
        # Render templates
        rendered_content = {}
        
        if template.subject_template:
            rendered_content['subject'] = self._render_text(
                template.subject_template, enhanced_context
            )
        
        if template.body_template:
            rendered_content['body'] = self._render_text(
                template.body_template, enhanced_context
            )
        
        if template.html_template:
            rendered_content['html'] = self._render_html(
                template.html_template, enhanced_context
            )
        
        return rendered_content
    
    def _sanitize_context(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize context data to prevent XSS"""
        sanitized = {}
        for key, value in context.items():
            if isinstance(value, str):
                sanitized[key] = self.security_service.sanitize_content(value)
            else:
                sanitized[key] = value
        return sanitized
    
    def _build_enhanced_context(self, context: Dict[str, Any], template: NotificationTemplate) -> Dict[str, Any]:
        """Build enhanced context with additional variables and functions"""
        enhanced = context.copy()
        
        # Add template metadata
        enhanced.update({
            'template_name': template.name,
            'template_type': template.notification_type,
            'channel': template.channel,
            'variables': template.variables or [],
        })
        
        # Add utility functions
        enhanced.update({
            'format_date': lambda dt, fmt='M d, Y': date(dt, fmt) if dt else '',
            'format_time': lambda dt, fmt='g:i A': time(dt, fmt) if dt else '',
            'format_number': lambda num, places=2: floatformat(num, places),
            'is_empty': lambda val: not val or (isinstance(val, str) and not val.strip()),
            'default': lambda val, default_val: val if val else default_val,
        })
        
        # Add conditional helpers
        enhanced.update({
            'has_value': lambda key: key in enhanced and enhanced[key] is not None,
            'get_value': lambda key, default='': enhanced.get(key, default),
        })
        
        return enhanced
    
    def _get_channel_template(self, template: NotificationTemplate, channel: str = None) -> str:
        """Get appropriate template content for the channel"""
        if not channel:
            channel = template.channel
        
        # For now, return the main template content
        # In the future, this could support channel-specific templates
        return template.body_template
    
    def _render_text(self, template_content: str, context: Dict[str, Any]) -> str:
        """Render text template with error handling"""
        try:
            template = Template(template_content)
            django_context = Context(context)
            return template.render(django_context)
        except Exception as e:
            logger.error(f"Error rendering text template: {str(e)}")
            return f"Error rendering template: {str(e)}"
    
    def _render_html(self, template_content: str, context: Dict[str, Any]) -> str:
        """Render HTML template with additional safety"""
        try:
            # Add HTML-specific context variables
            html_context = context.copy()
            html_context.update({
                'safe_html': lambda content: content,  # Mark as safe for HTML
                'line_breaks': lambda text: text.replace('\n', '<br>') if text else '',
            })
            
            template = Template(template_content)
            django_context = Context(html_context)
            rendered = template.render(django_context)
            
            # Additional HTML sanitization
            return self.security_service.sanitize_content(rendered)
            
        except Exception as e:
            logger.error(f"Error rendering HTML template: {str(e)}")
            return f"<p>Error rendering template: {str(e)}</p>"
    
    def validate_template(self, template_content: str, variables: List[str] = None) -> Dict[str, Any]:
        """Validate template syntax and variables"""
        validation_result = {
            'is_valid': True,
            'errors': [],
            'warnings': [],
            'variables_used': [],
            'variables_missing': []
        }
        
        try:
            # Test template compilation
            template = Template(template_content)
            
            # Extract variables from template
            used_vars = self._extract_template_variables(template_content)
            validation_result['variables_used'] = used_vars
            
            # Check for missing variables
            if variables:
                missing_vars = [var for var in variables if var not in used_vars]
                validation_result['variables_missing'] = missing_vars
                
                if missing_vars:
                    validation_result['warnings'].append(
                        f"Template variables defined but not used: {', '.join(missing_vars)}"
                    )
            
            # Check for undefined variables
            undefined_vars = [var for var in used_vars if variables and var not in variables]
            if undefined_vars:
                validation_result['warnings'].append(
                    f"Variables used but not defined: {', '.join(undefined_vars)}"
                )
            
        except Exception as e:
            validation_result['is_valid'] = False
            validation_result['errors'].append(f"Template syntax error: {str(e)}")
        
        return validation_result
    
    def _extract_template_variables(self, template_content: str) -> List[str]:
        """Extract variable names from template content"""
        import re
        
        # Simple regex to find Django template variables
        variable_pattern = r'\{\{\s*(\w+)\s*\}\}'
        variables = re.findall(variable_pattern, template_content)
        
        # Remove Django template tags and filters
        filtered_vars = []
        for var in variables:
            if not var.startswith(('if', 'for', 'end', 'else', 'elif', 'with', 'load', 'extends', 'block')):
                filtered_vars.append(var)
        
        return list(set(filtered_vars))  # Remove duplicates
    
    def create_template_preview(
        self,
        template: NotificationTemplate,
        sample_context: Dict[str, Any] = None
    ) -> Dict[str, str]:
        """Create a preview of the template with sample data"""
        
        if not sample_context:
            sample_context = self._generate_sample_context(template)
        
        return self.render_template(template, sample_context)
    
    def _generate_sample_context(self, template: NotificationTemplate) -> Dict[str, Any]:
        """Generate sample context data for template preview"""
        sample_data = {
            'recipient_name': 'John Doe',
            'recipient_email': 'john.doe@example.com',
            'case_number': 'CASE-2024-001',
            'case_title': 'Sample Case Title',
            'court_name': 'Sample Court',
            'hearing_date': timezone.now() + timezone.timedelta(days=7),
            'document_name': 'Sample Document.pdf',
            'judge_name': 'Judge Smith',
            'party_name': 'Sample Party',
            'amount': 1500.00,
            'status': 'Pending',
            'due_date': timezone.now() + timezone.timedelta(days=3),
        }
        
        # Add template-specific sample data
        if template.notification_type == 'hearing_scheduled':
            sample_data.update({
                'hearing_time': '10:00 AM',
                'courtroom': 'Courtroom 1A',
                'case_type': 'Civil Case',
            })
        elif template.notification_type == 'document_filed':
            sample_data.update({
                'document_type': 'Motion',
                'filed_by': 'Attorney Johnson',
                'filing_date': timezone.now(),
            })
        elif template.notification_type == 'payment_required':
            sample_data.update({
                'payment_amount': 250.00,
                'payment_due_date': timezone.now() + timezone.timedelta(days=5),
                'payment_method': 'Credit Card',
            })
        
        return sample_data
    
    def _register_custom_filters(self) -> Dict[str, Any]:
        """Register custom template filters"""
        return {
            'currency': lambda value: f"${value:,.2f}" if value else "$0.00",
            'phone': lambda value: self._format_phone(value) if value else '',
            'truncate': lambda value, length=50: value[:length] + '...' if len(value) > length else value,
            'pluralize': lambda value, singular, plural: singular if value == 1 else plural,
        }
    
    def _format_phone(self, phone: str) -> str:
        """Format phone number for display"""
        if not phone:
            return ''
        
        # Remove non-digits
        digits = ''.join(filter(str.isdigit, phone))
        
        if len(digits) == 10:
            return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
        elif len(digits) == 11 and digits[0] == '1':
            return f"+1 ({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
        else:
            return phone
    
    def get_template_statistics(self, template: NotificationTemplate) -> Dict[str, Any]:
        """Get statistics about template usage and performance"""
        from django.db.models import Count, Avg
        
        # Get notification statistics for this template
        notifications = template.notification_set.all()
        
        stats = {
            'total_notifications': notifications.count(),
            'delivery_rate': 0,
            'read_rate': 0,
            'click_rate': 0,
            'average_processing_time': 0,
            'channel_distribution': {},
            'priority_distribution': {},
            'recent_activity': []
        }
        
        if stats['total_notifications'] > 0:
            # Calculate rates
            delivered = notifications.filter(status='delivered').count()
            read = notifications.filter(read_at__isnull=False).count()
            clicked = notifications.filter(clicked_at__isnull=False).count()
            
            stats['delivery_rate'] = (delivered / stats['total_notifications']) * 100
            stats['read_rate'] = (read / stats['total_notifications']) * 100
            stats['click_rate'] = (clicked / stats['total_notifications']) * 100
            
            # Channel distribution
            channel_stats = notifications.values('channel').annotate(count=Count('id'))
            stats['channel_distribution'] = {
                item['channel']: item['count'] for item in channel_stats
            }
            
            # Priority distribution
            priority_stats = notifications.values('priority').annotate(count=Count('id'))
            stats['priority_distribution'] = {
                item['priority']: item['count'] for item in priority_stats
            }
            
            # Recent activity (last 10 notifications)
            recent = notifications.order_by('-created_at')[:10]
            stats['recent_activity'] = [
                {
                    'id': n.id,
                    'recipient': n.recipient.email,
                    'status': n.status,
                    'created_at': n.created_at.isoformat(),
                    'sent_at': n.sent_at.isoformat() if n.sent_at else None
                }
                for n in recent
            ]
        
        return stats
