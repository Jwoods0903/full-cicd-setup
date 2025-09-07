# procore-unified-punch-item-etl Lambda Function Documentation

## Lambda Configuration Details

**Function Name:** `procore-unified-punch-item-etl`  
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

**External Layers:** openpyxl (for Excel processing, included in deployment package - 836KB)

**IAM Role Requirements:**
- S3 read access to `procore-construction-data-prod-837107980418` bucket
- S3 write access to output location
- CloudWatch logs for function logging

**Environment Variables:** None explicitly set

---

## Input Files and Data Sources

**Primary Input Files:**
1. **Punch Items Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/punch_items.csv`
   - CSV format containing punch list item records
   - Left table in LEFT JOIN operation

2. **Projects Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects.xlsx`
   - Excel format containing project reference data
   - Right table in LEFT JOIN operation

**Required Join Column:**
- `project_id` - Present in both files, used as join key with dual-type matching

**File Location:** Customer-specific files under `customers/Haugland Group LLC/` prefix

---

## Output Files and Locations

**Primary Output:**
- **File:** `s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-punch-item.csv`
- **Format:** CSV with headers
- **Content:** Unified dataset combining punch items with project data and calculated performance metrics

**Output Structure:**
- `project_id` column first
- Project columns (with conflicting columns prefixed `project_`)
- Punch item columns (with conflicting columns prefixed `punch_item_`)
- 6 calculated performance and risk assessment fields

---

## Processing Steps and Business Logic

### Step 1: Load Source Data
1. **Read punch_items.csv** from S3 using CSV DictReader
2. **Read projects.xlsx** from S3 using openpyxl with read-only optimization
3. **Validate required columns** (`project_id`) exist in both files
4. **Parse and clean data** with proper null handling

### Step 2: Column Conflict Resolution
1. **Identify common columns** between punch items and projects datasets
2. **Exclude special columns** (`project_id`, `company_id`) from conflict handling
3. **Apply systematic prefixing:**
   - Projects: `project_` prefix for conflicting columns
   - Punch Items: `punch_item_` prefix for conflicting columns

### Step 3: Create Dual-Type Project Lookup
1. **Build flexible project lookup** supporting both original and string project_ids
2. **Store projects** indexed by both original type and string conversion
3. **Handle type mismatches** between CSV (string) and Excel (numeric) data
4. **Log sample project_ids** for debugging and type verification

### Step 4: Perform LEFT JOIN with Enhanced Matching
1. **Start with punch items** as base dataset (LEFT JOIN)
2. **For each punch item:**
   - Attempt dual-type project_id matching (original and string types)
   - Apply column prefixing for conflicts
   - Add project data when match found
   - Add empty project fields when no match
3. **Track join statistics** with detailed success/failure logging

### Step 5: Calculate Punch Item Performance Metrics
1. **Normalize date fields** to YYYY-MM-DD format before calculations
2. **Calculate 6 punch item-specific fields** including timing, quality, and risk metrics
3. **Apply business rules** including bounds checking and status-based logic
4. **Debug status tracking** for first few records to ensure proper processing

### Step 6: Format and Export Data
1. **Organize column order:** Project → Punch Item → Calculated fields
2. **Format datetime columns** to consistent YYYY-MM-DD format
3. **Generate comprehensive statistics** for all calculated metrics
4. **Upload to S3** with detailed performance metrics logging

---

## Calculated Fields and Business Logic

### Core Punch Item Performance Metrics

#### punch_item_lead_time
**Purpose:** Measures planning time available for punch item completion
**Calculation:** `(punch_item_due_date - created_at)` in days
**Business Rules:**
- Range: 0-30 days (bounded with min/max)
- Empty string if either date missing
- Uses `punch_item_due_date` field (not `due_date`)

#### punch_item_days_to_close
**Purpose:** Tracks actual time taken to complete punch item
**Calculation:** `(closed_at - created_at)` in days
**Business Rules:**
- Range: 0-30 days (bounded with min/max)
- Empty string if either date missing
- Uses `closed_at` field for completion date

#### punch_item_closed_on_time
**Purpose:** Binary performance indicator for timely completion
**Calculation:** `1 if punch_item_due_date >= closed_at else 0`
**Business Rules:**
- 1 = Punch item completed on or before due date
- 0 = Punch item completed after due date
- Uses `punch_item_due_date` field for comparison
- Empty string if either date missing

#### punch_item_documentation_quality_score
**Purpose:** Measures completeness of punch item documentation
**Calculation:** Count of completed fields / 6 total fields
**Checked Fields:**
1. `punch_item_due_date`
2. `assignees`
3. `ball_in_court_role`
4. `priority`
5. `trade_id`
6. `location_id`
**Business Rules:**
- Range: 0.0 to 1.0 (perfect documentation)
- Each completed field adds 1/6 to score (≈0.167 per field)
- Rounded to 3 decimal places

#### punch_item_id_risky
**Purpose:** Human-readable identifier for risk tracking and reporting
**Calculation:** `punch_item_id + " - " + name`
**Business Rules:**
- Uses `punch_item_id` field and `name` field
- Concatenated format for identification and description
- Handles missing values as empty strings

#### punch_item_risk_score
**Purpose:** Status and age-based risk assessment for open punch items
**Calculation:** Based on `workflow_status` and days since creation
**Business Rules:**
- **Closed punch items** (`workflow_status` == "Closed"): 0 points (no risk)
- **Open punch items** by age since creation:
  - < 7 days: 14 points
  - 7-14 days: 28 points
  - 15-21 days: 42 points
  - 22-28 days: 56 points
  - > 28 days: 70 points (highest risk)
- Uses `workflow_status` field (not `status`)

---

## Column Mapping and Data Transformations

### Advanced Date Processing

#### Date Normalization Strategy
**Pre-Processing:** All date fields normalized to YYYY-MM-DD format before calculations
**Supported Input Formats:**
- `YYYY-MM-DDTHH:MM:SSZ` (ISO format with timezone)
- `YYYY-MM-DD HH:MM:SS.fff` (microseconds)
- `YYYY-MM-DD HH:MM:SS` (standard datetime)
- `YYYY-MM-DD` (date only)
- `MM/DD/YYYY` formats (US style)

**Processing Logic:**
- Extract first 10 characters from ISO datetime strings
- Validate date format before conversion
- Graceful fallback for unparseable dates

#### Dual-Type Project ID Handling
**Problem:** CSV stores project_ids as strings, Excel may store as numbers
**Solution:** Store projects in lookup dictionary with both representations
**Implementation:**
- Index by original project_id value
- Also index by `str(project_id)` conversion
- Attempt both lookups during join operation

### Column Organization Strategy
**Output Column Order:**
1. **Join Key:** `project_id` (from punch items, maintains data source consistency)
2. **Project Columns:** All project fields except `company_id`, with conflict prefixing
3. **Punch Item Columns:** All punch item fields except `company_id`, with conflict prefixing
4. **Calculated Fields:** 6 comprehensive performance and risk metrics

### Status Value Processing
**Status Validation:** Collect unique status values for debugging and verification
**Case Sensitivity:** Exact string matching for "Closed" status
**Logging:** Track status distribution for data quality assessment

---

## Error Handling and Resilience

### Advanced Data Quality Management
1. **Date Format Standardization:** Pre-processing normalization prevents calculation errors
2. **Dual-Type Lookup Strategy:** Handles CSV/Excel data type inconsistencies gracefully
3. **Bounds Checking:** Min/max limits prevent invalid time calculations
4. **Status Debugging:** Comprehensive logging for risk score calculation verification

### Join Operation Robustness
1. **LEFT JOIN Guarantee:** All punch item records preserved regardless of project match
2. **Type-Flexible Matching:** Handles string/numeric project_id variations
3. **Missing Project Handling:** Empty project fields maintain dataset structure consistency
4. **Match Rate Tracking:** Detailed statistics for join success monitoring

### Calculation Safeguards
1. **Date Validation:** Multi-format parsing with error recovery
2. **Missing Value Handling:** Appropriate empty string returns for incomplete data
3. **Range Enforcement:** Automatic bounds application for time-based metrics
4. **Status Processing:** Case-sensitive exact matching with debug logging

### File Processing Reliability
1. **S3 Error Management:** Comprehensive exception handling for file access issues
2. **CSV/Excel Compatibility:** Format-specific readers with robust error handling
3. **Memory Optimization:** 3008MB allocation with read-only Excel processing
4. **Data Consistency:** Uniform null handling and type conversion

### Performance Monitoring and Statistics
1. **Comprehensive Metrics Calculation:** Real-time averages for all calculated fields
2. **Join Rate Analysis:** Percentage-based success tracking with detailed logging
3. **Quality Assessment:** Documentation score averages and completion rate tracking
4. **Risk Distribution:** Open vs closed punch item analysis with average risk scoring

### Function Response Details
- **200 Success:** Detailed metrics including join rates, averages for all calculated fields, and processing statistics
- **500 Error:** Comprehensive error logging with specific failure context
- **Performance Data:** Lead times, closure rates, documentation quality, and risk assessment metrics

**Business Impact:** Enables comprehensive punch item-project analysis with sophisticated data quality handling, providing reliable completion tracking and risk assessment for construction project quality management despite underlying data format and type inconsistencies.
