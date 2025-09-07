# procore-unified-photo-etl Glue Job Documentation

## 1. Configuration Details

### Basic Configuration
- **Job Name:** procore-unified-photo-etl
- **Job Type:** ETL Script (glueetl)
- **Glue Version:** 3.0
- **Python Version:** 3
- **Worker Type:** G.1X
- **Number of Workers:** 10
- **Allocated Capacity:** 10 DPU (Data Processing Units)
- **Max Capacity:** 10.0
- **Timeout:** 60 minutes
- **Max Concurrent Runs:** 1
- **Max Retries:** 0

### IAM Configuration
- **Service Role:** arn:aws:iam::837107980418:role/AWSGlueServiceRole
- **Created:** August 6, 2025
- **Last Modified:** August 6, 2025 (no subsequent modifications)

### Dependencies
- **Core Libraries:** PySpark, AWS Glue transforms, boto3, pandas, numpy
- **Excel Processing:** openpyxl (dynamically installed if missing)
- **Date Processing:** pandas datetime functions for temporal calculations
- **Storage:** S3 for input data retrieval and output storage

### Job Arguments
- **TempDir:** s3://procore-construction-data-prod-837107980418/temp/
- **job-bookmark-option:** job-bookmark-disable

### Script Location
- **S3 Path:** s3://procore-construction-data-prod-837107980418/procore-unified-data/glue-jobs/procore-unified-photo-etl.py

## 2. Input Files

### Primary Input Sources
1. **Photos Data**
   - **Source:** S3 CSV file
   - **Location:** s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/photos.csv
   - **Format:** CSV
   - **Key Fields:** project_id, photo_created_at, description, exposure_date, location_id, origin_id

2. **Projects Data**
   - **Source:** S3 Excel file
   - **Location:** s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects.xlsx
   - **Format:** Excel (.xlsx)
   - **Key Fields:** project_id, name, project_type, actual_start_date, projected_finish_date, company_id
   - **Join Key:** project_id (LEFT JOIN relationship)

### Data Processing Strategy
- **Primary Dataset:** Photos (preserved completely via LEFT JOIN)
- **Secondary Dataset:** Projects (lookup data for context enrichment)
- **Join Type:** LEFT JOIN ensures all photos are retained regardless of project match

## 3. Output Files

### Primary Output
- **File:** Single CSV file in S3
- **Location:** s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-photo.csv
- **Format:** Unified CSV with organized column structure
- **Content:** Enhanced photo data with project context and calculated timeline/quality metrics

### Column Organization
1. **Primary Key:** project_id (first column)
2. **Project Columns:** All project fields with 'project_' prefix for conflicts
3. **Photo Columns:** All photo fields with 'photo_' prefix for conflicts
4. **Calculated Columns:** photo_perc_into_proj, photo_documentation_quality_score

## 4. Processing Steps

### Step 1: Environment Setup and Dependency Management
- Initializes Spark Context and Glue Context with 10 DPU allocation
- Dynamically installs openpyxl if not available
- Sets up AWS clients for S3 operations

### Step 2: Data Ingestion
- Downloads photos CSV from S3 to local temp file (/tmp/photos.csv)
- Downloads projects Excel from S3 to local temp file (/tmp/projects.xlsx)
- Loads data into pandas DataFrames with validation
- Logs record counts and column statistics

### Step 3: Column Conflict Resolution
- **Conflict Detection:** Identifies columns present in both datasets
- **Special Handling:** 
  - project_id: Kept in both for join
  - company_id: Preserved without prefixing
- **Renaming Strategy:**
  - Projects: Conflicting columns prefixed with 'project_'
  - Photos: Conflicting columns prefixed with 'photo_'

### Step 4: Data Type Standardization
- **Mixed Type Columns:** owner_type, project_number, address, city, state_name, zip, county, description
- **Conversion:** Forces all mixed-type columns to string type
- **Purpose:** Prevents join failures due to type mismatches

### Step 5: LEFT JOIN Execution
- **Join Key:** project_id
- **Join Type:** LEFT JOIN (preserves all photos)
- **Duplicate Handling:** Drops duplicate columns with '_project_dup' suffix
- **Validation:** Confirms all photos are preserved in final dataset

### Step 6: Calculated Fields Generation
- Applies temporal business logic for project timeline analysis
- Calculates photo documentation quality metrics
- Includes date conversion and bounds checking for data quality

### Step 7: Column Organization and Export
- **Column Order:** project_id → Project fields → Photo fields → Calculated fields
- **Export Process:** Converts to CSV format and uploads to S3
- **Final Validation:** Provides comprehensive summary statistics including unique project count

## 5. Calculated Fields

### photo_perc_into_proj
- **Type:** Float (-0.5 to 1.5, with bounds checking)
- **Purpose:** Measures when photo was taken relative to project timeline
- **Calculation Logic:**
  ```
  (photo_created_at - actual_start_date) / (projected_finish_date - actual_start_date)
  ```
- **Required Fields:**
  1. **photo_created_at:** When the photo was taken
  2. **actual_start_date:** Project actual start date
  3. **projected_finish_date:** Project projected completion date

- **Business Interpretation:**
  - **< 0:** Photo taken before project start (pre-construction documentation)
  - **0.0:** Photo taken exactly at project start
  - **0.5:** Photo taken at project midpoint
  - **1.0:** Photo taken at projected completion
  - **> 1.0:** Photo taken after projected completion (post-completion documentation)

- **Data Quality Features:**
  - **Bounds Checking:** Values clamped to -0.5 to 1.5 range for outlier control
  - **Null Handling:** Returns NaN for missing date components
  - **Zero Division Protection:** Handles cases where projected_finish_date equals actual_start_date

### photo_documentation_quality_score
- **Type:** Float (0.0 to 1.0)
- **Purpose:** Measures completeness of photo documentation metadata
- **Calculation Logic:** (Number of completed documentation fields) / 4.0
- **Fields Evaluated:**
  1. **description:** Photo description/caption
  2. **exposure_date:** When the photo was taken
  3. **location_id:** Location identifier within project
  4. **origin_id:** Source/origin identifier for the photo

- **Scoring Rules:**
  - **1.0:** Perfect documentation (all 4 fields completed)
  - **0.75:** Excellent documentation (3 of 4 fields completed)
  - **0.5:** Good documentation (2 of 4 fields completed)
  - **0.25:** Fair documentation (1 of 4 fields completed)
  - **0.0:** No documentation (all fields empty)

- **Field Flexibility:** Handles both original field names and prefixed versions (e.g., 'description' or 'photo_description')
- **Business Value:** Identifies photos with incomplete metadata for quality improvement

## 6. Column Mapping and Processing Rules

### Column Conflict Resolution Strategy
- **Common Columns:** Automatically detected at runtime
- **Projects Prefix:** 'project_' added to conflicting columns from projects data
- **Photos Prefix:** 'photo_' added to conflicting columns from photos data
- **Special Cases:**
  - project_id: Preserved from both sources during join, photos duplicate removed after join
  - company_id: Kept unchanged without prefixing

### Data Type Handling
- **Date Conversion:** Explicit pandas datetime conversion for temporal calculations
- **String Conversion:** Applied to mixed-type columns to ensure join compatibility
- **Null Handling:** Comprehensive null checking for calculated fields
- **Numeric Safety:** Bounds checking for calculated percentage values

### Quality Assurance Features
- **Record Count Validation:** Confirms no data loss during processing
- **Join Success Monitoring:** Tracks photos with/without project matches
- **Column Count Tracking:** Monitors column changes through each processing step
- **Sample Data Display:** Shows representative records for validation
- **Unique Project Analysis:** Counts distinct projects represented in photos

### Documentation Field Handling
- **Flexible Field Mapping:** Handles both original and prefixed field names
- **Empty Value Detection:** Comprehensive checking for null, empty string, and 'nan' values
- **Row-by-Row Processing:** Uses pandas apply for accurate field-level quality assessment

## 7. Error Handling and Monitoring

### Dependency Management
- **Dynamic Installation:** Automatically installs openpyxl if missing
- **Import Validation:** Uses try/catch for import handling
- **Fallback Strategy:** Graceful handling of missing dependencies

### Data Validation
- **File Existence:** S3 download operations with error handling
- **Data Structure:** Validates DataFrame creation and column presence
- **Date Field Validation:** Confirms presence of required date columns for calculations
- **Type Conversion:** Safe string conversion with error logging

### Performance Monitoring
- **High-Performance Configuration:** 10 DPU allocation for large photo datasets
- **Processing Stages:** Detailed logging for each ETL step
- **Record Counts:** Tracks data volume through each transformation
- **Column Statistics:** Monitors column changes and conflicts
- **Quality Metrics:** Real-time calculation of timeline and documentation metrics

### Calculated Field Validation
- **Date Conversion Errors:** Handles invalid date formats gracefully
- **Mathematical Edge Cases:** Protects against division by zero
- **Bounds Validation:** Ensures calculated percentages remain within reasonable ranges
- **Missing Data Handling:** Proper null value propagation for incomplete records
- **Documentation Field Flexibility:** Adapts to various field naming patterns

### Output Validation
- **Final Record Count:** Confirms all photos preserved
- **Column Organization:** Validates proper column ordering
- **S3 Upload:** Confirms successful output file creation
- **Summary Statistics:** Comprehensive completion metrics including project distribution

### Logging and Observability
- **Stage-by-Stage Logging:** Detailed progress tracking with emoji indicators
- **Statistical Analysis:** Real-time metrics for both calculated fields
- **Error Context:** Comprehensive error reporting for debugging
- **Performance Metrics:** Processing time and data volume statistics
- **Business Intelligence:** Photo distribution across projects and quality insights

### Spark Context Management
- **Resource Allocation:** Proper Spark context initialization with 10 DPU
- **Job Lifecycle:** Clean job initialization and commit
- **Memory Management:** Efficient use of enhanced DPU allocation
- **Worker Coordination:** Optimized for 10-worker configuration for large photo datasets

### Visual Content Processing Considerations
- **Metadata Focus:** Processes photo metadata rather than image content
- **File Reference Handling:** Manages photo identifiers and location references
- **Documentation Standards:** Enforces quality standards for visual project documentation
