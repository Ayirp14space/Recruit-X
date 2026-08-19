from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from extensions import db
from models import User, UserRole, Company, PlacementDrive, Application, ApplicationStatus, CompanyApprovalStatus, DriveStatus, Student
from functools import wraps
from werkzeug.utils import secure_filename
import os
from datetime import datetime

company_bp = Blueprint('company', __name__)

def company_required(f):
    """Decorator to require company role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        current_user_id = get_jwt_identity()
        user = User.query.get(current_user_id)
        
        if not user or user.role != UserRole.COMPANY:
            return jsonify({'error': 'Company access required'}), 403
        
        return f(*args, **kwargs)
    return decorated_function

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']

@company_bp.route('/profile', methods=['GET'])
@jwt_required()
@company_required
def get_profile():
    """Get company profile with email from user"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        # Get email from user model
        user = User.query.get(current_user_id)
        
        profile_data = {
            'id': company.id,
            'name': company.name,
            'website': company.website,
            'approval_status': company.approval_status.value if hasattr(company.approval_status, 'value') else str(company.approval_status),
            'email': user.email if user else None,
            'created_at': company.created_at.isoformat() if company.created_at else None
        }
        
        return jsonify(profile_data), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get profile', 'details': str(e)}), 500

@company_bp.route('/profile', methods=['PUT'])
@jwt_required()
@company_required
def update_profile():
    """Update company profile"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        data = request.get_json()
        
        # Update allowed fields
        updatable_fields = ['name', 'description', 'industry', 'location', 'website']
        for field in updatable_fields:
            if field in data:
                setattr(company, field, data[field])
        
        db.session.commit()
        
        return jsonify({
            'message': 'Profile updated successfully',
            'company': company.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update profile', 'details': str(e)}), 500

@company_bp.route('/dashboard', methods=['GET'])
@jwt_required()
@company_required
def get_dashboard():
    """Get company dashboard data"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        # Get statistics
        total_drives = PlacementDrive.query.filter_by(company_id=company.id).count()
        
        # Get total applications across all drives
        total_applications = db.session.query(Application).join(PlacementDrive).filter(
            PlacementDrive.company_id == company.id
        ).count()
        
        # Get active drives
        active_drives = PlacementDrive.query.filter_by(
            company_id=company.id,
            status=DriveStatus.APPROVED
        ).count()
        
        # Get upcoming interviews
        upcoming_interviews = db.session.query(Application).join(PlacementDrive).filter(
            PlacementDrive.company_id == company.id,
            Application.interview_scheduled_at != None
        ).count()
        
        # Get recent applications (last 5)
        recent_applications = db.session.query(Application).join(PlacementDrive).filter(
            PlacementDrive.company_id == company.id
        ).order_by(Application.applied_at.desc()).limit(5).all()
        
        # Get all drives for this company
        drives = PlacementDrive.query.filter_by(company_id=company.id).order_by(
            PlacementDrive.created_at.desc()
        ).all()
        
        # Build recent applications data manually to avoid serialization issues
        recent_apps_data = []
        for app in recent_applications:
            app_data = {
                'id': app.id,
                'status': app.status.value if hasattr(app.status, 'value') else str(app.status),
                'application_date': app.applied_at.isoformat() if app.applied_at else None,
                'interview_scheduled_at': app.interview_scheduled_at.isoformat() if app.interview_scheduled_at else None,
                'fit_score': app.fit_score,
                'drive_id': app.drive_id
            }
            # Add student info safely
            if app.student:
                app_data['student_name'] = f"{app.student.first_name or ''} {app.student.last_name or ''}".strip()
                app_data['student_branch'] = app.student.branch
                app_data['student_cgpa'] = app.student.cgpa
            else:
                app_data['student_name'] = 'Unknown'
                app_data['student_branch'] = 'Unknown'
                app_data['student_cgpa'] = 0
            recent_apps_data.append(app_data)
        
        # Build drives data manually
        drives_data = []
        for drive in drives:
            drives_data.append({
                'id': drive.id,
                'job_title': drive.job_title,
                'job_description': drive.job_description,
                'status': drive.status.value if hasattr(drive.status, 'value') else str(drive.status),
                'created_at': drive.created_at.isoformat() if drive.created_at else None,
                'deadline': drive.application_deadline.isoformat() if drive.application_deadline else None
            })
        
        # Build company data manually
        company_data = {
            'id': company.id,
            'name': company.name,
            'website': company.website,
            'approval_status': company.approval_status.value if hasattr(company.approval_status, 'value') else str(company.approval_status)
        }
        
        return jsonify({
            'company': company_data,
            'statistics': {
                'total_drives': total_drives,
                'total_applications': total_applications,
                'active_drives': active_drives,
                'upcoming_interviews': upcoming_interviews
            },
            'recent_applications': recent_apps_data,
            'drives': drives_data
        }), 200
        
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"DASHBOARD ERROR: {e}\n{error_details}")
        return jsonify({'error': 'Failed to load dashboard', 'details': str(e)}), 500

@company_bp.route('/logo', methods=['POST'])
@jwt_required()
@company_required
def upload_logo():
    """Upload company logo"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        if 'file' not in request.files:
            return jsonify({'error': 'No file provided'}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if file and allowed_file(file.filename):
            filename = secure_filename(f"company_{company.id}_{file.filename}")
            file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            
            # Create upload directory if it doesn't exist
            os.makedirs(current_app.config['UPLOAD_FOLDER'], exist_ok=True)
            
            file.save(file_path)
            
            # Update company logo URL
            company.logo_url = f"/static/uploads/{filename}"
            db.session.commit()
            
            return jsonify({
                'message': 'Logo uploaded successfully',
                'logo_url': company.logo_url
            }), 200
        
        return jsonify({'error': 'File type not allowed'}), 400
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to upload logo', 'details': str(e)}), 500

@company_bp.route('/jobs', methods=['GET'])
@jwt_required()
@company_required
def get_jobs():
    """Get company's job postings"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        is_active = request.args.get('is_active', type=bool)
        
        query = JobPosting.query.filter_by(company_id=company.id)
        
        if is_active is not None:
            query = query.filter_by(is_active=is_active)
        
        jobs = query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'jobs': [job.to_dict() for job in jobs.items],
            'total': jobs.total,
            'pages': jobs.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get jobs', 'details': str(e)}), 500

@company_bp.route('/drives', methods=['GET'])
@jwt_required()
@company_required
def get_drives():
    """Get all placement drives for company"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        drives = PlacementDrive.query.filter_by(company_id=company.id).order_by(
            PlacementDrive.created_at.desc()
        ).all()
        
        drives_data = []
        for drive in drives:
            drive_dict = drive.to_dict()
            # Get application count for this drive
            app_count = Application.query.filter_by(drive_id=drive.id).count()
            drive_dict['application_count'] = app_count
            drives_data.append(drive_dict)
        
        return jsonify({
            'drives': drives_data,
            'total': len(drives_data)
        }), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get drives', 'details': str(e)}), 500


@company_bp.route('/drives', methods=['POST'])
@jwt_required()
@company_required
def create_drive():
    """Create new placement drive"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        # Check if company is approved
        if company.approval_status != CompanyApprovalStatus.APPROVED:
            return jsonify({'error': 'Company must be approved to create placement drives'}), 403
        
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['job_title', 'job_description']
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({'error': f'{field} is required'}), 400
        
        # Parse deadline if provided
        deadline = None
        if data.get('application_deadline'):
            try:
                deadline = datetime.fromisoformat(data['application_deadline'].replace('Z', '+00:00'))
            except ValueError:
                return jsonify({'error': 'Invalid deadline format. Use ISO format'}), 400
        
        # Parse eligibility criteria as JSON
        eligibility_criteria = data.get('eligibility_criteria', '{}')
        if isinstance(eligibility_criteria, dict):
            import json
            eligibility_criteria = json.dumps(eligibility_criteria)
        
        # Parse required skills as JSON
        required_skills = data.get('required_skills', '[]')
        if isinstance(required_skills, list):
            required_skills = json.dumps(required_skills)
        
        drive = PlacementDrive(
            company_id=company.id,
            job_title=data['job_title'],
            job_description=data['job_description'],
            eligibility_criteria=eligibility_criteria,
            required_skills=required_skills,
            application_deadline=deadline
        )
        
        db.session.add(drive)
        db.session.commit()
        
        return jsonify({
            'message': 'Placement drive created successfully and pending admin approval',
            'drive': drive.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to create placement drive', 'details': str(e)}), 500

@company_bp.route('/jobs/<int:job_id>', methods=['GET'])
@jwt_required()
@company_required
def get_job(job_id):
    """Get specific job posting"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        job = JobPosting.query.filter_by(id=job_id, company_id=company.id).first()
        
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        return jsonify(job.to_dict()), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get job', 'details': str(e)}), 500

@company_bp.route('/jobs/<int:job_id>', methods=['PUT'])
@jwt_required()
@company_required
def update_job(job_id):
    """Update job posting"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        job = JobPosting.query.filter_by(id=job_id, company_id=company.id).first()
        
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        data = request.get_json()
        
        # Update allowed fields
        updatable_fields = ['title', 'description', 'requirements', 'location', 'job_type', 'salary', 'is_active']
        for field in updatable_fields:
            if field in data:
                setattr(job, field, data[field])
        
        # Handle deadline separately
        if 'deadline' in data:
            if data['deadline']:
                try:
                    job.deadline = datetime.fromisoformat(data['deadline'].replace('Z', '+00:00'))
                except ValueError:
                    return jsonify({'error': 'Invalid deadline format. Use ISO format'}), 400
            else:
                job.deadline = None
        
        db.session.commit()
        
        return jsonify({
            'message': 'Job updated successfully',
            'job': job.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update job', 'details': str(e)}), 500

@company_bp.route('/jobs/<int:job_id>', methods=['DELETE'])
@jwt_required()
@company_required
def delete_job(job_id):
    """Delete job posting"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        job = JobPosting.query.filter_by(id=job_id, company_id=company.id).first()
        
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        db.session.delete(job)
        db.session.commit()
        
        return jsonify({'message': 'Job deleted successfully'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to delete job', 'details': str(e)}), 500

@company_bp.route('/applications', methods=['GET'])
@jwt_required()
@company_required
def get_all_applications():
    """Get all applications for company across all drives"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        # Get all applications for this company's drives
        applications = db.session.query(Application).join(PlacementDrive).filter(
            PlacementDrive.company_id == company.id
        ).order_by(Application.applied_at.desc()).all()
        
        applications_data = []
        for app in applications:
            # Get drive info
            drive = PlacementDrive.query.get(app.drive_id)
            drive_title = drive.job_title if drive else 'Unknown'
            
            # Get student info safely
            student_name = 'Unknown'
            student_email = ''
            if app.student_id:
                student = Student.query.get(app.student_id)
                if student:
                    student_name = f"{student.first_name or ''} {student.last_name or ''}".strip()
                    if student.user_id:
                        user = User.query.get(student.user_id)
                        if user:
                            student_email = user.email or ''
            
            app_dict = app.to_dict()
            app_dict['drive_title'] = drive_title
            app_dict['student_name'] = student_name
            app_dict['student_email'] = student_email
            applications_data.append(app_dict)
        
        return jsonify({
            'applications': applications_data,
            'total': len(applications_data)
        }), 200
        
    except Exception as e:
        import traceback
        print(f"APPLICATIONS ERROR: {e}\n{traceback.format_exc()}")
        return jsonify({'error': 'Failed to get applications', 'details': str(e)}), 500


@company_bp.route('/drives/<int:drive_id>/applications', methods=['GET'])
@jwt_required()
@company_required
def get_drive_applications(drive_id):
    """Get applications for a specific placement drive, ranked by fit score"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        drive = PlacementDrive.query.filter_by(id=drive_id, company_id=company.id).first()
        
        if not drive:
            return jsonify({'error': 'Placement drive not found'}), 404
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        status = request.args.get('status')
        
        query = Application.query.filter_by(drive_id=drive_id)
        
        if status:
            try:
                app_status = ApplicationStatus(status)
                query = query.filter_by(status=app_status)
            except ValueError:
                return jsonify({'error': 'Invalid status'}), 400
        
        # Order by fit score (descending), then by application date
        applications = query.order_by(Application.fit_score.desc(), Application.applied_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'applications': [app.to_dict() for app in applications.items],
            'total': applications.total,
            'pages': applications.pages,
            'current_page': page,
            'drive': drive.to_dict()
        }), 200
        
    except Exception as e:
        return jsonify({'error': 'Failed to get applications', 'details': str(e)}), 500

@company_bp.route('/applications/<int:application_id>/schedule-interview', methods=['PUT'])
@jwt_required()
@company_required
def schedule_interview(application_id):
    """Schedule interview for applicant"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        data = request.get_json()
        
        if 'interview_date' not in data:
            return jsonify({'error': 'Interview date is required'}), 400
        
        try:
            interview_date = datetime.fromisoformat(data['interview_date'].replace('Z', '+00:00'))
        except ValueError:
            return jsonify({'error': 'Invalid interview date format. Use ISO format'}), 400
        
        # Get application and verify it belongs to company's drive
        application = Application.query.join(PlacementDrive).filter(
            Application.id == application_id,
            PlacementDrive.company_id == company.id
        ).first()
        
        if not application:
            return jsonify({'error': 'Application not found'}), 404
        
        application.interview_scheduled = interview_date
        application.shortlisted_at = datetime.utcnow()
        application.status = ApplicationStatus.SHORTLISTED
        db.session.commit()
        
        return jsonify({
            'message': 'Interview scheduled successfully',
            'application': application.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to schedule interview', 'details': str(e)}), 500

@company_bp.route('/applications/<int:application_id>/final-selection', methods=['PUT'])
@jwt_required()
@company_required
def update_final_selection(application_id):
    """Update final selection result"""
    try:
        current_user_id = get_jwt_identity()
        company = Company.query.filter_by(user_id=current_user_id).first()
        
        if not company:
            return jsonify({'error': 'Company profile not found'}), 404
        
        data = request.get_json()
        
        if 'status' not in data:
            return jsonify({'error': 'Status is required'}), 400
        
        try:
            new_status = ApplicationStatus(data['status'])
        except ValueError:
            return jsonify({'error': 'Invalid status'}), 400
        
        if new_status not in [ApplicationStatus.SELECTED, ApplicationStatus.REJECTED]:
            return jsonify({'error': 'Status must be selected or rejected'}), 400
        
        # Get application and verify it belongs to company's drive
        application = Application.query.join(PlacementDrive).filter(
            Application.id == application_id,
            PlacementDrive.company_id == company.id
        ).first()
        
        if not application:
            return jsonify({'error': 'Application not found'}), 404
        
        application.status = new_status
        if new_status == ApplicationStatus.SELECTED:
            application.final_selection_date = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'message': 'Final selection updated successfully',
            'application': application.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to update final selection', 'details': str(e)}), 500
