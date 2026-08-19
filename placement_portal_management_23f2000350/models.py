from datetime import datetime
from extensions import db
from werkzeug.security import generate_password_hash, check_password_hash
from enum import Enum

class UserRole(Enum):
    ADMIN = "admin"
    COMPANY = "company"
    STUDENT = "student"

class ApplicationStatus(Enum):
    APPLIED = "applied"
    SHORTLISTED = "shortlisted"
    SELECTED = "selected"
    REJECTED = "rejected"

class DriveStatus(Enum):
    PENDING = "pending"
    APPROVED = "approved"
    CLOSED = "closed"

class CompanyApprovalStatus(Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    BLACKLISTED = "blacklisted"

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum(UserRole), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relationships
    student_profile = db.relationship('Student', backref='user', uselist=False, cascade='all, delete-orphan')
    company_profile = db.relationship('Company', backref='user', uselist=False, cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role.value,
            'created_at': self.created_at.isoformat(),
            'is_active': self.is_active
        }

class Company(db.Model):
    __tablename__ = 'companies'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    website = db.Column(db.String(200))
    approval_status = db.Column(db.Enum(CompanyApprovalStatus), default=CompanyApprovalStatus.PENDING)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    placement_drives = db.relationship('PlacementDrive', backref='company', lazy=True, cascade='all, delete-orphan')
    interviews = db.relationship('Interview', backref='company', lazy=True, cascade='all, delete-orphan')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'name': self.name,
            'website': self.website,
            'approval_status': self.approval_status.value if self.approval_status else 'pending',
            'is_active': True,  # Default value since column removed
            'total_hires': 0,  # Default value since column removed
            'created_at': self.created_at.isoformat(),
            'updated_at': self.created_at.isoformat()  # Use created_at as fallback
        }

class Student(db.Model):
    __tablename__ = 'students'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    roll_number = db.Column(db.String(50), unique=True, nullable=False)
    branch = db.Column(db.String(100))
    year = db.Column(db.Integer)
    cgpa = db.Column(db.Float)
    internship_count = db.Column(db.Integer, default=0)
    skills = db.Column(db.Text)  # JSON string of skills array
    resume_url = db.Column(db.String(500))
    
    # Relationships
    applications = db.relationship('Application', backref='student', lazy=True, cascade='all, delete-orphan')
    interviews = db.relationship('Interview', backref='student', lazy=True, cascade='all, delete-orphan')
    
    def get_skills_list(self):
        """Parse skills JSON string to list"""
        if self.skills:
            import json
            try:
                return json.loads(self.skills)
            except:
                return []
        return []
    
    def set_skills_list(self, skills_list):
        """Set skills from list"""
        import json
        self.skills = json.dumps(skills_list)
    
    def calculate_fit_score(self, required_skills):
        """Calculate fit score for a placement drive"""
        score = 0
        
        # CGPA weight (5 points per CGPA)
        if self.cgpa:
            score += self.cgpa * 5
        
        # Internship weight (10 points per internship)
        score += (self.internship_count or 0) * 10
        
        # Skill match weight (15 points per matching skill)
        student_skills = self.get_skills_list()
        matching_skills = len(set(student_skills) & set(required_skills))
        score += matching_skills * 15
        
        return score
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'roll_number': self.roll_number,
            'branch': self.branch,
            'year': self.year,
            'cgpa': self.cgpa,
            'internship_count': self.internship_count or 0,
            'skills': self.get_skills_list(),
            'resume_url': self.resume_url,
            'phone': None,
            'email': None,
            'placement_status': None,
            'placed_company': None,
            'package_offered': None,
            'backlogs': None,
            'is_active': True,
            'created_at': None,
            'updated_at': None
        }

class PlacementDrive(db.Model):
    __tablename__ = 'placement_drives'
    
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    job_title = db.Column(db.String(200), nullable=False)
    job_description = db.Column(db.Text, nullable=False)
    eligibility_criteria = db.Column(db.Text)  # JSON string for branch, CGPA, year requirements
    required_skills = db.Column(db.Text)  # JSON string of required skills array
    application_deadline = db.Column(db.DateTime)
    status = db.Column(db.Enum(DriveStatus), default=DriveStatus.PENDING)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    applications = db.relationship('Application', backref='placement_drive', lazy=True, cascade='all, delete-orphan')
    
    def get_required_skills_list(self):
        """Parse required skills JSON string to list"""
        if self.required_skills:
            import json
            try:
                return json.loads(self.required_skills)
            except:
                return []
        return []
    
    def set_required_skills_list(self, skills_list):
        """Set required skills from list"""
        import json
        self.required_skills = json.dumps(skills_list)
    
    def to_dict(self):
        return {
            'id': self.id,
            'company_id': self.company_id,
            'job_title': self.job_title,
            'job_description': self.job_description,
            'eligibility_criteria': self.eligibility_criteria,
            'required_skills': self.get_required_skills_list(),
            'application_deadline': self.application_deadline.isoformat() if self.application_deadline else None,
            'status': self.status.value,
            'created_at': self.created_at.isoformat(),
            'company': self.company.to_dict() if self.company else None
        }

class Application(db.Model):
    __tablename__ = 'applications'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    drive_id = db.Column(db.Integer, db.ForeignKey('placement_drives.id'), nullable=False)
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    shortlisted_at = db.Column(db.DateTime)
    interview_scheduled_at = db.Column(db.DateTime)
    selected_at = db.Column(db.DateTime)
    rejected_at = db.Column(db.DateTime)
    status = db.Column(db.Enum(ApplicationStatus), default=ApplicationStatus.APPLIED)
    fit_score = db.Column(db.Integer, default=0)
    skill_match_percentage = db.Column(db.Float, default=0.0)
    notes = db.Column(db.Text)
    
    # Unique constraint to prevent duplicate applications
    __table_args__ = (db.UniqueConstraint('student_id', 'drive_id', name='unique_application'),)
    
    def calculate_skill_match_percentage(self):
        """Calculate skill match percentage"""
        if not self.placement_drive or not self.student:
            return 0.0
        
        required_skills = self.placement_drive.get_required_skills_list()
        student_skills = self.student.get_skills_list()
        
        if not required_skills:
            return 0.0
        
        matching_skills = len(set(student_skills) & set(required_skills))
        percentage = (matching_skills / len(required_skills)) * 100
        
        return round(percentage, 2)
    
    def update_fit_score_and_skill_match(self):
        """Update fit score and skill match percentage"""
        if self.placement_drive and self.student:
            required_skills = self.placement_drive.get_required_skills_list()
            self.fit_score = self.student.calculate_fit_score(required_skills)
            self.skill_match_percentage = self.calculate_skill_match_percentage()
    
    def get_timeline(self):
        """Get application timeline"""
        timeline = []
        
        timeline.append({
            'stage': 'Applied',
            'date': self.applied_at.isoformat(),
            'status': 'completed'
        })
        
        if self.shortlisted_at:
            timeline.append({
                'stage': 'Shortlisted',
                'date': self.shortlisted_at.isoformat(),
                'status': 'completed'
            })
        
        if self.interview_scheduled_at:
            timeline.append({
                'stage': 'Interview Scheduled',
                'date': self.interview_scheduled_at.isoformat(),
                'status': 'completed'
            })
        
        if self.selected_at or self.rejected_at:
            stage = 'Selected' if self.status == ApplicationStatus.SELECTED else 'Rejected'
            date = self.selected_at if self.selected_at else self.rejected_at
            timeline.append({
                'stage': stage,
                'date': date.isoformat(),
                'status': 'completed'
            })
        
        return timeline
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'drive_id': self.drive_id,
            'application_date': self.applied_at.isoformat() if self.applied_at else None,
            'shortlisted_at': self.shortlisted_at.isoformat() if self.shortlisted_at else None,
            'interview_scheduled_at': self.interview_scheduled_at.isoformat() if self.interview_scheduled_at else None,
            'selected_at': self.selected_at.isoformat() if self.selected_at else None,
            'rejected_at': self.rejected_at.isoformat() if self.rejected_at else None,
            'status': self.status.value,
            'fit_score': self.fit_score,
            'skill_match_percentage': self.skill_match_percentage,
            'notes': self.notes,
            'student': self.student.to_dict() if self.student else None,
            'placement_drive': self.placement_drive.to_dict() if self.placement_drive else None,
            'timeline': self.get_timeline()
        }

class Interview(db.Model):
    __tablename__ = 'interviews'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    scheduled_at = db.Column(db.DateTime, nullable=False)
    interview_type = db.Column(db.String(50), default='Video Call')
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'company_id': self.company_id,
            'scheduled_at': self.scheduled_at.isoformat(),
            'type': self.interview_type,
            'notes': self.notes,
            'created_at': self.created_at.isoformat()
        }

class Job(db.Model):
    __tablename__ = 'jobs'
    
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(50), nullable=False)
    experience_level = db.Column(db.String(50), nullable=False)
    min_salary = db.Column(db.Integer)
    max_salary = db.Column(db.Integer)
    salary_type = db.Column(db.String(20), default='annually')
    application_deadline = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='Open')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    
    def get_required_skills_list(self):
        return []
    
    def set_required_skills_list(self, skills_list):
        pass
    
    def get_benefits_list(self):
        return []
    
    def is_expired(self):
        """Check if job has expired"""
        if self.application_deadline:
            return datetime.utcnow() > self.application_deadline
        return False
    
    def to_dict(self):
        return {
            'id': self.id,
            'company_id': self.company_id,
            'title': self.title,
            'description': self.description,
            'location': self.location,
            'type': self.type,
            'experienceLevel': self.experience_level,
            'minSalary': self.min_salary,
            'maxSalary': self.max_salary,
            'salaryType': self.salary_type,
            'applicationDeadline': self.application_deadline.isoformat() if self.application_deadline else None,
            'status': self.status,
            'requiredSkills': [],
            'benefits': [],
            'isRemote': False,
            'is_active': True,
            'isExpired': self.is_expired(),
            'created_at': self.created_at.isoformat(),
            'updated_at': self.created_at.isoformat()
        }

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    message = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(50), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': None,
            'message': self.message,
            'type': self.type,
            'targetAudience': 'all',
            'targetDepartment': None,
            'targetBatch': None,
            'targetCompanyId': None,
            'senderId': 1,
            'isRead': False,
            'scheduledAt': None,
            'sentAt': None,
            'createdAt': None
        }
