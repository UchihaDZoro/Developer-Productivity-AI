# Super_DAD Setup Script for Windows
# This script sets up the development environment for Super_DAD

Write-Host "🚀 Setting up Super_DAD development environment..." -ForegroundColor Green

# Function to print status
function Write-Status {
    param([string]$Message)
    Write-Host "[✓] $Message" -ForegroundColor Green
}

function Write-Warning {
    param([string]$Message)
    Write-Host "[!] $Message" -ForegroundColor Yellow
}

function Write-Error {
    param([string]$Message)
    Write-Host "[✗] $Message" -ForegroundColor Red
}

# Check prerequisites
function Check-Prerequisites {
    Write-Status "Checking prerequisites..."
    
    # Check Docker
    if (Get-Command docker -ErrorAction SilentlyContinue) {
        Write-Status "Docker is installed"
    } else {
        Write-Error "Docker is not installed. Please install Docker Desktop first."
        exit 1
    }
    
    # Check Docker Compose
    if (Get-Command docker-compose -ErrorAction SilentlyContinue) {
        Write-Status "Docker Compose is installed"
    } elseif (docker compose version -ErrorAction SilentlyContinue) {
        Write-Status "Docker Compose (v2) is installed"
    } else {
        Write-Error "Docker Compose is not installed. Please install Docker Compose first."
        exit 1
    }
    
    # Check Python
    if (Get-Command python -ErrorAction SilentlyContinue) {
        $pythonVersion = python --version
        Write-Status "Python is installed ($pythonVersion)"
    } else {
        Write-Error "Python is not installed. Please install Python 3.11 or higher."
        exit 1
    }
    
    # Check Node.js
    if (Get-Command node -ErrorAction SilentlyContinue) {
        $nodeVersion = node --version
        Write-Status "Node.js is installed ($nodeVersion)"
    } else {
        Write-Error "Node.js is not installed. Please install Node.js 18 or higher."
        exit 1
    }
}

# Start database services
function Start-Services {
    Write-Status "Starting database services..."
    
    if (Test-Path "docker-compose.dev.yml") {
        docker-compose -f docker-compose.dev.yml up -d
        Write-Status "Database services started"
    } else {
        Write-Error "docker-compose.dev.yml not found"
        exit 1
    }
    
    # Wait for services to be ready
    Write-Status "Waiting for services to be ready..."
    Start-Sleep -Seconds 10
}

# Setup backend
function Setup-Backend {
    Write-Status "Setting up backend..."
    
    Set-Location backend
    
    # Create virtual environment
    if (-not (Test-Path "venv")) {
        Write-Status "Creating Python virtual environment..."
        python -m venv venv
    }
    
    # Activate virtual environment and install dependencies
    Write-Status "Installing Python dependencies..."
    if (Test-Path "venv\Scripts\Activate.ps1") {
        & .\venv\Scripts\Activate.ps1
        pip install --upgrade pip
        pip install -r requirements.txt
        pip install -r requirements-dev.txt
    } else {
        Write-Error "Virtual environment not found"
        exit 1
    }
    
    # Create .env file if it doesn't exist
    if (-not (Test-Path ".env")) {
        Write-Status "Creating .env file from example..."
        Copy-Item .env.example .env
        Write-Warning "Please update the .env file with your API keys and configuration"
    }
    
    Set-Location ..
}

# Setup frontend
function Setup-Frontend {
    Write-Status "Setting up frontend..."
    
    Set-Location frontend
    
    # Install Node.js dependencies
    Write-Status "Installing Node.js dependencies..."
    npm install
    
    # Create .env.local file if it doesn't exist
    if (-not (Test-Path ".env.local")) {
        Write-Status "Creating .env.local file from example..."
        Copy-Item .env.example .env.local
    }
    
    Set-Location ..
}

# Run tests
function Run-Tests {
    Write-Status "Running tests..."
    
    # Backend tests
    Write-Status "Running backend tests..."
    Set-Location backend
    & .\venv\Scripts\Activate.ps1
    pytest tests/unit/ -v
    Set-Location ..
    
    # Frontend tests
    Write-Status "Running frontend tests..."
    Set-Location frontend
    npm test -- --passWithNoTests
    Set-Location ..
}

# Display setup completion
function Display-Completion {
    Write-Host ""
    Write-Host "🎉 Super_DAD setup completed successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Cyan
    Write-Host "1. Update API keys in backend/.env and frontend/.env.local"
    Write-Host "2. Start the development servers:"
    Write-Host "   - Backend: cd backend && .\venv\Scripts\Activate.ps1 && uvicorn src.main:app --reload"
    Write-Host "   - Frontend: cd frontend && npm run dev"
    Write-Host ""
    Write-Host "Services running:" -ForegroundColor Cyan
    Write-Host "   - PostgreSQL: localhost:5432"
    Write-Host "   - Redis: localhost:6379"
    Write-Host "   - Adminer (DB UI): http://localhost:8080"
    Write-Host "   - Redis Commander: http://localhost:8081"
    Write-Host ""
    Write-Host "Happy coding! 🚀" -ForegroundColor Green
}

# Main execution
function Main {
    Check-Prerequisites
    Start-Services
    Setup-Backend
    Setup-Frontend
    Run-Tests
    Display-Completion
}

# Run main function
Main