# Job Tracker

A Django-based web application for managing job applications with AI-powered job posting analysis and CV comparison features.

## Features

### 📝 Job Application Management
- Track job applications with detailed information (company, title, location, salary, etc.)
- Mark applications as applied or rejected
- Add custom notes and comments to each application
- Automatic date tracking for application submissions

### 🤖 AI-Powered Job Parsing
- Parse job postings from URLs using LLM (Local Language Models)
- Automatically extract:
  - Job title and company name
  - Location and salary information
  - Job description and requirements
  - Required skills
  - Remote work status
  - Company logo and social media links (LinkedIn, Twitter/X)
- Support for multiple job boards (LinkedIn, Indeed, etc.)
- Real-time parsing progress feedback

### 📊 CSV Import/Export
- Bulk import job applications from CSV files
- Automatic duplicate detection (by URL or Company+Title)
- Optional metadata fetching during import
- Support for rejection indicators (👎, "rejected", etc.)
- Import statistics and error reporting

### 📄 CV Comparison
- Upload and manage multiple CVs
- Compare job requirements against your CV
- AI-powered skill matching and gap analysis
- Get personalized recommendations for improving your application

### 👤 User Management
- Email-based authentication (no username required)
- Email verification system
- Libravatar integration for user avatars
- Secure password validation

## Technology Stack

- **Framework**: Django 6.0+
- **Python**: 3.12+
- **Database**: SQLite (development) / PostgreSQL (production)
- **Frontend**: HTMX for dynamic interactions
- **AI/LLM**: Support for local LLM providers (Exo, Ollama)
- **Web Scraping**: Playwright with stealth mode, BeautifulSoup4
- **PDF Processing**: PyPDF for CV text extraction

## Installation

### Prerequisites
- Python 3.12 or higher
- pip and virtualenv

### Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd job-tracker
   ```

2. **Create and activate virtual environment**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -e .
   ```

4. **Install Playwright browsers** (required for job parsing)
   ```bash
   playwright install
   ```

5. **Set up environment variables**
   
   Create a `.env` file in the project root:
   ```env
   SECRET_KEY=your-secret-key-here
   DEBUG=True
   ALLOWED_HOSTS=127.0.0.1,localhost
   
   # LLM Configuration (choose one)
   LLM_PROVIDER=exo  # or 'ollama'
   
   # For Exo
   EXO_API_URL=http://localhost:52415/v1
   EXO_MODEL=mlx-community/Llama-3.2-3B-Instruct-8bit
   EXO_API_KEY=not-needed
   
   # For Ollama
   OLLAMA_API_URL=http://localhost:11434/v1
   OLLAMA_MODEL=llama3
   
   # Database (optional, defaults to SQLite)
   # DATABASE_URL=postgresql://user:password@localhost/dbname
   ```

6. **Run migrations**
   ```bash
   python manage.py migrate
   ```

7. **Create a superuser**
   ```bash
   python manage.py createsuperuser
   ```

8. **Collect static files**
   ```bash
   python manage.py collectstatic --noinput
   ```

9. **Run the development server**
   ```bash
   python manage.py runserver
   ```

The application will be available at `http://127.0.0.1:8000/`

## Usage

### Adding Job Applications

#### Manual Entry
1. Navigate to "Add Job" from the main menu
2. Fill in the job details manually
3. Save the application

#### Parse from URL
1. Click "Add Job" and select "Parse from URL"
2. Enter the job posting URL
3. Wait for the AI to extract job details
4. Review and edit the parsed information
5. Save the application

#### CSV Import
1. Navigate to "Import Applications"
2. Upload a CSV file with the following columns:
   - `Company`: Company name (required)
   - `Title`: Job title (required)
   - `Applied`: y/n for application status
   - `Date`: Application date (YYYY-MM-DD, DD.MM.YYYY, or MM/DD/YYYY)
   - `Response`: Rejection status (👎, "rejected", "no", etc.)
   - `Salary indication`: Salary information
   - `Location`: Job location
   - `URL`: Job posting URL
3. Optionally enable "Fetch metadata" to automatically retrieve company logos and social links
4. Review import statistics

### Managing Applications

- **View All**: Browse all applications with pagination
- **Filter**: Filter by status (all, applied, not applied, rejected)
- **Edit**: Click on any application to edit details
- **Delete**: Remove individual applications or bulk delete
- **Search**: Find applications by company or title

### CV Comparison

1. Upload your CV in the profile section
2. Navigate to a job application
3. Click "Compare with CV"
4. Select which CV to compare
5. Review the AI-generated analysis showing:
   - Matching skills
   - Missing skills
   - Recommendations for improvement

## Configuration

### LLM Providers

The application supports two local LLM providers:

#### Exo
A distributed inference engine for running LLMs locally.
- Default port: 52415
- Recommended for Mac with Apple Silicon

#### Ollama
A popular local LLM runtime.
- Default port: 11434
- Cross-platform support

Set your preferred provider in the `.env` file using `LLM_PROVIDER`.

### Email Configuration

By default, emails are printed to the console. For production, configure a real email backend in `config/settings.py`:

```python
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'your-email@gmail.com'
EMAIL_HOST_PASSWORD = 'your-app-password'
```

## Development

### Running Tests

```bash
pytest
```

### Code Quality

The project uses:
- **Black**: Code formatting
- **isort**: Import sorting
- **Flake8**: Linting
- **Pyrefly**: Type checking

Run formatters:
```bash
black apps config
isort apps config
```

### Project Structure

```
job-tracker/
├── apps/
│   ├── core/          # Core functionality and base templates
│   ├── jobs/          # Job application management
│   │   ├── models.py      # JobApplication model
│   │   ├── views.py       # Views for CRUD operations
│   │   ├── forms.py       # Forms for job applications
│   │   ├── services.py    # Job parsing service
│   │   ├── importers.py   # CSV import functionality
│   │   └── compare.py     # CV comparison logic
│   └── users/         # User authentication and profiles
│       ├── models.py      # CustomUser and CV models
│       ├── views.py       # Auth views
│       └── forms.py       # User forms
├── config/            # Django settings and URLs
├── templates/         # HTML templates
├── static/            # Static files (CSS, JS)
├── media/             # User uploads (CVs)
└── manage.py          # Django management script
```

## Troubleshooting

### Job Parsing Issues

**Problem**: Parsing fails or returns incomplete data
- Ensure your LLM provider is running and accessible
- Check the LLM configuration in `.env`
- Verify Playwright browsers are installed: `playwright install`
- Some job sites may block automated access

**Problem**: "Invalid hexadecimal data" during parsing
- This is usually a transient issue with the LLM response
- Retry the parsing operation

### Import Issues

**Problem**: CSV import fails
- Verify CSV format matches expected columns
- Ensure Company and Title columns are not empty
- Check date format (YYYY-MM-DD, DD.MM.YYYY, or MM/DD/YYYY)

### Email Verification

**Problem**: Verification emails not received
- Check console output (default email backend)
- Verify email configuration in settings
- Ensure email address is correct

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- Built with [Django](https://www.djangoproject.com/) and [HTMX](https://htmx.org/)
- AI parsing powered by local LLM providers (but could be enhanced easily to use others)
- Avatar support via [Libravatar](https://libravatar.org)
