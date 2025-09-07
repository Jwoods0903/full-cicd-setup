# procore-unified-prime-contract-etl Lambda Function Documentation

## Lambda Configuration Details

**Function Name:** `procore-unified-prime-contract-etl`  
**Runtime:** Python 3.9  
**Architecture:** x86_64  
**Memory:** 1024 MB  
**Timeout:** 900 seconds (15 minutes)  
**Handler:** lambda_function.lambda_handler  

**Dependencies:**
- boto3 (AWS SDK)
- openpyxl (Excel file processing)
- json (JSON handling)
- csv (CSV file operations)
- logging (function logging)
- time (performance timing)
- collections.defaultdict (data grouping)
- io.StringIO, io.BytesIO (in-memory file operations)

**External Layers:** openpyxl (for Excel processing, included in deployment package - 809KB)

**IAM Role Requirements:**
- S3 read access to `procore-construction-data-prod-837107980418` bucket
- S3 write access to output location
- CloudWatch logs for function logging

**Environment Variables:**
- `PYTHONPATH`: "/var/runtime"
- `OPENPYXL_LXML_PARSE`: "0" (disables numpy in openpyxl for compatibility)

---

## Input Files and Data Sources

**Primary Input Files:**
1. **Prime Contracts Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/prime_contracts.csv`
   - CSV format containing prime contract records
   - Left table in LEFT JOIN operation

2. **Projects Data:** `s3://procore-construction-data-prod-837107980418/customers/Haugland Group LLC/projects.xlsx`
   - Excel format containing project reference data
   - Right table in LEFT JOIN operation

**Required Join Column:**
- `project_id` - Present in both files, used as join key

**File Location:** Customer-specific files under `customers/Haugland Group LLC/` prefix

---

## Output Files and Locations

**Primary Output:**
- **File:** `s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-prime-contract.csv`
- **Format:** CSV with headers
- **Content:** Unified dataset combining prime contracts with project data

**Output Structure:**
- Project columns first (with conflicting columns prefixed `project_`)
- `company_id` column (from prime contracts only)
- Prime contract columns last (with conflicting columns prefixed `PC_`)

---

## Processing Steps and Business Logic

### Step 1: Load Prime Contracts Data
1. **Read prime_contracts.csv** from S3 using CSV DictReader
2. **Parse into list** of dictionaries for processing
3. **Extract column names** for conflict detection
4. **Log metrics:** Row count, column count, processing time

### Step 2: Load Projects Data  
1. **Read projects.xlsx** from S3 using openpyxl
2. **Extract headers** from first row of Excel worksheet
3. **Parse data rows** starting from row 2, skipping empty rows
4. **Convert to dictionaries** with proper null handling
5. **Log metrics:** Row count, column count, processing time

### Step 3: Resolve Column Conflicts
1. **Identify common columns** between prime contracts and projects (excluding join keys)
2. **Create projects lookup dictionary** indexed by `project_id`
3. **Apply conflict resolution strategy:**
   - Projects: Prefix conflicting columns with `project_`
   - Prime Contracts: Prefix conflicting columns with `PC_`
   - **Special handling:** Skip `company_id` from projects to resolve ambiguity

### Step 4: Perform LEFT JOIN
1. **Join Operation:** LEFT JOIN prime_contracts with projects on `project_id`
2. **For each prime contract:**
   - Look up matching project in projects_lookup dictionary
   - Apply column prefixing for conflicts
   - Combine contract and project data into unified record
3. **Track join statistics:** Matched vs unmatched contracts
4. **Preserve all prime contract records** regardless of project match

### Step 5: Organize Column Order
1. **Categorize columns:**
   - Project columns: Columns starting with `project_` or exact match `project_id`
   - Company column: `company_id` (from prime contracts only)
   - Prime contract columns: All remaining columns including `PC_` prefixed
2. **Apply consistent ordering:** Projects → Company ID → Prime Contracts
3. **Reorder all data records** according to organized column sequence

### Step 6: Generate Output
1. **Create CSV content** using csv.DictWriter with organized column order
2. **Upload to S3** with proper content type headers
3. **Log completion metrics:** Processing time, row counts, match rates

---

## Calculated Fields and Business Logic

### Column Conflict Resolution

#### Automatic Prefixing Strategy
**Purpose:** Resolve naming conflicts between prime contracts and projects data
**Implementation:**
- **Project conflicts:** Add `project_` prefix (e.g., `name` → `project_name`)
- **Prime contract conflicts:** Add `PC_` prefix (e.g., `name` → `PC_name`)
- **Join keys preserved:** `project_id` maintains original name in both datasets

#### Special Column Handling
**Company ID Resolution:**
- **Issue:** Both files contain `company_id` causing ambiguity
- **Solution:** Keep `company_id` from prime contracts, exclude from projects
- **Business Logic:** Prime contract company_id is more relevant for contract analysis

### Performance Metrics

#### Join Success Tracking
**Matched Contracts:** Count of prime contracts with corresponding project data
**Unmatched Contracts:** Count of prime contracts without project matches
**Match Rate Percentage:** `(matched_contracts / total_contracts) * 100`

#### Processing Time Monitoring
- **Stage-level timing:** Each processing step individually measured
- **Total job duration:** End-to-end processing time tracking
- **Performance logging:** Detailed timing information for optimization

---

## Column Mapping and Data Transformations

### Data Type Handling
**CSV Processing (Prime Contracts):**
- Native string parsing with csv.DictReader
- Automatic field name extraction from headers
- No data type conversions applied

**Excel Processing (Projects):**
- openpyxl with `read_only=True` and `data_only=True` for performance
- Cell value extraction with None → empty string conversion
- Numeric and date values converted to strings for consistency

### Column Organization Strategy
**Final Column Order:**
1. **Project Columns:** All project-related fields including prefixed conflicts
2. **Company Identifier:** `company_id` from prime contracts
3. **Prime Contract Columns:** All contract fields including prefixed conflicts

**Prefixing Examples:**
- Original `name` in projects → `project_name`
- Original `name` in prime contracts → `PC_name`
- Original `created_at` in projects → `project_created_at`
- Original `created_at` in prime contracts → `PC_created_at`

### Data Consistency Rules
1. **Empty Value Handling:** Null/None values converted to empty strings
2. **Missing Project Data:** LEFT JOIN ensures all prime contracts preserved
3. **Column Standardization:** All field values converted to string type
4. **Row Filtering:** Empty Excel rows automatically skipped during processing

---

## Error Handling and Resilience

### File Processing Safeguards
1. **S3 Access Errors:** Explicit exception handling for missing files or access issues
2. **CSV Format Issues:** DictReader handles malformed CSV gracefully
3. **Excel Format Issues:** openpyxl error handling for corrupt or invalid Excel files
4. **Memory Management:** Read-only Excel processing minimizes memory usage

### Join Operation Resilience  
1. **Missing Project Data:** LEFT JOIN preserves all prime contract records
2. **Inconsistent Keys:** String-based dictionary lookup with exact matching
3. **Duplicate Projects:** Dictionary lookup handles multiple projects with same ID (last wins)
4. **Empty Datasets:** Graceful handling when either input file is empty

### Column Conflict Resolution
1. **Dynamic Conflict Detection:** Automatically identifies overlapping column names
2. **Systematic Prefixing:** Consistent naming strategy prevents data loss
3. **Reserved Column Protection:** Join keys (`project_id`) preserved without modification
4. **Ambiguity Resolution:** Clear precedence rules for conflicting columns

### Performance and Memory Management
1. **Streaming Excel Processing:** Row-by-row iteration minimizes memory footprint
2. **Efficient Lookups:** Dictionary-based project lookup provides O(1) join performance
3. **CSV Buffering:** In-memory StringIO for efficient CSV generation
4. **Resource Cleanup:** Explicit workbook closure after processing

### Error Response Handling
- **200 Success:** Comprehensive metrics including processing times, match rates, and output location
- **500 Error:** Detailed error logging with full stack traces for debugging
- **Performance Metrics:** Stage-by-stage timing information for optimization analysis

### Data Quality Validation
1. **Row Count Verification:** Input vs output record reconciliation
2. **Column Count Tracking:** Before and after column transformations
3. **Join Statistics:** Match rate monitoring for data quality assessment
4. **Processing Time Limits:** 900-second timeout with staged processing for monitoring

**Function Purpose:** Pure ETL operation focusing on data integration without complex calculations, optimized for reliable large-scale prime contract and project data unification.
