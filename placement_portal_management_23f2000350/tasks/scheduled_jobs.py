from celery import Celery
from datetime import datetime, timedelta
from extensions import db
from models import Application, PlacementDrive, Student, ApplicationStatus, DriveStatus
from tasks.celery_worker import send_email_async

# Initialize Celery
celery_app = Celery('placement_portal')

@celery_app.task
def auto_close_expired_drives():
    """Automatically close placement drives with passed deadlines"""
    try:
        from app import create_app
        
        app = create_app()
        
        with app.app_context():
            # Find approved drives whose deadlines have passed
            expired_drives = PlacementDrive.query.filter(
                PlacementDrive.status == DriveStatus.APPROVED,
                PlacementDrive.application_deadline <= datetime.utcnow()
            ).all()
            
            closed_drives = 0
            
            for drive in expired_drives:
                drive.status = DriveStatus.CLOSED
                closed_drives += 1
            
            db.session.commit()
            
            return f"Auto-closed {closed_drives} expired placement drives"
            
    except Exception as e:
        db.session.rollback()
        return f"Failed to auto-close drives: {str(e)}"

@celery_app.task
def send_application_reminders():
    """Send reminders for pending applications"""
    try:
        from app import create_app
        
        app = create_app()
        
        with app.app_context():
            # Find applications that have been pending for more than 3 days
            three_days_ago = datetime.utcnow() - timedelta(days=3)
            
            pending_applications = Application.query.filter(
                Application.status == ApplicationStatus.PENDING,
                Application.applied_at <= three_days_ago
            ).all()
            
            reminders_sent = 0
            
            for application in pending_applications:
                job = JobPosting.query.get(application.job_posting_id)
                if not job:
                    continue
                
                company = job.company
                if not company:
                    continue
                
                # Send reminder email to company
                subject = f"Reminder: Pending Applications for {job.title}"
                recipients = [company.user.email]
                
                html_body = f"""
                <h2>Application Reminder</h2>
                <p>Dear {company.name},</p>
                <p>You have pending applications for the position: <strong>{job.title}</strong></p>
                <p>Number of pending applications: {Application.query.filter_by(
                    job_posting_id=job.id, 
                    status=ApplicationStatus.PENDING
                ).count()}</p>
                <p>Please log in to your dashboard to review these applications.</p>
                <p>Best regards,<br>Placement Portal Team</p>
                """
                
                send_email_async.delay(subject, recipients, html_body)
                reminders_sent += 1
            
            return f"Sent {reminders_sent} application reminders"
            
    except Exception as e:
        return f"Failed to send application reminders: {str(e)}"

@celery_app.task
def cleanup_old_applications():
    """Clean up old rejected applications"""
    try:
        from app import create_app
        
        app = create_app()
        
        with app.app_context():
            # Find rejected applications older than 6 months
            six_months_ago = datetime.utcnow() - timedelta(days=180)
            
            old_applications = Application.query.filter(
                Application.status == ApplicationStatus.REJECTED,
                Application.updated_at <= six_months_ago
            ).all()
            
            deleted_count = 0
            
            for application in old_applications:
                db.session.delete(application)
                deleted_count += 1
            
            db.session.commit()
            
            return f"Cleaned up {deleted_count} old rejected applications"
            
    except Exception as e:
        db.session.rollback()
        return f"Failed to cleanup old applications: {str(e)}"

@celery_app.task
def send_deadline_reminders():
    """Send reminders for upcoming job deadlines"""
    try:
        from app import create_app
        
        app = create_app()
        
        with app.app_context():
            # Find jobs with deadlines in the next 3 days
            three_days_from_now = datetime.utcnow() + timedelta(days=3)
            
            upcoming_jobs = JobPosting.query.filter(
                JobPosting.is_active == True,
                JobPosting.deadline.isnot(None),
                JobPosting.deadline <= three_days_from_now,
                JobPosting.deadline > datetime.utcnow()
            ).all()
            
            reminders_sent = 0
            
            for job in upcoming_jobs:
                # Find students who haven't applied yet
                applied_students = db.session.query(Student.id).join(Application).filter(
                    Application.job_posting_id == job.id
                ).subquery()
                
                eligible_students = Student.query.filter(
                    ~Student.id.in_(applied_students)
                ).all()
                
                for student in eligible_students:
                    # Send reminder email to student
                    subject = f"Job Deadline Reminder: {job.title}"
                    recipients = [student.user.email]
                    
                    html_body = f"""
                    <h2>Job Deadline Reminder</h2>
                    <p>Dear {student.first_name} {student.last_name},</p>
                    <p>This is a reminder that the application deadline for the following position is approaching:</p>
                    <p><strong>{job.title}</strong> at {job.company.name}</p>
                    <p>Deadline: {job.deadline.strftime('%B %d, %Y %I:%M %p')}</p>
                    <p>Don't miss this opportunity! Apply now through your student dashboard.</p>
                    <p>Best regards,<br>Placement Portal Team</p>
                    """
                    
                    send_email_async.delay(subject, recipients, html_body)
                    reminders_sent += 1
            
            return f"Sent {reminders_sent} deadline reminders"
            
    except Exception as e:
        return f"Failed to send deadline reminders: {str(e)}"

@celery_app.task
def generate_weekly_reports():
    """Generate weekly activity reports for admins"""
    try:
        from app import create_app
        from models import User, UserRole
        
        app = create_app()
        
        with app.app_context():
            # Calculate weekly statistics
            one_week_ago = datetime.utcnow() - timedelta(days=7)
            
            new_users = User.query.filter(User.created_at >= one_week_ago).count()
            new_applications = Application.query.filter(Application.applied_at >= one_week_ago).count()
            new_jobs = JobPosting.query.filter(JobPosting.created_at >= one_week_ago).count()
            
            # Get admin users
            admin_users = User.query.filter_by(role=UserRole.ADMIN).all()
            
            report_html = f"""
            <h2>Weekly Placement Portal Report</h2>
            <p>Report for the week ending {datetime.utcnow().strftime('%B %d, %Y')}</p>
            
            <h3>Summary Statistics</h3>
            <ul>
                <li>New Users Registered: {new_users}</li>
                <li>New Job Postings: {new_jobs}</li>
                <li>New Applications: {new_applications}</li>
            </ul>
            
            <h3>Current Totals</h3>
            <ul>
                <li>Total Users: {User.query.count()}</li>
                <li>Total Companies: {len(set(app.job_posting.company_id for app in Application.query.all()))}</li>
                <li>Total Students: {Student.query.count()}</li>
                <li>Total Active Jobs: {JobPosting.query.filter_by(is_active=True).count()}</li>
                <li>Total Applications: {Application.query.count()}</li>
            </ul>
            
            <p>For detailed statistics, please log in to your admin dashboard.</p>
            <p>Best regards,<br>Placement Portal System</p>
            """
            
            # Send report to all admins
            for admin in admin_users:
                subject = "Weekly Placement Portal Report"
                recipients = [admin.email]
                
                send_email_async.delay(subject, recipients, report_html)
            
            return f"Weekly report sent to {len(admin_users)} admins"
            
    except Exception as e:
        return f"Failed to generate weekly reports: {str(e)}"

@celery_app.task
def generate_monthly_activity_report():
    """Generate monthly placement activity report for admin"""
    try:
        from app import create_app
        from models import User, UserRole
        
        app = create_app()
        
        with app.app_context():
            # Get current month and previous month
            now = datetime.utcnow()
            current_month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            
            if now.month == 1:
                previous_month_start = now.replace(year=now.year-1, month=12, day=1, hour=0, minute=0, second=0, microsecond=0)
            else:
                previous_month_start = now.replace(month=now.month-1, day=1, hour=0, minute=0, second=0, microsecond=0)
            
            # Calculate statistics for previous month
            drives_conducted = PlacementDrive.query.filter(
                PlacementDrive.status == DriveStatus.APPROVED,
                PlacementDrive.created_at >= previous_month_start,
                PlacementDrive.created_at < current_month_start
            ).count()
            
            students_applied = db.session.query(Application).join(PlacementDrive).filter(
                Application.application_date >= previous_month_start,
                Application.application_date < current_month_start
            ).distinct(Application.student_id).count()
            
            students_selected = db.session.query(Application).join(PlacementDrive).filter(
                Application.application_date >= previous_month_start,
                Application.application_date < current_month_start,
                Application.status == ApplicationStatus.SELECTED
            ).distinct(Application.student_id).count()
            
            total_applications = db.session.query(Application).join(PlacementDrive).filter(
                Application.application_date >= previous_month_start,
                Application.application_date < current_month_start
            ).count()
            
            # Get top companies
            top_companies = db.session.query(
                Company.name,
                db.func.count(Application.id).label('application_count')
            ).join(PlacementDrive).join(Application).filter(
                Application.application_date >= previous_month_start,
                Application.application_date < current_month_start
            ).group_by(
                Company.id, Company.name
            ).order_by(
                db.func.count(Application.id).desc()
            ).limit(5).all()
            
            # Generate HTML report
            month_name = previous_month_start.strftime("%B %Y")
            
            report_html = f"""
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 20px; }}
                    .header {{ background-color: #2c3e50; color: white; padding: 20px; text-align: center; }}
                    .content {{ padding: 20px; }}
                    .stats {{ display: flex; justify-content: space-around; margin: 20px 0; }}
                    .stat-box {{ background-color: #ecf0f1; padding: 15px; border-radius: 5px; text-align: center; }}
                    .table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
                    .table th, .table td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                    .table th {{ background-color: #3498db; color: white; }}
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>Monthly Placement Activity Report</h1>
                    <h2>{month_name}</h2>
                </div>
                
                <div class="content">
                    <h3>Summary Statistics</h3>
                    <div class="stats">
                        <div class="stat-box">
                            <h4>Drives Conducted</h4>
                            <h2>{drives_conducted}</h2>
                        </div>
                        <div class="stat-box">
                            <h4>Students Applied</h4>
                            <h2>{students_applied}</h2>
                        </div>
                        <div class="stat-box">
                            <h4>Students Selected</h4>
                            <h2>{students_selected}</h2>
                        </div>
                        <div class="stat-box">
                            <h4>Total Applications</h4>
                            <h2>{total_applications}</h2>
                        </div>
                    </div>
                    
                    <h3>Top Companies by Applications</h3>
                    <table class="table">
                        <tr>
                            <th>Company Name</th>
                            <th>Number of Applications</th>
                        </tr>
            """
            
            for company in top_companies:
                report_html += f"""
                        <tr>
                            <td>{company.name}</td>
                            <td>{company.application_count}</td>
                        </tr>
                """
            
            report_html += f"""
                    </table>
                    
                    <h3>Selection Rate</h3>
                    <p>Selection Rate: {(students_selected/students_applied*100):.1f}% if students_applied > 0 else 0%</p>
                    
                    <p><em>Report generated on {now.strftime('%Y-%m-%d %H:%M:%S')}</em></p>
                    <p>For detailed statistics, please log in to your admin dashboard.</p>
                    <p>Best regards,<br>Placement Portal System</p>
                </div>
            </body>
            </html>
            """
            
            # Send report to all admins
            admin_users = User.query.filter_by(role=UserRole.ADMIN).all()
            
            for admin in admin_users:
                subject = f"Monthly Placement Activity Report - {month_name}"
                recipients = [admin.email]
                
                send_email_async.delay(subject, recipients, report_html)
            
            return f"Monthly report for {month_name} sent to {len(admin_users)} admins"
            
    except Exception as e:
        return f"Failed to generate monthly report: {str(e)}"
