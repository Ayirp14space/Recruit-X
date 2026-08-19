from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, User, Student, Company, Job, Application, PlacementDrive, Notification, Interview, UserRole, ApplicationStatus, CompanyApprovalStatus
from extensions import db
from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_
import json

admin_bp = Blueprint('admin', __name__, url_prefix='/api/admin')

# Helper function to check admin role
def admin_required():
    def decorator(f):
        def wrapper(*args, **kwargs):
            current_user_id = get_jwt_identity()
            user = User.query.get(current_user_id)
            
            if not user or user.role != UserRole.ADMIN:
                return jsonify({'error': 'Admin access required'}), 403
                
            return f(*args, **kwargs)
        return wrapper
    return decorator

@admin_bp.route('/dashboard', methods=['GET'])
@jwt_required()
def get_dashboard():
    try:
        date_filter = request.args.get('date_filter', 'all')
        
        # Calculate date range based on filter
        end_date = datetime.utcnow()
        if date_filter == '7days':
            start_date = end_date - timedelta(days=7)
        elif date_filter == '30days':
            start_date = end_date - timedelta(days=30)
        elif date_filter == '12months':
            start_date = end_date - timedelta(days=365)
        else:
            start_date = None
        
        # Base queries with date filtering
        def apply_date_filter(query):
            if start_date:
                return query.filter(query.c.created_at >= start_date)
            return query
        
        # Get dashboard statistics
        stats = {}
        
        # Total Active Jobs
        jobs_query = db.session.query(func.count(Job.id)).filter(Job.status == 'Open')
        if start_date:
            jobs_query = jobs_query.filter(Job.created_at >= start_date)
        stats['totalJobs'] = jobs_query.scalar() or 0
        
        # Total Students
        students_query = db.session.query(func.count(Student.id))
        if start_date:
            students_query = students_query.filter(Student.created_at >= start_date)
        stats['totalStudents'] = students_query.scalar() or 0
        
        # Total Companies
        companies_query = db.session.query(func.count(Company.id))
        if start_date:
            companies_query = companies_query.filter(Company.created_at >= start_date)
        stats['totalCompanies'] = companies_query.scalar() or 0
        
        # Total Applications
        applications_query = db.session.query(func.count(Application.id))
        if start_date:
            applications_query = applications_query.filter(Application.applied_at >= start_date)
        stats['totalApplications'] = applications_query.scalar() or 0
        
        # Total Selections
        selections_query = db.session.query(func.count(Application.id)).filter(Application.status == ApplicationStatus.SELECTED)
        if start_date:
            selections_query = selections_query.filter(Application.selected_at >= start_date)
        stats['totalSelections'] = selections_query.scalar() or 0
        
        # Get recent activities
        recent_activities = []
        
        # Recent job postings
        recent_jobs = Job.query.order_by(Job.created_at.desc()).limit(5).all()
        for job in recent_jobs:
            if not start_date or job.created_at >= start_date:
                recent_activities.append({
                    'id': f'job_{job.id}',
                    'type': 'job_posted',
                    'description': f'New job posted: {job.title} at {job.company.name if job.company else "Unknown"}',
                    'timestamp': job.created_at.isoformat() if job.created_at else None,
                    'status': 'Success'
                })
        
        # Recent applications
        recent_applications = Application.query.order_by(Application.applied_at.desc()).limit(5).all()
        for app in recent_applications:
            if not start_date or app.applied_at >= start_date:
                recent_activities.append({
                    'id': f'app_{app.id}',
                    'type': 'application_submitted',
                    'description': f'Application submitted by {app.student.first_name} {app.student.last_name}',
                    'timestamp': app.applied_at.isoformat() if app.applied_at else None,
                    'status': 'Success'
                })
        
        # Recent student registrations
        recent_students = Student.query.order_by(Student.created_at.desc()).limit(5).all()
        for student in recent_students:
            if not start_date or student.created_at >= start_date:
                recent_activities.append({
                    'id': f'student_{student.id}',
                    'type': 'student_registered',
                    'description': f'New student registered: {student.first_name} {student.last_name}',
                    'timestamp': student.created_at.isoformat() if student.created_at else None,
                    'status': 'Success'
                })
        
        # Sort recent activities by timestamp
        recent_activities.sort(key=lambda x: x['timestamp'] or '', reverse=True)
        recent_activities = recent_activities[:10]  # Keep only latest 10
        
        # Chart data
        chart_data = {}
        
        # Application trends (last 6 months)
        application_trends = {'labels': [], 'data': []}
        for i in range(6):
            month_start = datetime.utcnow().replace(day=1) - timedelta(days=i*30)
            month_end = month_start + timedelta(days=32)
            month_end = month_end.replace(day=1) - timedelta(days=1)
            
            count = Application.query.filter(
                Application.applied_at >= month_start,
                Application.applied_at <= month_end
            ).count()
            
            application_trends['labels'].insert(0, month_start.strftime('%b %Y'))
            application_trends['data'].insert(0, count)
        
        chart_data['application_trends'] = application_trends
        
        # Placement statistics
        placed_count = Application.query.filter(Application.status == ApplicationStatus.SELECTED).count()
        in_progress_count = Application.query.filter(
            Application.status.in_([ApplicationStatus.APPLIED, ApplicationStatus.SHORTLISTED])
        ).count()
        not_placed_count = Student.query.count() - placed_count
        
        chart_data['placement_stats'] = [placed_count, in_progress_count, not_placed_count]
        
        return jsonify({
            'stats': stats,
            'recent_activities': recent_activities,
            'chart_data': chart_data
        })
        
    except Exception as e:
        return jsonify({'error': 'Failed to load dashboard data', 'details': str(e)}), 500

@admin_bp.route('/jobs', methods=['GET'])
@jwt_required()
def get_jobs():
    try:
        status_filter = request.args.get('status')
        company_filter = request.args.get('company')
        search_filter = request.args.get('search')
        
        # Build query
        query = Job.query.join(Company)
        
        if status_filter:
            query = query.filter(Job.status == status_filter)
        
        if company_filter:
            query = query.filter(Job.company_id == company_filter)
        
        if search_filter:
            query = query.filter(
                or_(
                    Job.title.ilike(f'%{search_filter}%'),
                    Job.description.ilike(f'%{search_filter}%'),
                    Company.name.ilike(f'%{search_filter}%')
                )
            )
        
        jobs = query.order_by(Job.created_at.desc()).all()
        
        result = []
        for job in jobs:
            applicants_count = Application.query.filter_by(job_id=job.id).count()
            result.append({
                'id': job.id,
                'title': job.title,
                'company_name': job.company.name if job.company else 'Unknown',
                'type': job.type,
                'location': job.location,
                'application_deadline': job.application_deadline.isoformat() if job.application_deadline else None,
                'status': job.status,
                'applicants_count': applicants_count,
                'created_at': job.created_at.isoformat() if job.created_at else None
            })
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': 'Failed to load jobs', 'details': str(e)}), 500

@admin_bp.route('/jobs/<int:job_id>/status', methods=['PUT'])
@jwt_required()
def update_job_status(job_id):
    try:
        data = request.get_json()
        new_status = data.get('status')
        
        job = Job.query.get_or_404(job_id)
        job.status = new_status
        db.session.commit()
        
        return jsonify({'message': 'Job status updated successfully'})
        
    except Exception as e:
        return jsonify({'error': 'Failed to update job status', 'details': str(e)}), 500

@admin_bp.route('/jobs/<int:job_id>', methods=['DELETE'])
@jwt_required()
def delete_job(job_id):
    try:
        job = Job.query.get_or_404(job_id)
        
        # Delete related applications first
        Application.query.filter_by(job_id=job_id).delete()
        
        db.session.delete(job)
        db.session.commit()
        
        return jsonify({'message': 'Job deleted successfully'})
        
    except Exception as e:
        return jsonify({'error': 'Failed to delete job', 'details': str(e)}), 500

@admin_bp.route('/students', methods=['GET'])
@jwt_required()
def get_students():
    try:
        department_filter = request.args.get('department')
        batch_filter = request.args.get('batch')
        search_filter = request.args.get('search')
        
        # Build query
        query = Student.query.join(User)
        
        if department_filter:
            query = query.filter(Student.branch == department_filter)
        
        if batch_filter:
            query = query.filter(Student.year == int(batch_filter))
        
        if search_filter:
            query = query.filter(
                or_(
                    Student.first_name.ilike(f'%{search_filter}%'),
                    Student.last_name.ilike(f'%{search_filter}%'),
                    Student.roll_number.ilike(f'%{search_filter}%'),
                    Student.email.ilike(f'%{search_filter}%')
                )
            )
        
        students = query.order_by(Student.created_at.desc()).all()
        
        result = []
        for student in students:
            # Check placement status
            placed_applications = Application.query.filter_by(
                student_id=student.id,
                status=ApplicationStatus.SELECTED
            ).count()
            
            placement_status = 'Placed' if placed_applications > 0 else 'Not Placed'
            if placed_applications == 0 and Application.query.filter_by(student_id=student.id).count() > 0:
                placement_status = 'In Progress'
            
            result.append({
                'id': student.id,
                'first_name': student.first_name,
                'last_name': student.last_name,
                'email': student.user.email if student.user else '',
                'roll_number': student.roll_number,
                'branch': student.branch,
                'year': student.year,
                'cgpa': student.cgpa,
                'is_active': student.user.is_active if student.user else False,
                'placement_status': placement_status,
                'created_at': student.created_at.isoformat() if student.created_at else None
            })
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': 'Failed to load students', 'details': str(e)}), 500

@admin_bp.route('/students/<int:student_id>/status', methods=['PUT'])
@jwt_required()
def update_student_status(student_id):
    try:
        data = request.get_json()
        is_active = data.get('is_active')
        
        student = Student.query.get_or_404(student_id)
        if student.user:
            student.user.is_active = is_active
            db.session.commit()
        
        return jsonify({'message': 'Student status updated successfully'})
        
    except Exception as e:
        return jsonify({'error': 'Failed to update student status', 'details': str(e)}), 500

@admin_bp.route('/companies', methods=['GET'])
@jwt_required()
def get_companies():
    try:
        # Build query
        query = Company.query.join(User)
        
        companies = query.order_by(Company.created_at.desc()).all()
        
        result = []
        for company in companies:
            # Count jobs
            jobs_count = Job.query.filter_by(company_id=company.id).count()
            # For selected count, just return 0 for now to avoid join complexity
            # Applications connect through PlacementDrive, not directly to Job
            selected_count = 0
            
            result.append({
                'id': company.id,
                'name': company.name,
                'email': company.user.email if company.user else '',
                'industry': '',  # Not in model
                'location': '',  # Not in model
                'approval_status': company.approval_status.value if company.approval_status else 'pending',
                'is_active': True,  # Default since column removed
                'jobs_count': jobs_count,
                'hiring_stats': f'{selected_count} selected',
                'created_at': company.created_at.isoformat() if company.created_at else None
            })
        
        return jsonify(result)
        
    except Exception as e:
        import traceback
        print("GET COMPANIES ERROR:", str(e))
        print(traceback.format_exc())
        return jsonify({'error': 'Failed to load companies', 'details': str(e)}), 500

@admin_bp.route('/companies/<int:company_id>/approve', methods=['PUT'])
@jwt_required()
def approve_company(company_id):
    try:
        data = request.get_json()
        approval_status = data.get('approval_status')
        
        company = Company.query.get_or_404(company_id)
        company.approval_status = approval_status
        db.session.commit()
        
        return jsonify({'message': f'Company {approval_status.lower()} successfully'})
        
    except Exception as e:
        return jsonify({'error': 'Failed to update company approval', 'details': str(e)}), 500

@admin_bp.route('/companies', methods=['POST'])
@jwt_required()
def create_company():
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['name', 'email', 'industry', 'location']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'{field} is required'}), 400
        
        # Check if email already exists
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'error': 'Email already exists'}), 400
        
        # Create unique username
        base_username = data['email'].split('@')[0]
        username = base_username
        counter = 1
        while User.query.filter_by(username=username).first():
            username = f"{base_username}{counter}"
            counter += 1
        
        user = User(
            username=username,
            email=data['email'],
            role=UserRole.COMPANY,
            is_active=True
        )
        user.set_password('company123')  # Default password
        db.session.add(user)
        db.session.flush()  # Get user ID
        
        # Create company profile - NEVER include location to avoid DB column issues
        company = Company(
            user_id=user.id,
            name=data['name'],
            website=data.get('website', ''),
            approval_status=CompanyApprovalStatus.APPROVED
        )
        db.session.add(company)
        db.session.commit()
        
        return jsonify({
            'message': 'Company created successfully',
            'company': {
                'id': company.id,
                'company_id': company.id,
                'name': company.name,
                'company_name': company.name,
                'email': user.email,
                'contact_email': user.email,
                'location': '',  # Removed from model
                'website': company.website,
                'approval_status': company.approval_status.value if company.approval_status else 'pending'
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        import traceback
        error_str = str(e)
        print("CREATE COMPANY ERROR:", error_str)
        print(traceback.format_exc())
        
        # Check for specific errors and return cleaner messages
        if 'UNIQUE constraint failed' in error_str:
            if 'users.email' in error_str:
                return jsonify({'error': 'Email already exists. Please use a different email.'}), 400
            if 'users.username' in error_str:
                return jsonify({'error': 'Username already exists. Please use a different email.'}), 400
        
        return jsonify({'error': 'Failed to create company', 'details': error_str}), 500

@admin_bp.route('/companies/<int:company_id>', methods=['PUT'])
@jwt_required()
def update_company(company_id):
    try:
        data = request.get_json()
        print("UPDATE COMPANY DATA:", data)
        
        company = Company.query.get_or_404(company_id)
        print("FOUND COMPANY:", company.name)
        
        # Update company details
        if 'name' in data:
            company.name = data['name']
        if 'location' in data:
            # Location removed from model, skip this field
            pass
        if 'website' in data:
            company.website = data['website']
        if 'approval_status' in data:
            status_map = {
                'Approved': CompanyApprovalStatus.APPROVED,
                'Pending': CompanyApprovalStatus.PENDING,
                'Rejected': CompanyApprovalStatus.REJECTED,
                'Blacklisted': CompanyApprovalStatus.BLACKLISTED
            }
            company.approval_status = status_map.get(data['approval_status'], CompanyApprovalStatus.PENDING)
        
        # Update email if provided and different
        if 'email' in data and data['email'] != company.user.email:
            if User.query.filter_by(email=data['email']).first():
                return jsonify({'error': 'Email already exists'}), 400
            company.user.email = data['email']
        
        db.session.commit()
        
        return jsonify({
            'message': 'Company updated successfully',
            'company': {
                'id': company.id,
                'company_id': company.id,
                'name': company.name,
                'company_name': company.name,
                'email': company.user.email if company.user else '',
                'contact_email': company.user.email if company.user else '',
                'location': '',  # Removed from model
                'website': company.website,
                'approval_status': company.approval_status.value if company.approval_status else 'pending'
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update company', 'details': str(e)}), 500

@admin_bp.route('/companies/<int:company_id>', methods=['DELETE'])
@jwt_required()
def delete_company(company_id):
    try:
        company = Company.query.get_or_404(company_id)
        
        # Delete related jobs first
        Job.query.filter_by(company_id=company_id).delete()
        
        # Delete company
        db.session.delete(company)
        
        # Delete user account
        if company.user:
            db.session.delete(company.user)
        
        db.session.commit()
        
        return jsonify({'message': 'Company deleted successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to delete company', 'details': str(e)}), 500

@admin_bp.route('/companies/<int:company_id>', methods=['GET'])
@jwt_required()
def get_company(company_id):
    try:
        company = Company.query.get_or_404(company_id)
        
        # Count jobs and hiring stats
        jobs_count = Job.query.filter_by(company_id=company.id).count()
        selected_count = Application.query.join(Job).filter(
            Job.company_id == company.id,
            Application.status == ApplicationStatus.SELECTED
        ).count()
        
        return jsonify({
            'id': company.id,
            'name': company.name,
            'email': company.user.email if company.user else '',
            'industry': '',  # Not in model
            'location': '',  # Removed from model
            'description': '',  # Not in model
            'website': company.website,
            'approval_status': company.approval_status,
            'is_active': True,  # Default since column removed
            'jobs_count': jobs_count,
            'hiring_count': selected_count,
            'created_at': company.created_at.isoformat() if company.created_at else None
        })
        
    except Exception as e:
        return jsonify({'error': 'Failed to load company', 'details': str(e)}), 500

@admin_bp.route('/applications', methods=['GET'])
@jwt_required()
def get_applications():
    try:
        status_filter = request.args.get('status')
        company_filter = request.args.get('company')
        student_filter = request.args.get('student')
        
        # Debug: Check raw counts
        total_apps = Application.query.count()
        total_students = Student.query.count()
        total_drives = PlacementDrive.query.count()
        print(f"DEBUG: Total applications={total_apps}, students={total_students}, drives={total_drives}")
        
        # Build query - Application links to PlacementDrive which links to Company
        query = Application.query.join(Student).join(PlacementDrive)
        
        if status_filter:
            query = query.filter(Application.status == status_filter)
        
        if company_filter:
            query = query.filter(PlacementDrive.company_id == company_filter)
        
        if student_filter:
            query = query.filter(
                or_(
                    Student.first_name.ilike(f'%{student_filter}%'),
                    Student.last_name.ilike(f'%{student_filter}%'),
                    Student.roll_number.ilike(f'%{student_filter}%')
                )
            )
        
        applications = query.order_by(Application.applied_at.desc()).all()
        print(f"DEBUG: Found {len(applications)} applications after query")
        
        result = []
        for app in applications:
            student = app.student
            drive = app.placement_drive
            company = drive.company if drive else None
            
            result.append({
                'id': app.id,
                'student_name': f'{student.first_name} {student.last_name}' if student else 'Unknown',
                'student_email': '',
                'student_phone': '',
                'student_roll_number': student.roll_number if student else '',
                'department': student.branch if student else 'Unknown',
                'cgpa': student.cgpa if student else 0,
                'company_name': company.name if company else 'Unknown',
                'job_title': drive.job_title if drive else 'Unknown',
                'job_type': 'Full-time',
                'job_location': '',
                'package': 0,  # Company model doesn't have package_offered
                'applied_at': app.applied_at.isoformat() if app.applied_at else None,
                'shortlisted_at': app.shortlisted_at.isoformat() if app.shortlisted_at else None,
                'interview_scheduled_at': app.interview_scheduled_at.isoformat() if app.interview_scheduled_at else None,
                'selected_at': app.selected_at.isoformat() if app.selected_at else None,
                'rejected_at': app.rejected_at.isoformat() if app.rejected_at else None,
                'status': app.status.value if app.status else None,
                'priority': 'Medium',
                'resume_file': student.resume_url if student else '',
                'resume_uploaded_date': ''
            })
        
        print(f"DEBUG: Returning {len(result)} applications")
        return jsonify(result)
        
    except Exception as e:
        import traceback
        print(f"DEBUG APPLICATIONS ERROR: {str(e)}")
        print(traceback.format_exc())
        return jsonify({'error': 'Failed to load applications', 'details': str(e)}), 500

@admin_bp.route('/notifications', methods=['GET'])
@jwt_required()
def get_notifications():
    try:
        notifications = Notification.query.order_by(Notification.id.desc()).limit(20).all()
        
        result = []
        for notification in notifications:
            result.append({
                'id': notification.id,
                'message': notification.message,
                'target': notification.type,
                'created_at': None,
                'status': 'Success'
            })
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'error': 'Failed to load notifications', 'details': str(e)}), 500

@admin_bp.route('/applications/<int:application_id>/status', methods=['PATCH'])
@jwt_required()
def update_application_status(application_id):
    try:
        data = request.get_json()
        new_status = data.get('status')
        note = data.get('note', '')
        
        print(f"DEBUG: Updating application {application_id} to status '{new_status}'")
        
        if not new_status:
            return jsonify({'error': 'Status is required'}), 400
        
        application = Application.query.get_or_404(application_id)
        print(f"DEBUG: Found application {application.id}, current status: {application.status}")
        
        # Map frontend status to ApplicationStatus enum
        status_map = {
            'Pending': ApplicationStatus.APPLIED,
            'Under Review': ApplicationStatus.SHORTLISTED,
            'Accepted': ApplicationStatus.SELECTED,
            'Rejected': ApplicationStatus.REJECTED,
            'Withdrawn': ApplicationStatus.REJECTED  # Map Withdrawn to REJECTED
        }
        
        app_status = status_map.get(new_status)
        if not app_status:
            return jsonify({'error': f'Invalid status: {new_status}'}), 400
        
        application.status = app_status
        
        # Update timestamp based on status
        if app_status == ApplicationStatus.SHORTLISTED and not application.shortlisted_at:
            application.shortlisted_at = datetime.utcnow()
        elif app_status == ApplicationStatus.SELECTED and not application.selected_at:
            application.selected_at = datetime.utcnow()
        elif app_status == ApplicationStatus.REJECTED and not application.rejected_at:
            application.rejected_at = datetime.utcnow()
        
        # Add note if provided - handle case where notes column doesn't exist
        if note:
            try:
                application.notes = note
            except Exception as note_error:
                print(f"DEBUG: Could not save note: {note_error}")
        
        db.session.commit()
        print(f"DEBUG: Successfully updated application {application_id}")
        
        return jsonify({
            'message': 'Application status updated successfully',
            'application': {
                'id': application.id,
                'status': application.status.value
            }
        })
        
    except Exception as e:
        db.session.rollback()
        import traceback
        print(f"DEBUG ERROR: {str(e)}")
        print(traceback.format_exc())
        return jsonify({'error': 'Failed to update application status', 'details': str(e)}), 500

@admin_bp.route('/notifications', methods=['POST'])
@jwt_required()
def send_notification():
    try:
        data = request.get_json()
        title = data.get('title')
        message = data.get('message')
        
        # Handle both old and new frontend field names
        notification_type = data.get('type', 'info')
        target_audience = data.get('target_audience') or data.get('target', 'all')
        target_department = data.get('target_department') or data.get('department')
        scheduled_at = data.get('scheduled_at')
        
        print(f"DEBUG NOTIFICATION: title={title}, type={notification_type}, target={target_audience}")
        
        if not title or not message:
            return jsonify({'error': 'Title and message are required'}), 400
        
        # Get current user ID for sender
        current_user_id = get_jwt_identity()
        print(f"DEBUG: current_user_id={current_user_id}")
        
        if not current_user_id:
            return jsonify({'error': 'Authentication required'}), 401
        
        # Parse scheduled_at if provided
        scheduled_datetime = None
        if scheduled_at:
            try:
                scheduled_datetime = datetime.fromisoformat(scheduled_at.replace('Z', '+00:00'))
            except:
                pass
        
        # Create notification - ONLY use existing columns
        # Get first student as default (required by DB schema)
        first_student = Student.query.first()
        student_id = first_student.id if first_student else 1
        
        notification = Notification(
            message=f"{title}: {message}",
            type=notification_type,
            student_id=student_id
        )
        db.session.add(notification)
        db.session.commit()
        
        return jsonify({
            'message': 'Notification created successfully',
            'notification': {
                'id': notification.id,
                'title': title,
                'type': notification.type,
                'target': 'all'
            }
        })
        
    except Exception as e:
        db.session.rollback()
        import traceback
        print(f"DEBUG NOTIFICATION ERROR: {str(e)}")
        print(traceback.format_exc())
        return jsonify({'error': 'Failed to send notification', 'details': str(e)}), 500

@admin_bp.route('/notifications/<int:notification_id>', methods=['PUT'])
@jwt_required()
def update_notification(notification_id):
    try:
        data = request.get_json()
        
        notification = Notification.query.get_or_404(notification_id)
        
        # Update fields
        if 'title' in data:
            try:
                notification.title = data['title']
            except Exception as title_error:
                # If title column doesn't exist, prepend to message
                if 'title' in str(title_error):
                    notification.message = f"{data['title']}: {notification.message}"
                else:
                    raise
        if 'message' in data:
            notification.message = data['message']
        if 'type' in data:
            notification.type = data['type']
        if 'scheduled_at' in data:
            try:
                notification.scheduled_at = datetime.fromisoformat(data['scheduled_at'].replace('Z', '+00:00'))
            except:
                pass
        
        db.session.commit()
        
        return jsonify({
            'message': 'Notification updated successfully',
            'notification': {
                'id': notification.id,
                'title': getattr(notification, 'title', ''),
                'type': notification.type,
                'target': notification.target_audience
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update notification', 'details': str(e)}), 500

@admin_bp.route('/logs', methods=['GET'])
@jwt_required()
def get_system_logs():
    try:
        # For now, return mock logs since we don't have a logs table
        # In a real implementation, you'd have a SystemLog model
        logs = [
            {
                'id': 1,
                'timestamp': datetime.utcnow().isoformat(),
                'user_role': 'Admin',
                'action': 'Dashboard Access',
                'details': 'Admin accessed the dashboard',
                'ip_address': request.remote_addr,
                'status': 'Success'
            },
            {
                'id': 2,
                'timestamp': (datetime.utcnow() - timedelta(hours=1)).isoformat(),
                'user_role': 'Student',
                'action': 'Application Submitted',
                'details': 'Student submitted job application',
                'ip_address': '192.168.1.100',
                'status': 'Success'
            },
            {
                'id': 3,
                'timestamp': (datetime.utcnow() - timedelta(hours=2)).isoformat(),
                'user_role': 'Company',
                'action': 'Job Posted',
                'details': 'Company posted new job opening',
                'ip_address': '192.168.1.101',
                'status': 'Success'
            }
        ]
        
        return jsonify(logs)
        
    except Exception as e:
        return jsonify({'error': 'Failed to load system logs', 'details': str(e)}), 500

# Celery task for automatic drive closure
@admin_bp.route('/auto-close-expired-jobs', methods=['POST'])
@jwt_required()
def auto_close_expired_jobs():
    try:
        # Find jobs with expired deadlines
        expired_jobs = Job.query.filter(
            Job.status == 'Open',
            Job.application_deadline < datetime.utcnow()
        ).all()
        
        closed_count = 0
        for job in expired_jobs:
            job.status = 'Closed'
            closed_count += 1
        
        db.session.commit()
        
        # Log the action
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        # In a real implementation, you'd create a system log entry
        print(f"Auto-closed {closed_count} expired jobs by {user.username if user else 'System'}")
        
        return jsonify({
            'message': f'Automatically closed {closed_count} expired jobs',
            'closed_jobs': closed_count
        })
        
    except Exception as e:
        return jsonify({'error': 'Failed to auto-close jobs', 'details': str(e)}), 500

# Additional Student Management Endpoints

@admin_bp.route('/students/add', methods=['POST'])
@jwt_required()
def add_student():
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['full_name', 'email', 'department', 'cgpa', 'graduation_year']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'{field} is required'}), 400
        
        # Check if email already exists
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'error': 'Email already exists'}), 400
        
        # Create user account
        username = data['email'].split('@')[0]
        user = User(
            username=username,
            email=data['email'],
            role=UserRole.STUDENT
        )
        user.set_password('student123')  # Default password
        db.session.add(user)
        db.session.flush()  # Get user ID
        
        # Create student profile
        student = Student(
            user_id=user.id,
            first_name=data['full_name'].split()[0],
            last_name=' '.join(data['full_name'].split()[1:]) if len(data['full_name'].split()) > 1 else '',
            roll_number=f'STU{user.id:04d}',
            branch=data['department'],
            cgpa=float(data['cgpa']),
            skills=json.dumps(data.get('skills', [])),
            year=int(data['graduation_year'])
        )
        db.session.add(student)
        db.session.commit()
        
        return jsonify({
            'message': 'Student added successfully',
            'student': {
                'student_id': student.roll_number,
                'full_name': f'{student.first_name} {student.last_name}',
                'email': user.email,
                'department': student.branch,
                'cgpa': student.cgpa,
                'graduation_year': student.year
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to add student', 'details': str(e)}), 500

@admin_bp.route('/students/<student_id>/edit', methods=['PUT'])
@jwt_required()
def edit_student(student_id):
    try:
        data = request.get_json()
        
        # Find student
        student = Student.query.filter_by(roll_number=student_id).first()
        if not student:
            return jsonify({'error': 'Student not found'}), 404
        
        # Update student details
        if 'full_name' in data:
            names = data['full_name'].split()
            student.first_name = names[0]
            student.last_name = ' '.join(names[1:]) if len(names) > 1 else ''
        
        if 'email' in data and data['email'] != student.user.email:
            # Check if new email already exists
            if User.query.filter_by(email=data['email']).first():
                return jsonify({'error': 'Email already exists'}), 400
            student.user.email = data['email']
        
        if 'department' in data:
            student.branch = data['department']
        
        if 'cgpa' in data:
            student.cgpa = float(data['cgpa'])
        
        if 'graduation_year' in data:
            student.year = int(data['graduation_year'])
        
        db.session.commit()
        
        return jsonify({
            'message': 'Student updated successfully',
            'student': {
                'student_id': student.roll_number,
                'full_name': f'{student.first_name} {student.last_name}',
                'email': student.user.email,
                'department': student.branch,
                'cgpa': student.cgpa,
                'graduation_year': student.year
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update student', 'details': str(e)}), 500

@admin_bp.route('/students/<student_id>/delete', methods=['DELETE'])
@jwt_required()
def delete_student(student_id):
    try:
        # Find student
        student = Student.query.filter_by(roll_number=student_id).first()
        if not student:
            return jsonify({'error': 'Student not found'}), 404
        
        # Delete related applications
        Application.query.filter_by(student_id=student.id).delete()
        
        # Delete student
        db.session.delete(student)
        
        # Delete user account
        if student.user:
            db.session.delete(student.user)
        
        db.session.commit()
        
        return jsonify({'message': 'Student deleted successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to delete student', 'details': str(e)}), 500

@admin_bp.route('/students/<student_id>/block', methods=['PATCH'])
@jwt_required()
def block_student(student_id):
    try:
        data = request.get_json()
        new_status = data.get('account_status', 'Blocked')
        
        # Find student
        student = Student.query.filter_by(roll_number=student_id).first()
        if not student:
            return jsonify({'error': 'Student not found'}), 404
        
        # Update user account status
        if student.user:
            student.user.is_active = (new_status == 'Active')
        
        db.session.commit()
        
        return jsonify({
            'message': f'Student {"unblocked" if new_status == "Active" else "blocked"} successfully',
            'account_status': new_status
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update student status', 'details': str(e)}), 500

@admin_bp.route('/students/<student_id>/reset-password', methods=['POST'])
@jwt_required()
def reset_student_password(student_id):
    try:
        # Find student
        student = Student.query.filter_by(roll_number=student_id).first()
        if not student:
            return jsonify({'error': 'Student not found'}), 404
        
        # Generate new password
        import random
        import string
        new_password = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
        
        # Update password
        if student.user:
            student.user.set_password(new_password)
            db.session.commit()
        
        # In a real implementation, you'd send an email with the new password
        # For now, just return the new password
        return jsonify({
            'message': 'Password reset successfully',
            'new_password': new_password,
            'email': student.user.email
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to reset password', 'details': str(e)}), 500

@admin_bp.route('/students/export/csv', methods=['GET'])
@jwt_required()
def export_students_csv():
    try:
        students = Student.query.join(User).all()
        
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            'Student ID', 'Full Name', 'Email', 'Phone', 'Department', 
            'CGPA', 'Graduation Year', 'Placement Status', 'Account Status'
        ])
        
        # Write data
        for student in students:
            # Check placement status
            placed_applications = Application.query.filter_by(
                student_id=student.id,
                status=ApplicationStatus.SELECTED
            ).first()
            
            placement_status = 'Placed' if placed_applications else 'Unplaced'
            account_status = 'Active' if student.user and student.user.is_active else 'Blocked'
            
            writer.writerow([
                student.roll_number,
                f'{student.first_name} {student.last_name}',
                student.user.email,
                '',
                student.branch,
                student.cgpa,
                student.year,
                placement_status,
                account_status
            ])
        
        output.seek(0)
        
        from flask import Response
        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': 'attachment; filename=students.csv'}
        )
        
    except Exception as e:
        return jsonify({'error': 'Failed to export CSV', 'details': str(e)}), 500

@admin_bp.route('/students/export/excel', methods=['GET'])
@jwt_required()
def export_students_excel():
    try:
        # For now, return CSV format (in a real implementation, you'd use a library like openpyxl)
        return export_students_csv()
        
    except Exception as e:
        return jsonify({'error': 'Failed to export Excel', 'details': str(e)}), 500

@admin_bp.route('/students/export/pdf', methods=['GET'])
@jwt_required()
def export_students_pdf():
    try:
        # For now, return a simple text response (in a real implementation, you'd use a library like ReportLab)
        students = Student.query.join(User).all()
        
        pdf_content = "Student List\n" + "="*50 + "\n\n"
        
        for student in students:
            pdf_content += f"{student.roll_number} - {student.first_name} {student.last_name}\n"
            pdf_content += f"Email: {student.user.email}\n"
            pdf_content += f"Department: {student.branch}\n"
            pdf_content += f"CGPA: {student.cgpa}\n"
            pdf_content += "-" * 30 + "\n"
        
        from flask import Response
        return Response(
            pdf_content,
            mimetype='text/plain',
            headers={'Content-Disposition': 'attachment; filename=students.txt'}
        )
        
    except Exception as e:
        return jsonify({'error': 'Failed to export PDF', 'details': str(e)}), 500
