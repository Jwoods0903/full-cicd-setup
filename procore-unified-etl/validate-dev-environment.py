# Dev Environment Validation Script
# Run this to check if your dev environment is properly configured

import subprocess
import sys
import json
from datetime import datetime

def check_aws_cli():
    """Check if AWS CLI is installed and configured"""
    try:
        result = subprocess.run(['aws', '--version'], capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ AWS CLI is installed:", result.stdout.strip())
            
            # Check if credentials are configured
            try:
                creds_result = subprocess.run(['aws', 'sts', 'get-caller-identity'], capture_output=True, text=True)
                if creds_result.returncode == 0:
                    identity = json.loads(creds_result.stdout)
                    print(f"✅ AWS credentials configured for account: {identity.get('Account')}")
                    return True
                else:
                    print("❌ AWS credentials not configured")
                    return False
            except:
                print("❌ Error checking AWS credentials")
                return False
        else:
            print("❌ AWS CLI not found")
            return False
    except FileNotFoundError:
        print("❌ AWS CLI not installed")
        return False

def check_lambda_functions():
    """Check if dev Lambda functions exist"""
    services = [
        "budget", "daily-log", "incidents", "inspections", 
        "observations", "punch-items", "rfis", "submittals"
    ]
    
    existing_functions = []
    missing_functions = []
    
    for service in services:
        function_name = f"procore-unified-{service}-etl-dev"
        try:
            result = subprocess.run([
                'aws', 'lambda', 'get-function', 
                '--function-name', function_name,
                '--region', 'us-east-1'
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                existing_functions.append(function_name)
            else:
                missing_functions.append(function_name)
        except:
            missing_functions.append(function_name)
    
    print(f"✅ Existing dev functions: {len(existing_functions)}")
    for func in existing_functions:
        print(f"   - {func}")
    
    if missing_functions:
        print(f"⚠️  Missing dev functions: {len(missing_functions)}")
        for func in missing_functions:
            print(f"   - {func}")
    
    return len(existing_functions), len(missing_functions)

def check_s3_bucket():
    """Check if dev S3 bucket exists and is accessible"""
    bucket_name = "procore-construction-data-dev-837107980418"
    
    try:
        result = subprocess.run([
            'aws', 's3', 'ls', f's3://{bucket_name}/',
            '--region', 'us-east-1'
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print(f"✅ Dev S3 bucket accessible: {bucket_name}")
            return True
        else:
            print(f"❌ Dev S3 bucket not accessible: {bucket_name}")
            return False
    except:
        print(f"❌ Error checking S3 bucket: {bucket_name}")
        return False

def check_python_environment():
    """Check Python environment and required packages"""
    print(f"✅ Python version: {sys.version}")
    
    required_packages = ['pandas', 'openpyxl', 'boto3']
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package)
            print(f"✅ {package} is installed")
        except ImportError:
            missing_packages.append(package)
            print(f"❌ {package} is missing")
    
    return len(missing_packages) == 0

def generate_dev_setup_commands():
    """Generate commands to set up missing components"""
    print("\n" + "="*50)
    print("DEV ENVIRONMENT SETUP COMMANDS")
    print("="*50)
    
    print("\n1. Install missing Python packages:")
    print("   pip install -r requirements-dev.txt")
    
    print("\n2. Create missing dev Lambda functions:")
    print("   .\\Deploy-ToDev.ps1 -All")
    
    print("\n3. Test a specific service:")
    print("   .\\Deploy-ToDev.ps1 budget")
    print("   .\\Deploy-ToDev.ps1 budget -Test")
    
    print("\n4. View logs for debugging:")
    print("   .\\Deploy-ToDev.ps1 budget -Logs")

def main():
    print("🔍 Procore ETL Dev Environment Validation")
    print("=" * 50)
    print(f"Validation time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    # Run all checks
    aws_ok = check_aws_cli()
    python_ok = check_python_environment()
    s3_ok = check_s3_bucket() if aws_ok else False
    existing_funcs, missing_funcs = check_lambda_functions() if aws_ok else (0, 0)
    
    # Summary
    print("\n" + "="*50)
    print("VALIDATION SUMMARY")
    print("="*50)
    
    total_score = 0
    max_score = 4
    
    if aws_ok:
        total_score += 1
        print("✅ AWS CLI and credentials")
    else:
        print("❌ AWS CLI and credentials")
    
    if python_ok:
        total_score += 1
        print("✅ Python environment")
    else:
        print("❌ Python environment")
    
    if s3_ok:
        total_score += 1
        print("✅ S3 dev bucket access")
    else:
        print("❌ S3 dev bucket access")
    
    if existing_funcs > 0:
        total_score += 1
        print(f"✅ Lambda functions ({existing_funcs} existing)")
    else:
        print("❌ Lambda functions (none found)")
    
    print(f"\nOverall score: {total_score}/{max_score}")
    
    if total_score == max_score:
        print("🎉 Dev environment is fully configured!")
        print("\nYou're ready to deploy and test your ETL services!")
    else:
        print("⚠️  Dev environment needs setup")
        generate_dev_setup_commands()
    
    # Next steps
    print("\n" + "="*50)
    print("QUICK START GUIDE")
    print("="*50)
    print("1. Make changes to your ETL code")
    print("2. Deploy to dev: .\\Deploy-ToDev.ps1 [service-name]")
    print("3. Test the deployment: .\\Deploy-ToDev.ps1 [service-name] -Test")
    print("4. Check logs if needed: .\\Deploy-ToDev.ps1 [service-name] -Logs")
    print("5. When satisfied, promote to staging/production")

if __name__ == "__main__":
    main()
