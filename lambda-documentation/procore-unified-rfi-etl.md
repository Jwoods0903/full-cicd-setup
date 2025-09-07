# procore-unified-rfi-etl Lambda Function Documentation

## Lambda Configuration Details

**Function Name:** `procore-unified-rfi-etl`  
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
- logging (function logging)
- datetime (date/time processing)
- io.StringIO, io.BytesIO (in-memory file operations)

**External Layers:** openpyxl (for Excel processing, included in deployment package - 833KB)

**IAM Role Requirements:**
- S3 read access to `procore-construction-data-prod-837107980418` bucket
- S3 write access to output location
- CloudWatch logs for function logging

**Environment Variables:** None explicitly set

---

## Input Files and Data Sources

**Primary Input Files:**
1. **RFIs Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/rfis.csv`
   - CSV format containing Request for Information records
   - Left table in LEFT JOIN operation

2. **Projects Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects.xlsx`
   - Excel format containing project reference data
   - Right table in LEFT JOIN operation

**Required Join Column:**
- `project_id` - Present in both files, used as join key with flexible type matching

**File Location:** Customer-specific files under `customers/Haugland Group LLC/` prefix

---

## Output Files and Locations

**Primary Output:**
- **File:** `s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-rfi.csv`
- **Format:** CSV with headers
- **Content:** Unified dataset combining RFIs with project data and comprehensive calculated metrics

**Output Structure:**
- `project_id` column first
- Project columns (with conflicting columns prefixed `project_`)
- RFI columns (with conflicting columns prefixed `rfi_`)
- 9 calculated performance and risk assessment fields

---

## Processing Steps and Business Logic

### Step 1: Load Source Data
1. **Read rfis.csv** from S3 using CSV DictReader
2. **Read projects.xlsx** from S3 using openpyxl with data_only mode
3. **Validate required columns** (`project_id`) exist in both files
4. **Parse and clean data** with null-to-empty-string conversion

### Step 2: Column Conflict Resolution
1. **Identify common columns** between RFIs and projects datasets
2. **Exclude special columns** (`project_id`, `company_id`) from conflict handling
3. **Apply systematic prefixing:**
   - Projects: `project_` prefix for conflicting columns
   - RFIs: `rfi_` prefix for conflicting columns

### Step 3: Create Flexible Project Lookup
1. **Build dual-type project lookup** supporting both string and integer project_ids
2. **Store projects** indexed by both string and numeric representations
3. **Handle type inconsistencies** between CSV and Excel data sources
4. **Log sample project_ids** for debugging and verification

### Step 4: Perform LEFT JOIN with Enhanced Matching
1. **Start with RFIs** as base dataset (LEFT JOIN)
2. **For each RFI:**
   - Attempt flexible project_id matching (string and numeric)
   - Apply column prefixing for conflicts
   - Add project data when match found
   - Add empty project fields when no match
3. **Track join statistics** with detailed logging

### Step 5: Calculate Comprehensive RFI Metrics
1. **Calculate 9 RFI-specific fields** including risk, quality, and timeline metrics
2. **Parse dates** with multiple format support for reliable calculations
3. **Apply business rules** including bounds checking and special handling
4. **Track calculation statistics** for reporting and quality assurance

### Step 6: Format and Export Data
1. **Organize column order:** Project → RFI → Calculated fields
2. **Format datetime columns** to YYYY-MM-DD consistency
3. **Generate CSV output** with proper field ordering
4. **Upload to S3** with comprehensive metrics logging

---

## Calculated Fields and Business Logic

### Core RFI Performance Metrics

#### rfi_lead_time
**Purpose:** Measures planning time available for RFI response
**Calculation:** `(due_date - created_at)` in days
**Business Rules:**
- Range: 0-30 days (bounded with min/max)
- Empty string if either date missing
- Minimum 0 days (no negative lead times)

#### rfi_days_to_close
**Purpose:** Tracks actual time taken to close RFI
**Calculation:** `(closed_at - created_at)` in days
**Business Rules:**
- Range: 0-30 days (bounded with min/max)
- Uses `closed_at` field (not `time_resolved`)
- Empty string if either date missing

#### rfi_closed_on_time
**Purpose:** Binary performance indicator for timely closure
**Calculation:** `1 if due_date >= closed_at else 0`
**Business Rules:**
- 1 = RFI closed on or before due date
- 0 = RFI closed after due date
- Uses `closed_at` field for determination
- Empty string if either date missing

#### rfi_documentation_quality_score
**Purpose:** Measures completeness of RFI documentation
**Calculation:** Count of completed fields / 6 total fields
**Checked Fields:**
- `due_date`
- `assignee`
- `subject`
- `priority`
- `status`
- `location_id`
**Business Rules:**
- Range: 0.0 to 1.0 (perfect documentation)
- Each completed field adds 1/6 to score (≈0.167 per field)
- Rounded to 3 decimal places

#### rfi_id_risky
**Purpose:** Human-readable identifier for risk tracking
**Calculation:** `rfi_header_id + " - " + subject`
**Business Rules:**
- Concatenated string format for identification
- Uses `rfi_header_id` field (not `source_rfi_header_id`)
- Uses RFI subject as description component
- Handles missing values as empty strings

#### rfi_risk_score
**Purpose:** Age-based risk assessment for unresolved RFIs
**Calculation:** Based on resolution status and days since creation
**Business Rules:**
- Resolved RFIs (`time_resolved` exists): 0 points (no risk)
- Unresolved RFIs by age:
  - < 7 days: 14 points
  - 7-14 days: 28 points
  - 15-21 days: 42 points
  - 22-28 days: 56 points
  - > 28 days: 70 points (highest risk)

### Advanced Project Timeline Metrics

#### rfi_perc_into_proj
**Purpose:** Shows project timeline context when RFI was created
**Calculation:** `(created_at - actual_start_date) / (projected_finish_date - actual_start_date)`
**Business Rules:**
- Bounded between -0.5 and 1.0 using clipping
- -0.5 = Created well before project start
- 0.0 = Created at project start
- 1.0 = Created at project completion
- Empty string if required project dates missing
- Rounded to 4 decimal places

#### rfi_resolved_on_time
**Purpose:** Strict timing performance indicator
**Calculation:** `1 if time_resolved < due_date else 0`
**Business Rules:**
- Stricter than `rfi_closed_on_time` (< vs >=)
- 1 = Resolved before due date
- 0 = Resolved on or after due date
- Empty string if either date missing

#### rfi_time_to_resolution
**Purpose:** Measures resolution performance relative to due date
**Calculation:** `(time_resolved - due_date)` in days (can be negative or positive)
**Business Rules:**
- Negative values indicate early resolution
- Positive values indicate late resolution  
- 0 indicates exact on-time resolution
- Empty string if either date missing

---

## Column Mapping and Data Transformations

### Flexible Data Type Handling

#### Dual-Type Project Lookup
**Problem:** Project IDs may be stored as strings in CSV or numbers in Excel
**Solution:** Create lookup dictionary with both string and numeric keys
**Implementation:**
- Store projects indexed by `str(project_id)`
- Also store projects indexed by `int(project_id)` when possible
- Attempt both lookups during join operation

#### Date Format Standardization
**Supported Input Formats:**
- `YYYY-MM-DD HH:MM:SS.fff` (microseconds)
- `YYYY-MM-DD HH:MM:SS` (standard datetime)
- `YYYY-MM-DD` (date only)
- `YYYY-MM-DDTHH:MM:SS` (ISO format)
- `MM/DD/YYYY` and `MM/DD/YY` (US formats)

**Special Handling:**
- Extract first 10 characters from datetime strings for date portion
- Graceful fallback for unparseable dates
- Consistent datetime object creation for calculations

### Column Organization Strategy
**Output Column Order:**
1. **Join Key:** `project_id` (from RFIs, maintains type consistency)
2. **Project Columns:** All project fields except `company_id`, with conflict prefixing
3. **RFI Columns:** All RFI fields except `company_id`, with conflict prefixing
4. **Calculated Fields:** 9 comprehensive performance and risk metrics

### Special Column Handling
**Company ID Resolution:**
- **Issue:** Both datasets contain `company_id`
- **Solution:** Keep `company_id` from projects, drop from RFIs
- **Rationale:** Project-level company identification is more reliable

---

## Error Handling and Resilience

### Advanced Data Quality Management
1. **Flexible Type Matching:** Dual-type project lookup handles CSV/Excel inconsistencies
2. **Robust Date Parsing:** Multiple format support with graceful error handling
3. **Null Value Normalization:** Consistent empty string conversion throughout
4. **Bounds Checking:** Min/max limits prevent invalid calculated values

### Join Operation Robustness
1. **LEFT JOIN Guarantee:** All RFI records preserved regardless of project match
2. **Type-Agnostic Matching:** Handles string/numeric project_id inconsistencies
3. **Missing Project Handling:** Empty project fields maintain dataset structure
4. **Comprehensive Logging:** Detailed join success/failure tracking

### Calculation Safeguards
1. **Date Validation:** Comprehensive error handling for date arithmetic
2. **Division by Zero Protection:** Explicit checks before percentage calculations
3. **Empty Value Handling:** Proper handling of missing dates in calculations
4. **Range Enforcement:** Automatic clipping for bounded fields

### File Processing Reliability
1. **S3 Error Management:** Exception handling for missing or inaccessible files
2. **CSV/Excel Robustness:** Format-specific readers with error recovery
3. **Memory Efficiency:** 3008MB allocation with optimized Excel processing
4. **Data Consistency:** Uniform data type conversion throughout pipeline

### Performance Monitoring
1. **Statistics Tracking:** Real-time calculation of averages and rates
2. **Join Rate Monitoring:** Percentage-based success measurement
3. **Quality Metrics:** Documentation score and risk assessment tracking
4. **Processing Validation:** Input vs output record reconciliation

### Function Response Details
- **200 Success:** Comprehensive metrics including join rates, quality scores, and performance statistics
- **500 Error:** Detailed error logging with specific failure context
- **Performance Data:** Lead times, closure rates, risk scores, and documentation quality metrics

**Business Impact:** Enables comprehensive RFI-project analysis with sophisticated data quality handling, providing reliable performance tracking and risk assessment for construction project communication management despite data type and format inconsistencies.
