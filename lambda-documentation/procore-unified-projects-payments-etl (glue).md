# procore-unified-projects-payments-etl Glue Job Documentation

## 1. Configuration Details

### Basic Configuration
- **Job Name:** procore-unified-projects-payments-etl
- **Job Type:** ETL Script (glueetl)
- **Glue Version:** 3.0
- **Python Version:** 3
- **Worker Type:** G.1X
- **Number of Workers:** 2
- **Allocated Capacity:** 2 DPU (Data Processing Units)
- **Max Capacity:** 2.0
- **Timeout:** 2880 minutes (48 hours - extended for large dataset processing)
- **Max Concurrent Runs:** 1
- **Max Retries:** 0

### IAM Configuration
- **Service Role:** arn:aws:iam::837107980418:role/GlueServiceRole
- **Created:** August 6, 2025
- **Last Modified:** August 6, 2025 (no subsequent modifications)

### Dependencies
- **Core Libraries:** PySpark, AWS Glue transforms, boto3
- **Glue Components:** DynamicFrame, Spark SQL functions
- **Data Processing:** Pure Spark-based processing (no pandas)
- **Storage:** S3 for input data retrieval and output storage

### Job Arguments
- **TempDir:** s3://procore-construction-data-prod-837107980418/procore-unified-data/temp/
- **job-bookmark-option:** job-bookmark-disable

### Script Location
- **S3 Path:** s3://procore-construction-data-prod-837107980418/procore-unified-data/glue-jobs/procore-unified-projects-payments-etl.py

## 2. Input Files

### Primary Input Sources
1. **Projects Data**
   - **Source:** S3 CSV file
   - **Location:** s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects_PRESERVED.csv
   - **Format:** CSV with headers
   - **Key Fields:** project_id (join key), company_id, project metadata fields
   - **Role:** Primary dataset (LEFT side of join)

2. **Prime Contract Payments Data**
   - **Source:** S3 CSV file
   - **Location:** s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/prime_contract_payments_PRESERVED.csv
   - **Format:** CSV with headers
   - **Key Fields:** project_id (join key), payment details, financial metrics
   - **Role:** Secondary dataset (RIGHT side of join)

### Data Processing Strategy
- **Primary Dataset:** Projects (all records preserved via LEFT JOIN)
- **Secondary Dataset:** Prime Contract Payments (lookup data for financial enrichment)
- **Join Type:** LEFT JOIN ensures all projects are retained regardless of payment match
- **Preserved Data Sources:** Uses "_PRESERVED.csv" versions for data integrity

## 3. Output Files

### Primary Output
- **File:** Single CSV file in S3
- **Location:** s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-projects-payments.csv
- **Format:** Unified CSV with organized column structure
- **Content:** Enhanced projects data with prime contract payment financial context

### Column Organization
1. **Project Columns:** All project fields with 'project_' prefix for conflicts
2. **Company Column:** company_id (from projects, conflicts resolved)
3. **Payment Columns:** All payment fields with 'PC_payments_' prefix for conflicts

### File Management Strategy
- **Temporary Location:** Uses temp directory for initial Spark output
- **Final Placement:** boto3 client moves single CSV to exact target location
- **Cleanup:** Automatically removes temporary files and _SUCCESS markers

## 4. Processing Steps

### Step 1: Environment Setup and Data Loading
- **Spark Context:** Initializes with 2 DPU configuration and error handling
- **Projects Loading:** Uses Glue DynamicFrame with CSV format options
- **Payments Loading:** Identical loading configuration for consistency
- **Validation:** Records count and column structure logging

### Step 2: Column Conflict Analysis
- **Conflict Detection:** Identifies columns present in both datasets
- **Protected Fields:** Excludes project_id and company_id from renaming
- **Systematic Analysis:** Logs all detected conflicts for transparency

### Step 3: Column Conflict Resolution
- **Projects Renaming:** Conflicting columns prefixed with 'project_'
- **Payments Renaming:** Conflicting columns prefixed with 'PC_payments_'
- **company_id Handling:** Dropped from payments to resolve ambiguity
- **Join Key Preservation:** project_id remains unchanged for join operation

### Step 4: LEFT JOIN Execution
- **Join Type:** LEFT JOIN (preserves all projects)
- **Join Key:** project_id
- **Performance:** Optimized Spark join operation
- **Validation:** Confirms join completion with result metrics

### Step 5: Column Organization
- **Logical Grouping:** Projects → Company → Payments
- **Column Categorization:** Systematic separation of data source columns
- **Final Selection:** Spark select operation for organized output
- **Statistics:** Detailed column count reporting by category

### Step 6: Output File Management
- **Coalescing:** Combines Spark partitions into single output file
- **Temporary Write:** Initial output to temp S3 location with proper CSV formatting
- **File Discovery:** boto3 identifies generated CSV part file
- **Final Placement:** Copies to exact target location with proper naming
- **Cleanup:** Removes temporary files and Spark success markers

## 5. Calculated Fields

### No Calculated Fields
This Glue job focuses on **pure data integration** without field calculation:
- **Primary Purpose:** Joins projects with prime contract payment financial data
- **Business Logic:** Preserves all projects while enriching with available payment information
- **Data Enrichment:** Adds comprehensive payment context to project records
- **Financial Integration:** Enables project-payment financial analysis

### Integration Benefits
- **Complete Project Coverage:** All projects retained regardless of payment status
- **Financial Context:** Payment details added where available
- **Clean Data Structure:** Systematic column organization for analysis
- **Scalable Design:** Handles varying payment volumes per project

## 6. Column Mapping and Processing Rules

### Spark-Native Processing
- **DynamicFrame Usage:** Leverages Glue's optimized data structures
- **Pure Spark Operations:** No pandas dependency for improved performance
- **Column Renaming:** Uses Spark's withColumnRenamed for efficiency
- **Memory Management:** Optimized for 2 DPU allocation

### Column Conflict Resolution Strategy
- **Automatic Detection:** Runtime identification of conflicting column names
- **Systematic Prefixing:** Consistent 'project_' and 'PC_payments_' prefixes
- **Join Key Preservation:** project_id remains clean for join operation
- **Special Handling:** company_id conflict resolved by dropping from payments

### Data Integrity Features
- **Preserved Sources:** Uses "_PRESERVED.csv" files for data stability
- **Record Count Validation:** Confirms no data loss during processing
- **Column Organization:** Logical grouping for analytical efficiency
- **Error Handling:** Comprehensive exception management

### Quality Assurance
- **Join Success Monitoring:** Tracks relationship establishment
- **Column Count Tracking:** Monitors transformations through each step
- **File Validation:** Confirms successful output file creation
- **Cleanup Verification:** Ensures temporary resource cleanup

## 7. Error Handling and Monitoring

### Comprehensive Exception Management
- **Global Try-Catch:** Wraps entire job execution
- **Stack Trace Logging:** Full error context capture
- **Graceful Failure:** Proper error propagation and reporting
- **Debug Information:** Detailed error messages for troubleshooting

### Data Validation
- **File Existence:** S3 path validation during DynamicFrame creation
- **Data Structure:** Validates DataFrame creation and column presence
- **Join Validation:** Confirms successful LEFT JOIN execution
- **Output Verification:** Validates final result structure and content

### Performance Monitoring
- **Extended Timeout:** 48-hour processing window for large datasets
- **Processing Stages:** Progress tracking through each transformation
- **Record Counts:** Data volume monitoring at each stage
- **Column Statistics:** Transformation impact analysis

### File System Management
- **S3 Operations:** Robust file handling with boto3
- **Temporary Management:** Proper cleanup of intermediate files
- **Path Validation:** Confirms output file creation and placement
- **Resource Cleanup:** Removes temporary directories and success markers

### Spark Context Management
- **Resource Allocation:** Efficient use of 2 DPU configuration
- **Job Lifecycle:** Proper initialization and commit processes
- **Memory Optimization:** Coalescing for single output file
- **Worker Coordination:** Optimized for 2-worker configuration

### Logging and Observability
- **Stage-by-Stage Logging:** Detailed progress tracking with emoji indicators
- **Performance Metrics:** Processing time and data volume statistics
- **Error Context:** Comprehensive debugging information
- **Success Confirmation:** Clear completion and output location reporting

### Extended Processing Capabilities
- **48-Hour Timeout:** Designed for large dataset processing
- **Scalable Architecture:** Handles varying data volumes efficiently
- **Preserved Data Integrity:** Uses stable input sources
- **Production-Ready:** Robust error handling and monitoring

### Output Quality Assurance
- **Single File Output:** Coalesced for analytical convenience
- **Clean CSV Format:** Proper headers and formatting
- **Organized Structure:** Logical column ordering for business analysis
- **File Placement:** Exact target location with consistent naming
