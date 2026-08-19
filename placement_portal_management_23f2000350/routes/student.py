from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from extensions import db
from models import User, UserRole, Student, PlacementDrive, Application, ApplicationStatus, DriveStatus, Job, Interview, Notification, Company
from werkzeug.utils import secure_filename
import os
from datetime import datetime

student_bp = Blueprint('student', __name__)

def student_required(f):
    """Decorator to require student role"""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if not user or user.role != UserRole.STUDENT:
            return jsonify({'error': 'Student access required'}), 403
        
        return f(*args, **kwargs)
    return decorated_function

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']

def get_notification_icon(notification_type):
    """Get font awesome icon class for notification type"""
    icons = {
        'interview': 'fa-calendar-check',
        'shortlist': 'fa-star',
        'selection': 'fa-check-circle',
        'rejection': 'fa-times-circle',
        'application': 'fa-file-alt',
        'deadline': 'fa-clock',
        'general': 'fa-info-circle'
    }
    return icons.get(notification_type, 'fa-bell')

@student_bp.route('/profile', methods=['GET'])
@jwt_required()
@student_required
def get_profile():
    """Get student profile"""
    try:
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        return jsonify(student.to_dict()), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get profile', 'details': str(e)}), 500

@student_bp.route('/profile', methods=['PUT'])
@jwt_required()
@student_required
def update_profile():
    """Update student profile"""
    try:
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        data = request.get_json()
        
        # Update allowed fields
        updatable_fields = ['first_name', 'last_name', 'branch', 'year', 'cgpa', 'phone', 'internship_count', 'skills']
        for field in updatable_fields:
            if field in data:
                if field == 'skills':
                    student.set_skills_list(data[field])
                elif field == 'internship_count':
                    student.internship_count = int(data[field]) if data[field] is not None else 0
                else:
                    setattr(student, field, data[field])
        
        db.session.commit()
        
        return jsonify({
            'message': 'Profile updated successfully',
            'student': student.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update profile', 'details': str(e)}), 500

@student_bp.route('/resume', methods=['POST'])
@jwt_required()
@student_required
def upload_resume():
    """Upload student resume"""
    try:
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if file and allowed_file(file.filename):
            filename = secure_filename(f"resume_{student.id}_{file.filename}")
            file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            
            # Create upload directory if it doesn't exist
            os.makedirs(current_app.config['UPLOAD_FOLDER'], exist_ok=True)
            
            file.save(file_path)
            
            # Update student resume URL
            student.resume_url = f"/static/uploads/{filename}"
            db.session.commit()
            
            return jsonify({
                'message': 'Resume uploaded successfully',
                'resume_url': student.resume_url
            }), 200
        
        return jsonify({'error': 'File type not allowed'}), 400
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to upload resume', 'details': str(e)}), 500

@student_bp.route('/jobs', methods=['GET'])
@jwt_required()
@student_required
def get_jobs():
    """Get available job postings"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        search = request.args.get('search', '')
        location = request.args.get('location', '')
        job_type = request.args.get('job_type', '')
        
        query = Job.query.filter_by(status='Open')
        
        # Filter by deadline (jobs that haven't expired)
        query = query.filter(
            (Job.application_deadline.is_(None)) | 
            (Job.application_deadline > datetime.utcnow())
        )
        
        # Apply search filters
        if search:
            query = query.filter(
                Job.title.contains(search) |
                Job.description.contains(search)
            )
        
        if location:
            query = query.filter(Job.location.contains(location))
        
        if job_type:
            query = query.filter(Job.type == job_type)
        
        jobs = query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        # Get current student's applications to mark applied jobs
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        applied_job_ids = [app.drive_id for app in student.applications] if student else []
        
        job_list = []
        for job in jobs.items:
            job_data = job.to_dict()
            job_data['has_applied'] = job.id in applied_job_ids
            job_list.append(job_data)
        
        return jsonify({
            'jobs': job_list,
            'total': jobs.total,
            'pages': jobs.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get jobs', 'details': str(e)}), 500

@student_bp.route('/jobs/<int:job_id>', methods=['GET'])
@jwt_required()
@student_required
def get_job(job_id):
    """Get specific job posting details"""
    try:
        job = Job.query.filter_by(id=job_id, status='Open').first()
        
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        # Check if deadline has passed
        if job.application_deadline and job.application_deadline <= datetime.utcnow():
            return jsonify({'error': 'Job application deadline has passed'}), 404
        
        # Check if student has already applied
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        has_applied = False
        if student:
            existing_application = Application.query.filter_by(
                student_id=student.id,
                drive_id=job_id
            ).first()
            has_applied = existing_application is not None
        
        job_data = job.to_dict()
        job_data['has_applied'] = has_applied
        
        return jsonify(job_data), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get job', 'details': str(e)}), 500

@student_bp.route('/drives/<int:drive_id>/apply', methods=['POST'])
@jwt_required()
@student_required
def apply_drive(drive_id):
    """Apply for a placement drive"""
    try:
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        # Check if drive exists and is approved
        drive = PlacementDrive.query.filter_by(id=drive_id, status=DriveStatus.APPROVED).first()
        
        if not drive:
            return jsonify({'error': 'Placement drive not found or not approved'}), 404
        
        # Check if deadline has passed
        if drive.application_deadline and drive.application_deadline <= datetime.utcnow():
            return jsonify({'error': 'Placement drive application deadline has passed'}), 400
        
        # Check eligibility criteria
        if drive.eligibility_criteria:
            import json
            try:
                eligibility = json.loads(drive.eligibility_criteria)
                
                # Check branch eligibility - map full names to codes
                branch_mapping = {
                    'Computer Science': 'CS',
                    'Information Technology': 'IT',
                    'Electronics': 'ECE',
                    'Electronics and Communication': 'ECE',
                    'Mechanical': 'MECH',
                    'Civil': 'CIVIL'
                }
                student_branch_code = branch_mapping.get(student.branch, student.branch)
                
                if 'branches' in eligibility and eligibility['branches']:
                    if student_branch_code not in eligibility['branches'] and student.branch not in eligibility['branches']:
                        return jsonify({'error': f'Branch {student.branch} is not eligible for this drive'}), 400
                
                # Check CGPA eligibility
                if 'min_cgpa' in eligibility and eligibility['min_cgpa']:
                    if student.cgpa < eligibility['min_cgpa']:
                        return jsonify({'error': f'CGPA {student.cgpa} is below minimum requirement {eligibility["min_cgpa"]}'}), 400
                
                # Check year eligibility
                if 'years' in eligibility and eligibility['years']:
                    if student.year not in eligibility['years']:
                        return jsonify({'error': f'Year {student.year} is not eligible for this drive'}), 400
                        
            except json.JSONDecodeError:
                return jsonify({'error': 'Invalid eligibility criteria format'}), 500
        
        # Check if already applied
        existing_application = Application.query.filter_by(
            student_id=student.id,
            drive_id=drive_id
        ).first()
        
        if existing_application:
            return jsonify({'error': 'Already applied for this placement drive'}), 400
        
        # Check if student has resume
        if not student.resume_url:
            return jsonify({'error': 'Please upload your resume before applying'}), 400
        
        # Create application
        application = Application(
            student_id=student.id,
            drive_id=drive_id,
            status=ApplicationStatus.APPLIED
        )
        
        # Calculate fit score and skill match percentage
        application.update_fit_score_and_skill_match()
        
        db.session.add(application)
        db.session.commit()
        
        return jsonify({
            'message': 'Application submitted successfully',
            'application': application.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to submit application', 'details': str(e)}), 500

@student_bp.route('/applications/<int:application_id>/timeline', methods=['GET'])
@jwt_required()
@student_required
def get_application_timeline(application_id):
    """Get detailed timeline for a specific application"""
    try:
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        application = Application.query.filter_by(
            id=application_id,
            student_id=student.id
        ).first()
        
        if not application:
            return jsonify({'error': 'Application not found'}), 404
        
        return jsonify({
            'application': application.to_dict(),
            'timeline': application.get_timeline()
        }), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get application timeline', 'details': str(e)}), 500

@student_bp.route('/placement-history', methods=['GET'])
@jwt_required()
@student_required
def placement_history():
    """Get student placement history"""
    try:
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        # Get all applications with placement drive details
        applications = db.session.query(Application).join(PlacementDrive).join(Company).filter(
            Application.student_id == student.id
        ).order_by(Application.application_date.desc()).all()
        
        history = []
        for app in applications:
            history.append({
                'application_id': app.id,
                'company_name': app.placement_drive.company.name,
                'drive_title': app.placement_drive.job_title,
                'application_date': app.application_date.isoformat(),
                'status': app.status.value,
                'interview_scheduled': app.interview_scheduled.isoformat() if app.interview_scheduled else None,
                'final_selection_date': app.final_selection_date.isoformat() if app.final_selection_date else None
            })
        
        return jsonify(history), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get placement history', 'details': str(e)}), 500

@student_bp.route('/courses', methods=['GET'])
@jwt_required()
@student_required
def get_courses():
    """Get student's courses"""
    try:
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        # Mock courses data for now - in real implementation, this would come from a courses table
        courses = [
            {
                'id': 1,
                'title': 'Advanced JavaScript & React',
                'description': 'Master modern web development',
                'progress': {
                    'completion': 75,
                    'practice': 60,
                    'projects': 68
                },
                'status': 'active'
            },
            {
                'id': 2,
                'title': 'Data Structures & Algorithms',
                'description': 'Essential for technical interviews',
                'progress': {
                    'completion': 45,
                    'practice': 80,
                    'projects': 55
                },
                'status': 'active'
            }
        ]
        
        return jsonify(courses), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get courses', 'details': str(e)}), 500

@student_bp.route('/applications', methods=['GET'])
@jwt_required()
@student_required
def get_applications():
    """Get student's applications"""
    try:
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        status = request.args.get('status')
        
        query = Application.query.filter_by(student_id=student.id)
        
        if status:
            try:
                app_status = ApplicationStatus(status)
                query = query.filter_by(status=app_status)
            except ValueError:
                return jsonify({'error': 'Invalid status'}), 400
        
        applications = query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'applications': [app.to_dict() for app in applications.items],
            'total': applications.total,
            'pages': applications.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get applications', 'details': str(e)}), 500

@student_bp.route('/applications/<int:application_id>', methods=['GET'])
@jwt_required()
@student_required
def get_application(application_id):
    """Get specific application details"""
    try:
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        application = Application.query.filter_by(
            id=application_id,
            student_id=student.id
        ).first()
        
        if not application:
            return jsonify({'error': 'Application not found'}), 404
        
        return jsonify(application.to_dict()), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get application', 'details': str(e)}), 500

@student_bp.route('/applications/<int:application_id>', methods=['DELETE'])
@jwt_required()
@student_required
def withdraw_application(application_id):
    """Withdraw application"""
    try:
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        application = Application.query.filter_by(
            id=application_id,
            student_id=student.id
        ).first()
        
        if not application:
            return jsonify({'error': 'Application not found'}), 404
        
        # Only allow withdrawal if application is still applied
        if application.status != ApplicationStatus.APPLIED:
            return jsonify({'error': 'Cannot withdraw application that is already being processed'}), 400
        
        db.session.delete(application)
        db.session.commit()
        
        return jsonify({'message': 'Application withdrawn successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to withdraw application', 'details': str(e)}), 500

@student_bp.route('/dashboard', methods=['GET'])
@jwt_required()
@student_required
def dashboard():
    """Get student dashboard data including statistics, recent applications, and notifications"""
    try:
        student = Student.query.filter_by(user_id=get_jwt_identity()).first()
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        # Get applications with timestamps
        applications = Application.query.filter_by(student_id=student.id)\
            .order_by(Application.applied_at.desc()).all()
        
        # Calculate statistics
        total_jobs = Job.query.filter_by(status='Open').count()
        applied_count = len([app for app in applications if app.status.value == 'applied'])
        shortlisted_count = len([app for app in applications if app.status.value == 'shortlisted'])
        rejected_count = len([app for app in applications if app.status.value == 'rejected'])
        selected_count = len([app for app in applications if app.status.value == 'selected'])
        total_applications = len(applications)
        
        # Calculate percentages
        applied_percentage = (applied_count / total_applications * 100) if total_applications > 0 else 0
        shortlisted_percentage = (shortlisted_count / total_applications * 100) if total_applications > 0 else 0
        rejected_percentage = (rejected_count / total_applications * 100) if total_applications > 0 else 0
        selected_percentage = (selected_count / total_applications * 100) if total_applications > 0 else 0
        
        # Get upcoming interviews
        upcoming_interviews = Interview.query.filter(
            Interview.student_id == student.id,
            Interview.scheduled_at >= datetime.utcnow()
        ).count()
        
        # Get recent applications (last 5)
        recent_applications = []
        for app in applications[:5]:
            drive = app.placement_drive
            company = drive.company if drive else None
            recent_applications.append({
                'id': app.id,
                'jobTitle': drive.job_title if drive else 'Unknown Position',
                'company': company.name if company else 'Unknown Company',
                'status': app.status.value,
                'appliedDate': app.applied_at.strftime('%Y-%m-%d') if app.applied_at else None,
                'applied_at': app.applied_at.isoformat() if app.applied_at else None,
                'shortlisted_at': app.shortlisted_at.isoformat() if app.shortlisted_at else None,
                'interview_scheduled_at': app.interview_scheduled_at.isoformat() if app.interview_scheduled_at else None,
                'selected_at': app.selected_at.isoformat() if app.selected_at else None,
                'rejected_at': app.rejected_at.isoformat() if app.rejected_at else None,
                'description': drive.job_description if drive else 'No description available'
            })
        
        # Get recent notifications (last 5) - simplified since Notification model has limited fields
        notifications = Notification.query.filter_by(
            student_id=student.id
        ).order_by(Notification.id.desc()).limit(5).all()
        
        recent_notifications = []
        for notif in notifications:
            recent_notifications.append({
                'id': notif.id,
                'message': notif.message,
                'type': notif.type,
                'icon': get_notification_icon(notif.type),
                'read': False,
                'createdAt': None
            })
        
        # Get profile data for completion calculation
        profile_data = {
            'resumeUrl': student.resume_url,
            'skills': student.get_skills_list() if student.skills else [],
            'cgpa': student.cgpa,
            'projects': [],
            'email': student.user.email
        }
        
        return jsonify({
            'totalJobs': total_jobs,
            'jobsApplied': applied_count,
            'shortlisted': shortlisted_count,
            'upcomingInterviews': upcoming_interviews,
            'appliedCount': applied_count,
            'appliedPercentage': round(applied_percentage),
            'shortlistedCount': shortlisted_count,
            'shortlistedPercentage': round(shortlisted_percentage),
            'rejectedCount': rejected_count,
            'rejectedPercentage': round(rejected_percentage),
            'selectedCount': selected_count,
            'selectedPercentage': round(selected_percentage),
            'recentApplications': recent_applications,
            'recentNotifications': recent_notifications,
            'profile': profile_data
        }), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get dashboard data', 'details': str(e)}), 500

@student_bp.route('/search/jobs', methods=['GET'])
@jwt_required()
@student_required
def search_jobs():
    """Advanced job search"""
    try:
        # Get search parameters
        search = request.args.get('search', '')
        location = request.args.get('location', '')
        job_type = request.args.get('job_type', '')
        min_salary = request.args.get('min_salary', type=int)
        company = request.args.get('company', '')
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        
        query = Job.query.filter_by(status='Open')
        
        # Filter by deadline
        query = query.filter(
            (Job.application_deadline.is_(None)) | 
            (Job.application_deadline > datetime.utcnow())
        )
        
        # Apply filters
        if search:
            query = query.filter(
                Job.title.contains(search) |
                Job.description.contains(search) |
                Job.description.contains(search)
            )
        
        if location:
            query = query.filter(Job.location.contains(location))
        
        if job_type:
            query = query.filter(Job.type == job_type)
        
        if company:
            query = query.join(Company).filter(Company.name.contains(company))
        
        # Salary filter (basic implementation)
        if min_salary:
            query = query.filter(Job.min_salary.isnot(None))
        
        jobs = query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        # Get current student's applications
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        applied_job_ids = [app.drive_id for app in student.applications] if student else []
        
        job_list = []
        for job in jobs.items:
            job_data = job.to_dict()
            job_data['has_applied'] = job.id in applied_job_ids
            job_list.append(job_data)
        
        return jsonify({
            'jobs': job_list,
            'total': jobs.total,
            'pages': jobs.pages,
            'current_page': page,
            'filters': {
                'search': search,
                'location': location,
                'job_type': job_type,
                'min_salary': min_salary,
                'company': company
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to search jobs', 'details': str(e)}), 500


@student_bp.route('/interviews/confirm', methods=['POST'])
@jwt_required()
@student_required
def confirm_interview():
    """Confirm interview time slot selection"""
    try:
        current_user_id = get_jwt_identity()
        student = Student.query.filter_by(user_id=current_user_id).first()
        
        if not student:
            return jsonify({'error': 'Student profile not found'}), 404
        
        data = request.get_json()
        interview_id = data.get('interview_id')
        selected_slot = data.get('selected_slot')
        
        if not interview_id or not selected_slot:
            return jsonify({'error': 'Interview ID and selected slot are required'}), 400
        
        # Find the interview
        interview = Interview.query.filter_by(
            id=interview_id,
            student_id=student.id
        ).first()
        
        if not interview:
            return jsonify({'error': 'Interview not found'}), 404
        
        # Parse the selected slot time
        # Expected format: "HH:MM AM/PM" or "HH:MM"
        try:
            # Import datetime module for combine function
            import datetime as dt_module
            
            # Try to parse the time
            if 'AM' in selected_slot or 'PM' in selected_slot:
                # Parse 12-hour format
                time_obj = dt_module.datetime.strptime(selected_slot.strip(), '%I:%M %p')
            else:
                # Parse 24-hour format
                time_obj = dt_module.datetime.strptime(selected_slot.strip(), '%H:%M')
            
            # Update the interview scheduled time
            original_date = interview.scheduled_at.date()
            interview.scheduled_at = dt_module.datetime.combine(original_date, time_obj.time())
            
            db.session.commit()
            
            return jsonify({
                'message': 'Interview time confirmed successfully',
                'interview': {
                    'id': interview.id,
                    'scheduled_at': interview.scheduled_at.isoformat(),
                    'type': interview.interview_type
                }
            }), 200
            
        except ValueError as ve:
            return jsonify({'error': f'Invalid time format: {str(ve)}'}), 400
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to confirm interview', 'details': str(e)}), 500
