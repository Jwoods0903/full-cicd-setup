# Lambda Function Documentation: procore-unified-observations-etl

## 1. Configuration Details

### Basic Configuration
- **Function Name**: procore-unified-observations-etl
- **Runtime**: Python 3.9
- **Handler**: lambda_function.lambda_handler
- **Memory**: 3008 MB
- **Timeout**: 900 seconds (15 minutes)
- **Architecture**: x86_64
- **Package Type**: Zip
- **Code Size**: 5441 bytes

### IAM Role & Permissions
- **Execution Role**: arn:aws:iam::837107980418:role/procore-lambda-execution-role-prod
- **Permissions**: S3 read/write access to procore-construction-data-prod-837107980418 bucket

### Dependencies & Layers
- **AWS Lambda Layer**: openpyxl-layer:3 (851,378 bytes)
  - Provides openpyxl library for Excel file processing
- **Built-in Libraries**: boto3, csv, json, logging, datetime, io

### Environment Configuration
- **Ephemeral Storage**: 512 MB
- **Tracing**: PassThrough mode
- **Logging**: CloudWatch Logs group `/aws/lambda/procore-unified-observations-etl`

## 2. Input Files

### Primary Input Files
1. **observations.csv**
   - **Location**: s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/observations.csv
   - **Format**: CSV
   - **Description**: Contains Procore observation records
   - **Key Join Field**: project_id

2. **projects.xlsx**
   - **Location**: s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects.xlsx
   - **Format**: Excel (.xlsx)
   - **Description**: Contains Procore project master data
   - **Key Join Field**: project_id

## 3. Output Files

### Primary Output File
1. **procore-unified-observation.csv**
   - **Location**: s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-observation.csv
   - **Format**: CSV
   - **Description**: Unified observation-project dataset with calculated risk metrics

## 4. Processing Steps

### Step 1: Data Loading
- Read observations.csv from S3 using CSV DictReader
- Read projects.xlsx from S3 using openpyxl library
- Convert both datasets to list of dictionaries

### Step 2: Data Validation
- Verify both datasets contain 'project_id' column
- Log sample project_id values and types for debugging
- Identify common columns between datasets for proper renaming

### Step 3: Column Mapping & Renaming
- **Common Column Handling**: Columns that exist in both files get prefixed:
  - Observation columns: `observation_{column_name}`
  - Project columns: `project_{column_name}`
- **Special Columns**: 
  - `project_id`: Used as join key, appears once in output
  - `company_id`: Dropped from observations, kept from projects only

### Step 4: Left Join Operation
- **Join Type**: LEFT JOIN (observations LEFT JOIN projects)
- **Join Logic**: observation.project_id = project.project_id
- **Type Handling**: Handles both original and string versions of project_id for robust matching
- Creates lookup dictionary from projects data for efficient joining

### Step 5: Calculated Fields Generation
For each observation record, calculates 6 risk metrics:

#### A. observation_days_to_close
- **Logic**: (closed_at - observation_created_at).days
- **Bounds**: 0-45 days (min=0, max=45)
- **Null Handling**: Empty string if closed_at or observation_created_at is missing

#### B. observation_lead_time  
- **Logic**: (due_date - observation_created_at).days
- **Bounds**: 0-30 days (min=0, max=30)
- **Null Handling**: Empty string if due_date or observation_created_at is missing

#### C. observation_closed_on_time
- **Logic**: 1 if closed_at < due_date, else 0
- **Data Type**: Binary (0 or 1)
- **Null Handling**: Empty string if closed_at or due_date is missing

#### D. observation_documentation_quality_score
- **Logic**: Count of non-empty documentation fields / 7 total fields
- **Documentation Fields**: ['assignee_id', 'contributing_behavior_id', 'contributing_condition_id', 'coordination_issue_id', 'observation_description', 'hazard_id', 'location_id']
- **Range**: 0.0 to 1.0 (rounded to 3 decimal places)
- **Null Handling**: Treats null, empty string, 'nan', 'None' as missing

#### E. observations_id_risky
- **Logic**: "{observation_id} - {name}"
- **Format**: String concatenation with " - " separator
- **Source Fields**: observation_id + name
- **Field Mapping**: observation_id field + name field (observation name is stored in 'name' field)

#### F. observations_risk_score
- **Logic**: Risk scoring based on status and age
- **Closed Status**: Risk score = 0
- **Open Status Risk Scale**:
  - < 7 days: Risk score = 6
  - 7-14 days: Risk score = 12  
  - 15-21 days: Risk score = 18
  - 22-30 days: Risk score = 24
  - > 30 days: Risk score = 30

### Step 6: DateTime Formatting
- **Auto-Detection**: Identifies datetime columns by name patterns
- **Patterns**: created_at, updated_at, date, time, timestamp, start_date, end_date, completion_date, finish_date, event_date, event_time, warranty_start_date, warranty_end_date, closed_at, due_date
- **Format Standardization**: Converts all datetime values to YYYY-MM-DD format
- **Multiple Input Formats Supported**:
  - '%Y-%m-%d %H:%M:%S.%f' (2024-05-08 18:36:53.350)
  - '%Y-%m-%d %H:%M:%S' (2024-05-08 18:36:53)
  - '%Y-%m-%d' (2024-05-08)
  - '%m/%d/%Y %H:%M:%S' (05/08/2024 18:36:53)
  - '%m/%d/%Y' (05/08/2024)

### Step 7: Output Generation
- Creates unified CSV with proper column ordering: Project → Observation → Calculated
- Uploads to S3 output location
- Generates comprehensive execution statistics

## 5. Column Mapping Details

### Input Columns - observations.csv
*Note: Exact column list would need to be extracted from actual file, but key columns include:*
- project_id (join key)
- procore_id 
- observation_name
- status
- created_at → observation_created_at
- closed_at
- due_date
- assignee_id
- contributing_behavior_id
- contributing_condition_id
- origin_payload_coordination_issue_id
- observation_description
- hazard_id
- location_id
- company_id (dropped)

### Input Columns - projects.xlsx  
*Note: Exact column list would need to be extracted from actual file, but key columns include:*
- project_id (join key)
- name → project_name
- created_at → project_created_at
- updated_at → project_updated_at
- company_id (retained)
- [Additional project metadata fields]

### Output Columns (Final Unified Dataset)
**Column Order**: project_id + project_columns + observation_columns + calculated_columns

1. **project_id** - Join key
2. **Project Columns** (prefixed with 'project_' for common columns)
3. **Observation Columns** (prefixed with 'observation_' for common columns, company_id excluded)
4. **Calculated Fields**:
   - observation_days_to_close
   - observation_lead_time  
   - observation_closed_on_time
   - observation_documentation_quality_score
   - observations_id_risky
   - observations_risk_score

### Excluded Columns & Logic
- **company_id from observations**: Dropped to avoid duplication (kept from projects only)
- **Empty rows**: Skipped during processing
- **Datetime microseconds**: Stripped during formatting (only date portion retained)

### New Naming Logic
- **Common columns get prefixed**: observation_{field} or project_{field}
- **Unique columns keep original names**
- **Special handling for join key**: project_id appears once without prefix
- **Calculated fields**: New columns with descriptive names following observation_ prefix pattern

## 6. Error Handling & Logging

### Error Scenarios
- Missing input files in S3
- Missing project_id column in either dataset
- Excel file corruption
- CSV parsing errors
- S3 upload failures

### Logging Strategy
- Comprehensive INFO level logging for each processing step
- Sample data logging for debugging join operations
- Statistics logging for data quality validation
- Error logging with full exception details

### Performance Monitoring
- Records processed counts for both input files
- Join success rate calculation and logging
- Average calculated field values for validation
- Processing time and memory usage tracking via CloudWatch
