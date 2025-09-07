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
    Lambda function for procore-unified-incidents-v2-etl
    Standardized Lambda template configuration: 3008MB / 900s / openpyxl layer
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Incidents V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Incidents file from S3...")
        
        # Download incidents file
        incidents_key = f"{input_prefix}/incidents.xlsx"
        incidents_obj = s3_client.get_object(Bucket=bucket_name, Key=incidents_key)
        incidents_df = pd.read_excel(io.BytesIO(incidents_obj['Body'].read()))
        logger.info(f"📊 Loaded Incidents: {len(incidents_df)} rows and {len(incidents_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        if 'name' in incidents_df.columns and 'name' in projects_df.columns:
            projects_df = projects_df.rename(columns={'name': 'project_name'})
            logger.info("✅ Renamed projects.name → project_name")
        
        if 'number' in incidents_df.columns and 'number' in projects_df.columns:
            projects_df = projects_df.rename(columns={'number': 'project_number'})
            logger.info("✅ Renamed projects.number → project_number")
        
        if 'city' in incidents_df.columns and 'city' in projects_df.columns:
            projects_df = projects_df.rename(columns={'city': 'project_city'})
            logger.info("✅ Renamed projects.city → project_city")
        
        if 'state' in incidents_df.columns and 'state' in projects_df.columns:
            projects_df = projects_df.rename(columns={'state': 'project_state'})
            logger.info("✅ Renamed projects.state → project_state")
        
        # Perform LEFT JOIN on project_id
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        unified_df = pd.merge(incidents_df, projects_df, on='project_id', how='left')
        logger.info(f"📊 After JOIN: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Save to S3
        logger.info("💾 Saving unified incidents data to S3...")
        output_path = f"{output_prefix}/output/unified-incidents/unified_incidents_{timestamp}.xlsx"
        
        # Convert to Excel
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            unified_df.to_excel(writer, index=False, sheet_name='Unified_Incidents')
        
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
        logger.info(f"Total incidents processed: {len(unified_df)}")
        logger.info(f"Incidents with project data: {unified_df['project_name'].notna().sum()}")
        if 'incident_date' in unified_df.columns:
            logger.info(f"Incidents with dates: {unified_df['incident_date'].notna().sum()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Incidents V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Incidents V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Incidents V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for incidents based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for incidents...")
    
    # incident_documentation_quality_score (6 fields, uses 'description' not 'incident_description')
    logger.info("📊 Creating incident_documentation_quality_score...")
    
    required_fields = ['description', 'incident_date', 'location', 'assignee', 'status', 'severity']
    available_fields = [field for field in required_fields if field in df.columns]
    
    score_components = []
    for field in available_fields:
        field_score = df[field].notna() & (df[field].astype(str) != '') & (df[field].astype(str) != 'nan')
        score_components.append(field_score.astype(int))
    
    if score_components:
        df['incident_documentation_quality_score'] = sum(score_components) / len(available_fields)
    else:
        df['incident_documentation_quality_score'] = 0
        logger.warning("⚠️ No valid fields found for incident_documentation_quality_score")
    
    # incident_id_risky (incident_id + " - " + description)
    logger.info("📊 Creating incident_id_risky field...")
    if 'incident_id' in df.columns and 'description' in df.columns:
        df['incident_id_risky'] = df['incident_id'].astype(str) + " - " + df['description'].astype(str).fillna('')
    else:
        df['incident_id_risky'] = df.get('incident_id', '').astype(str)
        logger.warning("⚠️ Missing incident_id or description columns")
    
    # incident_risk_score (50 if Open, 0 otherwise)
    logger.info("📊 Creating incident_risk_score field...")
    if 'status' in df.columns:
        df['incident_risk_score'] = np.where(
            df['status'].astype(str).str.upper() == 'OPEN',
            50,
            0
        )
    else:
        df['incident_risk_score'] = 0
        logger.warning("⚠️ Missing status column for incident_risk_score")
    
    logger.info("✅ All calculated fields created successfully!")
    
    # Summary statistics
    if 'incident_documentation_quality_score' in df.columns:
        avg_score = df['incident_documentation_quality_score'].mean()
        logger.info(f"📈 Average documentation quality score: {avg_score:.3f}")
        
        perfect_docs = (df['incident_documentation_quality_score'] == 1.0).sum()
        logger.info(f"📋 Incidents with perfect documentation: {perfect_docs}")
    
    if 'incident_risk_score' in df.columns:
        high_risk = (df['incident_risk_score'] == 50).sum()
        logger.info(f"🚨 High-risk incidents (Open): {high_risk}")
    
    return df
