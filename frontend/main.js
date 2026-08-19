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
                role: ''
            },
            
            // UI State
            loading: false,
            error: '',
            success: '',
            activeView: 'dashboard',
            
            // Dashboard Data
            dashboardStats: {},
            adminStats: {},
            recentUsers: [],
            recentApplications: [],
            
            // Jobs Data
            jobs: [],
            loadingJobs: false,
            jobSearch: '',
            jobLocation: '',
            jobType: '',
            
            // Modals
            showCreateJobModal: false,
            showEditJobModal: false,
            currentJob: null,
            
            // Job Form
            jobForm: {
                title: '',
                description: '',
                requirements: '',
                location: '',
                job_type: '',
                salary: '',
                deadline: '',
                is_active: true
            }
        };
    },
    
    mounted() {
        if (this.accessToken) {
            this.validateToken();
        } else {
            this.loading = false;
        }
    },
    
    methods: {
        // Authentication Methods
        async login() {
            this.loading = true;
            this.error = '';
            
            try {
                const response = await axios.post('/api/auth/login', this.authForm);
                
                if (response.data.access_token) {
                    this.accessToken = response.data.access_token;
                    localStorage.setItem('accessToken', this.accessToken);
                    localStorage.setItem('refreshToken', response.data.refresh_token);
                    
                    this.currentUser = response.data.user;
                    this.userRole = response.data.user.role;
                    this.isAuthenticated = true;
                    
                    // Set axios default header
                    axios.defaults.headers.common['Authorization'] = `Bearer ${this.accessToken}`;
                    
                    await this.loadDashboard();
                }
            } catch (error) {
                this.error = error.response?.data?.error || 'Login failed';
            } finally {
                this.loading = false;
            }
        },
        
        async register() {
            this.loading = true;
            this.error = '';
            this.success = '';
            
            try {
                const response = await axios.post('/api/auth/register', this.registerForm);
                
                if (response.data.access_token) {
                    this.accessToken = response.data.access_token;
                    localStorage.setItem('accessToken', this.accessToken);
                    localStorage.setItem('refreshToken', response.data.refresh_token);
                    
                    this.currentUser = response.data.user;
                    this.userRole = response.data.user.role;
                    this.isAuthenticated = true;
                    
                    // Set axios default header
                    axios.defaults.headers.common['Authorization'] = `Bearer ${this.accessToken}`;
                    
                    await this.loadDashboard();
                    
                    this.success = 'Registration successful!';
                }
            } catch (error) {
                this.error = error.response?.data?.error || 'Registration failed';
            } finally {
                this.loading = false;
            }
        },
        
        async validateToken() {
            try {
                if (!this.accessToken) {
                    this.loading = false;
                    return;
                }
                
                axios.defaults.headers.common['Authorization'] = `Bearer ${this.accessToken}`;
                
                const response = await axios.get('/api/auth/profile');
                this.currentUser = response.data;
                this.userRole = response.data.role;
                this.isAuthenticated = true;
                
                await this.loadDashboard();
            } catch (error) {
                this.logout();
            } finally {
                this.loading = false;
            }
        },
        
        logout() {
            this.isAuthenticated = false;
            this.currentUser = null;
            this.userRole = null;
            this.accessToken = null;
            
            localStorage.removeItem('accessToken');
            localStorage.removeItem('refreshToken');
            
            delete axios.defaults.headers.common['Authorization'];
            
            this.activeView = 'dashboard';
            this.authForm = { username: '', password: '' };
            this.registerForm = { username: '', email: '', password: '', role: '' };
        },
        
        toggleAuthMode() {
            this.isLogin = !this.isLogin;
            this.error = '';
            this.success = '';
        },
        
        // Navigation
        setActiveView(view) {
            this.activeView = view;
            
            if (view === 'jobs' && this.userRole === 'student') {
                this.loadJobs();
            } else if (view === 'my-jobs' && this.userRole === 'company') {
                this.loadCompanyJobs();
            } else if (view === 'admin' && this.userRole === 'admin') {
                this.loadAdminData();
            }
        },
        
        // Dashboard Methods
        async loadDashboard() {
            try {
                let endpoint = '/api/';
                
                if (this.userRole === 'student') {
                    endpoint = '/api/student/dashboard';
                } else if (this.userRole === 'company') {
                    endpoint = '/api/company/dashboard';
                } else if (this.userRole === 'admin') {
                    endpoint = '/api/admin/dashboard';
                }
                
                const response = await axios.get(endpoint);
                this.dashboardStats = response.data;
            } catch (error) {
                console.error('Failed to load dashboard:', error);
            }
        },
        
        // Jobs Methods (Students)
        async loadJobs() {
            this.loadingJobs = true;
            try {
                const params = new URLSearchParams();
                if (this.jobSearch) params.append('search', this.jobSearch);
                if (this.jobLocation) params.append('location', this.jobLocation);
                if (this.jobType) params.append('job_type', this.jobType);
                
                const response = await axios.get(`/api/student/jobs?${params}`);
                this.jobs = response.data.jobs;
            } catch (error) {
                this.error = error.response?.data?.error || 'Failed to load jobs';
            } finally {
                this.loadingJobs = false;
            }
        },
        
        async searchJobs() {
            await this.loadJobs();
        },
        
        async applyJob(jobId) {
            try {
                await axios.post(`/api/student/jobs/${jobId}/apply`);
                
                // Update job status in local data
                const job = this.jobs.find(j => j.id === jobId);
                if (job) {
                    job.has_applied = true;
                }
                
                this.success = 'Application submitted successfully!';
                
                // Reload dashboard to update stats
                await this.loadDashboard();
            } catch (error) {
                this.error = error.response?.data?.error || 'Failed to apply for job';
            }
        },
        
        // Company Jobs Methods
        async loadCompanyJobs() {
            this.loadingJobs = true;
            try {
                const response = await axios.get('/api/company/jobs');
                this.jobs = response.data.jobs;
            } catch (error) {
                this.error = error.response?.data?.error || 'Failed to load jobs';
            } finally {
                this.loadingJobs = false;
            }
        },
        
        async createJob() {
            try {
                await axios.post('/api/company/jobs', this.jobForm);
                
                this.showCreateJobModal = false;
                this.resetJobForm();
                
                await this.loadCompanyJobs();
                await this.loadDashboard();
                
                this.success = 'Job posted successfully!';
            } catch (error) {
                this.error = error.response?.data?.error || 'Failed to create job';
            }
        },
        
        async updateJob() {
            try {
                await axios.put(`/api/company/jobs/${this.currentJob.id}`, this.jobForm);
                
                this.showEditJobModal = false;
                this.resetJobForm();
                
                await this.loadCompanyJobs();
                
                this.success = 'Job updated successfully!';
            } catch (error) {
                this.error = error.response?.data?.error || 'Failed to update job';
            }
        },
        
        async toggleJobStatus(job) {
            try {
                await axios.put(`/api/company/jobs/${job.id}/toggle-status`);
                job.is_active = !job.is_active;
                
                await this.loadDashboard();
            } catch (error) {
                this.error = error.response?.data?.error || 'Failed to update job status';
            }
        },
        
        editJob(job) {
            this.currentJob = job;
            this.jobForm = {
                title: job.title,
                description: job.description,
                requirements: job.requirements || '',
                location: job.location || '',
                job_type: job.job_type || '',
                salary: job.salary || '',
                deadline: job.deadline ? new Date(job.deadline).toISOString().split('T')[0] : '',
                is_active: job.is_active
            };
            this.showEditJobModal = true;
        },
        
        viewApplications(jobId) {
            // This would open a modal or navigate to applications view
            alert(`View applications for job ${jobId} - Feature coming soon!`);
        },
        
        // Admin Methods
        async loadAdminData() {
            try {
                const [dashboardResponse, usersResponse, applicationsResponse] = await Promise.all([
                    axios.get('/api/admin/dashboard'),
                    axios.get('/api/admin/users?per_page=5'),
                    axios.get('/api/admin/applications?per_page=5')
                ]);
                
                this.adminStats = dashboardResponse.data;
                this.recentUsers = usersResponse.data.users;
                this.recentApplications = applicationsResponse.data.applications;
            } catch (error) {
                this.error = error.response?.data?.error || 'Failed to load admin data';
            }
        },
        
        async toggleUserStatus(user) {
            try {
                await axios.put(`/api/admin/users/${user.id}/toggle-status`);
                user.is_active = !user.is_active;
                
                await this.loadAdminData();
            } catch (error) {
                this.error = error.response?.data?.error || 'Failed to update user status';
            }
        },
        
        // Utility Methods
        resetJobForm() {
            this.jobForm = {
                title: '',
                description: '',
                requirements: '',
                location: '',
                job_type: '',
                salary: '',
                deadline: '',
                is_active: true
            };
            this.currentJob = null;
        },
        
        clearMessages() {
            this.error = '';
            this.success = '';
        }
    },
    
    watch: {
        activeView() {
            this.clearMessages();
        }
    }
}).mount('#app');
