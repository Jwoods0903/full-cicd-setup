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
    Lambda function for procore-unified-daily-log-v2-etl
    Standardized Lambda template configuration: 3008MB / 900s / openpyxl layer
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Daily Log V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Daily Logs file from S3...")
        
        # Download daily logs file
        daily_logs_key = f"{input_prefix}/daily-logs.xlsx"
        daily_logs_obj = s3_client.get_object(Bucket=bucket_name, Key=daily_logs_key)
        daily_logs_df = pd.read_excel(io.BytesIO(daily_logs_obj['Body'].read()))
        logger.info(f"📊 Loaded Daily Logs: {len(daily_logs_df)} rows and {len(daily_logs_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        if 'name' in daily_logs_df.columns and 'name' in projects_df.columns:
            projects_df = projects_df.rename(columns={'name': 'project_name'})
            logger.info("✅ Renamed projects.name → project_name")
        
        if 'number' in daily_logs_df.columns and 'number' in projects_df.columns:
            projects_df = projects_df.rename(columns={'number': 'project_number'})
            logger.info("✅ Renamed projects.number → project_number")
        
        if 'city' in daily_logs_df.columns and 'city' in projects_df.columns:
            projects_df = projects_df.rename(columns={'city': 'project_city'})
            logger.info("✅ Renamed projects.city → project_city")
        
        if 'state' in daily_logs_df.columns and 'state' in projects_df.columns:
            projects_df = projects_df.rename(columns={'state': 'project_state'})
            logger.info("✅ Renamed projects.state → project_state")
        
        # Perform LEFT JOIN on project_id
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        unified_df = pd.merge(daily_logs_df, projects_df, on='project_id', how='left')
        logger.info(f"📊 After JOIN: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Save to S3
        logger.info("💾 Saving unified daily log data to S3...")
        output_path = f"{output_prefix}/output/unified-daily-logs/unified_daily_logs_{timestamp}.xlsx"
        
        # Convert to Excel
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            unified_df.to_excel(writer, index=False, sheet_name='Unified_Daily_Logs')
        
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
        logger.info(f"Total daily logs processed: {len(unified_df)}")
        logger.info(f"Daily logs with project data: {unified_df['project_name'].notna().sum()}")
        if 'log_date' in unified_df.columns:
            logger.info(f"Daily logs with dates: {unified_df['log_date'].notna().sum()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Daily Log V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Daily Log V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Daily Log V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for daily logs based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for daily logs...")
    
    # daily_log_days_until_created (0-30 days)
    logger.info("📊 Creating daily_log_days_until_created field...")
    if 'created_at' in df.columns and 'log_date' in df.columns:
        df['created_at'] = pd.to_datetime(df['created_at'], errors='coerce')
        df['log_date'] = pd.to_datetime(df['log_date'], errors='coerce')
        
        # Calculate days between log date and creation
        days_diff = (df['created_at'] - df['log_date']).dt.days
        df['daily_log_days_until_created'] = np.clip(days_diff, 0, 30)
    else:
        df['daily_log_days_until_created'] = np.nan
        logger.warning("⚠️ Missing created_at or log_date columns")
    
    # daily_log_perc_into_proj (-0.5 to 1.5)
    logger.info("📊 Creating daily_log_perc_into_proj field...")
    if all(col in df.columns for col in ['log_date', 'actual_start_date', 'projected_finish_date']):
        df['actual_start_date'] = pd.to_datetime(df['actual_start_date'], errors='coerce')
        df['projected_finish_date'] = pd.to_datetime(df['projected_finish_date'], errors='coerce')
        
        # Calculate percentage into project
        numerator = (df['log_date'] - df['actual_start_date']).dt.days
        denominator = (df['projected_finish_date'] - df['actual_start_date']).dt.days
        
        df['daily_log_perc_into_proj'] = np.where(
            (denominator > 0) & (numerator.notna()) & (denominator.notna()),
            numerator / denominator,
            np.nan
        )
        
        # Apply bounds: -0.5 to 1.5
        df['daily_log_perc_into_proj'] = np.clip(df['daily_log_perc_into_proj'], -0.5, 1.5)
    else:
        df['daily_log_perc_into_proj'] = np.nan
        logger.warning("⚠️ Missing columns for daily_log_perc_into_proj calculation")
    
    logger.info("✅ All calculated fields created successfully!")
    
    # Summary statistics
    if 'daily_log_days_until_created' in df.columns:
        avg_days = df['daily_log_days_until_created'].mean()
        logger.info(f"📈 Average days until created: {avg_days:.2f}")
    
    if 'daily_log_perc_into_proj' in df.columns:
        avg_perc = df['daily_log_perc_into_proj'].mean()
        logger.info(f"📈 Average percentage into project: {avg_perc:.3f}")
    
    return df
