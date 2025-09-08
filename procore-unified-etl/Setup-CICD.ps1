# COMPLETE CI/CD SETUP GUIDE - STEP BY STEP
# Run this script and follow the instructions

Write-Host "🚀 Procore ETL CI/CD Setup Guide" -ForegroundColor Blue
Write-Host "=================================" -ForegroundColor Blue
Write-Host ""

# Check if we're in the right directory
if (!(Test-Path "v2.0")) {
    Write-Host "❌ ERROR: Please run this script from the procore-unified-etl directory" -ForegroundColor Red
    Write-Host "Current directory: $(Get-Location)" -ForegroundColor Red
    exit 1
}

Write-Host "✅ Correct directory detected" -ForegroundColor Green
Write-Host ""

# STEP 1: Check GitHub Setup
Write-Host "STEP 1: GitHub Repository Setup" -ForegroundColor Yellow
Write-Host "================================" -ForegroundColor Yellow

if (Test-Path ".github\workflows\deploy-dev.yml") {
    Write-Host "✅ GitHub Actions workflows are set up" -ForegroundColor Green
} else {
    Write-Host "❌ GitHub Actions workflows not found" -ForegroundColor Red
    Write-Host "Please make sure you've pushed the .github folder to GitHub" -ForegroundColor Red
}

Write-Host ""

# STEP 2: Check AWS CLI
Write-Host "STEP 2: AWS CLI Configuration" -ForegroundColor Yellow
Write-Host "=============================" -ForegroundColor Yellow

try {
    $awsVersion = aws --version 2>&1
    Write-Host "✅ AWS CLI installed: $awsVersion" -ForegroundColor Green
    
    # Check AWS credentials
    try {
        $identity = aws sts get-caller-identity 2>&1 | ConvertFrom-Json
        Write-Host "✅ AWS credentials configured for account: $($identity.Account)" -ForegroundColor Green
    }
    catch {
        Write-Host "❌ AWS credentials not configured" -ForegroundColor Red
        Write-Host "Please run: aws configure" -ForegroundColor Yellow
    }
}
catch {
    Write-Host "❌ AWS CLI not installed" -ForegroundColor Red
    Write-Host "Please install AWS CLI from: https://aws.amazon.com/cli/" -ForegroundColor Yellow
}

Write-Host ""

# STEP 3: Check for Dev S3 Bucket
Write-Host "STEP 3: Dev S3 Bucket Check" -ForegroundColor Yellow
Write-Host "============================" -ForegroundColor Yellow

try {
    aws s3 ls s3://procore-construction-data-dev-837107980418/ 2>&1 | Out-Null
    Write-Host "✅ Dev S3 bucket exists and is accessible" -ForegroundColor Green
}
catch {
    Write-Host "❌ Dev S3 bucket not accessible or doesn't exist" -ForegroundColor Red
    Write-Host "You need to:" -ForegroundColor Yellow
    Write-Host "1. Create bucket: procore-construction-data-dev-837107980418" -ForegroundColor Yellow
    Write-Host "2. Copy sample data from production bucket" -ForegroundColor Yellow
}

Write-Host ""

# STEP 4: Create Dev Lambda Functions
Write-Host "STEP 4: Create Dev Lambda Functions" -ForegroundColor Yellow
Write-Host "====================================" -ForegroundColor Yellow

$services = @("budget", "daily-log", "incidents", "inspections", "observations", "punch-items", "rfis", "submittals")

Write-Host "Available services to create dev functions for:" -ForegroundColor White
foreach ($service in $services) {
    $functionName = "procore-unified-$service-etl-dev"
    try {
        aws lambda get-function --function-name $functionName 2>&1 | Out-Null
        Write-Host "✅ $functionName already exists" -ForegroundColor Green
    }
    catch {
        Write-Host "❌ $functionName needs to be created" -ForegroundColor Red
    }
}

Write-Host ""

# STEP 5: Next Steps
Write-Host "STEP 5: What You Need to Do Next" -ForegroundColor Yellow
Write-Host "=================================" -ForegroundColor Yellow

Write-Host "1. GitHub Secrets Setup:" -ForegroundColor White
Write-Host "   Go to: https://github.com/CRAI-admin/procore-unified-etl/settings/secrets/actions" -ForegroundColor Cyan
Write-Host "   Add these secrets:" -ForegroundColor White
Write-Host "   - AWS_ACCESS_KEY_ID (your AWS access key)" -ForegroundColor Gray
Write-Host "   - AWS_SECRET_ACCESS_KEY (your AWS secret key)" -ForegroundColor Gray
Write-Host "   - AWS_ACCESS_KEY_ID_PROD (same as above for now)" -ForegroundColor Gray
Write-Host "   - AWS_SECRET_ACCESS_KEY_PROD (same as above for now)" -ForegroundColor Gray
Write-Host ""

Write-Host "2. Create Production Environment Protection:" -ForegroundColor White
Write-Host "   Go to: https://github.com/CRAI-admin/procore-unified-etl/settings/environments" -ForegroundColor Cyan
Write-Host "   - Create environment named: production" -ForegroundColor Gray
Write-Host "   - Enable 'Required reviewers' and add yourself" -ForegroundColor Gray
Write-Host ""

Write-Host "3. Create Dev S3 Bucket (if needed):" -ForegroundColor White
Write-Host "   aws s3 mb s3://procore-construction-data-dev-837107980418" -ForegroundColor Gray
Write-Host ""

Write-Host "4. Create Dev Lambda Functions:" -ForegroundColor White
Write-Host "   For each service you want to test, create a dev function:" -ForegroundColor Gray
Write-Host "   - Function name: procore-unified-[service]-etl-dev" -ForegroundColor Gray
Write-Host "   - Runtime: Python 3.9" -ForegroundColor Gray
Write-Host "   - Memory: 3008 MB" -ForegroundColor Gray
Write-Host "   - Timeout: 15 minutes (900 seconds)" -ForegroundColor Gray
Write-Host ""

Write-Host "5. Test the Setup:" -ForegroundColor White
Write-Host "   After completing steps 1-4:" -ForegroundColor Gray
Write-Host "   - Make a small change to any v2.0 file" -ForegroundColor Gray
Write-Host "   - Commit and push to GitHub" -ForegroundColor Gray
Write-Host "   - Check GitHub Actions tab to see auto-deployment" -ForegroundColor Gray
Write-Host ""

# Create a simple AWS CLI commands file
Write-Host "CREATING HELPER COMMANDS FILE..." -ForegroundColor Blue

$commands = @"
# AWS CLI Commands to Set Up Dev Environment

# 1. Create dev S3 bucket
aws s3 mb s3://procore-construction-data-dev-837107980418

# 2. Copy sample data (replace with your actual files)
aws s3 cp s3://procore-construction-data-837107980418/customers/ s3://procore-construction-data-dev-837107980418/customers/ --recursive

# 3. Create a dev Lambda function (example for budget service)
aws lambda create-function \
    --function-name procore-unified-budget-etl-dev \
    --runtime python3.9 \
    --role arn:aws:iam::837107980418:role/lambda-execution-role \
    --handler lambda_function.lambda_handler \
    --zip-file fileb://dummy.zip \
    --memory-size 3008 \
    --timeout 900 \
    --environment Variables='{\"ENVIRONMENT\":\"dev\",\"S3_BUCKET\":\"procore-construction-data-dev-837107980418\",\"LOG_LEVEL\":\"DEBUG\"}'

# 4. Update function code (after creating it)
aws lambda update-function-code \
    --function-name procore-unified-budget-etl-dev \
    --zip-file fileb://budget-deployment.zip

# Note: You'll need to create these functions for each service you want to test
"@

$commands | Out-File "AWS-SETUP-COMMANDS.txt" -Encoding UTF8

Write-Host "✅ Created AWS-SETUP-COMMANDS.txt with helper commands" -ForegroundColor Green
Write-Host ""

Write-Host "🎉 SETUP SUMMARY" -ForegroundColor Green
Write-Host "================" -ForegroundColor Green
Write-Host "Your CI/CD files are ready! Complete the manual steps above and you'll have:" -ForegroundColor White
Write-Host "✅ Automatic deployment to dev when you push code" -ForegroundColor Green
Write-Host "✅ Manual deployment to production with approval" -ForegroundColor Green
Write-Host "✅ Testing and validation before deployment" -ForegroundColor Green
Write-Host "✅ Safe, isolated development environment" -ForegroundColor Green
Write-Host ""
Write-Host "Questions? Check the DEV-PIPELINE-GUIDE.md file for detailed explanations!" -ForegroundColor Cyan
