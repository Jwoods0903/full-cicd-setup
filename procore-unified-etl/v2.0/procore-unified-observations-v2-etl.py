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
    Lambda function for procore-unified-observations-v2-etl
    Standardized Lambda template configuration: 3008MB / 900s / openpyxl layer
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Observations V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Observations file from S3...")
        
        # Download observations file
        observations_key = f"{input_prefix}/observations.xlsx"
        observations_obj = s3_client.get_object(Bucket=bucket_name, Key=observations_key)
        observations_df = pd.read_excel(io.BytesIO(observations_obj['Body'].read()))
        logger.info(f"📊 Loaded Observations: {len(observations_df)} rows and {len(observations_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        if 'name' in observations_df.columns and 'name' in projects_df.columns:
            projects_df = projects_df.rename(columns={'name': 'project_name'})
            logger.info("✅ Renamed projects.name → project_name")
        
        if 'number' in observations_df.columns and 'number' in projects_df.columns:
            projects_df = projects_df.rename(columns={'number': 'project_number'})
            logger.info("✅ Renamed projects.number → project_number")
        
        if 'city' in observations_df.columns and 'city' in projects_df.columns:
            projects_df = projects_df.rename(columns={'city': 'project_city'})
            logger.info("✅ Renamed projects.city → project_city")
        
        if 'state' in observations_df.columns and 'state' in projects_df.columns:
            projects_df = projects_df.rename(columns={'state': 'project_state'})
            logger.info("✅ Renamed projects.state → project_state")
        
        # Perform LEFT JOIN on project_id
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        unified_df = pd.merge(observations_df, projects_df, on='project_id', how='left')
        logger.info(f"📊 After JOIN: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Save to S3
        logger.info("💾 Saving unified observations data to S3...")
        output_path = f"{output_prefix}/output/unified-observations/unified_observations_{timestamp}.xlsx"
        
        # Convert to Excel
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            unified_df.to_excel(writer, index=False, sheet_name='Unified_Observations')
        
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
        logger.info(f"Total observations processed: {len(unified_df)}")
        logger.info(f"Observations with project data: {unified_df['project_name'].notna().sum()}")
        if 'observation_date' in unified_df.columns:
            logger.info(f"Observations with dates: {unified_df['observation_date'].notna().sum()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Observations V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Observations V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Observations V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for observations based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for observations...")
    
    # observation_days_to_close (0-45 days)
    logger.info("📊 Creating observation_days_to_close field...")
    if 'created_at' in df.columns and 'closed_at' in df.columns:
        df['created_at'] = pd.to_datetime(df['created_at'], errors='coerce')
        df['closed_at'] = pd.to_datetime(df['closed_at'], errors='coerce')
        
        days_diff = (df['closed_at'] - df['created_at']).dt.days
        df['observation_days_to_close'] = np.clip(days_diff, 0, 45)
    else:
        df['observation_days_to_close'] = np.nan
        logger.warning("⚠️ Missing created_at or closed_at columns")
    
    # observation_lead_time (0-30 days)
    logger.info("📊 Creating observation_lead_time field...")
    if 'due_date' in df.columns and 'created_at' in df.columns:
        df['due_date'] = pd.to_datetime(df['due_date'], errors='coerce')
        
        lead_time = (df['due_date'] - df['created_at']).dt.days
        df['observation_lead_time'] = np.clip(lead_time, 0, 30)
    else:
        df['observation_lead_time'] = np.nan
        logger.warning("⚠️ Missing due_date or created_at columns")
    
    # observation_closed_on_time
    logger.info("📊 Creating observation_closed_on_time field...")
    if 'closed_at' in df.columns and 'due_date' in df.columns:
        df['observation_closed_on_time'] = (df['closed_at'] <= df['due_date']).astype(int)
    else:
        df['observation_closed_on_time'] = 0
        logger.warning("⚠️ Missing closed_at or due_date columns")
    
    # observation_documentation_quality_score (7 fields)
    logger.info("📊 Creating observation_documentation_quality_score...")
    quality_fields = ['name', 'description', 'created_at', 'due_date', 'assignee', 'location', 'priority']
    available_fields = [field for field in quality_fields if field in df.columns]
    
    score_components = []
    for field in available_fields:
        field_score = df[field].notna() & (df[field].astype(str) != '') & (df[field].astype(str) != 'nan')
        score_components.append(field_score.astype(int))
    
    if score_components:
        df['observation_documentation_quality_score'] = sum(score_components) / len(available_fields)
    else:
        df['observation_documentation_quality_score'] = 0
        logger.warning("⚠️ No valid fields found for observation_documentation_quality_score")
    
    # observations_id_risky (coordination_issue_id + " - " + name)
    logger.info("📊 Creating observations_id_risky field...")
    if 'coordination_issue_id' in df.columns and 'name' in df.columns:
        df['observations_id_risky'] = df['coordination_issue_id'].astype(str) + " - " + df['name'].astype(str).fillna('')
    elif 'observation_id' in df.columns and 'name' in df.columns:
        df['observations_id_risky'] = df['observation_id'].astype(str) + " - " + df['name'].astype(str).fillna('')
    else:
        df['observations_id_risky'] = df.get('name', '').astype(str)
        logger.warning("⚠️ Missing coordination_issue_id or observation_id columns")
    
    # observations_risk_score (age-based)
    logger.info("📊 Creating observations_risk_score field...")
    if 'created_at' in df.columns:
        current_date = datetime.now()
        df['created_at'] = pd.to_datetime(df['created_at'], errors='coerce')
        
        age_days = (current_date - df['created_at']).dt.days
        
        # Risk score based on age: 0-7 days = 10, 8-14 = 20, 15-30 = 40, 31+ = 60
        df['observations_risk_score'] = np.where(
            age_days <= 7, 10,
            np.where(age_days <= 14, 20,
                    np.where(age_days <= 30, 40, 60)))
        
        # Set to 0 if closed
        if 'closed_at' in df.columns:
            df['observations_risk_score'] = np.where(
                df['closed_at'].notna(), 0, df['observations_risk_score'])
    else:
        df['observations_risk_score'] = 0
        logger.warning("⚠️ Missing created_at column for observations_risk_score")
    
    logger.info("✅ All calculated fields created successfully!")
    
    # Summary statistics
    if 'observation_days_to_close' in df.columns:
        avg_close_days = df['observation_days_to_close'].mean()
        logger.info(f"📈 Average days to close: {avg_close_days:.2f}")
    
    if 'observation_documentation_quality_score' in df.columns:
        avg_quality = df['observation_documentation_quality_score'].mean()
        logger.info(f"📈 Average documentation quality: {avg_quality:.3f}")
    
    if 'observations_risk_score' in df.columns:
        avg_risk = df['observations_risk_score'].mean()
        logger.info(f"🚨 Average risk score: {avg_risk:.1f}")
    
    return df
