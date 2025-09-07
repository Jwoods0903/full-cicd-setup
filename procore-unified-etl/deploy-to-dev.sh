#!/bin/bash

# Quick Deploy Script for Procore ETL Lambda Functions
# Usage: ./deploy-to-dev.sh [service-name] or ./deploy-to-dev.sh all

set -e

# Configuration
AWS_REGION="us-east-1"
DEV_BUCKET="procore-construction-data-dev-837107980418"
LAMBDA_LAYER="arn:aws:lambda:us-east-1:837107980418:layer:openpyxl:latest"

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🚀 Procore ETL Dev Deployment Script${NC}"
echo "=================================================="

# Available services
SERVICES=(
    "budget"
    "daily-log" 
    "incidents"
    "inspections"
    "observations"
    "punch-items"
    "rfis"
    "submittals"
    "prime-contract"
    "prime-contract-change-orders"
    "prime-contract-invoices-payments"
    "specification"
    "projects-payments"
    "projects-owner-invoices"
    "meeting"
    "photo"
)

# Function to deploy a single service
deploy_service() {
    local service=$1
    local function_name="procore-unified-${service}-etl-dev"
    local source_file="procore-unified-etl/v2.0/procore-unified-${service}-v2-etl.py"
    
    echo -e "${YELLOW}📦 Deploying ${service}...${NC}"
    
    # Check if source file exists
    if [[ ! -f "$source_file" ]]; then
        echo -e "${RED}❌ Source file not found: $source_file${NC}"
        return 1
    fi
    
    # Create temporary package directory
    local temp_dir="temp_${service}_package"
    mkdir -p "$temp_dir"
    
    # Copy the Lambda function
    cp "$source_file" "$temp_dir/lambda_function.py"
    
    # Create requirements.txt if needed
    cat > "$temp_dir/requirements.txt" << EOF
pandas==2.0.3
openpyxl==3.1.2
boto3==1.26.137
EOF
    
    # Create deployment package
    cd "$temp_dir"
    zip -r "../${service}-deployment.zip" .
    cd ..
    
    # Check if Lambda function exists
    if aws lambda get-function --function-name "$function_name" --region "$AWS_REGION" >/dev/null 2>&1; then
        echo -e "${BLUE}🔄 Updating existing function: $function_name${NC}"
        
        # Update function code
        aws lambda update-function-code \
            --function-name "$function_name" \
            --zip-file "fileb://${service}-deployment.zip" \
            --region "$AWS_REGION" >/dev/null
            
        # Update configuration
        aws lambda update-function-configuration \
            --function-name "$function_name" \
            --runtime python3.9 \
            --handler lambda_function.lambda_handler \
            --memory-size 3008 \
            --timeout 900 \
            --layers "$LAMBDA_LAYER" \
            --environment Variables="{ENVIRONMENT=dev,S3_BUCKET=$DEV_BUCKET,LOG_LEVEL=DEBUG}" \
            --region "$AWS_REGION" >/dev/null
    else
        echo -e "${BLUE}🆕 Creating new function: $function_name${NC}"
        
        # Create new function
        aws lambda create-function \
            --function-name "$function_name" \
            --runtime python3.9 \
            --role "arn:aws:iam::837107980418:role/lambda-execution-role" \
            --handler lambda_function.lambda_handler \
            --zip-file "fileb://${service}-deployment.zip" \
            --memory-size 3008 \
            --timeout 900 \
            --layers "$LAMBDA_LAYER" \
            --environment Variables="{ENVIRONMENT=dev,S3_BUCKET=$DEV_BUCKET,LOG_LEVEL=DEBUG}" \
            --region "$AWS_REGION" >/dev/null
    fi
    
    # Test the function
    echo -e "${BLUE}🧪 Testing function...${NC}"
    aws lambda invoke \
        --function-name "$function_name" \
        --payload '{}' \
        --region "$AWS_REGION" \
        "${service}-test-response.json" >/dev/null
        
    # Check response
    if grep -q '"statusCode": 200' "${service}-test-response.json" 2>/dev/null; then
        echo -e "${GREEN}✅ ${service} deployed and tested successfully!${NC}"
    else
        echo -e "${YELLOW}⚠️  ${service} deployed but test results need review${NC}"
        echo "Check ${service}-test-response.json for details"
    fi
    
    # Cleanup
    rm -rf "$temp_dir"
    rm "${service}-deployment.zip"
}

# Function to deploy all services
deploy_all() {
    echo -e "${BLUE}📋 Deploying all services to dev environment...${NC}"
    
    local success_count=0
    local total_count=${#SERVICES[@]}
    
    for service in "${SERVICES[@]}"; do
        if deploy_service "$service"; then
            ((success_count++))
        fi
        echo "---"
    done
    
    echo -e "${GREEN}🎉 Deployment Summary: ${success_count}/${total_count} services deployed successfully${NC}"
}

# Function to test a deployed service
test_service() {
    local service=$1
    local function_name="procore-unified-${service}-etl-dev"
    
    echo -e "${BLUE}🧪 Testing ${service}...${NC}"
    
    aws lambda invoke \
        --function-name "$function_name" \
        --payload '{}' \
        --region "$AWS_REGION" \
        "${service}-test-result.json"
        
    echo -e "${GREEN}Test completed. Check ${service}-test-result.json for results.${NC}"
}

# Function to show logs
show_logs() {
    local service=$1
    local function_name="procore-unified-${service}-etl-dev"
    local log_group="/aws/lambda/$function_name"
    
    echo -e "${BLUE}📋 Recent logs for ${service}:${NC}"
    
    aws logs describe-log-streams \
        --log-group-name "$log_group" \
        --order-by LastEventTime \
        --descending \
        --max-items 1 \
        --region "$AWS_REGION" \
        --query 'logStreams[0].logStreamName' \
        --output text | xargs -I {} aws logs get-log-events \
        --log-group-name "$log_group" \
        --log-stream-name {} \
        --region "$AWS_REGION" \
        --query 'events[*].message' \
        --output text
}

# Main script logic
case "${1:-help}" in
    "all")
        deploy_all
        ;;
    "test")
        if [[ -z "$2" ]]; then
            echo -e "${RED}❌ Please specify a service to test${NC}"
            echo "Usage: $0 test [service-name]"
            exit 1
        fi
        test_service "$2"
        ;;
    "logs")
        if [[ -z "$2" ]]; then
            echo -e "${RED}❌ Please specify a service to view logs${NC}"
            echo "Usage: $0 logs [service-name]"
            exit 1
        fi
        show_logs "$2"
        ;;
    "help"|"--help"|"-h")
        echo -e "${GREEN}Procore ETL Dev Deployment Script${NC}"
        echo ""
        echo "Usage:"
        echo "  $0 [service-name]     Deploy specific service to dev"
        echo "  $0 all               Deploy all services to dev"
        echo "  $0 test [service]    Test a deployed service"
        echo "  $0 logs [service]    View recent logs for a service"
        echo "  $0 help              Show this help message"
        echo ""
        echo "Available services:"
        printf '  %s\n' "${SERVICES[@]}"
        ;;
    *)
        # Deploy specific service
        service="$1"
        if [[ " ${SERVICES[@]} " =~ " ${service} " ]]; then
            deploy_service "$service"
        else
            echo -e "${RED}❌ Unknown service: $service${NC}"
            echo "Available services: ${SERVICES[*]}"
            echo "Use '$0 help' for more information"
            exit 1
        fi
        ;;
esac

echo -e "${BLUE}🏁 Deployment script completed${NC}"
