# Procore Unified ETL Services

## Repository Overview

This repository contains the complete collection of Procore Unified ETL (Extract, Transform, Load) services organized into two versions:

- **v1.0/**: Original production implementations (13 services)
- **v2.0/**: Standardized Lambda implementations with unified template (5 services)

## Directory Structure

```
procore-unified-etl/
├── v1.0/           # Original production ETL services (13 files)
├── v2.0/           # Standardized Lambda template implementations (5 files)
└── README.md       # This documentation
```

## Version Comparison

### V1.0 - Original Production Services (13 Services)
- Mixed infrastructure: AWS Glue and Lambda functions
- Production-verified implementations with proven business logic
- Varied configurations and dependencies
- Complete historical implementation collection
- All files use hyphenated naming convention for consistency

### V2.0 - Standardized Lambda Template (5 Services)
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

### V2.0 Services (5 files)
**Standardized Lambda Implementations:**
- `procore-unified-meeting-v2-etl.py` - Meeting data (Lambda template)
- `procore-unified-photo-v2-etl.py` - Photo processing (Lambda template)
- `procore-unified-specification-v2-etl.py` - Specification management
- `procore-unified-projects-payments-v2-etl.py` - Project payment processing
- `procore-unified-projects-owner-invoices-v2-etl.py` - Owner invoice management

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
**Total Services**: 18 ETL services (13 V1.0 + 5 V2.0)  
**Structure**: Clean, organized, and production-ready
