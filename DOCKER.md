# Docker Deployment Guide

This guide explains how to run the Job Tracker application using Docker with PostgreSQL.

## Prerequisites

- Docker installed on your system
- Docker Compose installed

## Quick Start

1. **Build and start the containers:**

```bash
docker-compose up --build
```

This will:
- Build the Docker image with Python 3.13
- Start a PostgreSQL 16 database container
- Start the web application container
- Run database migrations automatically
- Collect static files
- Start the application on http://localhost:8000

2. **Access the application:**

Open your browser and navigate to http://localhost:8000

## Configuration

### Environment Variables

The application uses environment variables for configuration. You can customize these in the `docker-compose.yml` file or create a `.env` file in the project root.

Key environment variables:

- `DEBUG`: Set to `False` in production
- `SECRET_KEY`: Change this to a random secret key in production
- `DATABASE_URL`: PostgreSQL connection string (automatically configured)
- `ALLOWED_HOSTS`: Comma-separated list of allowed hosts
- `LLM_PROVIDER`: LLM provider to use (exo, ollama, etc.)
- `EXO_API_URL`: URL for EXO API (uses host.docker.internal to access host machine)
- `OLLAMA_API_URL`: URL for Ollama API (uses host.docker.internal to access host machine)

### Database Configuration

The PostgreSQL database is configured with:
- Database name: `jobtracker`
- Username: `jobtracker`
- Password: `jobtracker_password` (change in production!)
- Port: 5432

**Important:** Change the database password in production by updating both the `db` service environment variables and the `DATABASE_URL` in the `web` service.

## Persistent Data

The following data is persisted using Docker volumes:

- **postgres_data**: PostgreSQL database files
- **static_volume**: Django static files
- **media_volume**: User-uploaded media files

These volumes ensure your data persists even when containers are stopped or removed.

## Common Commands

### Start the application

```bash
docker-compose up
```

### Start in detached mode (background)

```bash
docker-compose up -d
```

### Stop the application

```bash
docker-compose down
```

### View logs

```bash
# All services
docker-compose logs -f

# Web service only
docker-compose logs -f web

# Database only
docker-compose logs -f db
```

### Run Django management commands

```bash
# Create a superuser
docker-compose exec web python manage.py createsuperuser

# Run migrations
docker-compose exec web python manage.py migrate

# Collect static files
docker-compose exec web python manage.py collectstatic

# Open Django shell
docker-compose exec web python manage.py shell
```

### Access the database

```bash
docker-compose exec db psql -U jobtracker -d jobtracker
```

### Rebuild the containers

```bash
docker-compose up --build
```

### Remove all containers and volumes (⚠️ This will delete all data!)

```bash
docker-compose down -v
```

## Development vs Production

### Development Mode

For development, you can enable DEBUG mode by setting the environment variable:

```yaml
environment:
  - DEBUG=True
```

The current setup mounts the local directory as a volume, so code changes are reflected immediately without rebuilding.

### Production Mode

For production deployment:

1. **Generate a secure SECRET_KEY:**

```bash
python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
```

2. **Update environment variables:**
   - Set `DEBUG=False`
   - Set a strong `SECRET_KEY`
   - Change database password
   - Update `ALLOWED_HOSTS` to include your domain

3. **Remove volume mount** in `docker-compose.yml` (the `.:/app` line) to prevent code changes in production

4. **Use a reverse proxy** (nginx, Traefik) for SSL/TLS termination

## Ollama Integration

The Docker setup includes a local LLM service using Ollama.

### Components
1. **ollama**: The main service running the Ollama server.
2. **ollama-puller**: A helper service that runs briefly to download the `llama3.2` model.

### Model Downloading
On the first run, the `ollama-puller` service will automatically download the Llama 3.2 model. This download (approx 2GB) may take some time. You can check the progress by viewing logs:

```bash
docker-compose logs -f ollama-puller
```

Once the model is pulled, the service will exit. The model is stored in the `ollama_data` volume and will persist across restarts.

### Configuration
The web application is automatically configured to use the internal Ollama service via environment variables:
- `LLM_PROVIDER=ollama`
- `OLLAMA_API_URL=http://ollama:11434/v1`
- `OLLAMA_MODEL=llama3.2`

## Email Configuration (Mailpit)

The Docker setup includes **Mailpit**, a local email testing tool. All emails sent by the application are captured by Mailpit.

### Accessing Emails
Open your browser and navigate to: **http://localhost:8025**

This web interface allows you to view all sent emails.

### Settings
The application is pre-configured to use Mailpit:
- Host: `mailpit`
- Port: `1025` (SMTP)
- Web UI Port: `8025`

The web interface will display a banner when Mailpit is active, providing a direct link to the Mailpit UI.

If you want to use a real SMTP server (e.g., Gmail) in production, override these settings in your `.env` file:

```bash
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your_email@gmail.com
EMAIL_HOST_PASSWORD=your_app_password
```

## Accessing LLM Services

The Docker configuration uses `host.docker.internal` to allow the container to access services running on your host machine (like EXO or Ollama). This is configured in the `docker-compose.yml` file:

```yaml
extra_hosts:
  - "host.docker.internal:host-gateway"
```

If your LLM service is running on the host machine at `http://localhost:52415`, the container will access it at `http://host.docker.internal:52415`.

## Troubleshooting

### Database connection errors

If you see database connection errors, ensure the database is ready:

```bash
docker-compose logs db
```

The entrypoint script waits for PostgreSQL to be ready before starting the application.

### Static files not loading

Run collectstatic manually:

```bash
docker-compose exec web python manage.py collectstatic --noinput
```

### Permission errors

If you encounter permission errors with volumes, you may need to adjust file permissions or run Docker with appropriate user permissions.

### Playwright browser issues

If Playwright fails to run browsers, ensure the Dockerfile includes all necessary system dependencies. The current Dockerfile includes the required libraries for Chromium.

## Performance on macOS (Apple Silicon)

**Important:** Running Ollama inside Docker on macOS (M1/M2/M3) is significantly slower (5x-10x) than running it natively. This is because Docker containers on macOS run in a Linux VM that cannot access the Apple Neural Engine/GPU for compute tasks. The containerized Ollama runs on CPU only.

### Recommended Setup for Local Development

For the best performance on macOS, run Ollama natively on your host machine and configure Docker to connect to it.

1. **Install Ollama for Mac**: Download from [ollama.com](https://ollama.com)
2. **Pull the model** on your host: `ollama pull llama3.2`
3. **Start Ollama** (the Mac app usually runs in the background).
4. **Update `.env` or `docker-compose.yml`**:
   Change `OLLAMA_API_URL` to point to the host:
   ```bash
   OLLAMA_API_URL=http://host.docker.internal:11434/v1
   ```
   *Note: `LLM_PROVIDER` should still be `ollama`.*

This allows you to keep the web app containerized while leveraging your Mac's GPU for the LLM.

## Architecture

The Docker setup consists of:

1. **Web Service**: Django application running with Gunicorn (3 workers)
2. **Database Service**: PostgreSQL 16 Alpine
3. **Ollama Service**: Local LLM server (Optional on Mac if using native)
4. **Mailpit Service**: Local Email testing server
5. **Volumes**: Persistent storage for database, static files, media files, and LLM models
6. **Network**: Internal Docker network for service communication

The entrypoint script (`docker-entrypoint.sh`) ensures:
- PostgreSQL is ready before starting the app
- Database migrations are run automatically
- Static files are collected
- The application starts with the correct command
