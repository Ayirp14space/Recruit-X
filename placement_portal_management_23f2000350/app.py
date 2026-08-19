from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from config import config
from extensions import init_extensions
import os

def create_app(config_name=None):
    """Application factory pattern"""
    if config_name is None:
        config_name = os.environ.get('FLASK_CONFIG', 'default')
    
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    # Initialize extensions
    init_extensions(app)
    
    # Register blueprints
    from routes.auth import auth_bp
    from routes.admin import admin_bp
    from routes.company import company_bp
    from routes.student import student_bp
    
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(admin_bp, url_prefix='/api/admin')
    app.register_blueprint(company_bp, url_prefix='/api/company')
    app.register_blueprint(student_bp, url_prefix='/api/student')
    
    # Serve Vue.js frontend
    @app.route('/')
    def index():
        return render_template('index_clean.html')
    
    @app.route('/admin')
    def admin_dashboard():
        return render_template('admin_dashboard.html')
    
    @app.route('/admin/login')
    def admin_login():
        return render_template('admin_login.html')
    
    @app.route('/admin/students')
    def admin_students():
        return render_template('admin_students.html')
    
    @app.route('/admin/jobs')
    def admin_jobs():
        return render_template('admin_jobs.html')
    
    @app.route('/admin/companies')
    def admin_companies():
        return render_template('admin_companies.html')
    
    @app.route('/admin/applications')
    def admin_applications():
        return render_template('admin_applications.html')
    
    @app.route('/admin/analytics')
    def admin_analytics():
        return render_template('admin_analytics.html')
    
    @app.route('/admin/notifications')
    def admin_notifications():
        return render_template('admin_notifications.html')
    
    @app.route('/admin/settings')
    def admin_settings():
        return render_template('admin_settings.html')
    
    @app.route('/student')
    def student_dashboard():
        return render_template('student_dashboard.html')
    
    @app.route('/company')
    def company_dashboard():
        return render_template('company_dashboard.html')
    
    @app.route('/test')
    def test():
        return render_template('test.html')
    
    @app.route('/api/health')
    def health_check():
        return jsonify({'status': 'healthy', 'message': 'Placement Portal API is running'})
    
    # Error handlers
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({'error': 'Not found'}), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({'error': 'Internal server error'}), 500
    
    @app.errorhandler(403)
    def forbidden(error):
        return jsonify({'error': 'Forbidden'}), 403
    
    return app

# Create Celery instance
def make_celery(app):
    """Create Celery instance"""
    from celery import Celery
    celery = Celery(
        app.import_name,
        broker=app.config['CELERY_BROKER_URL'],
        backend=app.config['CELERY_RESULT_BACKEND']
    )
    celery.conf.update(app.config)
    
    class ContextTask(celery.Task):
        """Make celery tasks work with Flask app context."""
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)
    
    celery.Task = ContextTask
    return celery

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)
