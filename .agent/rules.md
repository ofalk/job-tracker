# Job Tracker Project Rules

## 1. Testing
- **MANDATORY**: Run tests before committing changes.
  - Command: `pytest`
- **MANDATORY**: New features require new tests. Never decrease coverage.

## 2. Type Hints
- **MANDATORY**: Include strict type hints for **ALL** new code.
- Use strict typing for all method arguments and return types.
  ```python
  def calculate_total(amount: Decimal, fee: Decimal) -> Decimal:
      ...
  ```

## 3. Code Quality
- **Formatter**: `black`
- **Import Sorter**: `isort`
- **Linter**: `flake8`
- **Command**: `flake8 apps/ config/` (once apps are created)
- Follow standard Python/Django best practices.

## 4. Technology Stack
- **Framework**: Django 6.x
- **Frontend**: Django Templates + HTMX
- **Database**: PostgreSQL (Production), SQLite (Dev)
- **CSS**: Bootstrap 5 (Simple/Clean)

## 5. Architecture Patterns
- **Views**: **MANDATORY** Class Based Views (CBV).
  - Use `django.views.generic` (ListView, CreateView, UpdateView, etc.).
  - Mixins for authentication (`LoginRequiredMixin`).
- **Business Logic**: Keep views thin. Complex logic goes into `services.py` or Model methods.
- **URL Parsing**: Parsing logic (Company/Salary extraction) should be in dedicated service classes.

## 6. File Structure
- `apps/`: All django apps (jobs, users, etc.)
- `config/`: Settings and WSGI/ASGI
- `tests/`: Co-located or in a top-level `tests/` directory (pytest style)

## 7. Development Workflow
- Use `python-decouple` for environment variables.
- Keep `requirements.txt` or `pyproject.toml` updated.
- Use `dj-database-url` for DB configuration.
