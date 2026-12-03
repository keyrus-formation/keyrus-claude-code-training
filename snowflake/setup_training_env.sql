-- Snowflake environment for the Claude Code training (to be run by an administrator).
-- Principles: least privilege, capped costs, one working schema per participant,
-- no real customer data (only the fictitious RetailCo dataset).

USE ROLE ACCOUNTADMIN;

-- 1. Cost cap: the monitor suspends the warehouse at 100% of the quota
CREATE OR REPLACE RESOURCE MONITOR TRAINING_RM
  WITH CREDIT_QUOTA = 20
  FREQUENCY = MONTHLY
  START_TIMESTAMP = IMMEDIATELY
  TRIGGERS ON 75 PERCENT DO NOTIFY
           ON 100 PERCENT DO SUSPEND;

-- 2. Minimal warehouse, suspended after 60 s of inactivity
CREATE OR REPLACE WAREHOUSE TRAINING_WH
  WAREHOUSE_SIZE = 'XSMALL'
  AUTO_SUSPEND = 60
  AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE
  RESOURCE_MONITOR = TRAINING_RM;

-- 3. Database and schema for raw data (read-only for participants)
CREATE DATABASE IF NOT EXISTS RETAILCO;
CREATE SCHEMA IF NOT EXISTS RETAILCO.RAW;

-- 4. Training role
USE ROLE SECURITYADMIN;
CREATE ROLE IF NOT EXISTS TRAINING_ROLE;
GRANT USAGE ON WAREHOUSE TRAINING_WH TO ROLE TRAINING_ROLE;
GRANT USAGE ON DATABASE RETAILCO TO ROLE TRAINING_ROLE;
GRANT USAGE ON SCHEMA RETAILCO.RAW TO ROLE TRAINING_ROLE;
GRANT SELECT ON ALL TABLES IN SCHEMA RETAILCO.RAW TO ROLE TRAINING_ROLE;
GRANT SELECT ON FUTURE TABLES IN SCHEMA RETAILCO.RAW TO ROLE TRAINING_ROLE;
-- Participants create their own DEV_<NAME> schemas (dbt target "snowflake")
GRANT CREATE SCHEMA ON DATABASE RETAILCO TO ROLE TRAINING_ROLE;

-- 5. One user per participant (repeat; prefer SSO or key pair if available)
-- CREATE USER TRAINEE_01 PASSWORD = '<generated>' DEFAULT_ROLE = TRAINING_ROLE
--   DEFAULT_WAREHOUSE = TRAINING_WH MUST_CHANGE_PASSWORD = TRUE;
-- GRANT ROLE TRAINING_ROLE TO USER TRAINEE_01;

-- 6. Loading the raw data: from a trainer machine
--    python scripts/generate_data.py && python -m retail_pipeline.pipeline --target snowflake
--    (with a role that has the CREATE TABLE privilege on RETAILCO.RAW)

-- 7. Clean-up after the training
-- DROP DATABASE RETAILCO; DROP WAREHOUSE TRAINING_WH; DROP RESOURCE MONITOR TRAINING_RM;
-- DROP ROLE TRAINING_ROLE;  (+ DROP USER TRAINEE_xx)
