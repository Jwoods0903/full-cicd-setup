# procore-unified-meeting-etl Glue Job Documentation

## 1. Configuration Details

### Basic Configuration
- **Job Name:** procore-unified-meeting-etl
- **Job Type:** ETL Script (glueetl)
- **Glue Version:** 3.0
- **Python Version:** 3
- **Worker Type:** G.1X
- **Number of Workers:** 2
- **Allocated Capacity:** 2 DPU (Data Processing Units)
- **Max Capacity:** 2.0
- **Timeout:** 60 minutes
- **Max Concurrent Runs:** 1
- **Max Retries:** 0

### IAM Configuration
- **Service Role:** arn:aws:iam::837107980418:role/AWSGlueServiceRole
- **Created:** August 5, 2025
- **Last Modified:** September 4, 2025

### Dependencies
- **Core Libraries:** PySpark, AWS Glue transforms, boto3, pandas, numpy
- **Excel Processing:** openpyxl (dynamically installed if missing)
- **Storage:** S3 for input data retrieval and output storage

### Job Arguments
- **TempDir:** s3://procore-construction-data-prod-837107980418/temp/
- **job-bookmark-option:** job-bookmark-disable
- **enable-metrics:** (enabled for monitoring)

### Script Location
- **S3 Path:** s3://procore-construction-data-prod-837107980418/procore-unified-data/glue-jobs/procore-unified-meetings-etl.py

## 2. Input Files

### Primary Input Sources
1. **Meetings Data**
   - **Source:** S3 CSV file
   - **Location:** s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/meetings.csv
   - **Format:** CSV
   - **Key Fields:** project_id, title, meeting_date, conclusion, meeting_template_id, location, starts_at, meeting_description

2. **Projects Data**
   - **Source:** S3 Excel file
   - **Location:** s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects.xlsx
   - **Format:** Excel (.xlsx)
   - **Key Fields:** project_id, name, project_type, created_at, company_id
   - **Join Key:** project_id (LEFT JOIN relationship)

### Data Processing Strategy
- **Primary Dataset:** Meetings (preserved completely via LEFT JOIN)
- **Secondary Dataset:** Projects (lookup data for enrichment)
- **Join Type:** LEFT JOIN ensures all meetings are retained regardless of project match

## 3. Output Files

### Primary Output
- **File:** Single CSV file in S3
- **Location:** s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-meeting.csv
- **Format:** Unified CSV with organized column structure
- **Content:** Enhanced meetings data with project context and calculated quality metrics

### Column Organization
1. **Primary Key:** project_id (first column)
2. **Project Columns:** All project fields (excluding duplicates)
3. **Meeting Columns:** All meeting fields with conflict resolution
4. **Calculated Columns:** meetings_documentation_quality_score

## 4. Processing Steps

### Step 1: Environment Setup and Dependency Management
- Initializes Spark Context and Glue Context
- Dynamically installs openpyxl if not available
- Sets up AWS clients for S3 operations

### Step 2: Data Ingestion
- Downloads meetings CSV from S3 to local temp file (/tmp/meetings.csv)
- Downloads projects Excel from S3 to local temp file (/tmp/projects.xlsx)
- Loads data into pandas DataFrames with validation
- Logs record counts and column statistics

### Step 3: Column Conflict Resolution
- **Conflict Detection:** Identifies columns present in both datasets
- **Special Handling:** 
  - project_id: Kept in both for join, final output uses project source
  - company_id: Dropped from meetings to avoid duplication
- **Renaming Strategy:**
  - Projects: Conflicting columns prefixed with 'project_'
  - Meetings: Conflicting columns prefixed with 'meeting_'

### Step 4: Data Type Standardization
- **Mixed Type Columns:** owner_type, project_number, address, city, state_name, zip, county, description
- **Conversion:** Forces all mixed-type columns to string type
- **Purpose:** Prevents join failures due to type mismatches

### Step 5: LEFT JOIN Execution
- **Join Key:** project_id
- **Join Type:** LEFT JOIN (preserves all meetings)
- **Duplicate Handling:** Drops duplicate project_id column from meetings
- **Validation:** Confirms all meetings are preserved in final dataset

### Step 6: Calculated Fields Generation
- Applies business logic for quality assessment
- Calculates comprehensive documentation completeness metrics
- Logs statistical analysis of calculated values

### Step 7: Column Organization and Export
- **Column Order:** project_id → Project fields → Meeting fields → Calculated fields
- **Export Process:** Converts to CSV format and uploads to S3
- **Final Validation:** Provides comprehensive summary statistics

## 5. Calculated Fields

### meetings_documentation_quality_score
- **Type:** Float (0.0 to 1.0)
- **Purpose:** Measures completeness of meeting documentation
- **Calculation Logic:**
  ```
  (attendees_filled + item_count_filled + location_filled + meeting_date_filled + overview_filled) / 5.0
  ```
- **Fields Evaluated:**
  1. **attendees:** Meeting attendees list (1 if not empty, 0 if empty)
  2. **item_count:** Number of meeting items/agenda items (1 if not empty, 0 if empty)  
  3. **location:** Meeting location (1 if not empty, 0 if empty)
  4. **meeting_date:** Meeting date/time (1 if not empty, 0 if empty)
  5. **overview:** Meeting overview/description (1 if not empty, 0 if empty)

- **Scoring Rules:**
  - **1.0:** Perfect documentation (all 5 fields completed)
  - **0.8:** Excellent documentation (4 of 5 fields completed)
  - **0.6:** Good documentation (3 of 5 fields completed)
  - **0.4:** Fair documentation (2 of 5 fields completed)
  - **0.2:** Poor documentation (1 of 5 fields completed)
  - **0.0:** No documentation (all fields empty)

- **Business Value:** Identifies meetings with incomplete documentation for follow-up

## 6. Column Mapping and Processing Rules

### Column Conflict Resolution Strategy
- **Common Columns:** Automatically detected at runtime
- **Projects Prefix:** 'project_' added to conflicting columns from projects data
- **Meetings Prefix:** 'meeting_' added to conflicting columns from meetings data
- **Special Cases:**
  - project_id: Preserved from both sources during join, meetings duplicate removed after join
  - company_id: Completely removed from meetings to eliminate ambiguity

### Data Type Handling
- **String Conversion:** Applied to mixed-type columns to ensure join compatibility
- **Null Handling:** Comprehensive null checking for calculated fields
- **Empty String Detection:** Uses pandas notna() and string comparison for quality scoring
- **Type Safety:** Explicit string conversion prevents pandas type inference issues

### Quality Assurance Features
- **Record Count Validation:** Confirms no data loss during processing
- **Join Success Monitoring:** Tracks meetings with/without project matches
- **Column Count Tracking:** Monitors column changes through each processing step
- **Sample Data Display:** Shows representative records for validation

## 7. Error Handling and Monitoring

### Dependency Management
- **Dynamic Installation:** Automatically installs openpyxl if missing
- **Import Validation:** Uses try/catch for import handling
- **Fallback Strategy:** Graceful handling of missing dependencies

### Data Validation
- **File Existence:** S3 download operations with error handling
- **Data Structure:** Validates DataFrame creation and column presence
- **Type Conversion:** Safe string conversion with error logging
- **Join Validation:** Confirms successful LEFT JOIN execution

### Performance Monitoring
- **Processing Stages:** Detailed logging for each ETL step
- **Record Counts:** Tracks data volume through each transformation
- **Column Statistics:** Monitors column changes and conflicts
- **Quality Metrics:** Real-time calculation of documentation scores

### Output Validation
- **Final Record Count:** Confirms all meetings preserved
- **Column Organization:** Validates proper column ordering
- **S3 Upload:** Confirms successful output file creation
- **Summary Statistics:** Comprehensive completion metrics

### Logging and Observability
- **Stage-by-Stage Logging:** Detailed progress tracking with emoji indicators
- **Statistical Analysis:** Real-time metrics for calculated fields
- **Error Context:** Comprehensive error reporting for debugging
- **Performance Metrics:** Processing time and data volume statistics

### Spark Context Management
- **Resource Allocation:** Proper Spark context initialization
- **Job Lifecycle:** Clean job initialization and commit
- **Memory Management:** Efficient use of 2 DPU allocation
- **Worker Coordination:** Optimized for 2-worker configuration
