# Lambda Function Documentation: procore-unified-prime-contract-invoices-and-payments-etl

## 1. Configuration Details

### Basic Configuration
- **Function Name**: procore-unified-prime-contract-invoices-and-payments-etl
- **Runtime**: Python 3.9
- **Handler**: lambda_function.lambda_handler
- **Memory**: 1024 MB
- **Timeout**: 900 seconds (15 minutes)
- **Architecture**: x86_64
- **Package Type**: Zip
- **Code Size**: 3382 bytes

### IAM Role & Permissions
- **Execution Role**: arn:aws:iam::837107980418:role/procore-lambda-execution-role-prod
- **Permissions**: S3 read/write access to procore-construction-data-prod-837107980418 bucket

### Dependencies & Layers
- **Built-in Libraries**: boto3, csv, json, datetime, io, collections
- **No External Layers**: Uses only standard Python libraries

### Environment Configuration
- **Environment Variables**:
  - ENVIRONMENT: "production"
- **Ephemeral Storage**: 512 MB
- **Tracing**: PassThrough mode
- **Logging**: CloudWatch Logs group `/aws/lambda/procore-unified-prime-contract-invoices-and-payments-etl`

## 2. Input Files

### Primary Input Files
1. **pay_applications.csv**
   - **Location**: s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/pay_applications.csv
   - **Format**: CSV
   - **Description**: Contains Procore pay application/invoice records (G702 forms)
   - **Key Join Field**: invoice_number

2. **prime_contract_payments_receiveds.csv**
   - **Location**: s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/prime_contract_payments_receiveds.csv
   - **Format**: CSV
   - **Description**: Contains payment receipt records
   - **Key Join Field**: invoice_number

## 3. Output Files

### Primary Output File
1. **procore-unified-prime-contract-invoices-and-payments.csv**
   - **Location**: s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-prime-contract-invoices-and-payments.csv
   - **Format**: CSV
   - **Description**: Unified invoice-payment dataset with financial risk metrics

## 4. Processing Steps

### Step 1: Data Loading
- Read pay_applications.csv from S3 using CSV DictReader
- Read prime_contract_payments_receiveds.csv from S3 using CSV DictReader
- Convert both datasets to list of dictionaries

### Step 2: Data Validation
- Verify both datasets contain records
- Log record counts for each input file

### Step 3: Payment Lookup Creation
- **Strategy**: Create dictionary lookup for efficient joining
- **Key**: invoice_number from payments data
- **Value**: Payment data with renamed columns:
  - amount → payment_amount
  - date → payment_date

### Step 4: Left Join Operation
- **Join Type**: LEFT JOIN (pay_applications LEFT JOIN payments)
- **Join Logic**: pay_applications.invoice_number = payments.invoice_number
- **Result**: All pay applications retained, with payment data added where matches exist

### Step 5: Financial Risk Calculations
For each joined record, calculates 8 financial risk metrics:

#### A. PC_time_to_pay_capped
- **Logic**: 
  - If payment_date exists: payment_date - billing_date
  - If no payment_date: today - billing_date
- **Bounds**: 0-180 days (min=0, max=180)
- **Purpose**: Days to pay invoice, capped for outlier control

#### B. PC_pmt_to_invoice_ratio_capped
- **Logic**: g702_less_previous / (g702_original_sum - g702_balance_to_finish)
- **Bounds**: 0.0-1.0 (only valid ratios kept)
- **Error Handling**: Returns empty string for invalid denominators or out-of-range ratios
- **Purpose**: Payment efficiency ratio

#### C. PC_late_pay
- **Logic**: 
  - 1 if (payment_date - billing_date) > 60 days
  - 1 if no payment_date AND (today - billing_date) > 60 days
  - 0 otherwise
- **Data Type**: Binary (0 or 1)
- **Purpose**: Late payment flag

#### D. PC_pay_date_error
- **Logic**: 1 if payment_date - billing_date < 0 OR > 180 days, else 0
- **Purpose**: Data quality flag for impossible payment dates

#### E. PC_underpayment
- **Logic**: 1 if payment_date exists AND payment_amount ≠ g702_current_payment_due, else 0
- **Purpose**: Payment amount discrepancy flag

#### F. PC_pmt_amt_err
- **Logic**: Formula validation: g702_less_previous = g702_original_sum - g702_current_payment_due - g702_balance_to_finish
- **Result**: 0 if formula balances, 1 if error detected
- **Purpose**: G702 form mathematical consistency check

#### G. PC_Unpaid_Invoice_ID_risky
- **Logic**: "{invoice_number} - {g702_current_payment_due} - {billing_date}"
- **Format**: String concatenation with " - " separators
- **Purpose**: Unique identifier for risky unpaid invoices

#### H. PC_Unpaid_Invoice_risk_score
- **Logic**: Age-based risk scoring for unpaid invoices
- **Paid Invoices**: Risk score = 0
- **Unpaid Invoice Age Scale**:
  - < 30 days: Risk score = 0
  - 30-44 days: Risk score = 20
  - 45-59 days: Risk score = 40
  - 60-74 days: Risk score = 60
  - 75-89 days: Risk score = 80
  - ≥ 90 days: Risk score = 100

### Step 6: Date Handling & Type Safety
- **Date Parsing**: Handles multiple formats with fallback logic
- **Supported Formats**: 'YYYY-MM-DD HH:MM:SS' and 'YYYY-MM-DD'
- **Float Conversion**: Safe conversion with null handling for financial fields
- **Error Handling**: Graceful degradation for unparseable dates/amounts

### Step 7: Output Generation & Statistics
- Creates unified CSV with all original columns plus 8 calculated risk metrics
- Generates comprehensive join statistics and processing metrics
- Uploads to S3 output location

## 5. Column Mapping Details

### Input Columns - pay_applications.csv
**Key Financial Fields**:
- invoice_number (join key)
- billing_date
- g702_less_previous_certificates_for_payment
- g702_original_contract_sum
- g702_balance_to_finish_including_retainage
- g702_current_payment_due
- [Additional G702 form fields]

### Input Columns - prime_contract_payments_receiveds.csv
**Payment Fields**:
- invoice_number (join key)
- amount → payment_amount (renamed)
- date → payment_date (renamed)

### Output Columns (Final Unified Dataset)
**Column Structure**: All pay_application_columns + renamed_payment_columns + calculated_risk_columns

**Original Pay Application Columns**: Preserved as-is
**Payment Columns** (renamed):
- payment_amount (from amount)
- payment_date (from date)

**New Calculated Risk Columns**:
1. PC_time_to_pay_capped
2. PC_pmt_to_invoice_ratio_capped
3. PC_late_pay
4. PC_underpayment
5. PC_pay_date_error
6. PC_pmt_amt_err
7. PC_Unpaid_Invoice_ID_risky
8. PC_Unpaid_Invoice_risk_score

### Data Quality & Validation Rules
- **Date Validation**: Payment dates must be after billing dates (within 180 days)
- **Amount Validation**: Payment amounts compared against expected G702 values
- **Formula Validation**: G702 mathematical relationships verified
- **Null Handling**: Empty strings used for missing calculated values
- **Type Safety**: Defensive programming with try/catch for all conversions

## 6. Business Logic & Risk Assessment

### Financial Risk Categories
1. **Timing Risk**: Late payments and extended payment cycles
2. **Amount Risk**: Underpayments and payment discrepancies  
3. **Data Quality Risk**: Inconsistent G702 forms and date errors
4. **Age Risk**: Unpaid invoice aging for cash flow impact

### Key Performance Indicators
- **Match Rate**: Percentage of pay applications with corresponding payments
- **Average Risk Score**: Overall portfolio risk assessment
- **Late Payment Rate**: Percentage of payments exceeding 60-day terms
- **Data Quality Score**: Percentage of records with validation errors

### Error Handling Strategy
- **Graceful Degradation**: Invalid data results in empty calculated fields rather than failures
- **Comprehensive Logging**: Detailed statistics for monitoring and debugging
- **Defensive Programming**: Safe type conversions and null checks throughout

## 7. Performance & Monitoring

### Processing Metrics
- **Input Records**: Count of pay applications and payments processed
- **Join Performance**: Match rate and unmatched record tracking
- **Calculation Success**: Count of successful risk metric calculations
- **Processing Time**: Total execution duration

### Data Quality Metrics
- **Join Success Rate**: Percentage of invoices with payment matches
- **Validation Error Rates**: Percentage of records with data quality issues
- **Risk Score Distribution**: Statistical analysis of calculated risk metrics

### Logging & Observability
- Step-by-step processing logs
- Join statistics and match rates
- Risk calculation summaries
- Performance timing metrics
- Error details for troubleshooting
