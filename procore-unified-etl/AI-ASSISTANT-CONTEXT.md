# AI Assistant Context File - Procore Unified ETL Repository
# Share this file with GitHub Copilot or any AI assistant to quickly provide full project context

## PROJECT OVERVIEW
Repository: procore-unified-etl
Purpose: Complete ETL (Extract, Transform, Load) service collection for Procore construction data
Total Services: 29 (13 V1.0 + 16 V2.0)
Infrastructure: AWS Lambda functions with S3 integration
Development Environment: VS Code with CI/CD pipeline via GitHub Actions

## REPOSITORY STRUCTURE
```
procore-unified-etl/
├── v1.0/                              # Original production ETL services (13 files)
│   ├── procore-unified-budget-etl.py
│   ├── procore-unified-daily-log-etl.py
│   └── ... (11 more services)
├── v2.0/                              # Standardized Lambda templates (16 files)
│   ├── procore-unified-budget-v2-etl.py
│   ├── procore-unified-daily-log-v2-etl.py
│   └── ... (14 more services)
├── .github/workflows/                 # CI/CD automation
│   ├── deploy-dev.yml                 # Auto-deploy to dev on main branch push
│   └── deploy-prod.yml                # Manual production deployment
├── tests/                             # Testing framework
│   └── test_etl_services.py
├── Deploy-ToDev.ps1                   # Manual dev deployment script
├── Setup-CICD.ps1                     # Environment validation script
├── validate-dev-environment.py       # Python validation script
├── DEV-PIPELINE-GUIDE.md             # Comprehensive dev pipeline docs
├── AWS-SETUP-COMMANDS.txt            # AWS CLI helper commands
└── README.md                         # Complete documentation
```

## CURRENT CI/CD WORKFLOW
1. Developer edits code in v2.0/ directory
2. Git commit & push to main branch
3. GitHub Actions automatically deploys to DEV environment
4. Developer tests changes in dev Lambda functions
5. Manual production deployment via GitHub Actions when ready

## AWS INFRASTRUCTURE

### Lambda Functions:
**Production Functions:**
- procore-unified-budget-etl
- procore-unified-daily-log-etl
- procore-unified-incidents-etl
- procore-unified-inspections-etl
- procore-unified-observations-etl
- procore-unified-punch-items-etl
- procore-unified-rfis-etl
- procore-unified-submittals-etl
- (+ 8 more production functions)

**Dev Functions (same names + "-dev" suffix):**
- procore-unified-budget-etl-dev
- procore-unified-daily-log-etl-dev
- (+ all other services with -dev suffix)

### S3 Buckets:
- Production: procore-construction-data-837107980418
- Dev: procore-construction-data-dev-837107980418

### Lambda Configuration:
- Runtime: Python 3.9
- Memory: 3008 MB
- Timeout: 900 seconds (15 minutes)
- Layer: openpyxl layer for Excel processing

## DEVELOPMENT PATTERNS

### Standard ETL Service Structure:
Each v2.0 ETL service follows this pattern:
1. Load projects.xlsx from S3 input directory
2. Load service-specific .xlsx file from S3
3. Perform LEFT JOIN on project_id field
4. Generate calculated fields and metrics
5. Export unified data to S3 output with timestamp

### Universal Lambda Template Configuration:
```python
import pandas as pd
import boto3
from openpyxl import load_workbook
import logging
from datetime import datetime

# Standard Lambda handler
def lambda_handler(event, context):
    # Standard error handling, logging, S3 operations
    # Universal calculated fields pattern
    # Consistent output format
```

### Calculated Fields Pattern:
All services include these standard calculated fields:
- created_date, created_month, created_year, created_quarter
- Service-specific metrics (budget variance, completion rates, etc.)
- Quality scores and risk assessments

## COMMON DEVELOPMENT TASKS

### To Update Lambda Code:
1. Edit files in v2.0/ directory
2. `git add . && git commit -m "description"`
3. `git push origin main`
4. Check GitHub Actions for auto-deployment to dev
5. Test in dev environment
6. Deploy to production via GitHub Actions when ready

### Manual Dev Deployment:
```powershell
.\Deploy-ToDev.ps1 budget              # Deploy specific service
.\Deploy-ToDev.ps1 -All                # Deploy all services
.\Deploy-ToDev.ps1 budget -Test        # Test deployed service
.\Deploy-ToDev.ps1 budget -Logs        # View service logs
```

### Production Deployment:
1. Go to GitHub Actions tab
2. Select "Deploy to Production" workflow
3. Click "Run workflow"
4. Enter services to deploy (or "all")
5. Type "DEPLOY" to confirm
6. Approve deployment when prompted

## GITHUB CONFIGURATION

### Required Secrets:
- AWS_ACCESS_KEY_ID (dev environment)
- AWS_SECRET_ACCESS_KEY (dev environment)
- AWS_ACCESS_KEY_ID_PROD (production environment)
- AWS_SECRET_ACCESS_KEY_PROD (production environment)

### Environment Protection:
- "production" environment with required reviewers enabled

## TESTING STRATEGY

### Unit Testing:
```powershell
python -m pytest tests/ -v
python tests/test_etl_services.py
```

### Environment Validation:
```powershell
.\Setup-CICD.ps1                      # PowerShell validation
python validate-dev-environment.py    # Python validation
```

## SERVICE INVENTORY

### V1.0 Original Services (13):
- budget, daily-log, meeting, photo
- incidents, inspections, observations, punch-items, rfis, submittals
- prime-contract, prime-contract-change-orders, prime-contract-invoices-payments

### V2.0 Standardized Services (16):
All V1.0 services plus:
- specification, projects-payments, projects-owner-invoices

## FILE NAMING CONVENTIONS
- V1.0: procore-unified-[service]-etl.py
- V2.0: procore-unified-[service]-v2-etl.py
- Dev Lambda: procore-unified-[service]-etl-dev
- Prod Lambda: procore-unified-[service]-etl

## COMMON PACKAGES & DEPENDENCIES
```python
pandas==2.0.3
openpyxl==3.1.2
boto3==1.26.137
```

## TROUBLESHOOTING COMMON ISSUES

### GitHub Actions Deployment Fails:
1. Check AWS credentials in GitHub secrets
2. Verify Lambda function exists in target environment
3. Check IAM permissions for Lambda deployment

### Dev Function Missing:
```powershell
.\Deploy-ToDev.ps1 [service-name]  # Creates function if missing
```

### S3 Access Issues:
- Verify bucket exists: procore-construction-data-dev-837107980418
- Check IAM role permissions for Lambda functions

### Testing Failures:
```powershell
python validate-dev-environment.py  # Comprehensive environment check
```

## QUICK REFERENCE COMMANDS

**Status Check:**
```powershell
.\Setup-CICD.ps1
```

**Deploy & Test:**
```powershell
.\Deploy-ToDev.ps1 budget -Test
```

**View Logs:**
```powershell
.\Deploy-ToDev.ps1 budget -Logs
```

**Run Tests:**
```powershell
python -m pytest tests/ -v
```

## PROJECT CONTEXT FOR AI ASSISTANTS

When working with this repository:
1. All active development happens in v2.0/ directory
2. V1.0 is for reference only (original production code)
3. Changes to v2.0/ files trigger automatic dev deployment
4. Production deployment requires manual approval for safety
5. All services follow the universal Lambda template pattern
6. Standard configuration: 3008MB/900s/openpyxl layer
7. Focus on maintaining consistency across all services
8. ETL pattern: S3 input → data joining → calculated fields → S3 output

## CURRENT STATUS
- Repository: Complete and ready for development
- CI/CD Pipeline: Fully configured and operational
- Dev Environment: All services deployed and tested
- Production Environment: Ready for deployment
- Documentation: Comprehensive and up-to-date

This context file provides everything needed to immediately start working with the Procore Unified ETL repository and its CI/CD workflow.
