# procore-unified-prime-contract-invoices-and-payments-etl Lambda Documentation

## 1. Configuration Details

### Basic Configuration
- **Function Name:** procore-unified-prime-contract-invoices-and-payments-etl
- **Runtime:** Python 3.9
- **Architecture:** x86_64
- **Handler:** lambda_function.lambda_handler
- **Memory:** 1024 MB
- **Timeout:** 900 seconds (15 minutes)
- **Environment Variables:** None

### IAM Configuration
- **Execution Role:** arn:aws:iam::837107980418:role/procore-lambda-execution-role-prod
- **Permissions:** S3 read/write access to procore-construction-data-prod-837107980418

### Dependencies
- **Core Libraries:** boto3, pandas, numpy, datetime, logging, json
- **Excel Processing:** openpyxl (included via package bundling)
- **Deployment:** Standard Lambda package (~1.5MB with dependencies)

### Layers
- **Excel Layer:** Not required (dependencies included in package)
- **Architecture Compatibility:** x86_64

## 2. Input Files

### Primary Input Sources
1. **Prime Contract Invoices Data**
   - **Source:** S3 Excel file
   - **Location:** s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/prime_contract_invoices_PRESERVED.xlsx
   - **Format:** Excel (.xlsx)
   - **Key Fields:** project_id, prime_contract_id, invoice_date, invoice_due_date, invoice_amount, invoice_status

2. **Prime Contract Payments Data**
   - **Source:** S3 Excel file
   - **Location:** s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/prime_contract_payments_PRESERVED.xlsx
   - **Format:** Excel (.xlsx)
   - **Key Fields:** project_id, prime_contract_id, payment_date, payment_amount, payment_status

3. **Projects Data**
   - **Source:** S3 Excel file
   - **Location:** s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects_PRESERVED.xlsx
   - **Format:** Excel (.xlsx)
   - **Key Fields:** project_id, name, project_number, city, state_name, company_id
   - **Join Key:** project_id (LEFT JOIN relationship)

### Data Processing Strategy
- **Primary Dataset:** Prime Contract Invoices (preserved completely via LEFT JOIN)
- **Secondary Datasets:** Projects (lookup data) and Payments (financial completion data)
- **Join Strategy:** 
  1. LEFT JOIN Invoices with Projects on project_id
  2. LEFT JOIN result with Payments on project_id + prime_contract_id (when available)

## 3. Output Files

### Primary Output
- **File:** Single Excel file in S3
- **Location:** s3://procore-construction-data-prod-837107980418/procore-unified-data/output/unified-prime-contract-invoices-payments/
- **Filename Pattern:** unified_prime_contract_invoices_payments_YYYY-MM-DD_HH-MM-SS.xlsx
- **Format:** Excel (.xlsx) with organized column structure

### Column Organization
1. **Join Keys:** project_id, prime_contract_id (if available)
2. **Project Columns:** All project fields with 'project_' prefix for conflicts
3. **Invoice Columns:** All invoice fields with 'invoice_' prefix for conflicts
4. **Payment Columns:** All payment fields with 'payment_' prefix for conflicts
5. **Calculated Columns:** invoice_payment_documentation_quality_score, invoice_payment_financial_risk_score, invoice_payment_status_summary

## 4. Processing Steps

### Step 1: Environment Setup
- Initializes AWS Lambda runtime environment
- Sets up logging configuration for monitoring
- Establishes S3 client for data operations

### Step 2: Multi-Source Data Ingestion
- Downloads projects Excel file from S3 to local temp storage (/tmp/projects_PRESERVED.xlsx)
- Downloads prime contract invoices Excel file to local temp (/tmp/prime_contract_invoices_PRESERVED.xlsx)
- Downloads prime contract payments Excel file to local temp (/tmp/prime_contract_payments_PRESERVED.xlsx)
- Loads all data into pandas DataFrames with validation
- Logs record counts and column statistics for each dataset

### Step 3: Advanced Column Conflict Resolution
- **Three-way Conflict Detection:** Identifies columns present across all three datasets
- **Special Handling:** 
  - project_id: Preserved in all for joining
  - prime_contract_id: Critical for invoice-payment matching
  - company_id: Preserved from project source only
- **Intelligent Renaming Strategy:**
  - Projects: Conflicting columns prefixed with 'project_'
  - Invoices: Conflicting columns prefixed with 'invoice_'
  - Payments: Conflicting columns prefixed with 'payment_'

### Step 4: Sequential JOIN Operations
- **First JOIN:** LEFT JOIN Invoices with Projects on project_id
  - Preserves all invoice records regardless of project match
  - Removes duplicate columns with '_project_dup' suffix
- **Second JOIN:** LEFT JOIN result with Payments on [project_id + prime_contract_id]
  - Uses composite key when prime_contract_id available for precise matching
  - Falls back to project_id only if prime_contract_id missing
  - Removes duplicate columns with '_payment_dup' suffix
- **Join Validation:** Confirms all original invoice records preserved

### Step 5: Financial Calculated Fields Generation
- Applies advanced business logic for financial analysis and risk assessment
- Calculates multi-dimensional quality and risk metrics
- Includes comprehensive documentation completeness scoring

### Step 6: Structured Column Organization and Export
- **Column Order:** Join keys → Project fields → Invoice fields → Payment fields → Calculated fields
- **Export Process:** Converts to Excel format with timestamp and uploads to S3
- **Final Validation:** Provides comprehensive summary statistics including financial distribution analysis

## 5. Calculated Fields

### invoice_payment_documentation_quality_score
- **Type:** Float (0.0 to 1.0)
- **Purpose:** Measures completeness of invoice and payment documentation
- **Calculation Logic:** (Number of completed documentation fields) / 7.0
- **Fields Evaluated:**
  1. **invoice_date:** When the invoice was issued
  2. **invoice_due_date:** Invoice payment due date
  3. **payment_date:** When payment was made
  4. **invoice_amount:** Invoice total amount
  5. **payment_amount:** Payment total amount
  6. **invoice_status:** Current invoice status
  7. **payment_status:** Current payment status

- **Scoring Rules:**
  - **1.0:** Perfect documentation (all 7 fields completed)
  - **0.86:** Excellent documentation (6 of 7 fields completed)
  - **0.71:** Good documentation (5 of 7 fields completed)
  - **0.57:** Fair documentation (4 of 7 fields completed)
  - **0.43:** Poor documentation (3 of 7 fields completed)
  - **0.29:** Minimal documentation (2 of 7 fields completed)
  - **0.14:** Very poor documentation (1 of 7 fields completed)
  - **0.0:** No documentation (all fields empty)

- **Field Flexibility:** Handles both original field names and prefixed versions (e.g., 'amount' or 'invoice_amount')
- **Business Value:** Identifies invoice-payment pairs with incomplete financial documentation

### invoice_payment_financial_risk_score
- **Type:** Integer (0 to 100)
- **Purpose:** Assesses financial risk based on amounts, discrepancies, and payment status
- **Calculation Logic:** Composite risk scoring algorithm
- **Risk Factors:**
  1. **Large Invoice Amounts:**
     - >$100,000: +30 points
     - $50,000-$100,000: +20 points
     - $10,000-$50,000: +10 points
     - <$10,000: 0 points
  2. **Payment Discrepancies:**
     - >5% difference between invoice and payment amounts: +25 points
  3. **Payment Status Issues:**
     - Status contains 'pending', 'delayed', 'overdue', 'rejected': +20 points

- **Scoring Interpretation:**
  - **0-25:** Low financial risk
  - **26-50:** Moderate financial risk
  - **51-75:** High financial risk
  - **76-100:** Very high financial risk

- **Business Value:** Prioritizes invoices requiring immediate financial attention

### invoice_payment_status_summary
- **Type:** String
- **Purpose:** Provides human-readable summary of invoice and payment status
- **Format:** "Invoice: [status] | Payment: [status]"
- **Examples:**
  - "Invoice: Approved | Payment: Completed"
  - "Invoice: Pending | Payment: N/A"
  - "Invoice: N/A | Payment: Processing"
  - "Invoice: N/A | Payment: N/A"

- **Dynamic Field Detection:** Automatically finds status columns regardless of exact naming
- **Business Value:** Quick status overview for financial reporting and follow-up actions

## 6. Column Mapping and Processing Rules

### Multi-Dataset Conflict Resolution
- **Three-Way Analysis:** Compares columns across Projects, Invoices, and Payments
- **Prefix Strategy:** Consistent prefixing to maintain data lineage
- **Special Key Preservation:** Maintains all join keys for relationship integrity

### Financial Data Handling
- **Amount Processing:** Handles various currency formats ($, commas, decimal places)
- **Status Standardization:** Normalizes status fields for consistent analysis
- **Date Conversion:** Processes various date formats for temporal calculations
- **Null Handling:** Comprehensive null checking for financial calculations

### Quality Assurance Features
- **Record Count Validation:** Confirms no invoice data loss during complex joins
- **Financial Integrity Checks:** Validates amount field processing
- **Status Field Mapping:** Tracks status field availability across datasets
- **Duplicate Detection:** Monitors and removes duplicate columns from multiple sources

## 7. Error Handling and Monitoring

### File Processing
- **S3 Download Validation:** Confirms successful file retrieval from all three sources
- **Excel Reading:** Handles various Excel format edge cases
- **Memory Management:** Efficient processing of large financial datasets within Lambda constraints

### Join Operation Safety
- **Key Validation:** Confirms availability of join keys before operations
- **Composite Key Handling:** Graceful fallback when optional keys unavailable
- **Data Type Consistency:** Ensures compatible data types for join operations

### Financial Calculation Safety
- **Amount Parsing:** Safe conversion of various currency format strings
- **Division by Zero Protection:** Prevents calculation errors in percentage computations
- **Boundary Validation:** Ensures risk scores remain within 0-100 range
- **Missing Data Handling:** Proper null value propagation for incomplete records

### Performance Monitoring
- **Memory Usage:** Optimized for 1024MB Lambda memory allocation
- **Processing Time:** Designed to complete within 900-second timeout
- **Record Volume Tracking:** Monitors data volume through each processing stage
- **S3 Upload Validation:** Confirms successful output file creation

### Comprehensive Logging
- **Stage-by-Stage Progress:** Detailed logging for each processing step
- **Error Context:** Comprehensive error reporting with financial data context
- **Summary Statistics:** Financial distribution analysis and completion metrics
- **Data Quality Metrics:** Real-time monitoring of calculated field distributions

### Lambda-Specific Optimizations
- **Temp File Management:** Efficient use of /tmp directory for large Excel files
- **Memory Optimization:** Strategic DataFrame operations to minimize memory footprint
- **Cold Start Mitigation:** Optimized import structure for faster initialization
- **Output Size Management:** Compressed Excel output for efficient S3 storage

### Financial Compliance
- **Data Lineage:** Clear tracking of data source for each field
- **Audit Trail:** Comprehensive logging for financial data processing compliance
- **Error Recovery:** Graceful handling of malformed financial data
- **Security:** No sensitive financial data logged or cached beyond processing
