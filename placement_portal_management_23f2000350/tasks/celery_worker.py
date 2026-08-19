from celery import Celery
from app import make_celery
from flask import current_app
from extensions import mail
from flask_mail import Message
import os

# Create Celery instance
def create_celery_app(app):
    """Create and configure Celery app"""
    celery = make_celery(app)
    
    # Configure Celery
    celery.conf.update(
        task_serializer='json',
        accept_content=['json'],
        result_serializer='json',
        timezone='UTC',
        enable_utc=True,
        beat_schedule={
            'send-application-reminders': {
                'task': 'tasks.scheduled_jobs.send_application_reminders',
                'schedule': 3600.0,  # Run every hour
            },
            'cleanup-old-applications': {
                'task': 'tasks.scheduled_jobs.cleanup_old_applications',
                'schedule': 86400.0,  # Run daily
            },
            'monthly-activity-report': {
                'task': 'tasks.scheduled_jobs.generate_monthly_activity_report',
                'schedule': 2592000.0,  # Run monthly (30 days)
            },
            'auto-close-expired-drives': {
                'task': 'tasks.scheduled_jobs.auto_close_expired_drives',
                'schedule': 86400.0,  # Run daily at midnight
            },
        },
    )
    
    return celery

# Initialize Celery
celery_app = Celery('placement_portal')

@celery_app.task
def send_email_async(subject, recipients, html_body, text_body=None):
    """Send email asynchronously"""
    try:
        from app import create_app
        app = create_app()
        
        with app.app_context():
            msg = Message(
                subject=subject,
                recipients=recipients,
                html=html_body,
                body=text_body
            )
            
            mail.send(msg)
            return f"Email sent successfully to {', '.join(recipients)}"
            
    except Exception as e:
        return f"Failed to send email: {str(e)}"

@celery_app.task
def process_resume_upload(file_path, student_id):
    """Process uploaded resume asynchronously"""
    try:
        from app import create_app
        from models import Student
        
        app = create_app()
        
        with app.app_context():
            # Here you could add resume parsing logic
            # For now, just validate the file exists
            if os.path.exists(file_path):
                # Update student record or perform additional processing
                student = Student.query.get(student_id)
                if student:
                    # Add any additional processing logic here
                    pass
                return f"Resume processed successfully for student {student_id}"
            else:
                return f"Resume file not found: {file_path}"
                
    except Exception as e:
        return f"Failed to process resume: {str(e)}"

@celery_app.task
def generate_application_report(company_id=None, student_id=None):
    """Generate application reports"""
    try:
        from app import create_app
        from models import Application, Company, Student
        
        app = create_app()
        
        with app.app_context():
            query = Application.query
            
            if company_id:
                query = query.join(JobPosting).filter(JobPosting.company_id == company_id)
            
            if student_id:
                query = query.filter(Application.student_id == student_id)
            
            applications = query.all()
            
            # Generate report data
            report_data = {
                'total_applications': len(applications),
                'pending': len([app for app in applications if app.status.value == 'pending']),
                'under_review': len([app for app in applications if app.status.value == 'under_review']),
                'shortlisted': len([app for app in applications if app.status.value == 'shortlisted']),
                'accepted': len([app for app in applications if app.status.value == 'accepted']),
                'rejected': len([app for app in applications if app.status.value == 'rejected']),
            }
            
            return report_data
            
    except Exception as e:
        return f"Failed to generate report: {str(e)}"

@celery_app.task
def notify_new_application(application_id):
    """Notify company about new application"""
    try:
        from app import create_app
        from models import Application, JobPosting, Company
        
        app = create_app()
        
        with app.app_context():
            application = Application.query.get(application_id)
            if not application:
                return f"Application {application_id} not found"
            
            job = JobPosting.query.get(application.job_posting_id)
            if not job:
                return f"Job posting {application.job_posting_id} not found"
            
            company = Company.query.get(job.company_id)
            if not company:
                return f"Company {job.company_id} not found"
            
            # Send notification email to company
            subject = f"New Application for {job.title}"
            recipients = [company.user.email]
            
            html_body = f"""
            <h2>New Application Received</h2>
            <p>Dear {company.name},</p>
            <p>You have received a new application for the position: <strong>{job.title}</strong></p>
            <p>Applicant: {application.student.first_name} {application.student.last_name}</p>
            <p>Please log in to your dashboard to review the application.</p>
            <p>Best regards,<br>Placement Portal Team</p>
            """
            
            send_email_async.delay(subject, recipients, html_body)
            
            return f"Notification sent for application {application_id}"
            
    except Exception as e:
        return f"Failed to send notification: {str(e)}"
