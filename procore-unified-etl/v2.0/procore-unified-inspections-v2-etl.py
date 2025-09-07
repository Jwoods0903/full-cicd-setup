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
    Lambda function for procore-unified-inspections-v2-etl
    Standardized Lambda template configuration: 3008MB / 900s / openpyxl layer
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Inspections V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Inspections file from S3...")
        
        # Download inspections file
        inspections_key = f"{input_prefix}/inspections.xlsx"
        inspections_obj = s3_client.get_object(Bucket=bucket_name, Key=inspections_key)
        inspections_df = pd.read_excel(io.BytesIO(inspections_obj['Body'].read()))
        logger.info(f"📊 Loaded Inspections: {len(inspections_df)} rows and {len(inspections_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        if 'name' in inspections_df.columns and 'name' in projects_df.columns:
            projects_df = projects_df.rename(columns={'name': 'project_name'})
            logger.info("✅ Renamed projects.name → project_name")
        
        if 'number' in inspections_df.columns and 'number' in projects_df.columns:
            projects_df = projects_df.rename(columns={'number': 'project_number'})
            logger.info("✅ Renamed projects.number → project_number")
        
        if 'city' in inspections_df.columns and 'city' in projects_df.columns:
            projects_df = projects_df.rename(columns={'city': 'project_city'})
            logger.info("✅ Renamed projects.city → project_city")
        
        if 'state' in inspections_df.columns and 'state' in projects_df.columns:
            projects_df = projects_df.rename(columns={'state': 'project_state'})
            logger.info("✅ Renamed projects.state → project_state")
        
        # Perform LEFT JOIN on project_id
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        unified_df = pd.merge(inspections_df, projects_df, on='project_id', how='left')
        logger.info(f"📊 After JOIN: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Save to S3
        logger.info("💾 Saving unified inspections data to S3...")
        output_path = f"{output_prefix}/output/unified-inspections/unified_inspections_{timestamp}.xlsx"
        
        # Convert to Excel
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            unified_df.to_excel(writer, index=False, sheet_name='Unified_Inspections')
        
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
        logger.info(f"Total inspections processed: {len(unified_df)}")
        logger.info(f"Inspections with project data: {unified_df['project_name'].notna().sum()}")
        if 'inspection_date' in unified_df.columns:
            logger.info(f"Inspections with dates: {unified_df['inspection_date'].notna().sum()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Inspections V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Inspections V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Inspections V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for inspections based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for inspections...")
    
    # inspection_documentation_quality_score (9 fields)
    logger.info("📊 Creating inspection_documentation_quality_score...")
    quality_fields = ['inspection_type', 'due_date', 'assignees', 'ball_in_court_role', 'location', 'description', 'status', 'priority', 'created_at']
    available_fields = [field for field in quality_fields if field in df.columns]
    
    score_components = []
    for field in available_fields:
        field_score = df[field].notna() & (df[field].astype(str) != '') & (df[field].astype(str) != 'nan')
        score_components.append(field_score.astype(int))
    
    if score_components:
        df['inspection_documentation_quality_score'] = sum(score_components) / len(available_fields)
    else:
        df['inspection_documentation_quality_score'] = 0
        logger.warning("⚠️ No valid fields found for inspection_documentation_quality_score")
    
    # incident_id_risky (1 if closed_at exists)
    logger.info("📊 Creating incident_id_risky field...")
    if 'closed_at' in df.columns:
        df['incident_id_risky'] = df['closed_at'].notna().astype(int)
    else:
        df['incident_id_risky'] = 0
        logger.warning("⚠️ Missing closed_at column")
    
    # inspection_id_summary (inspection_id + " - " + inspection_type)
    logger.info("📊 Creating inspection_id_summary field...")
    if 'inspection_id' in df.columns and 'inspection_type' in df.columns:
        df['inspection_id_summary'] = df['inspection_id'].astype(str) + " - " + df['inspection_type'].astype(str).fillna('')
    else:
        df['inspection_id_summary'] = df.get('inspection_type', '').astype(str)
        logger.warning("⚠️ Missing inspection_id or inspection_type columns")
    
    # inspection_completion_status
    logger.info("📊 Creating inspection_completion_status field...")
    if 'status' in df.columns:
        df['inspection_completion_status'] = df['status'].astype(str)
    elif 'closed_at' in df.columns:
        df['inspection_completion_status'] = np.where(
            df['closed_at'].notna(), 'Completed', 'Open'
        )
    else:
        df['inspection_completion_status'] = 'Unknown'
        logger.warning("⚠️ Missing status or closed_at columns")
    
    # inspections_risk_score (14 if Open, 0 if Closed)
    logger.info("📊 Creating inspections_risk_score field...")
    if 'status' in df.columns:
        df['inspections_risk_score'] = np.where(
            df['status'].astype(str).str.upper().isin(['OPEN', 'PENDING', 'IN PROGRESS']),
            14,
            0
        )
    elif 'closed_at' in df.columns:
        df['inspections_risk_score'] = np.where(
            df['closed_at'].isna(), 14, 0
        )
    else:
        df['inspections_risk_score'] = 14  # Default to high risk if unknown
        logger.warning("⚠️ Missing status or closed_at columns")
    
    logger.info("✅ All calculated fields created successfully!")
    
    # Summary statistics
    if 'inspection_documentation_quality_score' in df.columns:
        avg_quality = df['inspection_documentation_quality_score'].mean()
        logger.info(f"📈 Average documentation quality: {avg_quality:.3f}")
        
        perfect_docs = (df['inspection_documentation_quality_score'] == 1.0).sum()
        logger.info(f"📋 Inspections with perfect documentation: {perfect_docs}")
    
    if 'inspections_risk_score' in df.columns:
        high_risk = (df['inspections_risk_score'] == 14).sum()
        logger.info(f"🚨 High-risk inspections (Open): {high_risk}")
    
    if 'inspection_completion_status' in df.columns:
        status_counts = df['inspection_completion_status'].value_counts()
        logger.info(f"📊 Inspection status distribution: {status_counts.to_dict()}")
    
    return df
