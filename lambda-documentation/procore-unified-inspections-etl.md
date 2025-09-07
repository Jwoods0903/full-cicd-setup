# procore-unified-inspections-etl Lambda Function Documentation

## Lambda Configuration Details

**Function Name:** `procore-unified-inspections-etl`  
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

**External Layers:** openpyxl (for Excel processing, included in deployment package - 808KB)

**IAM Role Requirements:**
- S3 read access to `procore-construction-data-prod-837107980418` bucket
- S3 write access to output location
- CloudWatch logs for function logging

**Environment Variables:**
- `SOURCE_BUCKET`: "procore-construction-data-prod-837107980418"
- `OUTPUT_BUCKET`: "procore-construction-data-prod-837107980418"
- `OPENPYXL_LXML_PARSE`: "0" (disables numpy for compatibility)

---

## Input Files and Data Sources

**Primary Input Files:**
1. **Inspections Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/inspection_checklists.csv`
   - CSV format containing inspection checklist records
   - Left table in LEFT JOIN operation

2. **Projects Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects.xlsx`
   - Excel format containing project reference data
   - Right table in LEFT JOIN operation

**Required Join Column:**
- `project_id` - Present in both files, used as join key (with special mapping for data corruption)

**File Location:** Customer-specific files under `customers/Haugland Group LLC/` prefix

---

## Output Files and Locations

**Primary Output:**
- **File:** `s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-inspection.csv`
- **Format:** CSV with headers
- **Content:** Unified dataset combining inspections with project data and calculated quality metrics

**Output Structure:**
- `project_id` column first
- Project columns (with conflicting columns prefixed `project_`)
- Inspection columns (with conflicting columns prefixed `inspection_`)
- 5 calculated quality and risk assessment fields

---

## Processing Steps and Business Logic

### Step 1: Load Source Data
1. **Read inspection_checklists.csv** from S3 using CSV DictReader
2. **Read projects.xlsx** from S3 using openpyxl with optimized settings
3. **Validate required columns** (`project_id`) exist in both files
4. **Handle scientific notation conversion** in inspection project_ids

### Step 2: Identify Column Conflicts and Apply Prefixing
1. **Find common columns** between inspections and projects datasets
2. **Exclude special columns** (`project_id`, `company_id`) from conflict resolution
3. **Apply prefixing strategy:**
   - Projects: `project_` prefix for conflicting columns
   - Inspections: `inspection_` prefix for conflicting columns

### Step 3: Create Advanced Project ID Mapping
1. **Build lookup dictionaries** for both inspections and projects by `project_id`
2. **Detect Excel-induced project ID corruption** (scientific notation conversion)
3. **Create prefix-based mapping:** Match first 6 digits of corrupted IDs to real inspection IDs
4. **Generate comprehensive mapping dictionary** for join resolution

### Step 4: Perform LEFT JOIN with Enhanced Matching
1. **Start with inspections** as base dataset (LEFT JOIN)
2. **For each inspection:**
   - Use project ID mapping to find corresponding project data
   - Apply column prefixing for conflicts
   - Handle special column renaming (`due_date` → `due_at`)
   - Add project data when match found, empty fields when no match
3. **Track join statistics** and log sample matches for debugging

### Step 5: Transform Date Columns
1. **Apply date transformations** before calculating fields
2. **Extract date portions** from datetime strings (first 10 characters)
3. **Standardize date formats** for `closed_at` and `due_at` columns

### Step 6: Calculate Quality and Risk Metrics
1. **Calculate inspection_documentation_quality_score** based on 9 field completeness
2. **Determine completion flags** and risk scores based on status
3. **Generate inspection summary** and risk assessment fields

### Step 7: Format and Export Data
1. **Auto-detect datetime columns** using naming patterns
2. **Format datetime values** to YYYY-MM-DD consistency
3. **Generate CSV output** with organized column structure
4. **Upload to S3** with comprehensive processing metrics

---

## Calculated Fields and Business Logic

### inspection_documentation_quality_score
**Purpose:** Comprehensive quality assessment based on inspection completeness
**Calculation:** Sum of 9 field completion checks / 9 total fields
**Checked Fields:**
1. `due_date` (not renamed - original field name used)
2. `inspection_type`
3. `inspection_description`
4. `point_of_contact`
5. `responsible_contractor`
6. `signed_by`
7. `template_name`
8. `trade`
9. `closed_at`
**Business Rules:**
- Range: 0.0 to 1.0 (perfect documentation)
- Each completed field adds 1/9 to score (≈0.111 per field)
- Empty strings and null values not counted
- Rounded to 3 decimal places

### incident_id_risky
**Purpose:** Binary flag indicating if inspection has been completed
**Calculation:** `1 if str(inspection_row.get('closed_at', '')).strip() != '' else 0`
**Business Rules:**
- 1 = Inspection completed (has closure date)
- 0 = Inspection not completed (no closure date)
- Uses `closed_at` field to determine completion

### inspection_id_summary
**Purpose:** Summary description for inspection identification
**Calculation:** `f"{inspection_id} - {inspection_type}"`
**Business Rules:**
- Concatenates inspection_id and inspection_type with " - " separator
- Provides human-readable inspection identifier
- Used for reporting and identification purposes

### inspection_completion_status
**Purpose:** Standardized completion status categorization
**Calculation:** `"Closed" if str(inspection_row.get('status', '')).strip().lower() == 'closed' else "Open"`
**Business Rules:**
- Binary categorization: "Closed" or "Open"
- Case-insensitive status comparison
- Normalizes various status values to consistent format

### inspections_risk_score
**Purpose:** Risk assessment based on completion status
**Calculation:** `0 if str(inspection_row.get('status', '')).strip().lower() == 'closed' else 14`
**Business Rules:**
- Closed inspections: 0 points (no risk)
- Open inspections: 14 points (moderate risk)
- Used for prioritization and resource allocation

---

## Column Mapping and Data Transformations

### Special Column Transformations

#### Date Column Renaming
**Original:** `due_date` in inspections data
**Transformed:** `due_at` in unified output
**Purpose:** Standardize naming convention with other datetime fields

#### Date Format Standardization
**Transformation:** Extract first 10 characters from datetime strings
**Applied To:** `closed_at` and `due_at` columns
**Result:** Convert "YYYY-MM-DD HH:MM:SS" → "YYYY-MM-DD"
**Purpose:** Consistent date formatting for calculations

### Project ID Corruption Handling

#### Scientific Notation Detection and Recovery
**Issue:** Excel converts large project IDs to scientific notation
**Detection:** Look for 'E+' pattern in project_id values
**Conversion:** Scientific notation → full integer string
**Example:** "5.98134E+11" → "598134567890"

#### Advanced Prefix-Based Mapping
**Problem:** Corrupted project IDs prevent direct joins
**Solution:** Map real inspection project_ids to corrupted project project_ids
**Strategy:** Match first 6 digits of project IDs for mapping
**Implementation:** Dictionary-based lookup with detailed logging

### Column Organization Strategy
**Final Column Order:**
1. **Join Key:** `project_id` (from inspections, preserves accurate values)
2. **Project Columns:** All project fields with conflict prefixing
3. **Inspection Columns:** All inspection fields with conflict prefixing and renaming
4. **Calculated Fields:** 5 quality and risk assessment metrics

### DateTime Auto-Detection and Formatting

#### Recognized DateTime Patterns
**Column Name Indicators:**
- Standard: `created_at`, `updated_at`, `date`, `time`, `timestamp`
- Project-specific: `start_date`, `end_date`, `completion_date`, `finish_date`
- Inspection-specific: `closed_at`, `due_at` (includes renamed column)
- Extended: `event_date`, `event_time`, `warranty_start_date`, `warranty_end_date`

#### Supported DateTime Formats
**Input Formats Parsed:**
- `YYYY-MM-DD HH:MM:SS.fff` (microseconds)
- `YYYY-MM-DD HH:MM:SS` (standard)
- `YYYY-MM-DD` (date only)
- `MM/DD/YYYY HH:MM:SS` (US format)
- `MM/DD/YYYY` (US date)

**Output Format:** Standardized to `YYYY-MM-DD` for all datetime fields

---

## Error Handling and Resilience

### Advanced Data Quality Management
1. **Scientific Notation Recovery:** Automatic detection and conversion of corrupted project IDs
2. **Flexible Date Parsing:** Multiple format support with graceful fallback
3. **Column Conflict Resolution:** Systematic prefixing prevents data loss
4. **Missing Data Handling:** Empty field insertion maintains dataset structure

### Join Operation Robustness
1. **LEFT JOIN Guarantee:** All inspection records preserved regardless of project match
2. **Intelligent ID Mapping:** Sophisticated matching strategy overcomes data corruption
3. **Comprehensive Logging:** Detailed debugging information for join success/failure
4. **Sample Match Tracking:** First few successful/failed matches logged for analysis

### File Processing Resilience
1. **S3 Error Handling:** Comprehensive exception management for missing files
2. **CSV/Excel Format Support:** Robust parsing with encoding and format error recovery
3. **Memory Optimization:** 3008MB allocation with read-only Excel processing
4. **Data Type Consistency:** String normalization for reliable processing

### Performance and Scalability
1. **Dictionary-Based Lookups:** O(1) project lookup performance
2. **Streaming CSV Generation:** Efficient in-memory output creation
3. **Row-by-Row Processing:** Memory-efficient handling of large datasets
4. **Optimized openpyxl Usage:** Read-only mode minimizes resource consumption

### Quality Assurance Features
1. **Join Rate Monitoring:** Percentage-based success tracking
2. **Documentation Quality Metrics:** Average quality score calculation
3. **Data Transformation Validation:** Before/after comparison logging
4. **Column Count Verification:** Input vs output reconciliation

### Function Response Details
- **200 Success:** Comprehensive metrics including join rates, quality scores, and column counts
- **500 Error:** Detailed error logging with specific failure context
- **Processing Statistics:** Inspection counts, project matches, and datetime formatting results

**Business Value:** Enables comprehensive inspection-project analysis with sophisticated data quality recovery, providing reliable completion tracking and risk assessment for construction project management despite underlying data corruption challenges.
