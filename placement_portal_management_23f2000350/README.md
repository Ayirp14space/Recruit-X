# Placement Portal Management System

A comprehensive Flask + Vue.js placement portal management system that connects students, companies, and administrators for efficient job placement and recruitment processes.

## Features

### 🔐 Multi-Role Authentication
- **Admin**: Complete system oversight and user management
- **Company**: Job posting, application management, and recruitment
- **Student**: Job search, application tracking, and profile management

### 📊 Dashboard Analytics
- Real-time statistics and insights
- Application tracking and status monitoring
- Performance metrics for all user roles

### 💼 Job Management
- Create, edit, and deactivate job postings
- Application deadline management
- Advanced search and filtering

### 📄 Application System
- Seamless job application process
- Resume upload and management
- Application status tracking (Pending, Under Review, Shortlisted, Accepted, Rejected)

### 🔄 Background Processing
- Celery-powered asynchronous tasks
- Email notifications and reminders
- Automated system maintenance

### 🎨 Modern UI/UX
- Responsive Vue.js frontend
- Tailwind CSS styling
- Intuitive user interface

## Technology Stack

### Backend
- **Flask**: Web framework
- **SQLAlchemy**: ORM and database management
- **JWT**: Authentication and authorization
- **Celery**: Background task processing
- **Redis**: Message broker and caching
- **SQLite**: Database (easily configurable for PostgreSQL/MySQL)

### Frontend
- **Vue.js 3**: Progressive JavaScript framework
- **Axios**: HTTP client for API communication
- **Tailwind CSS**: Utility-first CSS framework
- **Font Awesome**: Icon library

## Installation

### Prerequisites
- Python 3.8+
- Node.js 14+ (for frontend development)
- Redis server
- Git

### Backend Setup

1. **Clone the repository**
```bash
git clone <repository-url>
cd placement_portal_app
```

2. **Create virtual environment**
```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Set up environment variables**
Create a `.env` file in the root directory:
```env
FLASK_APP=run.py
FLASK_ENV=development
SECRET_KEY=your-secret-key-here
JWT_SECRET_KEY=your-jwt-secret-key-here
DATABASE_URL=sqlite:///instance/placement.db
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# Email configuration (optional)
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-app-password
MAIL_DEFAULT_SENDER=your-email@gmail.com
```

5. **Initialize database**
```bash
python create_db.py
```

6. **Start Redis server**
```bash
redis-server
```

7. **Start Celery worker** (in a separate terminal)
```bash
celery -A tasks.celery_worker.celery_app worker --loglevel=info
```

8. **Start Celery beat scheduler** (in another separate terminal)
```bash
celery -A tasks.celery_worker.celery_app beat --loglevel=info
```

9. **Run the Flask application**
```bash
python run.py
```

The application will be available at `http://localhost:5000`

### Frontend Setup

The frontend is already integrated into the Flask application via the single `index.html` template. No separate frontend build process is required.

## Default Credentials

After running `create_db.py`, the following admin account is created:

- **Username**: `admin`
- **Password**: `admin123`
- **Role**: `admin`

## API Endpoints

### Authentication
- `POST /api/auth/register` - User registration
- `POST /api/auth/login` - User login
- `POST /api/auth/refresh` - Refresh access token
- `GET /api/auth/profile` - Get user profile
- `POST /api/auth/logout` - User logout

### Student Endpoints
- `GET /api/student/dashboard` - Student dashboard
- `GET /api/student/jobs` - Get available jobs
- `GET /api/student/jobs/{id}` - Get job details
- `POST /api/student/jobs/{id}/apply` - Apply for job
- `GET /api/student/applications` - Get student applications
- `GET /api/student/profile` - Get student profile
- `PUT /api/student/profile` - Update student profile
- `POST /api/student/resume` - Upload resume

### Company Endpoints
- `GET /api/company/dashboard` - Company dashboard
- `GET /api/company/jobs` - Get company jobs
- `POST /api/company/jobs` - Create job posting
- `GET /api/company/jobs/{id}` - Get job details
- `PUT /api/company/jobs/{id}` - Update job posting
- `DELETE /api/company/jobs/{id}` - Delete job posting
- `GET /api/company/jobs/{id}/applications` - Get job applications
- `PUT /api/company/applications/{id}/status` - Update application status
- `GET /api/company/profile` - Get company profile
- `PUT /api/company/profile` - Update company profile
- `POST /api/company/logo` - Upload company logo

### Admin Endpoints
- `GET /api/admin/dashboard` - Admin dashboard
- `GET /api/admin/users` - Get all users
- `GET /api/admin/users/{id}` - Get user details
- `PUT /api/admin/users/{id}/toggle-status` - Toggle user status
- `GET /api/admin/companies` - Get all companies
- `GET /api/admin/students` - Get all students
- `GET /api/admin/jobs` - Get all jobs
- `GET /api/admin/applications` - Get all applications
- `PUT /api/admin/applications/{id}/status` - Update application status
- `PUT /api/admin/jobs/{id}/toggle-status` - Toggle job status

## Database Schema

The application uses the following main tables:

- **users**: User authentication and role information
- **companies**: Company profiles and details
- **students**: Student profiles and academic information
- **job_postings**: Job listings and requirements
- **applications**: Student job applications and status tracking

## Background Tasks

The system includes several automated background tasks:

- **Application Reminders**: Sends reminders to companies about pending applications
- **Deadline Reminders**: Notifies students about upcoming job deadlines
- **Weekly Reports**: Generates and sends weekly activity reports to admins
- **Database Cleanup**: Removes old rejected applications
- **Job Status Updates**: Automatically deactivates expired job postings

## File Structure

```
placement_portal_app/
├── app.py                 # Flask application factory
├── config.py              # Configuration settings
├── extensions.py          # Flask extensions initialization
├── models.py              # Database models
├── create_db.py           # Database initialization
├── run.py                 # Application entry point
├── requirements.txt       # Python dependencies
├── README.md             # This file
├── routes/               # API route handlers
│   ├── auth.py           # Authentication routes
│   ├── admin.py          # Admin routes
│   ├── company.py        # Company routes
│   └── student.py        # Student routes
├── tasks/                # Background tasks
│   ├── celery_worker.py  # Celery configuration
│   ├── scheduled_jobs.py # Scheduled background tasks
│   └── async_jobs.py     # Asynchronous job processing
├── templates/            # HTML templates
│   └── index.html        # Vue.js single page application
├── static/               # Static assets
│   ├── css/             # CSS files
│   ├── js/              # JavaScript files
│   └── uploads/         # File uploads
├── frontend/             # Vue.js components and views
│   ├── components/      # Reusable Vue components
│   ├── views/          # Vue page views
│   └── main.js         # Vue.js application entry point
└── instance/            # Database files
    └── placement.db     # SQLite database
```

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support and questions, please open an issue in the GitHub repository or contact the development team.

## Future Enhancements

- [ ] Email template customization
- [ ] Advanced analytics and reporting
- [ ] Mobile application
- [ ] Integration with LinkedIn and other job platforms
- [ ] Video interview scheduling
- [ ] Skill assessment tests
- [ ] AI-powered job recommendations
- [ ] Multi-language support
- [ ] Advanced notification system
- [ ] API rate limiting and security enhancements
