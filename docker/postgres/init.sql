-- Super_DAD Database Initialization Script
-- This script runs when the PostgreSQL container is first created

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create additional database roles (optional)
-- CREATE ROLE super_dad_app WITH LOGIN PASSWORD 'app_password';
-- CREATE ROLE super_dad_readonly WITH LOGIN PASSWORD 'readonly_password';

-- Grant privileges
-- GRANT CONNECT ON DATABASE super_dad TO super_dad_app;
-- GRANT CONNECT ON DATABASE super_dad TO super_dad_readonly;

-- Set up schema (tables will be created by SQLAlchemy/Alembic)
-- This is just for any pre-table setup

-- Create schema if using schema separation
-- CREATE SCHEMA IF NOT EXISTS super_dad_schema;
-- GRANT USAGE ON SCHEMA super_dad_schema TO super_dad_app;
-- GRANT USAGE ON SCHEMA super_dad_schema TO super_dad_readonly;

-- Set search path for convenience
-- ALTER DATABASE super_dad SET search_path TO super_dad_schema, public;

-- Log successful initialization
DO $$
BEGIN
    RAISE NOTICE 'Super_DAD database initialized successfully';
END $$;