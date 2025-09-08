# Quick Context for AI Assistants - Procore ETL
# Load this for immediate project understanding

## WHAT THIS IS
Procore Unified ETL services: 29 AWS Lambda functions processing construction data
Repository: procore-unified-etl with full CI/CD pipeline

## CURRENT WORKFLOW
1. Edit code in v2.0/ folder → 2. Git push → 3. Auto-deploy to dev → 4. Test → 5. Manual prod deploy

## KEY DIRECTORIES
- `v2.0/` = Active development (16 standardized Lambda services)
- `v1.0/` = Original production code (reference only)
- `.github/workflows/` = CI/CD automation

## LAMBDA FUNCTIONS
**Pattern:** procore-unified-[service]-etl (prod) / procore-unified-[service]-etl-dev (dev)
**Config:** Python 3.9, 3008MB, 900s timeout, openpyxl layer
**Services:** budget, daily-log, incidents, inspections, observations, punch-items, rfis, submittals, + 8 more

## COMMON COMMANDS
```powershell
# Deploy to dev
.\Deploy-ToDev.ps1 budget

# Test deployment  
.\Deploy-ToDev.ps1 budget -Test

# Check setup
.\Setup-CICD.ps1

# Git workflow
git add . && git commit -m "changes" && git push origin main
```

## WHEN USER SAYS "UPDATE CODE"
1. They'll edit files in v2.0/ directory
2. Help with Lambda code following universal template pattern
3. Standard ETL: Load S3 → Join data → Calculate fields → Export S3
4. All services use pandas, openpyxl, boto3

## INFRASTRUCTURE
- AWS Account: 837107980418
- Prod S3: procore-construction-data-837107980418  
- Dev S3: procore-construction-data-dev-837107980418
- GitHub: CRAI-admin/procore-unified-etl

## STANDARD PATTERN
Every v2.0 service follows same template:
- Load projects.xlsx and service data from S3
- LEFT JOIN on project_id
- Add calculated fields (dates, metrics, scores)
- Export unified data with timestamp

Ready to help with Lambda development and CI/CD workflow!
