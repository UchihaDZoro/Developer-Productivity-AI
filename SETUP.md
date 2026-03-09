# Super_DAD Setup Guide

This guide will help you set up the Super_DAD development environment.

## Prerequisites

Before you begin, ensure you have the following installed:

### Required
- **Docker** and **Docker Compose** (for database services)
- **Python 3.11+** (for backend)
- **Node.js 18+** and **npm** (for frontend)

### Recommended
- **Git** (for version control)
- **VS Code** or your preferred IDE
- **Postman** or **Insomnia** (for API testing)

## Quick Start

### Option 1: Automated Setup (Recommended)

#### Windows (PowerShell)
```powershell
.\setup.ps1
```

#### Linux/macOS (Bash)
```bash
chmod +x setup.sh
./setup.sh
```

### Option 2: Manual Setup

#### 1. Start Database Services
```bash
docker-compose -f docker-compose.dev.yml up -d
```

#### 2. Setup Backend
```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
.\venv\Scripts\Activate.ps1
# Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Create environment file
cp .env.example .env
# Edit .env with your API keys

cd ..
```

#### 3. Setup Frontend
```bash
cd frontend

# Install dependencies
npm install

# Create environment file
cp .env.example .env.local
# Edit .env.local if needed

cd ..
```

## Running the Application

### Development Mode

#### Backend
```bash
cd backend
.\venv\Scripts\Activate.ps1  # Windows
# or source venv/bin/activate  # Linux/macOS
uvicorn src.main:app --reload
```

#### Frontend
```bash
cd frontend
npm run dev
```

### Production Mode

#### Using Docker Compose
```bash
docker-compose up -d
```

## Accessing Services

| Service | URL | Port | Purpose |
|---------|-----|------|---------|
| Frontend | http://localhost:3000 | 3000 | Web interface |
| Backend API | http://localhost:8000 | 8000 | REST API |
| API Docs | http://localhost:8000/docs | 8000 | Swagger UI |
| PostgreSQL | localhost:5432 | 5432 | Database |
| Redis | localhost:6379 | 6379 | Cache |
| Adminer | http://localhost:8080 | 8080 | Database UI |
| Redis Commander | http://localhost:8081 | 8081 | Redis UI |

## Testing

### Backend Tests
```bash
cd backend
.\venv\Scripts\Activate.ps1  # Windows
# or source venv/bin/activate  # Linux/macOS

# Run all tests
pytest

# Run unit tests only
pytest tests/unit/

# Run property tests
pytest tests/property/

# Run with coverage
pytest --cov=src --cov-report=html
```

### Frontend Tests
```bash
cd frontend

# Run all tests
npm test

# Run tests in watch mode
npm run test:watch

# Run with coverage
npm run test:coverage
```

## Environment Variables

### Backend (.env)
```bash
# Copy from example
cp backend/.env.example backend/.env

# Required variables to update:
OPENAI_API_KEY=your-openai-api-key
GEMINI_API_KEY=your-gemini-api-key
SECRET_KEY=generate-a-secure-random-key
```

### Frontend (.env.local)
```bash
# Copy from example
cp frontend/.env.example frontend/.env.local

# Optional variables to update:
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=ws://localhost:8000
```

## Database Management

### Using Alembic (Database Migrations)
```bash
cd backend
.\venv\Scripts\Activate.ps1

# Create a new migration
alembic revision --autogenerate -m "Description of changes"

# Apply migrations
alembic upgrade head

# Rollback migrations
alembic downgrade -1
```

### Using Adminer (Web UI)
1. Open http://localhost:8080
2. Login with:
   - System: PostgreSQL
   - Server: postgres
   - Username: postgres
   - Password: postgres
   - Database: super_dad

## Troubleshooting

### Common Issues

#### 1. Docker Services Not Starting
```bash
# Check if Docker is running
docker ps

# Check service logs
docker-compose -f docker-compose.dev.yml logs

# Restart services
docker-compose -f docker-compose.dev.yml down
docker-compose -f docker-compose.dev.yml up -d
```

#### 2. Python Virtual Environment Issues
```bash
# Recreate virtual environment
cd backend
rm -rf venv
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

#### 3. Node.js Dependencies Issues
```bash
# Clear node_modules and reinstall
cd frontend
rm -rf node_modules package-lock.json
npm install
```

#### 4. Database Connection Issues
```bash
# Check if PostgreSQL is running
docker ps | grep postgres

# Check connection
docker exec -it super_dad_postgres_dev psql -U postgres -d super_dad
```

### Getting Help

If you encounter issues not covered here:

1. Check the logs: `docker-compose logs [service_name]`
2. Verify all prerequisites are installed correctly
3. Ensure ports are not being used by other applications
4. Check the [GitHub Issues](https://github.com/your-org/super-dad/issues) for known problems

## Development Workflow

1. **Start services**: `docker-compose -f docker-compose.dev.yml up -d`
2. **Run backend**: `cd backend && uvicorn src.main:app --reload`
3. **Run frontend**: `cd frontend && npm run dev`
4. **Make changes** to code
5. **Run tests**: `pytest` (backend) or `npm test` (frontend)
6. **Commit changes** with descriptive messages

## Project Structure

```
super-dad/
├── backend/           # Python FastAPI backend
│   ├── src/          # Source code
│   ├── tests/        # Backend tests
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/         # Next.js frontend
│   ├── app/          # Next.js app router
│   ├── components/   # React components
│   ├── tests/        # Frontend tests
│   └── package.json
├── docker/           # Docker configuration
├── docker-compose.yml
└── README.md
```

## License

[Add license information here]