from celery import Celery
from datetime import datetime
from extensions import db
from models import Application, PlacementDrive, Student, Company, User
from tasks.celery_worker import send_email_async
import csv
import io
import os

# Initialize Celery
celery_app = Celery('placement_portal')

@celery_app.task
def export_applications_to_csv(company_id=None, student_id=None, status_filter=None):
    """Export applications to CSV format"""
    try:
        from app import create_app
        
        app = create_app()
        
        with app.app_context():
            query = Application.query
            
            if company_id:
                query = query.join(PlacementDrive).filter(PlacementDrive.company_id == company_id)
            
            if student_id:
                query = query.filter(Application.student_id == student_id)
            
            if status_filter:
                query = query.filter(Application.status == status_filter)
            
            applications = query.all()
            
            # Create CSV content
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write header
            writer.writerow([
                'Application ID', 'Student Name', 'Student Email', 'Drive Title',
                'Company Name', 'Status', 'Application Date', 'Interview Date', 'Final Selection Date', 'Notes'
            ])
            
            # Write data
            for app in applications:
                writer.writerow([
                    app.id,
                    f"{app.student.first_name} {app.student.last_name}",
                    app.student.user.email,
                    app.placement_drive.job_title,
                    app.placement_drive.company.name,
                    app.status.value,
                    app.application_date.strftime('%Y-%m-%d %H:%M:%S'),
                    app.interview_scheduled.strftime('%Y-%m-%d %H:%M:%S') if app.interview_scheduled else '',
                    app.final_selection_date.strftime('%Y-%m-%d %H:%M:%S') if app.final_selection_date else '',
                    app.notes or ''
                ])
            
            csv_content = output.getvalue()
            output.close()
            
            return {
                'success': True,
                'data': csv_content,
                'filename': f'applications_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv',
                'count': len(applications)
            }
            
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

@celery_app.task
def send_bulk_notifications(user_ids, subject, message, notification_type='email'):
    """Send bulk notifications to users"""
    try:
        from app import create_app
        
        app = create_app()
        
        with app.app_context():
            users = User.query.filter(User.id.in_(user_ids)).all()
            
            sent_count = 0
            failed_count = 0
            
            if notification_type == 'email':
                for user in users:
                    try:
                        html_body = f"""
                        <h2>{subject}</h2>
                        <p>Dear {user.username},</p>
                        <p>{message}</p>
                        <p>Best regards,<br>Placement Portal Team</p>
                        """
                        
                        send_email_async.delay(subject, [user.email], html_body)
                        sent_count += 1
                    except Exception:
                        failed_count += 1
            
            return {
                'success': True,
                'sent': sent_count,
                'failed': failed_count,
                'total': len(users)
            }
            
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

@celery_app.task
def backup_database():
    """Create a backup of the database"""
    try:
        from app import create_app
        import sqlite3
        import shutil
        
        app = create_app()
        
        with app.app_context():
            db_path = app.config['SQLALCHEMY_DATABASE_URI'].replace('sqlite:///', '')
            
            if os.path.exists(db_path):
                # Create backup filename with timestamp
                backup_filename = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
                backup_path = os.path.join(os.path.dirname(db_path), backup_filename)
                
                # Copy database file
                shutil.copy2(db_path, backup_path)
                
                return {
                    'success': True,
                    'backup_path': backup_path,
                    'filename': backup_filename,
                    'size': os.path.getsize(backup_path)
                }
            else:
                return {
                    'success': False,
                    'error': 'Database file not found'
                }
                
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

@celery_app.task
def analyze_application_trends():
    """Analyze application trends and generate insights"""
    try:
        from app import create_app
        from sqlalchemy import func
        from datetime import datetime, timedelta
        
        app = create_app()
        
        with app.app_context():
            # Get application trends for the last 30 days
            thirty_days_ago = datetime.utcnow() - timedelta(days=30)
            
            # Daily application counts
            daily_applications = db.session.query(
                func.date(Application.applied_at).label('date'),
                func.count(Application.id).label('count')
            ).filter(
                Application.applied_at >= thirty_days_ago
            ).group_by(
                func.date(Application.applied_at)
            ).order_by('date').all()
            
            # Top companies by applications
            top_companies = db.session.query(
                Company.name,
                func.count(Application.id).label('application_count')
            ).join(JobPosting).join(Application).group_by(
                Company.id, Company.name
            ).order_by(
                func.count(Application.id).desc()
            ).limit(10).all()
            
            # Top job types by applications
            top_job_types = db.session.query(
                JobPosting.job_type,
                func.count(Application.id).label('application_count')
            ).join(Application).filter(
                JobPosting.job_type.isnot(None)
            ).group_by(
                JobPosting.job_type
            ).order_by(
                func.count(Application.id).desc()
            ).limit(10).all()
            
            # Application status distribution
            status_distribution = db.session.query(
                Application.status,
                func.count(Application.id).label('count')
            ).group_by(Application.status).all()
            
            analysis = {
                'daily_trends': [
                    {'date': str(item.date), 'count': item.count}
                    for item in daily_applications
                ],
                'top_companies': [
                    {'name': item.name, 'applications': item.application_count}
                    for item in top_companies
                ],
                'top_job_types': [
                    {'type': item.job_type, 'applications': item.application_count}
                    for item in top_job_types
                ],
                'status_distribution': [
                    {'status': item.status.value, 'count': item.count}
                    for item in status_distribution
                ],
                'analysis_date': datetime.utcnow().isoformat(),
                'period_days': 30
            }
            
            return {
                'success': True,
                'analysis': analysis
            }
            
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

@celery_app.task
def send_welcome_emails(user_ids):
    """Send welcome emails to new users"""
    try:
        from app import create_app
        
        app = create_app()
        
        with app.app_context():
            users = User.query.filter(User.id.in_(user_ids)).all()
            
            sent_count = 0
            
            for user in users:
                try:
                    # Customize welcome message based on user role
                    if user.role.value == 'student':
                        subject = "Welcome to Placement Portal - Student Account"
                        html_body = f"""
                        <h2>Welcome to Placement Portal!</h2>
                        <p>Dear {user.username},</p>
                        <p>Welcome to our Placement Portal! Your student account has been successfully created.</p>
                        <p>Next steps:</p>
                        <ul>
                            <li>Complete your profile information</li>
                            <li>Upload your resume</li>
                            <li>Browse available job opportunities</li>
                            <li>Apply to positions that match your skills</li>
                        </ul>
                        <p>Log in to your dashboard to get started!</p>
                        <p>Best regards,<br>Placement Portal Team</p>
                        """
                    elif user.role.value == 'company':
                        subject = "Welcome to Placement Portal - Company Account"
                        html_body = f"""
                        <h2>Welcome to Placement Portal!</h2>
                        <p>Dear {user.username},</p>
                        <p>Welcome to our Placement Portal! Your company account has been successfully created.</p>
                        <p>Next steps:</p>
                        <ul>
                            <li>Complete your company profile</li>
                            <li>Upload your company logo</li>
                            <li>Post job opportunities</li>
                            <li>Review and manage applications</li>
                        </ul>
                        <p>Log in to your dashboard to get started!</p>
                        <p>Best regards,<br>Placement Portal Team</p>
                        """
                    else:
                        continue  # Skip admin users
                    
                    send_email_async.delay(subject, [user.email], html_body)
                    sent_count += 1
                    
                except Exception:
                    continue
            
            return {
                'success': True,
                'sent': sent_count,
                'total': len(users)
            }
            
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

@celery_app.task
def cleanup_temp_files():
    """Clean up temporary files older than 24 hours"""
    try:
        from app import create_app
        
        app = create_app()
        
        with app.app_context():
            upload_folder = app.config.get('UPLOAD_FOLDER', 'static/uploads')
            temp_folder = os.path.join(upload_folder, 'temp')
            
            if not os.path.exists(temp_folder):
                return {
                    'success': True,
                    'message': 'No temp folder to clean',
                    'files_deleted': 0
                }
            
            deleted_count = 0
            twenty_four_hours_ago = datetime.now().timestamp() - (24 * 3600)
            
            for filename in os.listdir(temp_folder):
                file_path = os.path.join(temp_folder, filename)
                
                if os.path.isfile(file_path):
                    file_mtime = os.path.getmtime(file_path)
                    
                    if file_mtime < twenty_four_hours_ago:
                        try:
                            os.remove(file_path)
                            deleted_count += 1
                        except Exception:
                            continue
            
            return {
                'success': True,
                'files_deleted': deleted_count,
                'temp_folder': temp_folder
            }
            
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }
