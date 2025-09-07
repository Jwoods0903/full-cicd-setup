# PowerShell Deploy Script for Procore ETL Lambda Functions
# Usage: .\Deploy-ToDev.ps1 [ServiceName] or .\Deploy-ToDev.ps1 -All

param(
    [Parameter(Position=0)]
    [string]$ServiceName,
    
    [switch]$All,
    [switch]$Test,
    [switch]$Logs,
    [switch]$Help
)

# Configuration
$AWS_REGION = "us-east-1"
$DEV_BUCKET = "procore-construction-data-dev-837107980418"
$LAMBDA_LAYER = "arn:aws:lambda:us-east-1:837107980418:layer:openpyxl:latest"
$EXECUTION_ROLE = "arn:aws:iam::837107980418:role/lambda-execution-role"

# Available services
$SERVICES = @(
    "budget",
    "daily-log", 
    "incidents",
    "inspections",
    "observations",
    "punch-items",
    "rfis",
    "submittals",
    "prime-contract",
    "prime-contract-change-orders",
    "prime-contract-invoices-payments",
    "specification",
    "projects-payments",
    "projects-owner-invoices",
    "meeting",
    "photo"
)

Write-Host "🚀 Procore ETL Dev Deployment Script" -ForegroundColor Blue
Write-Host "==================================================" -ForegroundColor Blue

function Deploy-Service {
    param([string]$Service)
    
    $FunctionName = "procore-unified-$Service-etl-dev"
    $SourceFile = "procore-unified-etl\v2.0\procore-unified-$Service-v2-etl.py"
    
    Write-Host "📦 Deploying $Service..." -ForegroundColor Yellow
    
    # Check if source file exists
    if (!(Test-Path $SourceFile)) {
        Write-Host "❌ Source file not found: $SourceFile" -ForegroundColor Red
        return $false
    }
    
    # Create temporary package directory
    $TempDir = "temp_${Service}_package"
    if (Test-Path $TempDir) { Remove-Item $TempDir -Recurse -Force }
    New-Item -ItemType Directory -Path $TempDir | Out-Null
    
    # Copy the Lambda function
    Copy-Item $SourceFile "$TempDir\lambda_function.py"
    
    # Create requirements.txt
    @"
pandas==2.0.3
openpyxl==3.1.2
boto3==1.26.137
"@ | Out-File "$TempDir\requirements.txt" -Encoding UTF8
    
    # Create deployment package
    $ZipFile = "${Service}-deployment.zip"
    Compress-Archive -Path "$TempDir\*" -DestinationPath $ZipFile -Force
    
    # Check if Lambda function exists
    try {
        aws lambda get-function --function-name $FunctionName --region $AWS_REGION 2>$null | Out-Null
        $FunctionExists = $true
    }
    catch {
        $FunctionExists = $false
    }
    
    if ($FunctionExists) {
        Write-Host "🔄 Updating existing function: $FunctionName" -ForegroundColor Blue
        
        # Update function code
        aws lambda update-function-code `
            --function-name $FunctionName `
            --zip-file "fileb://$ZipFile" `
            --region $AWS_REGION | Out-Null
            
        # Update configuration
        $EnvVars = '{"ENVIRONMENT":"dev","S3_BUCKET":"' + $DEV_BUCKET + '","LOG_LEVEL":"DEBUG"}'
        aws lambda update-function-configuration `
            --function-name $FunctionName `
            --runtime python3.9 `
            --handler lambda_function.lambda_handler `
            --memory-size 3008 `
            --timeout 900 `
            --layers $LAMBDA_LAYER `
            --environment "Variables=$EnvVars" `
            --region $AWS_REGION | Out-Null
    }
    else {
        Write-Host "🆕 Creating new function: $FunctionName" -ForegroundColor Blue
        
        # Create new function
        $EnvVars = '{"ENVIRONMENT":"dev","S3_BUCKET":"' + $DEV_BUCKET + '","LOG_LEVEL":"DEBUG"}'
        aws lambda create-function `
            --function-name $FunctionName `
            --runtime python3.9 `
            --role $EXECUTION_ROLE `
            --handler lambda_function.lambda_handler `
            --zip-file "fileb://$ZipFile" `
            --memory-size 3008 `
            --timeout 900 `
            --layers $LAMBDA_LAYER `
            --environment "Variables=$EnvVars" `
            --region $AWS_REGION | Out-Null
    }
    
    # Test the function
    Write-Host "🧪 Testing function..." -ForegroundColor Blue
    $TestResponse = "${Service}-test-response.json"
    aws lambda invoke `
        --function-name $FunctionName `
        --payload '{}' `
        --region $AWS_REGION `
        $TestResponse | Out-Null
        
    # Check response
    if ((Get-Content $TestResponse -Raw -ErrorAction SilentlyContinue) -match '"statusCode": 200') {
        Write-Host "✅ $Service deployed and tested successfully!" -ForegroundColor Green
    }
    else {
        Write-Host "⚠️ $Service deployed but test results need review" -ForegroundColor Yellow
        Write-Host "Check $TestResponse for details"
    }
    
    # Cleanup
    Remove-Item $TempDir -Recurse -Force
    Remove-Item $ZipFile -Force
    
    return $true
}

function Deploy-AllServices {
    Write-Host "📋 Deploying all services to dev environment..." -ForegroundColor Blue
    
    $SuccessCount = 0
    $TotalCount = $SERVICES.Length
    
    foreach ($Service in $SERVICES) {
        if (Deploy-Service $Service) {
            $SuccessCount++
        }
        Write-Host "---"
    }
    
    Write-Host "🎉 Deployment Summary: $SuccessCount/$TotalCount services deployed successfully" -ForegroundColor Green
}

function Test-Service {
    param([string]$Service)
    
    $FunctionName = "procore-unified-$Service-etl-dev"
    
    Write-Host "🧪 Testing $Service..." -ForegroundColor Blue
    
    $TestResult = "${Service}-test-result.json"
    aws lambda invoke `
        --function-name $FunctionName `
        --payload '{}' `
        --region $AWS_REGION `
        $TestResult
        
    Write-Host "Test completed. Check $TestResult for results." -ForegroundColor Green
}

function Show-Logs {
    param([string]$Service)
    
    $FunctionName = "procore-unified-$Service-etl-dev"
    $LogGroup = "/aws/lambda/$FunctionName"
    
    Write-Host "📋 Recent logs for $Service:" -ForegroundColor Blue
    
    # Get the latest log stream
    $LogStream = aws logs describe-log-streams `
        --log-group-name $LogGroup `
        --order-by LastEventTime `
        --descending `
        --max-items 1 `
        --region $AWS_REGION `
        --query 'logStreams[0].logStreamName' `
        --output text
    
    if ($LogStream -and $LogStream -ne "None") {
        aws logs get-log-events `
            --log-group-name $LogGroup `
            --log-stream-name $LogStream `
            --region $AWS_REGION `
            --query 'events[*].message' `
            --output text
    }
    else {
        Write-Host "No logs found for $Service" -ForegroundColor Yellow
    }
}

function Show-Help {
    Write-Host "Procore ETL Dev Deployment Script" -ForegroundColor Green
    Write-Host ""
    Write-Host "Usage:"
    Write-Host "  .\Deploy-ToDev.ps1 [ServiceName]     Deploy specific service to dev"
    Write-Host "  .\Deploy-ToDev.ps1 -All              Deploy all services to dev"
    Write-Host "  .\Deploy-ToDev.ps1 [ServiceName] -Test   Test a deployed service"
    Write-Host "  .\Deploy-ToDev.ps1 [ServiceName] -Logs   View recent logs for a service"
    Write-Host "  .\Deploy-ToDev.ps1 -Help             Show this help message"
    Write-Host ""
    Write-Host "Available services:"
    $SERVICES | ForEach-Object { Write-Host "  $_" }
}

# Main script logic
if ($Help) {
    Show-Help
}
elseif ($All) {
    Deploy-AllServices
}
elseif ($Test -and $ServiceName) {
    Test-Service $ServiceName
}
elseif ($Logs -and $ServiceName) {
    Show-Logs $ServiceName
}
elseif ($ServiceName) {
    if ($SERVICES -contains $ServiceName) {
        Deploy-Service $ServiceName
    }
    else {
        Write-Host "❌ Unknown service: $ServiceName" -ForegroundColor Red
        Write-Host "Available services: $($SERVICES -join ', ')"
        Write-Host "Use '.\Deploy-ToDev.ps1 -Help' for more information"
    }
}
else {
    Show-Help
}

Write-Host "🏁 Deployment script completed" -ForegroundColor Blue
