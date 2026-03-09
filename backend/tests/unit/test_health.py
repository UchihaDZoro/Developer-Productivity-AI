"""
Unit tests for health endpoints
"""

import pytest
from fastapi.testclient import TestClient

def test_health_endpoint(test_client: TestClient):
    """Test health endpoint returns healthy status"""
    response = test_client.get("/health")
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "super-dad-backend"

def test_root_endpoint(test_client: TestClient):
    """Test root endpoint returns welcome message"""
    response = test_client.get("/")
    
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert "Welcome to Super_DAD API" in data["message"]
    assert "version" in data
    assert "docs" in data
    assert "health" in data