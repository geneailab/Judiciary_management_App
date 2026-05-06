# Judiciary Management System (JMS) - Backend

A comprehensive Django REST API backend for the Zambian Judiciary Management System, designed to modernize and streamline judicial operations across all court levels.

## 🏛️ System Overview

The JMS is a complete digital transformation solution for the Zambian judicial system, addressing case backlogs, manual processes, and lack of centralized tracking. It provides secure, integrated management of court operations with enhanced transparency and access to justice.

## ✨ Key Features

### Core Modules
- **👥 User Management**: Role-based authentication for judges, clerks, lawyers, citizens, and administrators
- **⚖️ Case Management**: Complete case lifecycle with automated numbering, status tracking, and party management
- **🏛️ Court Management**: Court hierarchy, courtroom scheduling, and judge assignments
- **📄 Document Management**: Secure file handling, version control, and digital signatures
- **📅 Court Scheduling**: Automated hearing scheduling with conflict detection and notifications
- **📧 E-Filing System**: Online document submission with validation workflows and fee processing
- **🔄 Workflow Automation**: Intelligent case routing, task assignment, and progress tracking
- **📊 Reporting & Analytics**: Real-time dashboards, performance metrics, and trend analysis
- **🔔 Notification System**: Multi-channel notifications (email, SMS, push, in-app)
- **🌐 Public Portal**: Secure public access to case information and court schedules

### Technical Features
- **🔐 Security**: JWT authentication, role-based permissions, audit trails, data encryption
- **📱 API-First**: Comprehensive REST APIs designed for mobile-first Flutter frontend
- **⚡ Performance**: Redis caching, database optimization, background task processing
- **📈 Scalability**: Microservice-ready architecture, horizontal scaling support
- **🔍 Search & Filter**: Advanced filtering, full-text search, and data export capabilities

## 🏗️ Project Structure

\`\`\`
jms/
├── accounts/           # User management and authentication
├── cases/             # Case lifecycle management
├── courts/            # Court and judge administration
├── documents/         # Document management and storage
├── efiling/           # Electronic filing system
├── scheduling/        # Court scheduling and calendar
├── workflows/         # Workflow automation engine
├── reporting/         # Analytics and reporting
├── notifications/     # Multi-channel notification system
├── public_portal/     # Public access APIs
├── scripts/           # Data management and utilities
├── templates/         # Email and document templates
├── media/             # File uploads and storage
├── logs/              # System logs
└── jms/              # Main project configuration
\`\`\`

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.9+
- Redis Server
- PostgreSQL (for production)
- Git

### 1. Clone and Setup

\`\`\`bash
# Clone the repository
git clone <repository-url>
cd judiciary-management-system

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
\`\`\`

### 2. Environment Configuration

\`\`\`bash
# Copy environment template
cp .env.example .env

# Edit .env with your configuration
nano .env  # or your preferred editor
\`\`\`

### 3. Database Setup

\`\`\`bash
# Run migrations
python manage.py makemigrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser
\`\`\`

### 4. Load Sample Data

\`\`\`bash
# Load comprehensive sample data
python manage.py runscript create_comprehensive_sample_data
\`\`\`

### 5. Start Services

\`\`\`bash
# Start Redis (in separate terminal)
redis-server

# Start Celery worker (in separate terminal)
celery -A jms worker -l info

# Start Celery beat scheduler (in separate terminal)
celery -A jms beat -l info

# Start Django development server
python manage.py runserver
\`\`\`

## 📚 API Documentation

### Interactive Documentation
- **Swagger UI**: http://localhost:8000/swagger/
- **ReDoc**: http://localhost:8000/redoc/
- **Admin Panel**: http://localhost:8000/admin/

### Authentication
All API endpoints require authentication except public portal endpoints.

\`\`\`bash
# Login to get JWT tokens
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123"}'

# Use token in subsequent requests
curl -X GET http://localhost:8000/api/cases/ \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
\`\`\`

### Key API Endpoints

#### Authentication & Users
- `POST /api/auth/login/` - User login
- `POST /api/auth/register/` - User registration
- `GET /api/auth/profile/` - Current user profile
- `POST /api/auth/change-password/` - Change password

#### Case Management
- `GET /api/cases/` - List cases (role-filtered)
- `POST /api/cases/` - Create new case
- `GET /api/cases/{id}/` - Case details
- `PUT /api/cases/{id}/status/` - Update case status
- `GET /api/cases/statistics/` - Case statistics

#### Court Operations
- `GET /api/courts/` - List courts
- `GET /api/courts/judges/` - Judge assignments
- `GET /api/scheduling/hearings/` - Hearing schedule
- `POST /api/scheduling/hearings/` - Schedule hearing

#### Document Management
- `POST /api/documents/upload/` - Upload document
- `GET /api/documents/{id}/` - Download document
- `GET /api/documents/{id}/versions/` - Document versions

#### E-Filing
- `POST /api/efiling/submit/` - Submit e-filing
- `GET /api/efiling/submissions/` - List submissions
- `PUT /api/efiling/{id}/review/` - Review submission

#### Reporting
- `GET /api/reporting/dashboard/` - Dashboard data
- `GET /api/reporting/analytics/case-analytics/` - Case analytics
- `POST /api/reporting/export/` - Export reports

#### Notifications
- `GET /api/notifications/` - User notifications
- `PUT /api/notifications/{id}/read/` - Mark as read
- `GET /api/notifications/preferences/` - Notification preferences

#### Public Portal
- `GET /api/public/cases/search/` - Public case search
- `GET /api/public/hearings/` - Public hearing schedule
- `GET /api/public/courts/` - Court information

## 👥 User Roles & Permissions

### System Roles
- **🔧 Admin**: Full system access, user management, system configuration
- **👨‍💼 Manager**: Court operations, reporting, staff management
- **⚖️ Judge**: Case assignment, hearing management, judgment entry
- **📋 Clerk**: Case filing, document management, scheduling assistance
- **👨‍💼 Lawyer**: Client case access, document filing, hearing participation
- **👤 Citizen**: Public information access, e-filing submissions

### Permission Matrix
| Feature | Admin | Manager | Judge | Clerk | Lawyer | Citizen |
|---------|-------|---------|-------|-------|--------|---------|
| User Management | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| Case Creation | ✅ | ✅ | ❌ | ✅ | ❌ | ❌ |
| Case Assignment | ✅ | ✅ | ❌ | ✅ | ❌ | ❌ |
| Document Upload | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| Hearing Scheduling | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ |
| E-Filing | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Public Access | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

## 🧪 Testing

### Sample Login Credentials
\`\`\`
Admin:     admin / admin123
Manager:   manager / manager123
Judge:     judge_mwanawasa / judge123
Clerk:     clerk_lusaka / clerk123
Lawyer:    lawyer_commercial / lawyer123
Citizen:   citizen1 / citizen123
\`\`\`

### API Testing with curl

\`\`\`bash
# Login and get token
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123"}' | \
  python -c "import sys, json; print(json.load(sys.stdin)['access'])")

# Test case listing
curl -X GET http://localhost:8000/api/cases/ \
  -H "Authorization: Bearer $TOKEN"

# Test case creation
curl -X POST http://localhost:8000/api/cases/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test Case",
    "case_type": 1,
    "court": 1,
    "description": "Test case description"
  }'
\`\`\`

### Postman Collection
Import the OpenAPI specification from `/api/schema/` into Postman for comprehensive API testing.

## 🏭 Production Deployment

### Environment Setup
1. **Database**: Configure PostgreSQL
2. **Cache**: Set up Redis cluster
3. **Storage**: Configure AWS S3 or local storage
4. **Email**: Set up SMTP service
5. **Monitoring**: Configure Sentry for error tracking

### Security Checklist
- [ ] Change `SECRET_KEY` to a secure random value
- [ ] Set `DEBUG=False`
- [ ] Configure HTTPS/SSL
- [ ] Set up firewall rules
- [ ] Enable database encryption
- [ ] Configure backup strategies
- [ ] Set up monitoring and alerting

### Docker Deployment
\`\`\`bash
# Build and run with Docker Compose
docker-compose up -d

# Run migrations
docker-compose exec web python manage.py migrate

# Create superuser
docker-compose exec web python manage.py createsuperuser
\`\`\`

## 📊 System Architecture

### Technology Stack
- **Backend**: Django 4.2, Django REST Framework
- **Database**: PostgreSQL (production), SQLite (development)
- **Cache**: Redis
- **Task Queue**: Celery
- **Authentication**: JWT tokens
- **Documentation**: Swagger/OpenAPI
- **File Storage**: Local/AWS S3

### Integration Points
- **Frontend**: Flutter mobile app (API consumer)
- **External Systems**: Government e-services, legal databases
- **Third-party Services**: Email providers, SMS gateways, payment processors

## 🔧 Development

### Code Style
- Follow PEP 8 guidelines
- Use Black for code formatting
- Type hints for better code documentation
- Comprehensive docstrings

### Testing
\`\`\`bash
# Run tests
python manage.py test

# Run with coverage
coverage run --source='.' manage.py test
coverage report
\`\`\`

### Contributing
1. Fork the repository
2. Create feature branch
3. Write tests for new features
4. Ensure all tests pass
5. Submit pull request

## 📞 Support

### Documentation
- API Documentation: `/swagger/`
- Admin Guide: Available in `/docs/`
- User Manual: Available in `/docs/`

### Contact
- **Technical Support**: tech-support@jms.gov.zm
- **System Admin**: admin@jms.gov.zm
- **Project Lead**: project-lead@jms.gov.zm

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- Zambian Judiciary for requirements and guidance
- Django and DRF communities for excellent frameworks
- Contributors and testers

---

**Built with ❤️ for the Zambian Judiciary System**
