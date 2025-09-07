# procore-unified-incidents-etl Lambda Function Documentation

## Lambda Configuration Details

**Function Name:** `procore-unified-incidents-etl`  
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

**Environment Variables:**
- `SOURCE_BUCKET`: "procore-construction-data-prod-837107980418"
- `OUTPUT_BUCKET`: "vista-kroo"
- `OPENPYXL_LXML_PARSE`: "0" (disables numpy for compatibility)

---

## Input Files and Data Sources

**Primary Input Files:**
1. **Incidents Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/incidents.csv`
   - CSV format containing incident records
   - Left table in LEFT JOIN operation

2. **Projects Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects.xlsx`
   - Excel format containing project reference data
   - Right table in LEFT JOIN operation

**Required Join Column:**
- `project_id` - Present in both files, used as join key (with special handling for data corruption)

**File Location:** Customer-specific files under `customers/Haugland Group LLC/` prefix

---

## Output Files and Locations

**Primary Output:**
- **File:** `s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-incident.csv`
- **Format:** CSV with headers
- **Content:** Unified dataset combining incidents with project data and calculated risk metrics

**Output Structure:**
- `project_id` column first
- Project columns (with conflicting columns prefixed `project_`)
- Incident columns (with conflicting columns prefixed `incident_`)
- 3 calculated risk and quality fields

---

## Processing Steps and Business Logic

### Step 1: Load Source Data
1. **Read incidents.csv** from S3 using CSV DictReader
2. **Read projects.xlsx** from S3 using openpyxl with optimized settings
3. **Validate required columns** (`project_id`) exist in both files
4. **Handle scientific notation conversion** in incident project_ids

### Step 2: Identify Column Conflicts
1. **Find common columns** between incidents and projects datasets
2. **Exclude special columns** (`project_id`, `company_id`) from conflict resolution
3. **Apply prefixing strategy:**
   - Projects: `project_` prefix for conflicting columns
   - Incidents: `incident_` prefix for conflicting columns

### Step 3: Create Project ID Mapping (Data Corruption Workaround)
1. **Build lookup dictionaries** for both incidents and projects by `project_id`
2. **Detect project ID corruption** (scientific notation in Excel data)
3. **Create mapping strategy:** Match first 6 digits of corrupted IDs to real incident IDs
4. **Generate ID mapping dictionary** for join resolution

### Step 4: Perform LEFT JOIN with Enhanced Matching
1. **Start with incidents** as base dataset (LEFT JOIN)
2. **For each incident:**
   - Use project ID mapping to find corresponding project data
   - Apply column prefixing for conflicts
   - Add project data when match found
   - Add empty project fields when no match
3. **Track join statistics** for quality monitoring

### Step 5: Calculate Risk and Quality Metrics
1. **Calculate incident_documentation_quality_score** based on field completeness
2. **Generate incident_id_risky** as concatenated identifier
3. **Determine incident_risk_score** based on status (Open = 50, else 0)

### Step 6: Format and Export Data
1. **Auto-detect datetime columns** based on naming patterns
2. **Format datetime values** to YYYY-MM-DD consistency
3. **Generate CSV output** with organized column structure
4. **Upload to S3** with comprehensive logging

---

## Calculated Fields and Business Logic

### incident_documentation_quality_score
**Purpose:** Measures completeness of incident documentation
**Calculation:** Count of completed fields / 6 total fields
**Checked Fields:**
- `contribution_behavior_id`
- `contribution_condition_id` 
- `description` (note: field name is 'description', not 'incident_description')
- `distribution_members`
- `hazard_id`
- `location_id`
**Business Rules:**
- Range: 0.0 to 1.0 (perfect documentation)
- Each completed field adds 1/6 to score (1/6.0 = 0.167)
- Empty, null, 'nan', 'None', or blank string values not counted
- Rounded to 3 decimal places

### incident_id_risky
**Purpose:** Human-readable identifier for risk tracking
**Calculation:** `incident_id + " - " + description` (note: uses 'description' field)
**Business Rules:**
- Concatenated string format for reporting
- Handles missing values as empty strings
- Used for risk identification and escalation

### incident_risk_score
**Purpose:** Binary risk assessment based on incident status
**Calculation:** Status-based scoring system
**Business Rules:**
- Open incidents: 50 points (high risk)
- All other statuses: 0 points (no active risk)
- Case-insensitive status comparison
- Used for priority scoring and resource allocation

---

## Column Mapping and Data Transformations

### Data Corruption Handling

#### Project ID Scientific Notation Fix
**Issue:** Excel processing converts large project IDs to scientific notation
**Detection:** Look for 'E+' pattern in project_id values
**Resolution:** Convert scientific notation back to full integer string
**Example:** "5.98134E+11" → "598134567890"

#### Project ID Mapping Strategy
**Problem:** Corrupted project IDs prevent direct joins
**Solution:** Prefix-based matching using first 6 digits
**Logic:** Match incident project_id prefix with corrupted project_id prefix
**Mapping:** Real ID → Corrupted ID dictionary for join resolution

### Column Organization Strategy
**Final Column Order:**
1. **Join Key:** `project_id` (from incidents, preserves real values)
2. **Project Columns:** All project fields with conflict prefixing
3. **Incident Columns:** All incident fields with conflict prefixing  
4. **Calculated Fields:** 3 risk and quality metrics

### Date/Time Standardization

#### Automatic DateTime Detection
**Patterns Recognized:**
- Column names containing: `created_at`, `updated_at`, `date`, `time`, `timestamp`
- Project timeline fields: `start_date`, `end_date`, `completion_date`, `finish_date`
- Incident-specific: `event_date`, `event_time`, `warranty_start_date`, `warranty_end_date`

#### DateTime Format Standardization
**Supported Input Formats:**
- `YYYY-MM-DD HH:MM:SS.fff` (with microseconds)
- `YYYY-MM-DD HH:MM:SS` (standard datetime)
- `YYYY-MM-DD` (date only)
- `MM/DD/YYYY HH:MM:SS` (US datetime)
- `MM/DD/YYYY` (US date)

**Output Format:** All datetime values standardized to `YYYY-MM-DD` date format

### Special Column Handling
**Company ID Resolution:**
- **Issue:** Both datasets contain `company_id` causing conflicts
- **Solution:** Drop `company_id` from both datasets to eliminate ambiguity
- **Rationale:** Project-incident relationship doesn't require company context

---

## Error Handling and Resilience

### File Processing Safeguards
1. **S3 Access Errors:** Comprehensive exception handling for missing files
2. **CSV Format Issues:** Robust DictReader with encoding error handling
3. **Excel Corruption:** openpyxl error handling with read-only optimization
4. **Memory Management:** 3008MB allocation for large Excel file processing

### Data Quality Validation
1. **Required Column Checks:** Pre-validation of join keys before processing
2. **Scientific Notation Detection:** Automatic identification and conversion
3. **Data Type Consistency:** String normalization for reliable joins
4. **Empty Value Handling:** Consistent treatment of nulls, empty strings, and 'nan'

### Join Operation Resilience
1. **LEFT JOIN Guarantee:** All incident records preserved regardless of project match
2. **Missing Project Handling:** Empty project fields added for consistency
3. **ID Mapping Fallback:** Multiple strategies for handling corrupted project IDs
4. **Join Success Tracking:** Detailed logging of match rates and failure reasons

### Performance Optimization
1. **Dictionary Lookups:** O(1) project lookup performance via dictionary indexing
2. **Read-Only Excel Processing:** Minimized memory footprint with openpyxl optimization
3. **Streaming CSV Generation:** In-memory StringIO for efficient output creation
4. **Batch Processing:** Row-by-row processing to handle large datasets

### Advanced Error Recovery
1. **Project ID Corruption Workaround:** Sophisticated prefix-based matching system
2. **Scientific Notation Recovery:** Automatic detection and conversion of corrupted IDs
3. **Graceful Degradation:** Continues processing even when some joins fail
4. **Comprehensive Logging:** Detailed debugging information for troubleshooting

### Function Response Handling
- **200 Success:** Detailed metrics including join rates, quality scores, and processing statistics
- **500 Error:** Comprehensive error logging with specific failure details
- **Quality Metrics:** Average documentation scores, open incident counts, datetime formatting stats

**Business Impact:** Enables comprehensive incident-project analysis despite data quality challenges, providing reliable risk assessment and documentation quality tracking for construction project management.
