# Procore Unified ETL Services

## Repository Overview

This repository contains the complete collection of Procore Unified ETL (Extract, Transform, Load) services organized into two versions:

- **v1.0/**: Original production implementations (13 services)
- **v2.0/**: Standardized Lambda implementations with unified template (16 services)

## Directory Structure

```
procore-unified-etl/
├── v1.0/           # Original production ETL services (13 files)
├── v2.0/           # Standardized Lambda template implementations (16 files)
└── README.md       # This documentation
```

## Version Comparison

### V1.0 - Original Production Services (13 Services)
- Mixed infrastructure: AWS Glue and Lambda functions
- Production-verified implementations with proven business logic
- Varied configurations and dependencies
- Complete historical implementation collection
- All files use hyphenated naming convention for consistency

### V2.0 - Standardized Lambda Template (16 Services)
- Unified Lambda implementation (converted from original Glue jobs)
- Consistent 3008MB memory / 900s timeout configuration
- Standardized openpyxl layer dependency approach
- Template-based architecture for scalability and maintenance

## Complete File Inventory

### V1.0 Services (13 files)
**Core Data Processing:**
- `procore-unified-budget-etl.py` - Budget data unification
- `procore-unified-daily-log-etl.py` - Daily log data processing
- `procore-unified-meeting-etl.py` - Meeting data aggregation
- `procore-unified-photo-etl.py` - Photo metadata processing

**Project Management Services:**
- `procore-unified-incidents-etl.py` - Incident tracking and analysis
- `procore-unified-inspections-etl.py` - Inspection data unification
- `procore-unified-observations-etl.py` - Observation management
- `procore-unified-punch-items-etl.py` - Punch list processing
- `procore-unified-rfis-etl.py` - RFI (Request for Information) handling
- `procore-unified-submittals-etl.py` - Submittal workflow processing

**Financial & Contract Services:**
- `procore-unified-prime-contract-etl.py` - Prime contract management
- `procore-unified-prime-contract-change-orders-etl.py` - Change order processing
- `procore-unified-prime-contract-invoices-payments-etl.py` - Financial transactions

### V2.0 Services (16 files)
**Standardized Lambda Template Implementations:**

**Core Data Processing:**
- `procore-unified-budget-v2-etl.py` - Budget data with revision tracking
- `procore-unified-daily-log-v2-etl.py` - Daily log processing with project percentage
- `procore-unified-meeting-v2-etl.py` - Meeting data with documentation quality scoring
- `procore-unified-photo-v2-etl.py` - Photo processing with metadata analysis

**Project Management Services:**
- `procore-unified-incidents-v2-etl.py` - Incident tracking with risk scoring
- `procore-unified-inspections-v2-etl.py` - Inspection management with completion status
- `procore-unified-observations-v2-etl.py` - Observation processing with lead time analysis
- `procore-unified-punch-items-v2-etl.py` - Punch list management with workflow tracking
- `procore-unified-rfis-v2-etl.py` - RFI processing with resolution tracking
- `procore-unified-submittals-v2-etl.py` - Submittal workflow with quality metrics

**Financial & Contract Services:**
- `procore-unified-prime-contract-v2-etl.py` - Prime contract data unification
- `procore-unified-prime-contract-change-orders-v2-etl.py` - Change order processing with risk analysis
- `procore-unified-prime-contract-invoices-payments-v2-etl.py` - Invoice/payment status tracking

**Specification & Project Data:**
- `procore-unified-specification-v2-etl.py` - Specification section management
- `procore-unified-projects-payments-v2-etl.py` - Project payment velocity analysis
- `procore-unified-projects-owner-invoices-v2-etl.py` - Owner invoice processing

## Architecture Overview

Each ETL service follows the standard unified pattern:
1. **Load Projects**: Read projects.xlsx from S3 input directory
2. **Load Service Data**: Read service-specific .xlsx file from S3
3. **Data Joining**: Perform LEFT JOIN on project_id field
4. **Field Calculation**: Generate derived metrics and quality scores
5. **Export Results**: Save unified data to S3 output directory with timestamp

## GitHub Transfer Instructions

To transfer this repository to another GitHub account:

1. **Clone the repository**:
   ```bash
   git clone [current-repo-url]
   cd procore-unified-etl
   ```

2. **Create new repository** in target GitHub account

3. **Update remote origin**:
   ```bash
   git remote set-url origin [new-repo-url]
   git push -u origin master
   ```

4. **Verify transfer**:
   ```bash
   git remote -v
   ```

## Development Guidelines

### For New Services:
- Follow the V2.0 template pattern for consistency
- Use standardized Lambda configuration (3008MB / 900s)
- Implement openpyxl layer dependency approach
- Maintain hyphenated naming convention: `procore-unified-[service]-etl.py`

### For Existing Services:
- V1.0 services contain production-verified business logic
- Preserve original implementations for historical reference
- Document any deviations from standard configuration
- Test thoroughly before production deployment

### Quality Standards:
- All services generate unified timestamp-based output files
- Consistent error handling and logging implementation
- Standardized S3 input/output directory structure
- Comprehensive field documentation and calculated metrics

---

**Repository Status**: ✅ Complete collection ready for GitHub transfer  
**Total Services**: 29 ETL services (13 V1.0 + 16 V2.0)  
**Structure**: Clean, organized, and production-ready
