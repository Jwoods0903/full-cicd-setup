import json
import boto3
import pandas as pd
import numpy as np
from datetime import datetime
import logging
import io

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger()

def lambda_handler(event, context):
    """
    Lambda function for procore-unified-budget-v2-etl
    Standardized Lambda template configuration: 3008MB / 900s / openpyxl layer
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Budget V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Budgets file from S3...")
        
        # Download budgets file
        budgets_key = f"{input_prefix}/budgets.xlsx"
        budgets_obj = s3_client.get_object(Bucket=bucket_name, Key=budgets_key)
        budgets_df = pd.read_excel(io.BytesIO(budgets_obj['Body'].read()))
        logger.info(f"📊 Loaded Budgets: {len(budgets_df)} rows and {len(budgets_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        if 'name' in budgets_df.columns and 'name' in projects_df.columns:
            projects_df = projects_df.rename(columns={'name': 'project_name'})
            logger.info("✅ Renamed projects.name → project_name")
        
        if 'number' in budgets_df.columns and 'number' in projects_df.columns:
            projects_df = projects_df.rename(columns={'number': 'project_number'})
            logger.info("✅ Renamed projects.number → project_number")
        
        if 'city' in budgets_df.columns and 'city' in projects_df.columns:
            projects_df = projects_df.rename(columns={'city': 'project_city'})
            logger.info("✅ Renamed projects.city → project_city")
        
        if 'state' in budgets_df.columns and 'state' in projects_df.columns:
            projects_df = projects_df.rename(columns={'state': 'project_state'})
            logger.info("✅ Renamed projects.state → project_state")
        
        # Perform LEFT JOIN on project_id
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        unified_df = pd.merge(budgets_df, projects_df, on='project_id', how='left')
        logger.info(f"📊 After JOIN: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Save to S3
        logger.info("💾 Saving unified budget data to S3...")
        output_path = f"{output_prefix}/output/unified-budgets/unified_budgets_{timestamp}.xlsx"
        
        # Convert to Excel
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            unified_df.to_excel(writer, index=False, sheet_name='Unified_Budgets')
        
        excel_buffer.seek(0)
        s3_client.put_object(
            Bucket=bucket_name,
            Key=output_path,
            Body=excel_buffer.getvalue(),
            ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
        logger.info(f"📄 Output saved to: {output_path}")
        logger.info(f"📊 Final dataset: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        logger.info("\n📈 Summary Statistics:")
        logger.info(f"Total budgets processed: {len(unified_df)}")
        logger.info(f"Budgets with project data: {unified_df['project_name'].notna().sum()}")
        if 'budget_created_at' in unified_df.columns:
            logger.info(f"Budgets with creation dates: {unified_df['budget_created_at'].notna().sum()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Budget V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Budget V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Budget V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for budgets based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for budgets...")
    
    # budget_revision = 1 if budget_created_at < budget_updated_at, 0 otherwise
    logger.info("📊 Creating budget_revision field...")
    if 'budget_created_at' in df.columns and 'budget_updated_at' in df.columns:
        df['budget_created_at'] = pd.to_datetime(df['budget_created_at'], errors='coerce')
        df['budget_updated_at'] = pd.to_datetime(df['budget_updated_at'], errors='coerce')
        
        df['budget_revision'] = ((df['budget_created_at'].notna()) & 
                                (df['budget_updated_at'].notna()) & 
                                (df['budget_created_at'] < df['budget_updated_at'])).astype(int)
    else:
        df['budget_revision'] = 0
        logger.warning("⚠️ Missing budget_created_at or budget_updated_at columns")
    
    # budget_perc_into_proj = (budget_created_at - actual_start_date) / (projected_finish_date - actual_start_date)
    logger.info("📊 Creating budget_perc_into_proj field...")
    if all(col in df.columns for col in ['budget_created_at', 'actual_start_date', 'projected_finish_date']):
        df['actual_start_date'] = pd.to_datetime(df['actual_start_date'], errors='coerce')
        df['projected_finish_date'] = pd.to_datetime(df['projected_finish_date'], errors='coerce')
        
        # Calculate percentage into project
        numerator = (df['budget_created_at'] - df['actual_start_date']).dt.days
        denominator = (df['projected_finish_date'] - df['actual_start_date']).dt.days
        
        df['budget_perc_into_proj'] = np.where(
            (denominator > 0) & (numerator.notna()) & (denominator.notna()),
            numerator / denominator,
            np.nan
        )
        
        # Apply bounds: -1.0 to 1.5
        df['budget_perc_into_proj'] = np.clip(df['budget_perc_into_proj'], -1.0, 1.5)
    else:
        df['budget_perc_into_proj'] = np.nan
        logger.warning("⚠️ Missing columns for budget_perc_into_proj calculation")
    
    logger.info("✅ All calculated fields created successfully!")
    
    # Summary statistics
    if 'budget_revision' in df.columns:
        revision_count = df['budget_revision'].sum()
        logger.info(f"📈 Budgets with revisions: {revision_count} out of {len(df)}")
    
    if 'budget_perc_into_proj' in df.columns:
        avg_perc = df['budget_perc_into_proj'].mean()
        logger.info(f"📈 Average budget percentage into project: {avg_perc:.3f}")
    
    return df
