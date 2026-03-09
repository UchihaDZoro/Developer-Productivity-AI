#!/bin/bash

# Super_DAD Setup Script
# This script sets up the development environment for Super_DAD

set -e

echo "🚀 Setting up Super_DAD development environment..."

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    print_status "Checking prerequisites..."
    
    # Check Docker
    if command -v docker &> /dev/null; then
        print_status "Docker is installed"
    else
        print_error "Docker is not installed. Please install Docker first."
        exit 1
    fi
    
    # Check Docker Compose
    if command -v docker-compose &> /dev/null || docker compose version &> /dev/null; then
        print_status "Docker Compose is installed"
    else
        print_error "Docker Compose is not installed. Please install Docker Compose first."
        exit 1
    fi
    
    # Check Python
    if command -v python3 &> /dev/null; then
        print_status "Python 3 is installed"
    else
        print_error "Python 3 is not installed. Please install Python 3.11 or higher."
        exit 1
    fi
    
    # Check Node.js
    if command -v node &> /dev/null; then
        print_status "Node.js is installed"
    else
        print_error "Node.js is not installed. Please install Node.js 18 or higher."
        exit 1
    fi
}

# Start database services
start_services() {
    print_status "Starting database services..."
    
    if [ -f "docker-compose.dev.yml" ]; then
        docker-compose -f docker-compose.dev.yml up -d
        print_status "Database services started"
    else
        print_error "docker-compose.dev.yml not found"
        exit 1
    fi
    
    # Wait for services to be ready
    print_status "Waiting for services to be ready..."
    sleep 10
}

# Setup backend
setup_backend() {
    print_status "Setting up backend..."
    
    cd backend || exit 1
    
    # Create virtual environment
    if [ ! -d "venv" ]; then
        print_status "Creating Python virtual environment..."
        python3 -m venv venv
    fi
    
    # Activate virtual environment and install dependencies
    print_status "Installing Python dependencies..."
    if [ -f "venv/bin/activate" ]; then
        source venv/bin/activate
        pip install --upgrade pip
        pip install -r requirements.txt
        pip install -r requirements-dev.txt
    else
        print_error "Virtual environment not found"
        exit 1
    fi
    
    # Create .env file if it doesn't exist
    if [ ! -f ".env" ]; then
        print_status "Creating .env file from example..."
        cp .env.example .env
        print_warning "Please update the .env file with your API keys and configuration"
    fi
    
    cd ..
}

# Setup frontend
setup_frontend() {
    print_status "Setting up frontend..."
    
    cd frontend || exit 1
    
    # Install Node.js dependencies
    print_status "Installing Node.js dependencies..."
    npm install
    
    # Create .env.local file if it doesn't exist
    if [ ! -f ".env.local" ]; then
        print_status "Creating .env.local file from example..."
        cp .env.example .env.local
    fi
    
    cd ..
}

# Run tests
run_tests() {
    print_status "Running tests..."
    
    # Backend tests
    print_status "Running backend tests..."
    cd backend && source venv/bin/activate && pytest tests/unit/ -v
    cd ..
    
    # Frontend tests
    print_status "Running frontend tests..."
    cd frontend && npm test -- --passWithNoTests
    cd ..
}

# Display setup completion
display_completion() {
    echo ""
    echo "🎉 Super_DAD setup completed successfully!"
    echo ""
    echo "Next steps:"
    echo "1. Update API keys in backend/.env and frontend/.env.local"
    echo "2. Start the development servers:"
    echo "   - Backend: cd backend && source venv/bin/activate && uvicorn src.main:app --reload"
    echo "   - Frontend: cd frontend && npm run dev"
    echo ""
    echo "Services running:"
    echo "   - PostgreSQL: localhost:5432"
    echo "   - Redis: localhost:6379"
    echo "   - Adminer (DB UI): http://localhost:8080"
    echo "   - Redis Commander: http://localhost:8081"
    echo ""
    echo "Happy coding! 🚀"
}

# Main execution
main() {
    check_prerequisites
    start_services
    setup_backend
    setup_frontend
    run_tests
    display_completion
}

# Run main function
main