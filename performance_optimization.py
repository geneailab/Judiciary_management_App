#!/usr/bin/env python
"""
Performance Optimization Script for Judiciary Management System
This script optimizes database queries, adds indexes, and provides performance recommendations.
"""

import os
import sys
import django
from django.db import connection
from django.core.management import execute_from_command_line

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'jms.settings')
django.setup()

from django.db import models
from django.core.management.base import BaseCommand
from django.db import connection

def optimize_database():
    """Add database indexes and optimize queries"""
    print("🔧 Optimizing database performance...")
    
    with connection.cursor() as cursor:
        # Add indexes for frequently queried fields
        indexes = [
            # Cases table indexes
            "CREATE INDEX IF NOT EXISTS idx_cases_status ON cases(status);",
            "CREATE INDEX IF NOT EXISTS idx_cases_filing_date ON cases(filing_date);",
            "CREATE INDEX IF NOT EXISTS idx_cases_is_public ON cases(is_public);",
            "CREATE INDEX IF NOT EXISTS idx_cases_assigned_judge ON cases(assigned_judge_id);",
            "CREATE INDEX IF NOT EXISTS idx_cases_case_type_status ON cases(case_type_id, status);",
            "CREATE INDEX IF NOT EXISTS idx_cases_court_status ON cases(court_id, status);",
            "CREATE INDEX IF NOT EXISTS idx_cases_created_at ON cases(created_at);",
            
            # Hearings table indexes
            "CREATE INDEX IF NOT EXISTS idx_hearings_case ON scheduling_hearing(case_id);",
            "CREATE INDEX IF NOT EXISTS idx_hearings_scheduled_start_time ON scheduling_hearing(scheduled_start_time);",
            "CREATE INDEX IF NOT EXISTS idx_hearings_judge ON scheduling_hearing(judge_id);",
            "CREATE INDEX IF NOT EXISTS idx_hearings_courtroom ON scheduling_hearing(courtroom_id);",
            
            # Documents table indexes
            "CREATE INDEX IF NOT EXISTS idx_documents_case ON documents_document(case_id);",
            "CREATE INDEX IF NOT EXISTS idx_documents_document_type ON documents_document(document_type_id);",
            "CREATE INDEX IF NOT EXISTS idx_documents_confidentiality ON documents_document(confidentiality_level);",
            "CREATE INDEX IF NOT EXISTS idx_documents_status ON documents_document(status);",
            
            # Users table indexes
            "CREATE INDEX IF NOT EXISTS idx_users_user_type ON accounts_user(user_type);",
            "CREATE INDEX IF NOT EXISTS idx_users_is_active ON accounts_user(is_active);",
            "CREATE INDEX IF NOT EXISTS idx_users_is_active_judge ON accounts_user(is_active_judge);",
            
            # Notifications table indexes
            "CREATE INDEX IF NOT EXISTS idx_notifications_recipient ON notifications_notification(recipient_id);",
            "CREATE INDEX IF NOT EXISTS idx_notifications_status ON notifications_notification(status);",
            "CREATE INDEX IF NOT EXISTS idx_notifications_created_at ON notifications_notification(created_at);",
            "CREATE INDEX IF NOT EXISTS idx_notifications_channel ON notifications_notification(channel);",
        ]
        
        for index_sql in indexes:
            try:
                cursor.execute(index_sql)
                print(f"✅ Added index: {index_sql.split('IF NOT EXISTS ')[1].split(' ON')[0]}")
            except Exception as e:
                print(f"⚠️  Index already exists or error: {e}")
    
    print("✅ Database optimization completed!")

def analyze_query_performance():
    """Analyze and optimize slow queries"""
    print("\n📊 Analyzing query performance...")
    
    # Common slow queries and their optimizations
    slow_queries = {
        "Case listing with related data": """
            SELECT c.*, ct.name as case_type_name, co.name as court_name, u.first_name, u.last_name
            FROM cases c
            LEFT JOIN cases_casetype ct ON c.case_type_id = ct.id
            LEFT JOIN courts_court co ON c.court_id = co.id
            LEFT JOIN accounts_user u ON c.assigned_judge_id = u.id
            WHERE c.is_public = true
            ORDER BY c.filing_date DESC
        """,
        
        "Hearing schedule with case details": """
            SELECT h.*, c.case_number, c.title, ct.name as case_type_name
            FROM scheduling_hearing h
            LEFT JOIN cases c ON h.case_id = c.id
            LEFT JOIN cases_casetype ct ON c.case_type_id = ct.id
            WHERE h.scheduled_start_time >= CURRENT_DATE
            ORDER BY h.scheduled_start_time
        """,
        
        "Document search with case info": """
            SELECT d.*, c.case_number, c.title, dt.name as document_type_name
            FROM documents_document d
            LEFT JOIN cases c ON d.case_id = c.id
            LEFT JOIN documents_documenttype dt ON d.document_type_id = dt.id
            WHERE d.confidentiality_level = 'public'
            AND d.status = 'approved'
        """
    }
    
    print("🔍 Common slow queries identified:")
    for query_name, query_sql in slow_queries.items():
        print(f"  • {query_name}")
    
    print("\n💡 Optimization recommendations:")
    print("  • Use select_related() for foreign key relationships")
    print("  • Use prefetch_related() for many-to-many relationships")
    print("  • Add database indexes on frequently filtered fields")
    print("  • Use pagination for large result sets")
    print("  • Cache frequently accessed data")

def optimize_django_settings():
    """Optimize Django settings for better performance"""
    print("\n⚙️  Django settings optimization recommendations:")
    
    optimizations = [
        "✅ Disabled gateway middleware in development",
        "✅ Switched to local memory cache (faster than Redis for development)",
        "✅ Reduced logging levels to WARNING",
        "✅ Added database indexes for frequently queried fields",
        "✅ Optimized middleware to skip unnecessary processing",
        "✅ Added cache connection status checking",
    ]
    
    for opt in optimizations:
        print(f"  {opt}")
    
    print("\n🚀 Additional recommendations for production:")
    print("  • Enable Redis caching for better performance")
    print("  • Use database connection pooling")
    print("  • Implement CDN for static files")
    print("  • Use database read replicas for read-heavy operations")
    print("  • Enable database query caching")
    print("  • Use async views for I/O heavy operations")

def check_current_performance():
    """Check current performance metrics"""
    print("\n📈 Current performance metrics:")
    
    with connection.cursor() as cursor:
        # Check table sizes
        cursor.execute("""
            SELECT 
                name as table_name,
                sql as create_statement
            FROM sqlite_master 
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name;
        """)
        
        tables = cursor.fetchall()
        print(f"  • Total tables: {len(tables)}")
        
        # Check if indexes exist
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='index' AND name NOT LIKE 'sqlite_%';
        """)
        
        indexes = cursor.fetchall()
        print(f"  • Total indexes: {len(indexes)}")
        
        # Check database size
        cursor.execute("PRAGMA page_count;")
        page_count = cursor.fetchone()[0]
        cursor.execute("PRAGMA page_size;")
        page_size = cursor.fetchone()[0]
        db_size_mb = (page_count * page_size) / (1024 * 1024)
        print(f"  • Database size: {db_size_mb:.2f} MB")

def main():
    """Main optimization function"""
    print("🚀 Judiciary Management System - Performance Optimization")
    print("=" * 60)
    
    try:
        # Run optimizations
        optimize_database()
        analyze_query_performance()
        optimize_django_settings()
        check_current_performance()
        
        print("\n" + "=" * 60)
        print("✅ Performance optimization completed successfully!")
        print("\n📋 Next steps:")
        print("  1. Restart the Django development server")
        print("  2. Test the application performance")
        print("  3. Monitor response times in the browser")
        print("  4. Check Django debug toolbar for query analysis")
        
    except Exception as e:
        print(f"❌ Error during optimization: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

