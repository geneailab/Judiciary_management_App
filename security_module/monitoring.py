import time
import json
import re
from datetime import datetime, timedelta
from django.core.cache import cache
from django.conf import settings
from django.contrib.auth import get_user_model
from .models import SecurityAlert
from .audit import audit_logger
import logging

User = get_user_model()
logger = logging.getLogger(__name__)


class SecurityMonitor:
    """
    Real-time security monitoring and threat detection
    """
    
    def __init__(self):
        self.suspicious_ips = set()
        self.failed_login_attempts = {}
        self.rate_limit_thresholds = {
            'login_attempts': 5,  # Max failed attempts per minute
            'api_requests': 100,  # Max API requests per minute
            'data_access': 50,    # Max data access operations per minute
        }
    
    def monitor_login_attempt(self, username, ip_address, success, user_agent):
        """Monitor login attempts for suspicious activity"""
        cache_key = f"login_attempts:{ip_address}"
        
        # Get current attempts
        attempts = cache.get(cache_key, [])
        current_time = time.time()
        
        # Add current attempt
        attempts.append({
            'username': username,
            'success': success,
            'timestamp': current_time,
            'user_agent': user_agent
        })
        
        # Keep only recent attempts (last 5 minutes)
        attempts = [a for a in attempts if current_time - a['timestamp'] < 300]
        
        # Check for suspicious patterns
        self._check_login_patterns(attempts, ip_address)
        
        # Store updated attempts
        cache.set(cache_key, attempts, 300)
    
    def _check_login_patterns(self, attempts, ip_address):
        """Check for suspicious login patterns"""
        if not attempts:
            return
        
        # Count failed attempts
        failed_attempts = [a for a in attempts if not a['success']]
        
        # Check for brute force attack
        if len(failed_attempts) >= self.rate_limit_thresholds['login_attempts']:
            self._create_brute_force_alert(ip_address, failed_attempts)
        
        # Check for multiple usernames from same IP
        usernames = set(a['username'] for a in failed_attempts)
        if len(usernames) > 3:
            self._create_suspicious_ip_alert(ip_address, usernames)
    
    def _create_brute_force_alert(self, ip_address, failed_attempts):
        """Create brute force attack alert"""
        alert = SecurityAlert.objects.create(
            alert_type='brute_force',
            severity='high',
            title=f'Brute Force Attack Detected from {ip_address}',
            description=f'Multiple failed login attempts detected from IP {ip_address}',
            details={
                'ip_address': ip_address,
                'attempt_count': len(failed_attempts),
                'attempts': failed_attempts,
                'time_window': '5 minutes'
            }
        )
        
        # Log the alert
        audit_logger.log_security_alert(
            'brute_force',
            f'Brute force attack detected from {ip_address}',
            severity='high',
            alert_id=str(alert.id)
        )
        
        logger.warning(f"Brute force attack detected from {ip_address}")
    
    def _create_suspicious_ip_alert(self, ip_address, usernames):
        """Create suspicious IP alert"""
        alert = SecurityAlert.objects.create(
            alert_type='suspicious_ip',
            severity='medium',
            title=f'Suspicious Activity from {ip_address}',
            description=f'Multiple usernames attempted from single IP',
            details={
                'ip_address': ip_address,
                'usernames': list(usernames),
                'username_count': len(usernames)
            }
        )
        
        audit_logger.log_security_alert(
            'suspicious_ip',
            f'Suspicious IP activity from {ip_address}',
            severity='medium',
            alert_id=str(alert.id)
        )
    
    def monitor_api_access(self, user, ip_address, endpoint, method):
        """Monitor API access for unusual patterns"""
        cache_key = f"api_access:{ip_address}"
        
        # Get current API access
        access_log = cache.get(cache_key, [])
        current_time = time.time()
        
        # Add current access
        access_log.append({
            'user': user.username if user else 'anonymous',
            'endpoint': endpoint,
            'method': method,
            'timestamp': current_time
        })
        
        # Keep only recent access (last minute)
        access_log = [a for a in access_log if current_time - a['timestamp'] < 60]
        
        # Check for unusual patterns
        self._check_api_patterns(access_log, ip_address)
        
        # Store updated access log
        cache.set(cache_key, access_log, 60)
    
    def _check_api_patterns(self, access_log, ip_address):
        """Check for unusual API access patterns"""
        if len(access_log) > self.rate_limit_thresholds['api_requests']:
            self._create_api_abuse_alert(ip_address, access_log)
        
        # Check for unusual endpoints
        endpoints = [a['endpoint'] for a in access_log]
        if self._is_suspicious_endpoint_pattern(endpoints):
            self._create_suspicious_api_alert(ip_address, endpoints)
    
    def _is_suspicious_endpoint_pattern(self, endpoints):
        """Check if endpoint access pattern is suspicious"""
        # Check for rapid access to sensitive endpoints
        sensitive_endpoints = ['/api/admin/', '/api/users/', '/api/security/']
        sensitive_access = [e for e in endpoints if any(se in e for se in sensitive_endpoints)]
        
        return len(sensitive_access) > 5
    
    def _create_api_abuse_alert(self, ip_address, access_log):
        """Create API abuse alert"""
        alert = SecurityAlert.objects.create(
            alert_type='unusual_activity',
            severity='medium',
            title=f'API Abuse Detected from {ip_address}',
            description=f'Excessive API requests detected',
            details={
                'ip_address': ip_address,
                'request_count': len(access_log),
                'time_window': '1 minute'
            }
        )
        
        audit_logger.log_security_alert(
            'api_abuse',
            f'API abuse detected from {ip_address}',
            severity='medium',
            alert_id=str(alert.id)
        )
    
    def _create_suspicious_api_alert(self, ip_address, endpoints):
        """Create suspicious API access alert"""
        alert = SecurityAlert.objects.create(
            alert_type='unusual_activity',
            severity='high',
            title=f'Suspicious API Access from {ip_address}',
            description=f'Unusual access pattern to sensitive endpoints',
            details={
                'ip_address': ip_address,
                'endpoints': endpoints
            }
        )
        
        audit_logger.log_security_alert(
            'suspicious_api',
            f'Suspicious API access from {ip_address}',
            severity='high',
            alert_id=str(alert.id)
        )
    
    def monitor_data_access(self, user, action, object_type, object_id, ip_address):
        """Monitor data access for unusual patterns"""
        cache_key = f"data_access:{user.id if user else 'anonymous'}"
        
        # Get current data access
        access_log = cache.get(cache_key, [])
        current_time = time.time()
        
        # Add current access
        access_log.append({
            'action': action,
            'object_type': object_type,
            'object_id': object_id,
            'ip_address': ip_address,
            'timestamp': current_time
        })
        
        # Keep only recent access (last minute)
        access_log = [a for a in access_log if current_time - a['timestamp'] < 60]
        
        # Check for unusual patterns
        self._check_data_access_patterns(access_log, user, ip_address)
        
        # Store updated access log
        cache.set(cache_key, access_log, 60)
    
    def _check_data_access_patterns(self, access_log, user, ip_address):
        """Check for unusual data access patterns"""
        if len(access_log) > self.rate_limit_thresholds['data_access']:
            self._create_data_access_alert(user, ip_address, access_log)
        
        # Check for unusual object access patterns
        object_types = [a['object_type'] for a in access_log]
        if self._is_suspicious_object_access(object_types):
            self._create_suspicious_data_alert(user, ip_address, object_types)
    
    def _is_suspicious_object_access(self, object_types):
        """Check if object access pattern is suspicious"""
        # Check for rapid access to many different object types
        unique_types = set(object_types)
        return len(unique_types) > 10
    
    def _create_data_access_alert(self, user, ip_address, access_log):
        """Create data access alert"""
        alert = SecurityAlert.objects.create(
            alert_type='unusual_activity',
            severity='medium',
            title=f'Excessive Data Access by {user.username if user else "anonymous"}',
            description=f'Unusually high number of data access operations',
            details={
                'user': user.username if user else 'anonymous',
                'ip_address': ip_address,
                'access_count': len(access_log),
                'time_window': '1 minute'
            }
        )
        
        audit_logger.log_security_alert(
            'data_access_abuse',
            f'Excessive data access by {user.username if user else "anonymous"}',
            severity='medium',
            alert_id=str(alert.id)
        )
    
    def _create_suspicious_data_alert(self, user, ip_address, object_types):
        """Create suspicious data access alert"""
        alert = SecurityAlert.objects.create(
            alert_type='unusual_activity',
            severity='high',
            title=f'Suspicious Data Access Pattern by {user.username if user else "anonymous"}',
            description=f'Unusual access pattern to multiple object types',
            details={
                'user': user.username if user else 'anonymous',
                'ip_address': ip_address,
                'object_types': object_types,
                'unique_types': len(set(object_types))
            }
        )
        
        audit_logger.log_security_alert(
            'suspicious_data_access',
            f'Suspicious data access by {user.username if user else "anonymous"}',
            severity='high',
            alert_id=str(alert.id)
        )
    
    def get_security_status(self):
        """Get current security status"""
        return {
            'active_alerts': SecurityAlert.objects.filter(status='open').count(),
            'suspicious_ips': len(self.suspicious_ips),
            'failed_login_attempts': len(self.failed_login_attempts),
            'last_updated': datetime.now().isoformat()
        }


class ThreatDetector:
    """
    Advanced threat detection using pattern recognition
    """
    
    def __init__(self):
        self.threat_patterns = {
            'sql_injection': [
                r"(\b(union|select|insert|update|delete|drop|create|alter)\b)",
                r"(--|\b(and|or)\b\s+\d+\s*=\s*\d+)",
                r"(\b(exec|execute|xp_|sp_)\b)",
            ],
            'xss_attack': [
                r"(<script[^>]*>.*?</script>)",
                r"(javascript:.*?)",
                r"(on\w+\s*=\s*['\"].*?['\"])",
            ],
            'path_traversal': [
                r"(\.\./|\.\.\\)",
                r"(/%2e%2e%2f|%2e%2e%5c)",
            ],
            'command_injection': [
                r"(\b(cmd|command|exec|system|shell)\b)",
                r"(\||&|;|\$\(|`)",
            ]
        }
    
    def detect_threats(self, request_data, user_input=None):
        """Detect potential security threats"""
        threats = []
        
        # Check request data
        if request_data:
            threats.extend(self._check_input(request_data, 'request_data'))
        
        # Check user input
        if user_input:
            threats.extend(self._check_input(user_input, 'user_input'))
        
        return threats
    
    def _check_input(self, data, source):
        """Check input data for threats"""
        threats = []
        
        # Convert data to string for pattern matching
        if isinstance(data, dict):
            data_str = json.dumps(data)
        elif isinstance(data, list):
            data_str = json.dumps(data)
        else:
            data_str = str(data)
        
        # Check each threat pattern
        for threat_type, patterns in self.threat_patterns.items():
            for pattern in patterns:
                if re.search(pattern, data_str, re.IGNORECASE):
                    threats.append({
                        'type': threat_type,
                        'pattern': pattern,
                        'source': source,
                        'severity': 'high',
                        'timestamp': datetime.now().isoformat()
                    })
        
        return threats
    
    def analyze_user_behavior(self, user, recent_actions):
        """Analyze user behavior for anomalies"""
        anomalies = []
        
        # Check for unusual time patterns
        if self._is_unusual_time_activity(recent_actions):
            anomalies.append({
                'type': 'unusual_time_activity',
                'description': 'User activity at unusual hours',
                'severity': 'medium'
            })
        
        # Check for unusual location patterns
        if self._is_unusual_location_activity(recent_actions):
            anomalies.append({
                'type': 'unusual_location_activity',
                'description': 'User activity from unusual locations',
                'severity': 'high'
            })
        
        return anomalies
    
    def _is_unusual_time_activity(self, actions):
        """Check if user activity is at unusual times"""
        # Simple check for activity between 2 AM and 6 AM
        unusual_hours = [2, 3, 4, 5]
        
        for action in actions:
            if hasattr(action, 'timestamp'):
                hour = action.timestamp.hour
                if hour in unusual_hours:
                    return True
        
        return False
    
    def _is_unusual_location_activity(self, actions):
        """Check if user activity is from unusual locations"""
        # This would typically check against known user locations
        # For now, we'll use a simple implementation
        locations = set()
        
        for action in actions:
            if hasattr(action, 'ip_address') and action.ip_address:
                locations.add(action.ip_address)
        
        # Flag if more than 3 different IPs in recent activity
        return len(locations) > 3


# Global security monitoring instances
security_monitor = SecurityMonitor()
threat_detector = ThreatDetector()
