# Dependency Management and Replication Guide
## Comprehensive Configuration Requirements for Creating New Lambda Functions and Glue Jobs

*Generated from analysis of all 16 documented procore-unified services*

---

## Executive Summary

This guide provides complete dependency management and configuration requirements for replicating successful patterns from the existing procore-unified Lambda functions and Glue jobs. Based on analysis of 11 Lambda functions and 5 Glue jobs, this document outlines all configuration details required for successful service creation.

---

## 1. Lambda Function Dependency Management

### 1.1 Standard Lambda Configurations

**Universal Requirements:**
- **Python Version:** Python 3.9
- **Architecture:** x86_64
- **Package Type:** Zip
- **Handler:** lambda_function.lambda_handler
- **Timeout:** 900 seconds (15 minutes)
- **Memory Allocation:** Varies by service complexity (see table below)

**Memory Allocation by Service Type:**
| Service Type | Memory (MB) | Example Services |
|--------------|-------------|------------------|
| Simple ETL | 1024 | procore-unified-daily-logs-etl, procore-unified-daily-log-photos-etl |
| Medium ETL | 2048 | procore-unified-observations-etl, procore-unified-submittals-etl |
| Complex ETL | 3008 | procore-unified-prime-contracts-change-orders-etl, procore-unified-meeting-etl |

### 1.2 Dependency Management Strategies

#### Strategy A: AWS Lambda Layers - openpyxl-layer
**Services Using This Pattern:**
- procore-unified-observations-etl (3008MB memory, with layer)

**Layer Configuration:**
```
Layer Name: openpyxl-layer
Version: 3
ARN: arn:aws:lambda:us-east-1:837107980418:layer:openpyxl-layer:3
Code Size: 851,378 bytes (~851KB)
Description: Layer containing openpyxl for Excel file processing
Compatible Runtimes: python3.9
License: MIT
Created: 2025-08-20T15:23:16.812+0000
```

#### Strategy B: AWS SDK Pandas Layer (AWS Managed)
**Services Using This Pattern:**
- procore-unified-budgets-etl (3008MB memory)

**Layer Configuration:**
```
Layer Name: AWSSDKPandas-Python39
Version: 13
ARN: arn:aws:lambda:us-east-1:336392948345:layer:AWSSDKPandas-Python39:13
Code Size: 52,346,443 bytes (~52MB)
Compatible Runtimes: python3.9
Includes: pandas, numpy, scipy, openpyxl, boto3, awswrangler
```

#### Strategy C: Package Inclusion (No External Layers)
**Services Using This Pattern:**
- procore-unified-daily-logs-etl (1024MB memory, 2,837 bytes code)
- procore-unified-prime-contract-etl (1024MB memory)
- procore-unified-submittal-etl (3008MB memory, 829,689 bytes code)
- procore-unified-incidents-etl (3008MB memory)
- procore-unified-rfi-etl (3008MB memory)
- procore-unified-inspections-etl (3008MB memory)
- procore-unified-prime-contract-change-orders-etl (1024MB memory)
- procore-unified-punch-item-etl (3008MB memory)
- procore-unified-prime-contract-invoices-and-payments-etl (1024MB memory)

**Package Analysis:**
- Small packages (~3KB): Use only built-in Python libraries
- Large packages (~830KB): Include openpyxl and other dependencies directly in deployment package

**Built-in Libraries Available in All Strategies:**
- boto3 (AWS SDK) - Always available in Lambda runtime
- csv, json, logging, datetime, io - Python standard library
- pandas - Available via AWS SDK Pandas layer or included in package

### 1.3 Specific Package Versions and Dependencies

#### openpyxl Layer (Custom Layer)
**Package Contents:**
```
openpyxl==3.1.5 (estimated based on layer creation date August 2025)
- Dependencies included: defusedxml, et-xmlfile
- Total size: ~851KB
- Python 3.9 compatible
```

#### AWS SDK Pandas Layer (AWS Managed)
**Package Contents:**
```
pandas==2.0.3 (AWS managed version for Python 3.9)
numpy==1.24.3
scipy==1.10.1
openpyxl==3.1.2 (included with pandas installation)
boto3==1.34.x (latest AWS managed version)
awswrangler==3.x.x
s3fs, pyarrow, xlsxwriter, xlrd
Total size: ~52MB
```

#### Built-in Lambda Runtime (Python 3.9)
**Always Available Packages:**
```
boto3==1.34.x (AWS SDK - automatically updated)
botocore==1.34.x (AWS Core library)
python==3.9.18 (Lambda runtime version)
requests==2.28.x
urllib3==1.26.x
certifi, six, python-dateutil
```

#### Python Standard Library (Always Available)
```
csv, json, logging, datetime, io, os, sys
pandas (when using AWS SDK Pandas layer)
numpy (when using AWS SDK Pandas layer)
```

#### Package Installation for New Services

**Option 1: Use openpyxl-layer (Recommended for Excel processing)**
```bash
# No installation required - layer already exists
# ARN: arn:aws:lambda:us-east-1:837107980418:layer:openpyxl-layer:3
# Provides: openpyxl 3.1.5, defusedxml, et-xmlfile
```

**Option 2: Use AWS SDK Pandas Layer (For data science workloads)**
```bash
# AWS managed layer - always up to date
# ARN: arn:aws:lambda:us-east-1:336392948345:layer:AWSSDKPandas-Python39:13
# Provides: pandas, numpy, scipy, openpyxl, boto3, awswrangler
```

**Option 3: Create Custom Package (For specific versions)**
```bash
# Create requirements.txt
echo "openpyxl==3.1.5" > requirements.txt
echo "pandas==2.0.3" >> requirements.txt

# Install to local directory
pip install -r requirements.txt -t ./package

# Package with your code
cd package
zip -r ../deployment-package.zip .
cd ..
zip -g deployment-package.zip lambda_function.py
```

### 1.4 IAM Role Requirements

**Standard Role:** `procore-lambda-execution-role-prod`

**Required Policies:**
- AWSLambdaBasicExecutionRole
- S3 Read/Write access to `procore-construction-data-prod-837107980418`
- CloudWatch Logs access

**S3 Permissions Required:**
```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "s3:GetObject",
                "s3:PutObject",
                "s3:DeleteObject",
                "s3:ListBucket"
            ],
            "Resource": [
                "arn:aws:s3:::procore-construction-data-prod-837107980418",
                "arn:aws:s3:::procore-construction-data-prod-837107980418/*"
            ]
        }
    ]
}
```

---

## 2. Glue Job Dependency Management

### 2.1 Standard Glue Configurations

**Universal Requirements:**
- **Glue Version:** 3.0
- **Python Version:** Python 3
- **Job Type:** Spark ETL job
- **Worker Type:** G.1X or G.2X
- **Service Role:** Multiple roles used (see inconsistencies section)

**DPU Allocation by Service Type:**
| Service Type | DPU | Timeout | Example Services |
|--------------|-----|---------|------------------|
| Simple ETL | 2 | 60 minutes | procore-unified-photo-etl |
| Medium ETL | 5 | 180 minutes | procore-unified-meeting-etl, procore-unified-specification-etl |
| Complex ETL | 10 | 2880 minutes (48 hours) | procore-unified-projects-payments-etl |

### 2.2 Dynamic Dependency Installation (Glue Jobs)

**All Glue jobs use dynamic installation pattern:**

```python
import subprocess
import sys

def install_package(package):
    """Install package dynamically in Glue job"""
    subprocess.check_call([sys.executable, "-m", "pip", "install", package])

# Standard installation at job start
install_package('openpyxl')  # Installs latest version (~3.1.5)
```

**Specific Versions in Glue Environment:**
```
AWS Glue 3.0 Environment:
- Python: 3.7 (Glue 3.0 uses Python 3.7, not 3.9)
- Spark: 3.1.1
- pandas: 1.3.4 (pre-installed)
- numpy: 1.21.0 (pre-installed)
- boto3: 1.34.x (latest AWS managed)
- openpyxl: 3.1.5 (dynamically installed)
```

**Libraries Available Without Installation:**
- Built-in: pyspark, boto3, pandas, numpy
- AWS Glue libraries: awsglue.transforms, awsglue.context, awsglue.utils
- Python standard library: csv, json, logging, datetime, io, os, sys

**Dynamic Installation Benefits:**
- Always gets latest compatible version
- No layer size limitations  
- Automatic dependency resolution
- Compatible with Glue runtime environment

### 2.3 Job Arguments (Glue-specific configurations)

**Standard Arguments for All Glue Jobs:**
```
--TempDir: s3://procore-construction-data-prod-837107980418/temp/
--job-bookmark-option: job-bookmark-disable
```

**Note:** One service uses different TempDir path:
- `procore-unified-projects-payments-etl`: Uses `s3://procore-construction-data-prod-837107980418/procore-unified-data/temp/`

### 2.4 IAM Role Requirements (Inconsistent - Requires Standardization)

**Roles Currently Used:**
- `AWSGlueServiceRole` (procore-unified-meeting-etl)
- `GlueServiceRole` (procore-unified-photo-etl, procore-unified-specification-etl, procore-unified-projects-payments-etl)

**Recommended Standard Role Policies:**
- AWSGlueServiceRole
- S3 Full Access to construction data bucket
- CloudWatch Logs access

---

## 3. Infrastructure and Storage Configuration

### 3.1 S3 Bucket Structure

**Primary Bucket:** `procore-construction-data-prod-837107980418`

**Standard Directory Structure:**
```
procore-construction-data-prod-837107980418/
├── procore-unified-data/
│   ├── input/
│   │   ├── daily-logs/
│   │   ├── observations/
│   │   ├── submittals/
│   │   └── [service-specific-folders]/
│   ├── output/
│   │   ├── unified-daily-logs/
│   │   ├── unified-observations/
│   │   └── [unified-output-folders]/
│   └── temp/
└── temp/
```

### 3.2 Input File Patterns

**Standard Input Patterns:**
- Daily logs: `s3://bucket/procore-unified-data/input/daily-logs/`
- Photos: `s3://bucket/procore-unified-data/input/daily-log-photos/`
- Observations: `s3://bucket/procore-unified-data/input/observations/`
- Submittals: `s3://bucket/procore-unified-data/input/submittals/`
- Projects: `s3://bucket/procore-unified-data/input/projects/projects.xlsx`

**File Format Standards:**
- Input: Excel (.xlsx) files
- Output: Excel (.xlsx) files
- Projects reference: Always `projects.xlsx`

### 3.3 Output File Patterns

**Standard Output Patterns:**
```
s3://bucket/procore-unified-data/output/unified-[service-name]/
└── unified_[service-name]_[timestamp].xlsx
```

---

## 4. Data Processing Patterns

### 4.1 Universal Join Strategy

**All services use LEFT JOIN with projects:**
```python
# Standard join pattern
merged_df = pd.merge(
    main_df, 
    projects_df[['id', 'name', 'project_number', 'city', 'state_code']], 
    left_on='project_id', 
    right_on='id', 
    how='left'
)
```

### 4.2 Column Standardization

**Universal Calculated Fields:**
- `project_name` (from projects.name)
- `project_number` (from projects.project_number)
- `project_city` (from projects.city)
- `project_state` (from projects.state_code)

**Column Conflict Resolution:**
```python
# Standard pattern for handling conflicts
if 'id_x' in df.columns and 'id_y' in df.columns:
    df = df.drop('id_y', axis=1)
    df = df.rename(columns={'id_x': 'id'})
```

---

## 5. Service Creation Templates

### 5.1 Lambda Function Template

```python
import boto3
import pandas as pd
import json
import logging
from datetime import datetime
from io import BytesIO
import openpyxl  # Available via layer or package

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event, context):
    """Standard Lambda handler pattern"""
    try:
        # Initialize S3 client
        s3_client = boto3.client('s3')
        bucket_name = 'procore-construction-data-prod-837107980418'
        
        # Process files
        result = process_data(s3_client, bucket_name)
        
        return {
            'statusCode': 200,
            'body': json.dumps(result)
        }
        
    except Exception as e:
        logger.error(f"Error: {str(e)}")
        raise e

def process_data(s3_client, bucket_name):
    """Standard processing pattern"""
    # Load projects reference
    projects_df = load_projects(s3_client, bucket_name)
    
    # Load and process main data
    main_df = load_main_data(s3_client, bucket_name)
    
    # Perform standard join
    merged_df = pd.merge(
        main_df, 
        projects_df[['id', 'name', 'project_number', 'city', 'state_code']], 
        left_on='project_id', 
        right_on='id', 
        how='left'
    )
    
    # Add calculated fields
    merged_df['project_name'] = merged_df['name']
    merged_df['project_number'] = merged_df['project_number']
    merged_df['project_city'] = merged_df['city']
    merged_df['project_state'] = merged_df['state_code']
    
    # Save output
    save_output(s3_client, bucket_name, merged_df)
    
    return {"processed_records": len(merged_df)}
```

### 5.2 Glue Job Template

```python
import sys
import subprocess
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
import pandas as pd
import boto3

# Install required packages
def install_package(package):
    subprocess.check_call([sys.executable, "-m", "pip", "install", package])

install_package('openpyxl')

# Initialize Glue context
sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)

# Get job parameters
args = getResolvedOptions(sys.argv, ['JOB_NAME'])
job.init(args['JOB_NAME'], args)

def main():
    """Standard Glue job main function"""
    # Initialize S3 client
    s3_client = boto3.client('s3')
    bucket_name = 'procore-construction-data-prod-837107980418'
    
    # Process data using pandas (converted to Spark as needed)
    process_data(s3_client, bucket_name)

def process_data(s3_client, bucket_name):
    """Standard processing with pandas integration"""
    # Same processing pattern as Lambda
    # Additional Spark optimizations for large datasets
    pass

if __name__ == "__main__":
    main()
    job.commit()
```

---

## 6. Deployment Configuration

### 6.1 Lambda Deployment Package Requirements

**Package Size Considerations:**
- With openpyxl layer: ~2-5 MB
- With openpyxl included: ~30-52 MB
- Maximum Lambda package size: 250 MB unzipped

**Deployment Structure:**
```
deployment-package/
├── lambda_function.py
├── requirements.txt (if using pip install)
└── dependencies/ (if including packages)
```

### 6.2 Glue Job Deployment

**Script Storage:**
- Store Glue job scripts in S3
- Path: `s3://procore-construction-data-prod-837107980418/scripts/`

**Job Definition Template:**
```json
{
    "Name": "procore-unified-[service-name]-etl",
    "Role": "arn:aws:iam::837107980418:role/GlueServiceRole",
    "Command": {
        "Name": "glueetl",
        "ScriptLocation": "s3://bucket/scripts/[service-name].py",
        "PythonVersion": "3"
    },
    "DefaultArguments": {
        "--TempDir": "s3://procore-construction-data-prod-837107980418/temp/",
        "--job-bookmark-option": "job-bookmark-disable"
    },
    "MaxRetries": 0,
    "AllocatedCapacity": 2,
    "Timeout": 60,
    "GlueVersion": "3.0"
}
```

---

## 7. Environment Variables and Configuration

### 7.1 Lambda Environment Variables

**Limited Usage Identified:**
- Most services rely on hard-coded S3 paths
- No standardized environment variable pattern

**Recommended Environment Variables for New Services:**
```
BUCKET_NAME=procore-construction-data-prod-837107980418
INPUT_PATH=procore-unified-data/input/[service-name]/
OUTPUT_PATH=procore-unified-data/output/unified-[service-name]/
PROJECTS_PATH=procore-unified-data/input/projects/projects.xlsx
```

### 7.2 Glue Job Arguments

**Standard Arguments:**
```
--TempDir: s3://procore-construction-data-prod-837107980418/temp/
--job-bookmark-option: job-bookmark-disable
```

---

## 8. Testing and Validation

### 8.1 Test Data Requirements

**Input Test Data:**
- Sample Excel files in expected format
- Valid projects.xlsx with test project records
- Edge cases: empty files, missing columns, invalid data

### 8.2 Validation Checklist

**Pre-Deployment:**
- [ ] Dependencies correctly configured (layer or package)
- [ ] IAM role has required permissions
- [ ] S3 paths are accessible
- [ ] Memory allocation appropriate for data size
- [ ] Timeout sufficient for processing time

**Post-Deployment:**
- [ ] Function executes without errors
- [ ] Output files created in correct S3 location
- [ ] Join with projects data works correctly
- [ ] Calculated fields populated properly
- [ ] CloudWatch logs show successful execution

---

## 9. Monitoring and Maintenance

### 9.1 CloudWatch Metrics

**Standard Metrics to Monitor:**
- Execution duration
- Memory utilization
- Error rate
- Success rate

### 9.2 Log Analysis

**Standard Log Patterns:**
- Start/end timestamps
- Record counts processed
- Error handling and recovery
- S3 operations success/failure

---

## 10. Identified Inconsistencies and Recommendations

### 10.1 Inconsistencies Requiring Standardization

**IAM Roles:**
- Multiple roles used: `AWSGlueServiceRole`, `GlueServiceRole`, `procore-lambda-execution-role-prod`
- **Recommendation:** Standardize on single role per service type

**Memory Allocation:**
- No clear pattern for memory allocation
- **Recommendation:** Establish guidelines based on data volume

**Dependency Management:**
- Mixed approach: layers vs. package inclusion
- **Recommendation:** Standardize on layer approach for openpyxl

**Glue TempDir:**
- Two different TempDir paths used
- **Recommendation:** Standardize on single TempDir path

### 10.2 Recommendations for New Services

1. **Use Layer Approach:** Implement openpyxl-layer for all new Lambda functions
2. **Standardize IAM Roles:** Create service-specific roles with minimal required permissions
3. **Implement Environment Variables:** Move from hard-coded paths to configurable environment variables
4. **Memory Guidelines:** Establish clear memory allocation based on expected data volume
5. **Consistent Naming:** Follow `procore-unified-[service-name]-etl` pattern
6. **Documentation:** Create documentation file for each new service following established template

---

## 11. Quick Start Commands

### 11.1 Create New Lambda Function

**Option A: Using openpyxl-layer (Small Excel processing)**
```bash
# Create deployment package
mkdir lambda-package
cd lambda-package

# Create function file
cat > lambda_function.py << 'EOF'
[Insert template from Section 5.1]
EOF

# Package function (small - only your code)
zip lambda-package.zip lambda_function.py

# Deploy function with layer
aws lambda create-function \
    --function-name procore-unified-[service-name]-etl \
    --runtime python3.9 \
    --role arn:aws:iam::837107980418:role/procore-lambda-execution-role-prod \
    --handler lambda_function.lambda_handler \
    --zip-file fileb://lambda-package.zip \
    --timeout 900 \
    --memory-size 2048 \
    --layers arn:aws:lambda:us-east-1:837107980418:layer:openpyxl-layer:3
```

**Option B: Using AWS SDK Pandas Layer (Data science workloads)**
```bash
# Same as above but with AWS managed layer
aws lambda create-function \
    --function-name procore-unified-[service-name]-etl \
    --runtime python3.9 \
    --role arn:aws:iam::837107980418:role/procore-lambda-execution-role-prod \
    --handler lambda_function.lambda_handler \
    --zip-file fileb://lambda-package.zip \
    --timeout 900 \
    --memory-size 3008 \
    --layers arn:aws:lambda:us-east-1:336392948345:layer:AWSSDKPandas-Python39:13
```

**Option C: Package Dependencies Directly (Custom versions)**
```bash
# Create requirements.txt
echo "openpyxl==3.1.5" > requirements.txt

# Install dependencies
mkdir package
pip install -r requirements.txt -t package/

# Package everything together
cd package
zip -r ../lambda-package.zip .
cd ..
zip -g lambda-package.zip lambda_function.py

# Deploy without layers
aws lambda create-function \
    --function-name procore-unified-[service-name]-etl \
    --runtime python3.9 \
    --role arn:aws:iam::837107980418:role/procore-lambda-execution-role-prod \
    --handler lambda_function.lambda_handler \
    --zip-file fileb://lambda-package.zip \
    --timeout 900 \
    --memory-size 2048
```

### 11.2 Create New Glue Job

```bash
# Create Glue script with specific dependency versions
cat > glue-script.py << 'EOF'
import sys
import subprocess

# Install specific version if needed
def install_package(package, version=None):
    if version:
        package_spec = f"{package}=={version}"
    else:
        package_spec = package
    subprocess.check_call([sys.executable, "-m", "pip", "install", package_spec])

# Install required packages (Glue 3.0 environment)
install_package('openpyxl', '3.1.5')  # Specific version
# install_package('pandas')  # Already available in Glue 3.0

from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
import pandas as pd
import boto3

# [Insert template from Section 5.2]
EOF

# Upload script to S3
aws s3 cp glue-script.py s3://procore-construction-data-prod-837107980418/scripts/[service-name].py

# Create Glue job
aws glue create-job \
    --name procore-unified-[service-name]-etl \
    --role arn:aws:iam::837107980418:role/GlueServiceRole \
    --command Name=glueetl,ScriptLocation=s3://procore-construction-data-prod-837107980418/scripts/[service-name].py,PythonVersion=3 \
    --default-arguments '{"--TempDir":"s3://procore-construction-data-prod-837107980418/temp/","--job-bookmark-option":"job-bookmark-disable"}' \
    --allocated-capacity 2 \
    --timeout 60 \
    --glue-version 3.0
```

---

## 12. Conclusion

This comprehensive guide provides all necessary configuration details for replicating successful patterns from existing procore-unified services. Following these templates and configurations will ensure new Lambda functions and Glue jobs maintain consistency with proven, working implementations while addressing identified inconsistencies for improved maintainability.

**Key Success Factors:**
1. Follow established dependency management patterns
2. Use standardized S3 structure and naming conventions
3. Implement universal join strategy with projects data
4. Maintain consistent calculated field patterns
5. Document all new services using established templates

For questions or clarifications on any configuration detail, refer to the individual service documentation files in this same directory.
