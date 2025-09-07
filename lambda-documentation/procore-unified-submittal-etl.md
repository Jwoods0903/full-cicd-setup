# procore-unified-submittal-etl Lambda Function Documentation

## Lambda Configuration Details

**Function Name:** `procore-unified-submittal-etl`  
**Runtime:** Python 3.9  
**Architecture:** x86_64  
**Memory:** 3008 MB  
**Timeout:** 900 seconds (15 minutes)  
**Handler:** lambda_function.lambda_handler  

**Dependencies:**
- boto3 (AWS SDK)
- openpyxl (Excel file processing)
- json (JSON handling)
- csv (CSV file operations)
- datetime (date/time processing)
- logging (function logging)
- io.BytesIO, io.StringIO (in-memory file operations)

**External Layers:** openpyxl (for Excel processing, included in deployment package - 829KB)

**IAM Role Requirements:**
- S3 read access to `procore-construction-data-prod-837107980418` bucket
- S3 write access to output location
- CloudWatch logs for function logging

**Environment Variables:** None explicitly set

---

## Input Files and Data Sources

**Primary Input Files:**
1. **Submittals Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/submittals.csv`
   - CSV format containing submittal records
   - Left table in join operation

2. **Projects Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects.xlsx`
   - Excel format containing project reference data
   - Right table in join operation

**Required Columns in Submittals File:**
- `project_id` - Join key to projects data
- `issue_date` - When submittal was created (datetime string)
- `due_date` - When submittal is due (datetime string)
- `updated_at` - When submittal was last updated/closed (datetime string)
- `source_submittal_log_id` - Submittal identifier
- `title` - Submittal title/description
- `status_name` - Current status (used for risk scoring)
- `description` - Submittal description
- `received_from_id` - Who submittal was received from
- `responsible_contractor_id` - Responsible contractor
- `received_date` - Date submittal was received

**File Location:** Customer-specific files under `customers/Haugland Group LLC/` prefix

---

## Output Files and Locations

**Primary Output:**
- **File:** `s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-submittal.csv`
- **Format:** CSV with headers
- **Content:** Unified dataset combining submittals with project data and calculated risk metrics

**Output Structure:**
- Project columns (prefixed with `project_`)
- All original submittal columns
- 10 calculated risk and performance fields

---

## Processing Steps and Business Logic

### Step 1: Load Source Data
1. **Read submittals.csv** from S3 using CSV reader
2. **Read projects.xlsx** from S3 using openpyxl
3. **Validate required columns** exist in both files
4. **Create projects lookup dictionary** indexed by `project_id`

### Step 2: Perform LEFT JOIN
1. **Join Operation:** LEFT JOIN submittals with projects on `project_id`
2. **Add project data** with `project_` prefix to avoid column conflicts
3. **Handle missing project data** by adding empty project fields for consistency

### Step 3: Calculate Original Submittal Fields (5 fields)
**Calculated during join process:**
1. `submittal_lead_time` - Days between issue_date and due_date
2. `submittal_days_to_close` - Days between issue_date and updated_at
3. `submittal_closed_on_time` - Binary flag (1/0) if closed by due date
4. `submittal_id_risky` - Concatenated ID: "source_submittal_log_id - title"
5. `submittal_risk_score` - Age-based risk scoring (0-40 points)

### Step 4: Calculate Additional Performance Fields (5 fields)
**Calculated after project data is joined:**
1. `submittals_documentation_quality_score` - Completeness score (0-1.0)
2. `submittals_lead_time` - Lead time with null handling
3. `submittals_perc_into_proj` - Project timeline percentage (-0.5 to 1.0)
4. `submittals_resolved_on_time` - Binary resolution timing flag
5. `submittals_time_to_resolution` - Total resolution time in days

### Step 5: Format and Save Output
1. **Format datetime columns** to YYYY-MM-DD HH:MM:SS format
2. **Order columns:** Project columns first, then submittal columns, then calculated fields
3. **Convert to CSV** format and upload to S3 output location

---

## Calculated Fields and Business Logic

### Basic Submittal Fields (6 fields)

#### A. submittal_lead_time
- **Logic**: (due_date - created_at).days
- **Bounds**: Minimum 0 days
- **Null Handling**: Returns 0 if due_date or created_at is missing

#### B. submittal_days_to_close
- **Logic**: (closed_at - created_at).days
- **Bounds**: Minimum 0 days
- **Null Handling**: Returns 0 if closed_at or created_at is missing

#### C. submittal_closed_on_time
- **Logic**: 1 if closed_at <= due_date, else 0
- **Data Type**: Binary (0 or 1)
- **Null Handling**: Returns 0 if closed_at or due_date is missing

#### D. submittal_documentation_quality_score
- **Logic**: Count of non-empty quality fields / 6 total fields
- **Quality Fields**: ['title', 'specification_section', 'submittal_manager', 'status', 'description', 'assignee']
- **Range**: 0.0 to 1.0 (rounded to 3 decimal places)
- **Null Handling**: Treats null, empty string, 'nan', 'None' as missing

#### E. submittal_id_risky
- **Logic**: "{submittal_log_id} - {title}"
- **Format**: String concatenation with " - " separator
- **Source Fields**: submittal_log_id + title

#### F. submittal_risk_score
- **Logic**: Risk scoring based on status and age
- **Closed Status**: Risk score = 0
- **Open Status Risk Scale**:
  - < 7 days: Risk score = 8
  - 7-14 days: Risk score = 16
  - 15-21 days: Risk score = 24
  - 22-28 days: Risk score = 32
  - > 28 days: Risk score = 40

### Advanced Submittal Fields (5 additional fields - calculated after project join)

#### G. submittals_documentation_quality_score
- **Logic**: Count of non-empty advanced quality fields / 6 total fields
- **Advanced Quality Fields**: ['description', 'final_due_date', 'received_from', 'responsible_contractor', 'ball_in_court', 'closed_at']
- **Range**: 0.0 to 1.0 (rounded to 3 decimal places)
- **Null Handling**: Treats null, empty string, 'nan', 'None', 'null' as missing

#### H. submittals_lead_time
- **Logic**: (final_due_date - created_at).days
- **Error Handling**: Returns empty string if calculation fails
- **Null Handling**: Returns empty string if final_due_date or created_at is missing

#### I. submittals_perc_into_proj
- **Logic**: (created_at - project_actual_start_date) / (project_projected_finish_date - project_actual_start_date)
- **Range**: Decimal percentage (rounded to 4 decimal places)
- **Error Handling**: Returns empty string if calculation fails or denominator is 0
- **Null Handling**: Returns empty string if any required project dates are missing

#### J. submittals_resolved_on_time
- **Logic**: 1 if closed_at < final_due_date, else 0
- **Data Type**: Binary (0 or 1)
- **Null Handling**: Returns empty string if closed_at or final_due_date is missing

#### K. submittals_time_to_resolution
- **Logic**: (closed_at - created_at).days
- **Error Handling**: Returns empty string if calculation fails
- **Null Handling**: Returns empty string if closed_at or created_at is missing
**Business Rules:**
- 1 = Closed on or before due date
- 0 = Closed after due date or still open

#### submittal_id_risky
**Purpose:** Human-readable identifier combining ID and title
**Calculation:** `source_submittal_log_id + " - " + title`
**Business Rules:**
- Concatenated string for risk tracking and reporting
- Handles missing values as empty strings

#### submittal_risk_score
**Purpose:** Age-based risk scoring for open submittals
**Calculation:** Based on days since creation and status
**Business Rules:**
- Closed submittals: 0 points (no risk)
- Open submittals by age:
  - < 7 days: 8 points
  - 7-14 days: 16 points
  - 15-21 days: 24 points
  - 22-28 days: 32 points
  - > 28 days: 40 points (highest risk)

### Advanced Performance Fields

#### submittals_documentation_quality_score
**Purpose:** Measures completeness of submittal documentation
**Calculation:** Count of completed fields / 6 total fields
**Checked Fields:** `description`, `due_date`, `received_from_id`, `responsible_contractor_id`, `received_date`, `updated_at`
**Business Rules:**
- Range: 0.0 to 1.0 (perfect documentation)
- Each completed field adds 1/6 to score
- Rounded to 3 decimal places

#### submittals_lead_time (Enhanced)
**Purpose:** Lead time with improved null handling
**Calculation:** `(due_date - issue_date)` in days
**Business Rules:**
- Returns empty string if calculation < 0 (invalid data)
- Returns empty string if required dates missing
- More robust than original submittal_lead_time

#### submittals_perc_into_proj
**Purpose:** Shows project timeline context when submittal was created
**Calculation:** `(issue_date - project_actual_start_date) / (project_projected_finish_date - project_actual_start_date)`
**Business Rules:**
- Bounded between -0.5 and 1.0 using min/max clipping
- -0.5 = Created well before project start
- 0.0 = Created at project start
- 1.0 = Created at project completion
- Empty string if required project dates missing

#### submittals_resolved_on_time
**Purpose:** Binary indicator for timely resolution
**Calculation:** `1 if updated_at < due_date else 0`
**Business Rules:**
- Stricter than `submittal_closed_on_time` (< vs <=)
- Empty string if either date missing

#### submittals_time_to_resolution
**Purpose:** Total processing time measurement
**Calculation:** `(updated_at - issue_date)` in days
**Business Rules:**
- Uses `updated_at` as resolution date
- Empty string if either date missing
- Can be negative if dates are inconsistent

---

## Column Mapping and Data Transformations

### Date Column Processing
**Supported Formats:**
- YYYY-MM-DD (ISO date)
- YYYY-MM-DD HH:MM:SS (datetime)
- YYYY-MM-DD HH:MM:SS.fff (with microseconds)
- YYYY-MM-DDTHH:MM:SS (ISO datetime)
- MM/DD/YYYY and MM/DD/YY (US formats)

**Datetime Columns Auto-Detected:**
- Columns containing: `_at`, `_date`, `created`, `updated`, `due`, `start`, `end`, `finish`
- Standardized to YYYY-MM-DD HH:MM:SS format in output

### Project Data Integration
**Column Prefixing:**
- All project columns prefixed with `project_` except `project_id`
- Prevents column name conflicts with submittal data
- Maintains referential integrity for joins

### Data Type Conversions
- **CSV Input:** String-based parsing with None→empty string conversion
- **Excel Input:** Cell value extraction with openpyxl, None→empty string conversion
- **Datetime Fields:** Flexible parsing with multiple format support
- **Numeric Calculations:** Integer days for time differences, float for percentages

---

## Error Handling and Resilience

### File Processing Safeguards
1. **Missing Files:** Explicit error handling with detailed logging
2. **File Format Issues:** Separate CSV/Excel readers with format-specific error handling
3. **Column Validation:** Pre-check for required columns before processing
4. **Empty Files:** Graceful handling of files with no data rows

### Date Processing Resilience
1. **Multiple Format Support:** Handles various datetime string formats
2. **Parse Error Recovery:** Returns None for unparseable dates, continues processing
3. **Missing Date Handling:** Calculations return appropriate defaults (0, empty string)
4. **Timezone Handling:** Extracts date portion from datetime strings for consistency

### Join Operation Safeguards
1. **Missing Project Data:** LEFT JOIN ensures all submittal records preserved
2. **Key Normalization:** String conversion and trimming for consistent matching
3. **Duplicate Handling:** Dictionary lookup handles multiple projects with same ID
4. **Data Consistency:** Empty project fields added when join fails

### Calculation Error Handling
1. **Division by Zero:** Explicit checks before percentage calculations
2. **Invalid Date Math:** Try-catch blocks around date arithmetic
3. **Null Propagation:** Proper handling of missing values in calculations
4. **Bounds Checking:** Min/max clipping for percentage fields

### Memory and Performance Management
1. **Large File Support:** 3008MB memory allocation for Excel processing
2. **Streaming Processing:** Row-by-row processing minimizes memory footprint
3. **Efficient Lookups:** Dictionary-based project lookup for O(1) joins
4. **CSV Buffering:** StringIO for efficient in-memory CSV generation

### Function Response Handling
- **200 Success:** Detailed metrics including join rates, averages, and processing counts
- **500 Error:** Comprehensive error logging with specific failure details
- **Summary Statistics:** Average calculations for quality scores, lead times, and risk metrics

**Processing Efficiency:** Handles typical submittal datasets efficiently with optimized join operations and minimal memory overhead despite openpyxl dependency
