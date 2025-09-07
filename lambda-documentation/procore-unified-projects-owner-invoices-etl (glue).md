# procore-unified-projects-owner-invoices-etl Glue Job Documentation

## 1. Configuration Details

### Basic Configuration
- **Job Name:** procore-unified-projects-owner-invoices-etl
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
- **Last Modified:** August 8, 2025

### Dependencies
- **Core Libraries:** PySpark, AWS Glue transforms, boto3
- **PySpark Functions:** F, col, when, coalesce, lit for data transformations
- **Logging:** Comprehensive logging with timing and progress tracking
- **Storage:** S3 for input data retrieval and output storage

### Script Location
- **S3 Path:** s3://procore-construction-data-prod-837107980418/procore-unified-data/glue-jobs/procore-unified-projects-owner-invoices-etl.py

## 2. Input Files

### Primary Input Sources
1. **Projects Data**
   - **Source:** S3 CSV file
   - **Location:** s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects_PRESERVED.csv
   - **Format:** CSV with headers
   - **Key Fields:** project_id (join key), project metadata fields
   - **Role:** Primary dataset (LEFT side of join)

2. **Owner Invoices Data**
   - **Source:** S3 CSV file
   - **Location:** s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/owner_invoices_PRESERVED.csv
   - **Format:** CSV with headers
   - **Key Fields:** project_id (join key), owner_invoice_id, invoice details
   - **Role:** Secondary dataset (RIGHT side of join)

### Data Processing Strategy
- **Primary Dataset:** Projects (all records preserved via LEFT JOIN)
- **Secondary Dataset:** Owner Invoices (lookup data for financial enrichment)
- **Join Type:** LEFT JOIN ensures all projects are retained regardless of invoice match
- **Schema Detection:** Dynamic column discovery (no hardcoded schemas)

## 3. Output Files

### Primary Output
- **File:** Single CSV file in S3
- **Location:** s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-owner-invoices.csv
- **Format:** Unified CSV with organized column structure
- **Content:** Enhanced projects data with owner invoice financial context

### Column Organization
1. **Primary Key:** project_id (first column)
2. **Project Columns:** All project fields with 'project_' prefix for conflicts
3. **Owner Invoice Columns:** All invoice fields with 'owner_invoices_' prefix for conflicts

### File Management Strategy
- **Temporary Location:** Uses temp directory for initial Spark output
- **Final Placement:** boto3 client moves single CSV to exact target location
- **Cleanup:** Automatically removes temporary files after successful transfer

## 4. Processing Steps

### Step 1: Projects Data Ingestion
- **Method:** Spark CSV reader with dynamic schema detection
- **Options:** header=true, quote handling, multiline support, no schema inference for data types
- **Validation:** Records count and column structure logging
- **Performance:** Optimized with proper CSV parsing options

### Step 2: Owner Invoices Data Ingestion
- **Method:** Spark CSV reader with dynamic schema detection
- **Options:** Identical parsing configuration to projects for consistency
- **Validation:** Records count and column discovery with preview
- **Quality Check:** Validates presence of owner_invoice_id field

### Step 3: Critical Column Validation
- **Join Key Validation:** Confirms project_id exists in both datasets
- **Business Key Validation:** Verifies owner_invoice_id presence and data quality
- **Data Quality Metrics:** Counts non-null values for key fields
- **Error Handling:** Throws exceptions for missing critical columns

### Step 4: Column Conflict Resolution
- **Conflict Detection:** Identifies columns present in both datasets (excluding join keys)
- **Renaming Strategy:**
  - Projects: Conflicting columns prefixed with 'project_'
  - Owner Invoices: Conflicting columns prefixed with 'owner_invoices_'
- **Join Key Preservation:** project_id remains unchanged for join operation

### Step 5: LEFT JOIN Execution
- **Join Type:** LEFT JOIN (preserves all projects)
- **Join Key:** project_id
- **Performance Monitoring:** Tracks join execution time and result size
- **Quality Metrics:** Calculates join ratio (output/input ratios)

### Step 6: Result Validation
- **Data Integrity:** Confirms all projects preserved in final result
- **Business Logic Validation:** Verifies owner_invoice_id distribution in output
- **Sample Data Analysis:** Displays representative invoice-project relationships
- **Quality Assurance:** Logs data quality metrics for monitoring

### Step 7: Column Organization
- **Column Categorization:** Separates project vs invoice columns
- **Logical Ordering:** project_id → Project columns → Invoice columns
- **Performance Optimization:** Uses Spark select for efficient column reordering

### Step 8: S3 Output Management
- **Coalescing:** Combines Spark partitions into single output file
- **Temporary Write:** Initial output to temp S3 location
- **File Management:** boto3 moves part file to exact target location
- **Cleanup:** Removes temporary Spark output files
- **Validation:** Confirms successful file creation

## 5. Calculated Fields

### No Calculated Fields
This Glue job focuses on **data integration** rather than field calculation:
- **Primary Purpose:** Joins projects with owner invoice financial data
- **Business Logic:** Preserves all projects while enriching with available invoice information
- **Data Enrichment:** Adds financial context to project records when invoices exist
- **Future Enhancement:** Ready for calculated field addition if business requirements emerge

### Potential Calculated Fields (Not Currently Implemented)
- Invoice-to-project ratios
- Payment status indicators
- Financial completion percentages
- Invoice aging calculations

## 6. Column Mapping and Processing Rules

### Dynamic Schema Handling
- **Schema Detection:** Automatic column discovery for both datasets
- **Flexibility:** Adapts to changing input file structures
- **No Hardcoding:** Avoids brittle column specifications
- **Future-Proof:** Handles new columns automatically

### Column Conflict Resolution Strategy
- **Automatic Detection:** Runtime identification of conflicting column names
- **Systematic Prefixing:** Consistent 'project_' and 'owner_invoices_' prefixes
- **Join Key Preservation:** project_id remains clean for join operation
- **Transparency:** Logs all detected conflicts for monitoring

### Data Type Handling
- **String Preservation:** All columns maintained as strings to prevent type conflicts
- **Join Compatibility:** Ensures project_id types match for successful joins
- **CSV Formatting:** Proper quote and escape handling for complex data
- **Multiline Support:** Handles CSV records spanning multiple lines

### Quality Assurance Features
- **Record Count Validation:** Confirms no data loss during processing
- **Column Count Tracking:** Monitors column changes through each step
- **Sample Data Display:** Shows representative records for validation
- **Join Success Monitoring:** Tracks relationship success rates

## 7. Error Handling and Monitoring

### Critical Validation
- **Missing Join Keys:** Throws exceptions if project_id missing from either dataset
- **Schema Validation:** Confirms expected column structures
- **Data Quality Gates:** Validates key business fields like owner_invoice_id
- **Process Integrity:** Ensures each processing step completes successfully

### Performance Monitoring
- **Stage-by-Stage Timing:** Detailed execution time tracking for each processing step
- **Data Volume Metrics:** Records counts at each transformation stage
- **Join Performance:** Monitors join execution time and efficiency
- **S3 Operation Timing:** Tracks file I/O performance

### Logging and Observability
- **Comprehensive Logging:** Structured logging with timestamps and severity levels
- **Progress Tracking:** Real-time status updates for long-running operations
- **Quality Metrics:** Statistical analysis of data relationships
- **Error Context:** Detailed error information for debugging

### Resource Management
- **Spark Context:** Proper initialization and cleanup
- **Memory Optimization:** Efficient use of 2 DPU allocation
- **File System:** Temporary file cleanup and S3 resource management
- **Job Lifecycle:** Clean job initialization and commit processes

### Extended Timeout Handling
- **48-Hour Timeout:** Extended processing window for large datasets
- **Checkpoint Strategy:** Logs progress for monitoring long-running jobs
- **Resource Monitoring:** Tracks resource utilization during extended runs
- **Failure Recovery:** Comprehensive error reporting for timeout scenarios

### Data Integrity Assurance
- **Input Validation:** Confirms data quality before processing
- **Join Validation:** Ensures successful LEFT JOIN execution
- **Output Verification:** Validates final result structure and content
- **File Creation:** Confirms successful S3 output file generation
