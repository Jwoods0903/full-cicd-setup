# procore-unified-daily-logs-etl Lambda Function Documentation

## Lambda Configuration Details

**Function Name:** `procore-unified-daily-logs-etl`  
**Runtime:** Python 3.9  
**Architecture:** x86_64  
**Memory:** 1024 MB  
**Timeout:** 900 seconds (15 minutes)  
**Handler:** lambda_function.lambda_handler  

**Dependencies:**
- boto3 (AWS SDK)
- pandas (data manipulation)
- numpy (numerical operations)
- io.StringIO (in-memory string operations)

**External Layers:** None (uses built-in packages)

**IAM Role Requirements:**
- S3 read access to `procore-construction-data-prod-837107980418` bucket
- S3 write access to output location
- CloudWatch logs for function logging

**Environment Variables:** None explicitly set

---

## Input Files and Data Sources

**Primary Input Files:**
1. **Projects Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects.csv`
   - Master project reference data
   - Contains project timeline and metadata

2. **Daily Log Files (15 types):**
   - `accident_logs.csv` → mapped to 'accident_log'
   - `delay_logs.csv` → mapped to 'delay_log'  
   - `delivery_logs.csv` → mapped to 'delivery_log'
   - `dumpster_logs.csv` → mapped to 'dumpster_log'
   - `inspection_logs.csv` → mapped to 'inspection_log'
   - `manpower_logs.csv` → mapped to 'manpower_log'
   - `notes_logs.csv` → mapped to 'note_log'
   - `weather_logs.csv` → mapped to 'weather_log'
   - `call_logs.csv` → mapped to 'phone_call_log'
   - `productivity_logs.csv` → mapped to 'productivity_log'
   - `quantity_logs.csv` → mapped to 'quantity_log'
   - `safety_violation_logs.csv` → mapped to 'safety_violation_log'
   - `work_logs.csv` → mapped to 'scheduled_work_log'
   - `visitor_logs.csv` → mapped to 'visitor_log'
   - `waste_logs.csv` → mapped to 'waste_log'

**Required Columns in Daily Log Files:**
- `project_id` - Links to projects data
- `created_at` - When log entry was created
- `date` - Date of the logged activity

**File Location:** All input files located under `customers/Haugland Group LLC/` prefix

---

## Output Files and Locations

**Primary Output:**
- **File:** `s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-daily-logs.csv`
- **Format:** CSV with headers
- **Content:** Unified dataset combining projects with daily log entries

**Output Structure:**
- All original project columns
- Extended with daily log information:
  - `daily_log_created_at` - When log was created
  - `daily_log_type` - Type of daily log entry
  - `daily_log_days_until_created` - Calculated time metric
  - `daily_log_perc_into_proj` - Project timeline percentage

---

## Processing Steps and Business Logic

### Step 1: Load Projects Data
1. Read `projects.csv` from S3
2. Convert project date columns to UTC datetime:
   - `actual_start_date`
   - `projected_finish_date`
   - `estimated_start_date`
   - `estimated_completion_date`

### Step 2: Build Daily Logs Temporary Table
1. **Iterate through 15 daily log file types**
2. **For each file:**
   - Check if file exists in S3 (skip if missing)
   - Load CSV and validate required columns exist
   - Extract 4 core columns: `project_id`, `created_at`, `date`, `daily_log_type`
   - Rename `created_at` to `daily_log_created_at`
   - Add `daily_log_type` based on file mapping
   - Convert date columns to UTC datetime
   - Remove rows with null project_id or invalid dates
3. **Consolidate all valid daily log data** into single temporary dataset

### Step 3: Perform LEFT JOIN
1. **Join Operation:** LEFT JOIN projects with consolidated daily logs on `project_id`
2. **Result:** Each project row is duplicated for each daily log entry
3. **Fallback:** If no daily log data exists, output projects-only dataset with null daily log columns

### Step 4: Calculate Derived Fields
1. **daily_log_days_until_created** = `daily_log_created_at` - `date`
   - Measures days between log entry date and when it was created
   - Bounds: 0-30 days (clipped)
2. **daily_log_perc_into_proj** = project timeline percentage
   - Formula: (`daily_log_created_at` - `actual_start_date`) / (`projected_finish_date` - `actual_start_date`)
   - Bounds: -0.5 to 1.5 (clipped)

### Step 5: Save Final Dataset
1. Remove temporary `date` column
2. Convert to CSV format
3. Upload to S3 output location

---

## Calculated Fields and Business Logic

### daily_log_days_until_created
**Purpose:** Measures lag time between when an activity occurred and when it was logged
**Calculation:** `daily_log_created_at` - `date` (in days)
**Business Rules:**
- Only calculated when both dates are valid
- Bounded between 0-30 days using `np.clip()`
- Negative values clamped to 0 (immediate logging)
- Values >30 days clamped to 30 (maximum tracked lag)

### daily_log_perc_into_proj  
**Purpose:** Shows what percentage through the project timeline the daily log was created
**Calculation:** `(daily_log_created_at - actual_start_date) / (projected_finish_date - actual_start_date)`
**Business Rules:**
- Only calculated when all three dates are valid and project duration > 0
- Bounded between -0.5 to 1.5 using `np.clip()`
- Values <-0.5 indicate logs created well before project start
- Values >1.5 indicate logs created well after project completion
- Used for project timeline analysis and progress tracking

---

## Column Mapping and Data Transformations

### Projects Data (Preserved)
- All original project columns maintained
- Date columns converted to UTC datetime format
- No column exclusions or modifications

### Daily Logs Data (Standardized)
**Source Mapping:**
- `created_at` → `daily_log_created_at`
- `date` → `date` (temporary, removed after calculations)
- `project_id` → `project_id` (join key)
- File name → `daily_log_type` (categorical mapping)

**Log Type Mapping:**
- accident_logs.csv → 'accident_log'
- delay_logs.csv → 'delay_log'
- delivery_logs.csv → 'delivery_log'
- dumpster_logs.csv → 'dumpster_log'
- inspection_logs.csv → 'inspection_log'
- manpower_logs.csv → 'manpower_log'
- notes_logs.csv → 'note_log'
- weather_logs.csv → 'weather_log'
- call_logs.csv → 'phone_call_log'
- productivity_logs.csv → 'productivity_log'
- quantity_logs.csv → 'quantity_log'
- safety_violation_logs.csv → 'safety_violation_log'
- work_logs.csv → 'scheduled_work_log'
- visitor_logs.csv → 'visitor_log'
- waste_logs.csv → 'waste_log'

### Added Columns
- `daily_log_created_at` - Datetime when log entry was created
- `daily_log_type` - Categorical type of daily log entry
- `daily_log_days_until_created` - Calculated lag metric (0-30 days)
- `daily_log_perc_into_proj` - Project timeline percentage (-0.5 to 1.5)

---

## Error Handling and Resilience

### File-Level Error Handling
1. **Missing Files:** Skip gracefully with logged warning if daily log file doesn't exist
2. **Empty Files:** Skip files with zero rows, continue processing others
3. **Missing Columns:** Skip files lacking required columns (`project_id`, `created_at`, `date`)
4. **Invalid Data:** Remove rows with null project_id or unparseable dates

### Data Quality Safeguards
1. **Date Validation:** Convert dates with `errors='coerce'`, remove rows with invalid dates
2. **Null Handling:** Dropna on critical columns before processing
3. **Bounds Checking:** Clip calculated fields to valid business ranges
4. **Division by Zero:** Check denominator > 0 before calculating percentages

### Graceful Degradation
1. **No Daily Log Data:** If all log files fail/missing, output projects-only dataset
2. **Partial File Failure:** Continue processing with available files, skip failed ones
3. **Calculation Failures:** Leave calculated fields as null if required data missing

### Error Reporting
1. **Detailed Logging:** Print statements track each processing step and file status
2. **Exception Handling:** Top-level try-catch returns HTTP 500 with error details
3. **Success Metrics:** Final output includes row counts, processed file counts, and data distribution

### Function Response Codes
- **200 Success:** Returns processed row/column counts and S3 output location
- **500 Error:** Returns detailed error message for debugging

**Memory Management:** 1024MB handles typical dataset sizes; processes files sequentially to minimize memory usage
