import logging
import requests
import json
from typing import Dict, List, Any, Optional, Union
from django.utils import timezone
from django.conf import settings
from django.core.cache import cache
from datetime import timedelta
from .models import (
    Notification, NotificationChannel, NotificationLog,
    NotificationTemplate, RealTimeNotification
)

logger = logging.getLogger(__name__)

class NotificationIntegrationService:
    """Advanced integration service for external notification providers and APIs"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.timeout = 30
        self.retry_attempts = 3
        self.cache_timeout = 300  # 5 minutes
        
        # Configure providers
        self.providers = self._configure_providers()
    
    def _configure_providers(self) -> Dict[str, Dict[str, Any]]:
        """Configure external notification providers"""
        return {
            'email': {
                'name': 'Email Provider',
                'api_url': getattr(settings, 'EMAIL_PROVIDER_URL', 'https://api.email-provider.com'),
                'api_key': getattr(settings, 'EMAIL_PROVIDER_API_KEY', ''),
                'webhook_url': getattr(settings, 'EMAIL_WEBHOOK_URL', ''),
                'rate_limit': 1000,  # per hour
                'enabled': True
            },
            'sms': {
                'name': 'SMS Provider',
                'api_url': getattr(settings, 'SMS_PROVIDER_URL', 'https://api.sms-provider.com'),
                'api_key': getattr(settings, 'SMS_PROVIDER_API_KEY', ''),
                'webhook_url': getattr(settings, 'SMS_WEBHOOK_URL', ''),
                'rate_limit': 100,  # per hour
                'enabled': True
            },
            'push': {
                'name': 'Push Notification Provider',
                'api_url': getattr(settings, 'PUSH_PROVIDER_URL', 'https://api.push-provider.com'),
                'api_key': getattr(settings, 'PUSH_PROVIDER_API_KEY', ''),
                'webhook_url': getattr(settings, 'PUSH_WEBHOOK_URL', ''),
                'rate_limit': 5000,  # per hour
                'enabled': True
            },
            'slack': {
                'name': 'Slack Integration',
                'api_url': 'https://slack.com/api',
                'api_key': getattr(settings, 'SLACK_BOT_TOKEN', ''),
                'webhook_url': getattr(settings, 'SLACK_WEBHOOK_URL', ''),
                'rate_limit': 50,  # per minute
                'enabled': getattr(settings, 'SLACK_ENABLED', False)
            },
            'teams': {
                'name': 'Microsoft Teams',
                'api_url': 'https://graph.microsoft.com/v1.0',
                'api_key': getattr(settings, 'TEAMS_WEBHOOK_URL', ''),
                'webhook_url': getattr(settings, 'TEAMS_WEBHOOK_URL', ''),
                'rate_limit': 100,  # per minute
                'enabled': getattr(settings, 'TEAMS_ENABLED', False)
            }
        }
    
    def send_notification_via_provider(
        self,
        notification: Notification,
        provider: str,
        retry_count: int = 0
    ) -> Dict[str, Any]:
        """Send notification via external provider"""
        
        if not self._is_provider_enabled(provider):
            return {
                'success': False,
                'error': f'Provider {provider} is not enabled',
                'provider': provider
            }
        
        try:
            # Check rate limits
            if not self._check_rate_limit(provider):
                return {
                    'success': False,
                    'error': f'Rate limit exceeded for {provider}',
                    'provider': provider
                }
            
            # Prepare payload
            payload = self._prepare_provider_payload(notification, provider)
            
            # Send via provider
            response = self._send_to_provider(provider, payload)
            
            # Handle response
            if response['success']:
                # Update notification status
                notification.status = 'sent'
                notification.sent_at = timezone.now()
                notification.metadata = notification.metadata or {}
                notification.metadata.update({
                    'provider': provider,
                    'provider_response': response.get('provider_response', {}),
                    'sent_via': 'external_provider'
                })
                notification.save()
                
                # Log success
                self._log_integration_event(notification, provider, 'sent', response)
                
                return {
                    'success': True,
                    'provider': provider,
                    'message_id': response.get('message_id'),
                    'provider_response': response.get('provider_response', {})
                }
            else:
                # Handle failure
                self._handle_provider_failure(notification, provider, response, retry_count)
                return response
                
        except Exception as e:
            logger.error(f"Error sending notification via {provider}: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'provider': provider
            }
    
    def _is_provider_enabled(self, provider: str) -> bool:
        """Check if provider is enabled"""
        return self.providers.get(provider, {}).get('enabled', False)
    
    def _check_rate_limit(self, provider: str) -> bool:
        """Check if provider rate limit is exceeded"""
        provider_config = self.providers.get(provider, {})
        rate_limit = provider_config.get('rate_limit', 100)
        
        cache_key = f"rate_limit:{provider}:{timezone.now().strftime('%Y-%m-%d-%H')}"
        current_count = cache.get(cache_key, 0)
        
        if current_count >= rate_limit:
            return False
        
        cache.set(cache_key, current_count + 1, 3600)  # 1 hour
        return True
    
    def _prepare_provider_payload(self, notification: Notification, provider: str) -> Dict[str, Any]:
        """Prepare payload for specific provider"""
        
        base_payload = {
            'notification_id': notification.id,
            'recipient': {
                'id': notification.recipient.id,
                'email': notification.recipient.email,
                'name': notification.recipient.get_full_name()
            },
            'content': {
                'subject': notification.subject,
                'message': notification.message,
                'html_content': notification.html_content
            },
            'metadata': notification.metadata or {},
            'timestamp': timezone.now().isoformat()
        }
        
        # Provider-specific payload preparation
        if provider == 'email':
            return self._prepare_email_payload(base_payload, notification)
        elif provider == 'sms':
            return self._prepare_sms_payload(base_payload, notification)
        elif provider == 'push':
            return self._prepare_push_payload(base_payload, notification)
        elif provider == 'slack':
            return self._prepare_slack_payload(base_payload, notification)
        elif provider == 'teams':
            return self._prepare_teams_payload(base_payload, notification)
        else:
            return base_payload
    
    def _prepare_email_payload(self, base_payload: Dict[str, Any], notification: Notification) -> Dict[str, Any]:
        """Prepare email-specific payload"""
        return {
            **base_payload,
            'to': notification.recipient.email,
            'from': getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@example.com'),
            'subject': notification.subject,
            'html': notification.html_content,
            'text': notification.message,
            'reply_to': getattr(settings, 'REPLY_TO_EMAIL', ''),
            'attachments': notification.metadata.get('attachments', []) if notification.metadata else []
        }
    
    def _prepare_sms_payload(self, base_payload: Dict[str, Any], notification: Notification) -> Dict[str, Any]:
        """Prepare SMS-specific payload"""
        return {
            **base_payload,
            'to': notification.recipient.phone_number if hasattr(notification.recipient, 'phone_number') else '',
            'message': notification.message,
            'from': getattr(settings, 'SMS_FROM_NUMBER', ''),
            'priority': notification.priority
        }
    
    def _prepare_push_payload(self, base_payload: Dict[str, Any], notification: Notification) -> Dict[str, Any]:
        """Prepare push notification payload"""
        return {
            **base_payload,
            'device_tokens': notification.metadata.get('device_tokens', []) if notification.metadata else [],
            'title': notification.subject,
            'body': notification.message,
            'data': notification.metadata.get('push_data', {}) if notification.metadata else {},
            'badge': notification.metadata.get('badge', 1) if notification.metadata else 1,
            'sound': notification.metadata.get('sound', 'default') if notification.metadata else 'default'
        }
    
    def _prepare_slack_payload(self, base_payload: Dict[str, Any], notification: Notification) -> Dict[str, Any]:
        """Prepare Slack webhook payload"""
        return {
            'text': f"*{notification.subject}*\n{notification.message}",
            'attachments': [{
                'color': self._get_priority_color(notification.priority),
                'fields': [
                    {
                        'title': 'Recipient',
                        'value': notification.recipient.get_full_name(),
                        'short': True
                    },
                    {
                        'title': 'Priority',
                        'value': notification.priority.upper(),
                        'short': True
                    }
                ],
                'footer': f"Notification ID: {notification.id}",
                'ts': int(timezone.now().timestamp())
            }]
        }
    
    def _prepare_teams_payload(self, base_payload: Dict[str, Any], notification: Notification) -> Dict[str, Any]:
        """Prepare Microsoft Teams webhook payload"""
        return {
            '@type': 'MessageCard',
            '@context': 'http://schema.org/extensions',
            'themeColor': self._get_priority_color(notification.priority),
            'summary': notification.subject,
            'sections': [{
                'activityTitle': notification.subject,
                'activitySubtitle': f"To: {notification.recipient.get_full_name()}",
                'activityText': notification.message,
                'facts': [
                    {
                        'name': 'Priority',
                        'value': notification.priority.upper()
                    },
                    {
                        'name': 'Notification ID',
                        'value': str(notification.id)
                    }
                ]
            }]
        }
    
    def _get_priority_color(self, priority: str) -> str:
        """Get color for priority level"""
        colors = {
            'urgent': '#ff0000',
            'high': '#ff6600',
            'normal': '#0066cc',
            'low': '#00cc00'
        }
        return colors.get(priority, '#666666')
    
    def _send_to_provider(self, provider: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Send payload to external provider"""
        provider_config = self.providers.get(provider, {})
        
        try:
            headers = {
                'Content-Type': 'application/json',
                'Authorization': f"Bearer {provider_config.get('api_key', '')}",
                'User-Agent': 'Judiciary-Notification-System/1.0'
            }
            
            # Use webhook URL if available, otherwise use API URL
            url = provider_config.get('webhook_url') or provider_config.get('api_url')
            
            response = self.session.post(
                url,
                json=payload,
                headers=headers,
                timeout=30
            )
            
            if response.status_code in [200, 201, 202]:
                return {
                    'success': True,
                    'message_id': response.json().get('id') if response.content else None,
                    'provider_response': response.json() if response.content else {}
                }
            else:
                return {
                    'success': False,
                    'error': f"Provider returned status {response.status_code}",
                    'provider_response': response.text
                }
                
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'error': f"Request failed: {str(e)}"
            }
    
    def _handle_provider_failure(self, notification: Notification, provider: str, response: Dict[str, Any], retry_count: int):
        """Handle provider failure and retry logic"""
        max_retries = 3
        
        if retry_count < max_retries:
            # Schedule retry
            retry_delay = 2 ** retry_count  # Exponential backoff: 2, 4, 8 minutes
            
            logger.warning(f"Provider {provider} failed for notification {notification.id}, retrying in {retry_delay} minutes")
            
            # Update notification for retry
            notification.status = 'pending'
            notification.retry_count = retry_count + 1
            notification.save()
            
            # Log the failure
            self._log_integration_event(notification, provider, 'failed', response)
            
        else:
            # Max retries exceeded
            notification.status = 'failed'
            notification.save()
            
            logger.error(f"Provider {provider} failed for notification {notification.id} after {max_retries} retries")
            self._log_integration_event(notification, provider, 'failed_max_retries', response)
    
    def _log_integration_event(self, notification: Notification, provider: str, event_type: str, details: Dict[str, Any]):
        """Log integration events"""
        NotificationLog.objects.create(
            notification=notification,
            event_type=f'integration_{event_type}',
            details={
                'provider': provider,
                'event_type': event_type,
                'timestamp': timezone.now().isoformat(),
                'details': details
            }
        )
    
    def get_provider_status(self, provider: str = None) -> Dict[str, Any]:
        """Get status of notification providers"""
        if provider:
            return self._check_single_provider_status(provider)
        else:
            return {
                provider_name: self._check_single_provider_status(provider_name)
                for provider_name in self.providers.keys()
            }
    
    def _check_single_provider_status(self, provider: str) -> Dict[str, Any]:
        """Check status of a single provider"""
        provider_config = self.providers.get(provider, {})
        
        if not provider_config.get('enabled', False):
            return {
                'provider': provider,
                'status': 'disabled',
                'enabled': False
            }
        
        try:
            # Check provider health
            health_check = self._perform_health_check(provider)
            
            return {
                'provider': provider,
                'status': 'healthy' if health_check['success'] else 'unhealthy',
                'enabled': True,
                'last_check': timezone.now().isoformat(),
                'health_check': health_check
            }
            
        except Exception as e:
            return {
                'provider': provider,
                'status': 'error',
                'enabled': True,
                'error': str(e),
                'last_check': timezone.now().isoformat()
            }
    
    def _perform_health_check(self, provider: str) -> Dict[str, Any]:
        """Perform health check for provider"""
        provider_config = self.providers.get(provider, {})
        
        try:
            # Simple health check - try to connect to provider
            response = self.session.get(
                f"{provider_config.get('api_url', '')}/health",
                timeout=10,
                headers={'Authorization': f"Bearer {provider_config.get('api_key', '')}"}
            )
            
            return {
                'success': response.status_code == 200,
                'response_time': response.elapsed.total_seconds(),
                'status_code': response.status_code
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def sync_with_external_system(self, system_name: str, sync_type: str = 'full') -> Dict[str, Any]:
        """Sync notification data with external system"""
        sync_results = {
            'system': system_name,
            'sync_type': sync_type,
            'synced_records': 0,
            'errors': [],
            'start_time': timezone.now().isoformat()
        }
        
        try:
            if system_name == 'crm':
                sync_results.update(self._sync_with_crm(sync_type))
            elif system_name == 'erp':
                sync_results.update(self._sync_with_erp(sync_type))
            elif system_name == 'analytics':
                sync_results.update(self._sync_with_analytics(sync_type))
            else:
                sync_results['errors'].append(f"Unknown system: {system_name}")
            
        except Exception as e:
            sync_results['errors'].append(str(e))
        
        sync_results['end_time'] = timezone.now().isoformat()
        return sync_results
    
    def _sync_with_crm(self, sync_type: str) -> Dict[str, Any]:
        """Sync with CRM system"""
        # Implementation would depend on your CRM system
        return {
            'synced_records': 0,
            'message': 'CRM sync not implemented'
        }
    
    def _sync_with_erp(self, sync_type: str) -> Dict[str, Any]:
        """Sync with ERP system"""
        # Implementation would depend on your ERP system
        return {
            'synced_records': 0,
            'message': 'ERP sync not implemented'
        }
    
    def _sync_with_analytics(self, sync_type: str) -> Dict[str, Any]:
        """Sync with analytics system"""
        # Implementation would depend on your analytics system
        return {
            'synced_records': 0,
            'message': 'Analytics sync not implemented'
        }

