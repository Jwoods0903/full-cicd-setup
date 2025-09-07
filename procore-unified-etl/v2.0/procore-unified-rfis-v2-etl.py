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
    Lambda function for procore-unified-rfis-v2-etl
    Standardized Lambda template configuration: 3008MB / 900s / openpyxl layer
    """
    
    try:
        logger.info("🚀 Starting Procore Unified RFIs V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading RFIs file from S3...")
        
        # Download rfis file
        rfis_key = f"{input_prefix}/rfis.xlsx"
        rfis_obj = s3_client.get_object(Bucket=bucket_name, Key=rfis_key)
        rfis_df = pd.read_excel(io.BytesIO(rfis_obj['Body'].read()))
        logger.info(f"📊 Loaded RFIs: {len(rfis_df)} rows and {len(rfis_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        if 'name' in rfis_df.columns and 'name' in projects_df.columns:
            projects_df = projects_df.rename(columns={'name': 'project_name'})
            logger.info("✅ Renamed projects.name → project_name")
        
        if 'number' in rfis_df.columns and 'number' in projects_df.columns:
            projects_df = projects_df.rename(columns={'number': 'project_number'})
            logger.info("✅ Renamed projects.number → project_number")
        
        if 'city' in rfis_df.columns and 'city' in projects_df.columns:
            projects_df = projects_df.rename(columns={'city': 'project_city'})
            logger.info("✅ Renamed projects.city → project_city")
        
        if 'state' in rfis_df.columns and 'state' in projects_df.columns:
            projects_df = projects_df.rename(columns={'state': 'project_state'})
            logger.info("✅ Renamed projects.state → project_state")
        
        # Perform LEFT JOIN on project_id
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        unified_df = pd.merge(rfis_df, projects_df, on='project_id', how='left')
        logger.info(f"📊 After JOIN: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Save to S3
        logger.info("💾 Saving unified RFIs data to S3...")
        output_path = f"{output_prefix}/output/unified-rfis/unified_rfis_{timestamp}.xlsx"
        
        # Convert to Excel
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            unified_df.to_excel(writer, index=False, sheet_name='Unified_RFIs')
        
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
        logger.info(f"Total RFIs processed: {len(unified_df)}")
        logger.info(f"RFIs with project data: {unified_df['project_name'].notna().sum()}")
        if 'created_at' in unified_df.columns:
            logger.info(f"RFIs with creation dates: {unified_df['created_at'].notna().sum()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified RFIs V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in RFIs V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'RFIs V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for RFIs based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for RFIs...")
    
    # rfi_lead_time (0-30 days)
    logger.info("📊 Creating rfi_lead_time field...")
    if 'due_date' in df.columns and 'created_at' in df.columns:
        df['created_at'] = pd.to_datetime(df['created_at'], errors='coerce')
        df['due_date'] = pd.to_datetime(df['due_date'], errors='coerce')
        
        lead_time = (df['due_date'] - df['created_at']).dt.days
        df['rfi_lead_time'] = np.clip(lead_time, 0, 30)
    else:
        df['rfi_lead_time'] = np.nan
        logger.warning("⚠️ Missing due_date or created_at columns")
    
    # rfi_days_to_close (uses closed_at)
    logger.info("📊 Creating rfi_days_to_close field...")
    if 'created_at' in df.columns and 'closed_at' in df.columns:
        df['closed_at'] = pd.to_datetime(df['closed_at'], errors='coerce')
        
        days_diff = (df['closed_at'] - df['created_at']).dt.days
        df['rfi_days_to_close'] = days_diff
    else:
        df['rfi_days_to_close'] = np.nan
        logger.warning("⚠️ Missing created_at or closed_at columns")
    
    # rfi_closed_on_time (uses closed_at)
    logger.info("📊 Creating rfi_closed_on_time field...")
    if 'closed_at' in df.columns and 'due_date' in df.columns:
        df['rfi_closed_on_time'] = (df['closed_at'] <= df['due_date']).astype(int)
    else:
        df['rfi_closed_on_time'] = 0
        logger.warning("⚠️ Missing closed_at or due_date columns")
    
    # rfi_documentation_quality_score (6 fields)
    logger.info("📊 Creating rfi_documentation_quality_score...")
    quality_fields = ['subject', 'description', 'created_at', 'due_date', 'assignee', 'location']
    available_fields = [field for field in quality_fields if field in df.columns]
    
    score_components = []
    for field in available_fields:
        field_score = df[field].notna() & (df[field].astype(str) != '') & (df[field].astype(str) != 'nan')
        score_components.append(field_score.astype(int))
    
    if score_components:
        df['rfi_documentation_quality_score'] = sum(score_components) / len(available_fields)
    else:
        df['rfi_documentation_quality_score'] = 0
        logger.warning("⚠️ No valid fields found for rfi_documentation_quality_score")
    
    # rfi_id_risky (rfi_header_id + " - " + subject)
    logger.info("📊 Creating rfi_id_risky field...")
    if 'rfi_header_id' in df.columns and 'subject' in df.columns:
        df['rfi_id_risky'] = df['rfi_header_id'].astype(str) + " - " + df['subject'].astype(str).fillna('')
    elif 'rfi_id' in df.columns and 'subject' in df.columns:
        df['rfi_id_risky'] = df['rfi_id'].astype(str) + " - " + df['subject'].astype(str).fillna('')
    else:
        df['rfi_id_risky'] = df.get('subject', '').astype(str)
        logger.warning("⚠️ Missing rfi_header_id or rfi_id columns")
    
    # rfi_risk_score (age-based)
    logger.info("📊 Creating rfi_risk_score field...")
    if 'created_at' in df.columns:
        current_date = datetime.now()
        df['created_at'] = pd.to_datetime(df['created_at'], errors='coerce')
        
        age_days = (current_date - df['created_at']).dt.days
        
        # Risk score based on age: 0-7 days = 15, 8-14 = 30, 15-30 = 45, 31+ = 60
        df['rfi_risk_score'] = np.where(
            age_days <= 7, 15,
            np.where(age_days <= 14, 30,
                    np.where(age_days <= 30, 45, 60)))
        
        # Set to 0 if closed
        if 'closed_at' in df.columns:
            df['rfi_risk_score'] = np.where(
                df['closed_at'].notna(), 0, df['rfi_risk_score'])
    else:
        df['rfi_risk_score'] = 0
        logger.warning("⚠️ Missing created_at column for rfi_risk_score")
    
    # rfi_perc_into_proj
    logger.info("📊 Creating rfi_perc_into_proj field...")
    if all(col in df.columns for col in ['created_at', 'actual_start_date', 'projected_finish_date']):
        df['actual_start_date'] = pd.to_datetime(df['actual_start_date'], errors='coerce')
        df['projected_finish_date'] = pd.to_datetime(df['projected_finish_date'], errors='coerce')
        
        numerator = (df['created_at'] - df['actual_start_date']).dt.days
        denominator = (df['projected_finish_date'] - df['actual_start_date']).dt.days
        
        df['rfi_perc_into_proj'] = np.where(
            (denominator > 0) & (numerator.notna()) & (denominator.notna()),
            numerator / denominator,
            np.nan
        )
    else:
        df['rfi_perc_into_proj'] = np.nan
        logger.warning("⚠️ Missing columns for rfi_perc_into_proj calculation")
    
    # rfi_resolved_on_time
    logger.info("📊 Creating rfi_resolved_on_time field...")
    df['rfi_resolved_on_time'] = df.get('rfi_closed_on_time', 0)
    
    # rfi_time_to_resolution (allows negative)
    logger.info("📊 Creating rfi_time_to_resolution field...")
    df['rfi_time_to_resolution'] = df.get('rfi_days_to_close', np.nan)
    
    logger.info("✅ All calculated fields created successfully!")
    
    # Summary statistics
    if 'rfi_lead_time' in df.columns:
        avg_lead_time = df['rfi_lead_time'].mean()
        logger.info(f"📈 Average lead time: {avg_lead_time:.2f} days")
    
    if 'rfi_documentation_quality_score' in df.columns:
        avg_quality = df['rfi_documentation_quality_score'].mean()
        logger.info(f"📈 Average documentation quality: {avg_quality:.3f}")
    
    if 'rfi_risk_score' in df.columns:
        avg_risk = df['rfi_risk_score'].mean()
        logger.info(f"🚨 Average risk score: {avg_risk:.1f}")
    
    return df
