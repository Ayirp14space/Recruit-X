const { createApp } = Vue;

createApp({
    data() {
        return {
            // Authentication
            isAuthenticated: false,
            isLogin: true,
            currentUser: null,
            userRole: null,
            accessToken: localStorage.getItem('accessToken'),
            
            // Forms
            authForm: {
                username: '',
                password: ''
            },
            registerForm: {
                username: '',
                email: '',
                password: '',
                role: '',
                first_name: '',
                last_name: '',
                roll_number: '',
                branch: '',
                year: '',
                cgpa: '',
                phone: '',
                company_name: '',
                hr_contact: '',
                website: ''
            },
            
            // UI State
            loading: false,
            error: '',
            success: '',
            activeView: 'dashboard',
            
            // Data
            users: [],
            companies: [],
            students: [],
            jobs: [],
            applications: [],
            jobSearch: '',
            jobLocation: '',
            dashboardStats: {
                totalJobs: 0,
                totalApplications: 0,
                pendingApplications: 0,
                acceptedApplications: 0
            },
            adminStats: {
                totalUsers: 0,
                totalCompanies: 0,
                totalStudents: 0,
                totalJobs: 0
            },
            recentUsers: [],
            recentApplications: []
        }
    },
    
    mounted() {
        this.checkAuth();
    },
    
    methods: {
        checkAuth() {
            if (this.accessToken) {
                this.isAuthenticated = true;
                this.fetchUserProfile();
            } else {
                this.isAuthenticated = false;
                this.activeView = 'auth';
            }
        },
        
        async fetchUserProfile() {
            try {
                const response = await axios.get('/api/auth/profile', {
                    headers: {
                        'Authorization': `Bearer ${this.accessToken}`
                    }
                });
                
                this.currentUser = response.data.user;
                this.userRole = response.data.user.role;
                this.loadDashboardData();
            } catch (error) {
                console.error('Failed to fetch user profile:', error);
                this.logout();
            }
        },
        
        async loadDashboardData() {
            if (this.userRole === 'student') {
                await this.loadStudentDashboard();
            } else if (this.userRole === 'company') {
                await this.loadCompanyDashboard();
            } else if (this.userRole === 'admin') {
                await this.loadAdminDashboard();
            }
        },
        
        async loadStudentDashboard() {
            try {
                const response = await axios.get('/api/student/dashboard', {
                    headers: {
                        'Authorization': `Bearer ${this.accessToken}`
                    }
                });
                this.dashboardStats = response.data;
                await this.loadJobs();
            } catch (error) {
                console.error('Failed to load student dashboard:', error);
            }
        },
        
        async loadCompanyDashboard() {
            try {
                const response = await axios.get('/api/company/dashboard', {
                    headers: {
                        'Authorization': `Bearer ${this.accessToken}`
                    }
                });
                this.dashboardStats = response.data;
                await this.loadJobs();
            } catch (error) {
                console.error('Failed to load company dashboard:', error);
            }
        },
        
        async loadAdminDashboard() {
            try {
                const response = await axios.get('/api/admin/dashboard', {
                    headers: {
                        'Authorization': `Bearer ${this.accessToken}`
                    }
                });
                this.adminStats = response.data;
                await this.loadRecentData();
            } catch (error) {
                console.error('Failed to load admin dashboard:', error);
            }
        },
        
        async loadRecentData() {
            try {
                const [usersResponse, appsResponse] = await Promise.all([
                    axios.get('/api/admin/users', {
                        headers: { 'Authorization': `Bearer ${this.accessToken}` }
                    }),
                    axios.get('/api/admin/applications', {
                        headers: { 'Authorization': `Bearer ${this.accessToken}` }
                    })
                ]);
                
                this.recentUsers = usersResponse.data.users?.slice(0, 5) || [];
                this.recentApplications = appsResponse.data.applications?.slice(0, 5) || [];
            } catch (error) {
                console.error('Failed to load recent data:', error);
            }
        },
        
        async loadJobs() {
            try {
                this.loading = true;
                let url = '/api/jobs';
                
                if (this.userRole === 'student') {
                    url = '/api/student/drives';
                } else if (this.userRole === 'company') {
                    url = '/api/company/drives';
                }
                
                const response = await axios.get(url, {
                    headers: {
                        'Authorization': `Bearer ${this.accessToken}`
                    }
                });
                
                // Process drives and add fit scores for students
                this.jobs = (response.data.drives || response.data.jobs || []).map(drive => {
                    if (this.userRole === 'student' && drive.applications) {
                        return {
                            ...drive,
                            has_applied: drive.applications.length > 0,
                            fit_score: drive.applications[0]?.fit_score || 0,
                            skill_match_percentage: drive.applications[0]?.skill_match_percentage || 0
                        };
                    }
                    return drive;
                });
            } catch (error) {
                console.error('Failed to load placement drives:', error);
                this.error = 'Failed to load placement drives';
            } finally {
                this.loading = false;
            }
        },
        
        setActiveView(view) {
            this.activeView = view;
            this.error = '';
            this.success = '';
            
            if (view === 'drives' && this.userRole === 'student') {
                this.loadJobs();
            } else if (view === 'my-drives' && this.userRole === 'company') {
                this.loadJobs();
            }
        },
        
        toggleAuthMode() {
            this.isLogin = !this.isLogin;
            this.error = '';
            this.success = '';
        },
        
        async login() {
            try {
                this.loading = true;
                this.error = '';
                
                const response = await axios.post('/api/auth/login', {
                    username: this.authForm.username,
                    password: this.authForm.password
                });
                
                localStorage.setItem('accessToken', response.data.access_token);
                this.accessToken = response.data.access_token;
                this.isAuthenticated = true;
                this.currentUser = response.data.user;
                this.userRole = response.data.user.role;
                
                await this.loadDashboardData();
                this.success = 'Login successful!';
                
                setTimeout(() => {
                    this.success = '';
                }, 3000);
                
            } catch (error) {
                this.error = error.response?.data?.error || 'Login failed';
            } finally {
                this.loading = false;
            }
        },
        
        async register() {
            try {
                this.loading = true;
                this.error = '';
                
                const registrationData = {
                    username: this.registerForm.username,
                    email: this.registerForm.email,
                    password: this.registerForm.password,
                    role: this.registerForm.role
                };
                
                // Add role-specific fields
                if (this.registerForm.role === 'student') {
                    Object.assign(registrationData, {
                        first_name: this.registerForm.first_name,
                        last_name: this.registerForm.last_name,
                        roll_number: this.registerForm.roll_number,
                        branch: this.registerForm.branch,
                        year: parseInt(this.registerForm.year),
                        cgpa: parseFloat(this.registerForm.cgpa),
                        phone: this.registerForm.phone
                    });
                } else if (this.registerForm.role === 'company') {
                    Object.assign(registrationData, {
                        company_name: this.registerForm.company_name,
                        hr_contact: this.registerForm.hr_contact,
                        website: this.registerForm.website
                    });
                }
                
                await axios.post('/api/auth/register', registrationData);
                
                this.success = 'Registration successful! Please login.';
                this.isLogin = true;
                this.registerForm = { 
                    username: '', 
                    email: '', 
                    password: '', 
                    role: '',
                    first_name: '',
                    last_name: '',
                    roll_number: '',
                    branch: '',
                    year: '',
                    cgpa: '',
                    phone: '',
                    company_name: '',
                    hr_contact: '',
                    website: ''
                };
                
            } catch (error) {
                this.error = error.response?.data?.error || 'Registration failed';
            } finally {
                this.loading = false;
            }
        },
        
        logout() {
            localStorage.removeItem('accessToken');
            this.accessToken = null;
            this.isAuthenticated = false;
            this.currentUser = null;
            this.userRole = null;
            this.activeView = 'auth';
            this.authForm = { username: '', password: '' };
        },
        
        async applyDrive(driveId) {
            try {
                this.loading = true;
                await axios.post(`/api/student/drives/${driveId}/apply`, {}, {
                    headers: {
                        'Authorization': `Bearer ${this.accessToken}`
                    }
                });
                
                this.success = 'Application submitted successfully!';
                await this.loadJobs();
                
                setTimeout(() => {
                    this.success = '';
                }, 3000);
                
            } catch (error) {
                this.error = error.response?.data?.error || 'Application failed';
            } finally {
                this.loading = false;
            }
        },
        
        async searchJobs() {
            try {
                this.loading = true;
                let url = '/api/student/drives';
                
                const params = {};
                if (this.jobSearch) params.search = this.jobSearch;
                if (this.jobLocation) params.location = this.jobLocation;
                
                const response = await axios.get(url, {
                    params,
                    headers: {
                        'Authorization': `Bearer ${this.accessToken}`
                    }
                });
                
                this.jobs = response.data.drives || [];
            } catch (error) {
                console.error('Failed to search jobs:', error);
                this.error = 'Failed to search jobs';
            } finally {
                this.loading = false;
            }
        }
    }
}).mount('#app');
