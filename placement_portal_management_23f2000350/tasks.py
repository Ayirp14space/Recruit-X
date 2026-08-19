from celery import Celery
from datetime import datetime, timedelta
from models import Job, ApplicationStatus, db
from app import create_app

# Initialize Celery
app = create_app()
celery = Celery(app.name, broker='redis://localhost:6379/0')

@celery.task
def close_expired_drives():
    """Automatically close job drives that have passed their deadline"""
    try:
        # Get all open jobs with expired deadlines
        expired_jobs = Job.query.filter(
            Job.status == 'Open',
            Job.application_deadline < datetime.utcnow()
        ).all()
        
        closed_count = 0
        for job in expired_jobs:
            job.status = ApplicationStatus.CLOSED
            closed_count += 1
        
        # Commit changes
        if closed_count > 0:
            db.session.commit()
            print(f"Automatically closed {closed_count} expired job drives")
        
        return {
            'closed_count': closed_count,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        db.session.rollback()
        print(f"Error in close_expired_drives: {str(e)}")
        return {
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }

# Schedule the task to run daily at midnight
celery.conf.beat_schedule = {
    'close-expired-drives': {
        'task': 'tasks.close_expired_drives',
        'schedule': 60.0,  # Run every 60 seconds for testing (change to 86400 for daily)
    }
}
