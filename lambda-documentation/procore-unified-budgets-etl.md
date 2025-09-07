# Lambda Function Documentation: procore-unified-budgets-etl

## 1. Configuration Details

### Basic Configuration
- **Function Name**: procore-unified-budgets-etl
- **Runtime**: Python 3.9
- **Handler**: lambda_function.lambda_handler
- **Memory**: 3008 MB
- **Timeout**: 900 seconds (15 minutes)
- **Architecture**: x86_64
- **Package Type**: Zip
- **Code Size**: 3999 bytes

### IAM Role & Permissions
- **Execution Role**: arn:aws:iam::837107980418:role/procore-lambda-execution-role-prod
- **Permissions**: S3 read/write access to procore-construction-data-prod-837107980418 bucket

### Dependencies & Layers
- **AWS Lambda Layer**: AWSSDKPandas-Python39:13 (52,346,443 bytes)
  - Provides pandas, numpy, and related data processing libraries
- **Built-in Libraries**: boto3, json, logging, datetime, io
- **Additional Dependencies**: openpyxl (for Excel file processing)

### Environment Configuration
- **Ephemeral Storage**: 512 MB
- **Tracing**: PassThrough mode
- **Logging**: CloudWatch Logs group `/aws/lambda/procore-unified-budgets-etl`

## 2. Input Files

### Primary Input Files
1. **budget_line_items.xlsx**
   - **Location**: s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/budget_line_items.xlsx
   - **Format**: Excel (.xlsx)
   - **Description**: Contains Procore budget line item records with detailed budget breakdowns
   - **Key Join Field**: project_id

2. **projects.xlsx**
   - **Location**: s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects.xlsx
   - **Format**: Excel (.xlsx)
   - **Description**: Contains Procore project master data with timeline information
   - **Key Join Field**: project_id

## 3. Output Files

### Primary Output File
1. **procore-unified-budget.csv**
   - **Location**: s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-budget.csv
   - **Format**: CSV
   - **Description**: Unified budget-project dataset with calculated timeline metrics

## 4. Processing Steps

### Step 1: Excel Data Loading
- **Custom Excel Reader**: Uses openpyxl with read_only=True and data_only=True for performance
- **Memory Optimization**: Processes data in streaming fashion to handle large Excel files
- **Error Handling**: Comprehensive exception handling for file corruption or access issues

### Step 2: ID Column Preservation
- **Critical ID Fields**: ['project_id', 'company_id', 'budget_line_item_id', 'prime_contract_id', 'parent_job_id', 'office_id']
- **String Conversion**: All ID columns converted to strings to preserve full numeric precision
- **Data Cleaning**: Handles None/NaN/null values by converting to empty strings

### Step 3: Column Conflict Resolution
- **Conflict Detection**: Identifies common columns between budget and project datasets
- **Special Column Handling**: 
  - `project_id`: Used as join key, appears once in output
  - `company_id`: Dropped from budget data, kept from projects only
- **Prefix Strategy**: Common columns get prefixed:
  - Budget columns: `budget_{column_name}`
  - Project columns: `project_{column_name}`

### Step 4: Data Type Standardization
- **Mixed Type Columns**: ['owner_type', 'project_number', 'address', 'city', 'state_name', 'zip', 'county', 'description']
- **String Conversion**: All mixed-type columns converted to strings to prevent join issues
- **Consistent Formatting**: Ensures data type consistency across both datasets

### Step 5: Left Join Operation
- **Join Type**: LEFT JOIN (budget_line_items LEFT JOIN projects)
- **Join Logic**: budget_line_items.project_id = projects.project_id
- **Preservation**: All budget line items retained, with project data added where matches exist
- **Duplicate Handling**: Removes any duplicate project_id columns created during merge

### Step 6: Calculated Field Generation
For each joined record, calculates 2 timeline and revision metrics:

#### A. budget_revision
- **Logic**: Compares budget_created_at with budget_updated_at dates
- **Calculation**: 1 if budget_created_at < budget_updated_at (budget was updated after creation), else 0
- **Date Handling**: Uses datetime comparison with pandas
- **Null Handling**: Returns NaN if either date is missing
- **Purpose**: Identifies budget line items that have been revised after initial creation

#### B. budget_perc_into_proj
- **Logic**: (budget_created_at - actual_start_date) / (projected_finish_date - actual_start_date)
- **Bounds**: -1.0 to 1.5 (clipped for outlier control)
- **Validation**: Requires all three dates present and positive project duration
- **Purpose**: Measures when in the project timeline the budget was created
- **Interpretation**: 
  - 0.0 = Budget created at project start
  - 0.5 = Budget created halfway through project
  - 1.0 = Budget created at project end
  - < 0 = Budget created before project start
  - > 1 = Budget created after projected finish

### Step 7: Column Ordering & Output Generation
- **Column Structure**: project_id + project_columns + budget_columns + calculated_columns
- **CSV Generation**: Uses pandas to_csv for efficient conversion
- **S3 Upload**: Uploads final unified dataset to designated output location

## 5. Column Mapping Details

### Input Columns - budget_line_items.xlsx
**Key Budget Fields**:
- project_id (join key)
- budget_line_item_id
- original_budget_amount
- budget_created_at → budget_created_at
- budget_updated_at → budget_updated_at
- [Additional budget fields with budget_ prefix]

### Input Columns - projects.xlsx
**Key Project Fields**:
- project_id (join key)
- name (project name)
- actual_start_date
- projected_finish_date
- created_at → project_created_at
- updated_at → project_updated_at
- company_id (retained)
- [Additional project fields with project_ prefix for common columns]

### Output Columns (Final Unified Dataset)
**Column Order**: project_id + project_columns + budget_columns + calculated_columns

1. **project_id** - Join key
2. **Project Columns** (prefixed with 'project_' for common columns)
3. **Budget Columns** (prefixed with 'budget_' for common columns, company_id excluded)
4. **Calculated Fields**:
   - budget_revision
   - budget_perc_into_proj

### Excluded Columns & Logic
- **company_id from budget data**: Dropped to avoid duplication (kept from projects only)
- **Empty/null values**: Converted to empty strings for ID columns
- **Time components**: Removed from dates for day-based comparisons

### ID Preservation Strategy
- **Critical Requirement**: All ID columns must maintain full numeric precision
- **String Conversion**: Prevents scientific notation and truncation issues
- **Validation**: Sample ID values logged for verification
- **Consistency**: Applied to both input datasets before joining

## 6. Business Logic & Financial Metrics

### Budget Revision Analysis
- **Purpose**: Track budget stability and change management
- **Metric**: Binary flag indicating if budget was modified after initial creation
- **Business Impact**: Frequent revisions may indicate scope creep or poor initial planning

### Project Timeline Integration
- **Purpose**: Understand budget creation timing relative to project lifecycle
- **Metric**: Percentage of project completion when budget was established
- **Business Impact**: Late budget creation may indicate planning issues or scope changes

### Data Quality Assurance
- **ID Integrity**: Ensures all identification fields maintain precision
- **Date Validation**: Validates logical date relationships
- **Amount Validation**: Checks for reasonable budget amounts and totals

## 7. Performance Optimization

### Memory Management
- **Large Dataset Handling**: 3008 MB memory allocation for processing large Excel files
- **Streaming Processing**: openpyxl read_only mode for memory efficiency
- **Garbage Collection**: Explicit workbook closing and data cleanup

### Processing Efficiency
- **Vectorized Operations**: Uses pandas/numpy for bulk calculations
- **Efficient Joins**: Single merge operation instead of iterative lookups
- **Batch Processing**: Handles all records in single pass

### Error Recovery
- **Graceful Degradation**: Missing date columns result in NaN calculated fields
- **Data Type Safety**: Defensive programming for mixed data types
- **Comprehensive Logging**: Detailed progress tracking for debugging

## 8. Monitoring & Quality Control

### Processing Metrics
- **Input Validation**: Record counts for budget line items and projects
- **Join Success**: Verification of successful merge operations
- **Calculation Success**: Count of records with valid calculated fields
- **Processing Time**: Execution duration monitoring

### Data Quality Metrics
- **ID Preservation**: Sample ID verification in output
- **Budget Totals**: Sum and average budget amounts for validation
- **Timeline Coverage**: Count of records with complete date information
- **Revision Rate**: Percentage of budgets with revisions

### Business Intelligence
- **Project Coverage**: Number of projects with budget data
- **Budget Distribution**: Statistical analysis of budget amounts
- **Timeline Analysis**: Distribution of budget creation timing
- **Data Completeness**: Percentage of records with all required fields
