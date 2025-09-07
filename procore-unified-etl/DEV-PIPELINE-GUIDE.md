# ETL Lambda Development Pipeline Setup Guide

## Overview
This guide outlines the complete development pipeline for Procore Unified ETL Lambda functions, including dev environment setup, testing procedures, and deployment automation.

## Pipeline Architecture

### Environment Strategy
```
Local Development → Dev Environment → Staging → Production
     ↓                    ↓             ↓          ↓
   Testing         Integration Test   UAT Test   Live Data
```

## Dev Environment Infrastructure

### 1. AWS Lambda Dev Configuration
```bash
# Standard Dev Lambda Configuration
Function Name: procore-unified-[service]-etl-dev
Runtime: python3.9
Memory: 3008 MB
Timeout: 900 seconds
Layer: openpyxl-layer:latest
Environment Variables:
  - ENVIRONMENT=dev
  - S3_BUCKET=procore-construction-data-dev-837107980418
  - LOG_LEVEL=DEBUG
```

### 2. S3 Dev Environment Structure
```
procore-construction-data-dev-837107980418/
├── customers/
│   └── Haugland Group LLC/
│       ├── [service-name].xlsx (test data)
│       └── projects_PRESERVED.xlsx (test projects)
├── procore-unified-data/
│   └── output/
│       └── unified-[service-name]/
│           └── [dev test outputs]
└── dev-testing/
    ├── sample-data/
    ├── test-outputs/
    └── validation-reports/
```

### 3. IAM Roles & Permissions
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::procore-construction-data-dev-837107980418/*",
        "arn:aws:s3:::procore-construction-data-dev-837107980418"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:*:*:*"
    }
  ]
}
```

## Development Workflow

### Step 1: Local Development
1. **Update Lambda Code**: Modify the ETL service in your local repo
2. **Validate Syntax**: Ensure Python syntax is correct
3. **Review Calculated Fields**: Verify business logic changes
4. **Update Tests**: Modify unit tests if logic changes

### Step 2: Version Control
```bash
# Commit your changes
git add procore-unified-etl/v2.0/procore-unified-[service]-v2-etl.py
git commit -m "feat: Update [service] ETL - [specific changes]"
git push origin main
```

### Step 3: Deploy to Dev
```bash
# Option 1: AWS CLI Deployment
aws lambda update-function-code \
    --function-name procore-unified-[service]-etl-dev \
    --zip-file fileb://lambda-package.zip \
    --region us-east-1

# Option 2: Automated CI/CD (recommended)
# Triggered by GitHub push to main branch
```

### Step 4: Dev Testing
```bash
# Test with dev data
aws lambda invoke \
    --function-name procore-unified-[service]-etl-dev \
    --payload '{}' \
    --region us-east-1 \
    response.json

# Check output
cat response.json
```

## Testing Strategy

### 1. Unit Testing Framework
```python
# tests/test_[service]_etl.py
import unittest
import pandas as pd
from procore_unified_[service]_v2_etl import create_calculated_fields

class Test[Service]ETL(unittest.TestCase):
    def setUp(self):
        self.sample_data = pd.DataFrame({
            'project_id': [1, 2, 3],
            'created_at': ['2024-01-01', '2024-01-02', '2024-01-03'],
            # ... other test data
        })
    
    def test_calculated_fields(self):
        result = create_calculated_fields(self.sample_data)
        self.assertIn('[calculated_field_name]', result.columns)
        # Add specific assertions for your business logic
```

### 2. Integration Testing
```python
# tests/integration/test_s3_integration.py
def test_s3_read_write():
    # Test S3 file reading
    # Test S3 file writing
    # Validate output format
    pass

def test_data_validation():
    # Test data quality checks
    # Test calculated field accuracy
    # Test output completeness
    pass
```

### 3. Dev Environment Test Data
Create smaller, representative datasets for faster testing:
```
dev-sample-data/
├── budgets_sample.xlsx (100 rows instead of 10k)
├── daily-logs_sample.xlsx (50 rows)
├── projects_dev.xlsx (20 test projects)
└── [service]_sample.xlsx
```

## CI/CD Pipeline Implementation

### 1. GitHub Actions Workflow
```yaml
# .github/workflows/deploy-dev.yml
name: Deploy to Dev
on:
  push:
    branches: [main]
    paths: ['procore-unified-etl/v2.0/**']

jobs:
  deploy-dev:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      
      - name: Setup Python
        uses: actions/setup-python@v2
        with:
          python-version: 3.9
          
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          
      - name: Run tests
        run: |
          python -m pytest tests/
          
      - name: Package Lambda
        run: |
          zip -r lambda-package.zip procore-unified-etl/v2.0/
          
      - name: Deploy to AWS
        env:
          AWS_ACCESS_KEY_ID: ${{ secrets.AWS_ACCESS_KEY_ID }}
          AWS_SECRET_ACCESS_KEY: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
        run: |
          aws lambda update-function-code \
            --function-name procore-unified-[service]-etl-dev \
            --zip-file fileb://lambda-package.zip
```

### 2. AWS CodePipeline Alternative
```json
{
  "pipeline": {
    "name": "procore-etl-dev-pipeline",
    "stages": [
      {
        "name": "Source",
        "actions": [
          {
            "name": "GitHubSource",
            "actionTypeId": {
              "category": "Source",
              "owner": "ThirdParty",
              "provider": "GitHub"
            }
          }
        ]
      },
      {
        "name": "Test",
        "actions": [
          {
            "name": "RunTests",
            "actionTypeId": {
              "category": "Test",
              "owner": "AWS",
              "provider": "CodeBuild"
            }
          }
        ]
      },
      {
        "name": "Deploy",
        "actions": [
          {
            "name": "DeployToDev",
            "actionTypeId": {
              "category": "Deploy",
              "owner": "AWS",
              "provider": "CloudFormation"
            }
          }
        ]
      }
    ]
  }
}
```

## Monitoring & Validation

### 1. CloudWatch Monitoring
```python
# Add to Lambda function for enhanced monitoring
import boto3
cloudwatch = boto3.client('cloudwatch')

def put_custom_metric(metric_name, value, unit='Count'):
    cloudwatch.put_metric_data(
        Namespace='ProCore/ETL/Dev',
        MetricData=[
            {
                'MetricName': metric_name,
                'Value': value,
                'Unit': unit,
                'Dimensions': [
                    {
                        'Name': 'Service',
                        'Value': '[service-name]'
                    },
                    {
                        'Name': 'Environment',
                        'Value': 'dev'
                    }
                ]
            }
        ]
    )
```

### 2. Data Validation Pipeline
```python
# validation/validate_etl_output.py
def validate_output(output_file_path):
    """Validate ETL output meets quality standards"""
    checks = {
        'record_count': check_record_count,
        'required_fields': check_required_fields,
        'data_types': check_data_types,
        'calculated_fields': check_calculated_fields,
        'business_rules': check_business_rules
    }
    
    results = {}
    for check_name, check_func in checks.items():
        results[check_name] = check_func(output_file_path)
    
    return results
```

## Quick Start Commands

### Deploy Single Service to Dev
```bash
# 1. Package the function
cd procore-unified-etl/v2.0/
zip -r ../../[service]-v2-dev.zip procore-unified-[service]-v2-etl.py

# 2. Deploy to dev
aws lambda update-function-code \
    --function-name procore-unified-[service]-etl-dev \
    --zip-file fileb://[service]-v2-dev.zip

# 3. Test the deployment
aws lambda invoke \
    --function-name procore-unified-[service]-etl-dev \
    --payload '{}' \
    dev-test-response.json

# 4. Check results
cat dev-test-response.json
```

### Bulk Deploy All V2.0 Services
```bash
# Deploy all services to dev environment
for service in budget daily-log incidents inspections observations punch-items rfis submittals prime-contract prime-contract-change-orders prime-contract-invoices-payments; do
    echo "Deploying $service to dev..."
    aws lambda update-function-code \
        --function-name procore-unified-$service-etl-dev \
        --zip-file fileb://lambda-packages/$service-v2.zip
done
```

## Environment Variables Configuration

### Dev Environment Settings
```bash
# Set these in each dev Lambda function
ENVIRONMENT=dev
S3_BUCKET=procore-construction-data-dev-837107980418
LOG_LEVEL=DEBUG
INPUT_PREFIX=customers/Haugland Group LLC
OUTPUT_PREFIX=procore-unified-data/dev
ENABLE_VALIDATION=true
SAMPLE_MODE=true  # Use smaller datasets for faster testing
```

This pipeline ensures:
- ✅ **Fast feedback loop** for development
- ✅ **Automated testing** before deployment
- ✅ **Safe dev environment** isolated from production
- ✅ **Comprehensive monitoring** and validation
- ✅ **Easy rollback** capabilities
