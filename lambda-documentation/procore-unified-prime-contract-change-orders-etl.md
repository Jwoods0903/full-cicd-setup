# procore-unified-prime-contract-change-orders-etl Lambda Function Documentation

## 1. Configuration Details

### Basic Configuration
- **Function Name:** procore-unified-prime-contract-change-orders-etl
- **Runtime:** Python 3.9
- **Memory:** 1024 MB
- **Timeout:** 900 seconds (15 minutes)
- **Package Size:** 2.4 MB (largest in the procore-unified series)

### Dependencies
- **Core Libraries:** boto3, csv, json, time, logging, StringIO
- **Excel Processing:** openpyxl (for handling Excel-formatted project data)
- **S3 Operations:** Native boto3 client for data retrieval and output storage

### Environment Variables
- Uses S3 bucket name and keys passed through event payload
- No hard-coded environment dependencies

## 2. Input Files

### Primary Input Sources
1. **Prime Contract Change Orders Data**
   - **Source:** S3 bucket (specified in event payload)
   - **Format:** CSV file
   - **Location:** Dynamic based on event['change_orders_key']
   - **Key Fields:** prime_contract_change_order_id, project_id, title, status, grand_total

2. **Projects Data** 
   - **Source:** S3 bucket (same as change orders)
   - **Format:** CSV file
   - **Location:** Dynamic based on event['projects_key']
   - **Key Fields:** project_id, company_id, project metadata
   - **Join Key:** project_id (LEFT JOIN relationship)

### Event Payload Structure
```json
{
  "bucket_name": "target-s3-bucket",
  "change_orders_key": "path/to/change-orders.csv",
  "projects_key": "path/to/projects.csv",
  "output_key": "path/to/output.csv"
}
```

## 3. Output Files

### Primary Output
- **File:** Single CSV file in S3
- **Location:** s3://[bucket_name]/[output_key]
- **Format:** Unified CSV with organized column structure
- **Content:** Enhanced change orders data with project context and calculated risk metrics

### Column Organization
1. **Project Columns:** All project fields prefixed with 'project_'
2. **Company Column:** company_id (from projects, conflicts resolved)
3. **Change Order Columns:** Original change order fields, some prefixed with 'PC_change_orders_'
4. **Calculated Columns:** PC_CO_documentation_quality_score, PC_CO_ID_risky, PC_CO_risk_score

## 4. Processing Steps

### Step 1: Data Loading and Validation
- Downloads change orders CSV from S3
- Downloads projects CSV from S3
- Validates data structure and logs record counts
- Handles CSV parsing with proper error handling

### Step 2: Column Conflict Detection
- Identifies columns that exist in both datasets
- Creates mapping for conflict resolution
- Logs all detected conflicts for transparency

### Step 3: Column Conflict Resolution
- **Change Orders:** Conflicting columns prefixed with 'PC_change_orders_'
- **Projects:** Conflicting columns prefixed with 'project_'
- **Special Handling:** company_id from projects is skipped to resolve ambiguity
- Creates optimized lookup dictionary for projects

### Step 4: LEFT JOIN Execution
- Primary dataset: Prime Contract Change Orders
- Secondary dataset: Projects (lookup via project_id)
- **Join Type:** LEFT JOIN (preserves all change orders)
- Tracks matched vs unmatched records for quality metrics

### Step 5: Calculated Fields Generation
- Adds three calculated fields with business logic
- Calculates comprehensive quality and risk metrics
- Logs statistical analysis of calculated values

### Step 6: Column Organization and Output
- Organizes columns in logical order (Projects → Company → Change Orders → Calculated)
- Writes unified dataset to S3 as single CSV
- Provides comprehensive completion summary

## 5. Calculated Fields

### PC_CO_documentation_quality_score
- **Type:** Float (0.0 to 1.0)
- **Logic:** Measures completeness of 8 key documentation fields
- **Fields Evaluated:**
  1. PC_change_orders_description
  2. due_date
  3. invoiced_date
  4. paid_date
  5. schedule_impact_amount
  6. reviewed_at
  7. revised_substantial_completion_date
  8. signed_change_order_received_date
- **Calculation:** (Number of non-empty fields) / 8.0
- **Business Value:** Quality assessment for change order documentation

### PC_CO_ID_risky
- **Type:** String
- **Logic:** Concatenation of prime_contract_change_order_id + " - " + title
- **Purpose:** Creates human-readable identifier combining ID and description
- **Format:** "[ID] - [Title]"
- **Fallback:** Empty string if both components are missing

### PC_CO_risk_score
- **Type:** Integer (0, 20, 40, 60, 80, 100)
- **Logic:** Financial risk assessment based on completion status and amount
- **Risk Scoring Rules:**
  1. **Score 0:** If status="approved" OR invoiced_date is not empty (completed)
  2. **Score 20:** grand_total < $10,000 (low financial risk)
  3. **Score 40:** grand_total $10,000-$49,999 (moderate risk)
  4. **Score 60:** grand_total $50,000-$99,999 (elevated risk)
  5. **Score 80:** grand_total $100,000-$249,999 (high risk)
  6. **Score 100:** grand_total ≥ $250,000 (critical risk)
- **Default:** Score 20 for invalid/missing grand_total values
- **Business Value:** Prioritizes change orders requiring urgent attention

## 6. Column Mapping and Processing Rules

### Column Conflict Resolution
- **Common Columns:** Automatically detected during runtime
- **Change Orders Prefix:** 'PC_change_orders_' added to conflicting columns
- **Projects Prefix:** 'project_' added to conflicting columns
- **company_id Exception:** Skipped from projects to resolve ambiguity

### Data Type Handling
- **Strings:** Direct assignment, empty string fallbacks
- **Numeric Fields:** Float conversion with error handling for grand_total
- **Date Fields:** String preservation (no date parsing/conversion)
- **Boolean Logic:** String comparison for status field

### Quality Assurance
- **Empty Field Detection:** Comprehensive null/empty checking with .strip()
- **Numeric Validation:** Try/catch blocks for grand_total conversion
- **Logging:** Detailed statistics for all calculated fields
- **Match Rate Tracking:** Monitors JOIN success rate for data quality

## 7. Error Handling

### Exception Management
- **Global Try-Catch:** Wraps entire lambda_handler execution
- **Detailed Logging:** Full stack trace capture for debugging
- **Graceful Degradation:** Default values for calculation failures

### Data Validation
- **CSV Parsing:** Handles malformed CSV files
- **Missing Fields:** Graceful handling of missing columns
- **Type Conversion:** Safe numeric conversion with fallbacks
- **Empty Datasets:** Handles zero-record scenarios

### Monitoring and Observability
- **Comprehensive Logging:** Stage-by-stage timing and progress
- **Statistical Analysis:** Real-time metrics for calculated fields
- **Performance Tracking:** Detailed execution time for each processing stage
- **Match Rate Analysis:** Quality metrics for JOIN operations

### Return Values
- **Success:** HTTP 200 with comprehensive processing statistics
- **Failure:** HTTP 500 with error details and stack trace
- **Metrics Included:** Processing counts, timing, match rates, calculated field statistics
