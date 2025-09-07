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
    Lambda function for procore-unified-punch-items-v2-etl
    Standardized Lambda template configuration: 3008MB / 900s / openpyxl layer
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Punch Items V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Punch Items file from S3...")
        
        # Download punch items file
        punch_items_key = f"{input_prefix}/punch-items.xlsx"
        punch_items_obj = s3_client.get_object(Bucket=bucket_name, Key=punch_items_key)
        punch_items_df = pd.read_excel(io.BytesIO(punch_items_obj['Body'].read()))
        logger.info(f"📊 Loaded Punch Items: {len(punch_items_df)} rows and {len(punch_items_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        if 'name' in punch_items_df.columns and 'name' in projects_df.columns:
            projects_df = projects_df.rename(columns={'name': 'project_name'})
            logger.info("✅ Renamed projects.name → project_name")
        
        if 'number' in punch_items_df.columns and 'number' in projects_df.columns:
            projects_df = projects_df.rename(columns={'number': 'project_number'})
            logger.info("✅ Renamed projects.number → project_number")
        
        if 'city' in punch_items_df.columns and 'city' in projects_df.columns:
            projects_df = projects_df.rename(columns={'city': 'project_city'})
            logger.info("✅ Renamed projects.city → project_city")
        
        if 'state' in punch_items_df.columns and 'state' in projects_df.columns:
            projects_df = projects_df.rename(columns={'state': 'project_state'})
            logger.info("✅ Renamed projects.state → project_state")
        
        # Perform LEFT JOIN on project_id
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        unified_df = pd.merge(punch_items_df, projects_df, on='project_id', how='left')
        logger.info(f"📊 After JOIN: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Save to S3
        logger.info("💾 Saving unified punch items data to S3...")
        output_path = f"{output_prefix}/output/unified-punch-items/unified_punch_items_{timestamp}.xlsx"
        
        # Convert to Excel
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            unified_df.to_excel(writer, index=False, sheet_name='Unified_Punch_Items')
        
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
        logger.info(f"Total punch items processed: {len(unified_df)}")
        logger.info(f"Punch items with project data: {unified_df['project_name'].notna().sum()}")
        if 'created_at' in unified_df.columns:
            logger.info(f"Punch items with creation dates: {unified_df['created_at'].notna().sum()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Punch Items V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Punch Items V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Punch Items V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for punch items based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for punch items...")
    
    # punch_item_lead_time (uses punch_item_due_date)
    logger.info("📊 Creating punch_item_lead_time field...")
    if 'punch_item_due_date' in df.columns and 'created_at' in df.columns:
        df['created_at'] = pd.to_datetime(df['created_at'], errors='coerce')
        df['punch_item_due_date'] = pd.to_datetime(df['punch_item_due_date'], errors='coerce')
        
        lead_time = (df['punch_item_due_date'] - df['created_at']).dt.days
        df['punch_item_lead_time'] = lead_time
    elif 'due_date' in df.columns and 'created_at' in df.columns:
        df['due_date'] = pd.to_datetime(df['due_date'], errors='coerce')
        
        lead_time = (df['due_date'] - df['created_at']).dt.days
        df['punch_item_lead_time'] = lead_time
    else:
        df['punch_item_lead_time'] = np.nan
        logger.warning("⚠️ Missing punch_item_due_date/due_date or created_at columns")
    
    # punch_item_days_to_close
    logger.info("📊 Creating punch_item_days_to_close field...")
    if 'created_at' in df.columns and 'closed_at' in df.columns:
        df['closed_at'] = pd.to_datetime(df['closed_at'], errors='coerce')
        
        days_diff = (df['closed_at'] - df['created_at']).dt.days
        df['punch_item_days_to_close'] = days_diff
    else:
        df['punch_item_days_to_close'] = np.nan
        logger.warning("⚠️ Missing created_at or closed_at columns")
    
    # punch_item_closed_on_time
    logger.info("📊 Creating punch_item_closed_on_time field...")
    due_date_col = 'punch_item_due_date' if 'punch_item_due_date' in df.columns else 'due_date'
    
    if 'closed_at' in df.columns and due_date_col in df.columns:
        df['punch_item_closed_on_time'] = (df['closed_at'] <= df[due_date_col]).astype(int)
    else:
        df['punch_item_closed_on_time'] = 0
        logger.warning("⚠️ Missing closed_at or due_date columns")
    
    # punch_item_documentation_quality_score (6 fields)
    logger.info("📊 Creating punch_item_documentation_quality_score...")
    quality_fields = ['punch_item_due_date', 'assignees', 'ball_in_court_role', 'priority', 'trade_id', 'location_id']
    
    # Try alternative field names if primary ones don't exist
    alternative_fields = {
        'punch_item_due_date': 'due_date',
        'assignees': 'assignee',
        'location_id': 'location'
    }
    
    available_fields = []
    for field in quality_fields:
        if field in df.columns:
            available_fields.append(field)
        elif field in alternative_fields and alternative_fields[field] in df.columns:
            available_fields.append(alternative_fields[field])
    
    score_components = []
    for field in available_fields:
        field_score = df[field].notna() & (df[field].astype(str) != '') & (df[field].astype(str) != 'nan')
        score_components.append(field_score.astype(int))
    
    if score_components:
        df['punch_item_documentation_quality_score'] = sum(score_components) / len(available_fields)
    else:
        df['punch_item_documentation_quality_score'] = 0
        logger.warning("⚠️ No valid fields found for punch_item_documentation_quality_score")
    
    # punch_item_id_risky (punch_item_id + " - " + name)
    logger.info("📊 Creating punch_item_id_risky field...")
    if 'punch_item_id' in df.columns and 'name' in df.columns:
        df['punch_item_id_risky'] = df['punch_item_id'].astype(str) + " - " + df['name'].astype(str).fillna('')
    elif 'id' in df.columns and 'name' in df.columns:
        df['punch_item_id_risky'] = df['id'].astype(str) + " - " + df['name'].astype(str).fillna('')
    else:
        df['punch_item_id_risky'] = df.get('name', '').astype(str)
        logger.warning("⚠️ Missing punch_item_id or name columns")
    
    # punch_item_risk_score (uses workflow_status, age-based)
    logger.info("📊 Creating punch_item_risk_score field...")
    if 'workflow_status' in df.columns:
        # Risk based on workflow status and age
        current_date = datetime.now()
        
        if 'created_at' in df.columns:
            age_days = (current_date - df['created_at']).dt.days
            
            # Base risk on status
            status_risk = np.where(
                df['workflow_status'].astype(str).str.upper().isin(['OPEN', 'PENDING', 'IN PROGRESS']),
                30,  # High risk for open items
                0    # Low risk for closed items
            )
            
            # Add age-based risk for open items
            age_risk = np.where(
                df['workflow_status'].astype(str).str.upper().isin(['OPEN', 'PENDING', 'IN PROGRESS']),
                np.where(age_days <= 7, 5,
                        np.where(age_days <= 14, 10,
                                np.where(age_days <= 30, 20, 30))),
                0
            )
            
            df['punch_item_risk_score'] = status_risk + age_risk
        else:
            # Just use status-based risk if no creation date
            df['punch_item_risk_score'] = np.where(
                df['workflow_status'].astype(str).str.upper().isin(['OPEN', 'PENDING', 'IN PROGRESS']),
                30,
                0
            )
    elif 'closed_at' in df.columns:
        # Fallback to closed status
        df['punch_item_risk_score'] = np.where(df['closed_at'].isna(), 30, 0)
    else:
        df['punch_item_risk_score'] = 30  # Default to high risk if unknown
        logger.warning("⚠️ Missing workflow_status or closed_at columns")
    
    logger.info("✅ All calculated fields created successfully!")
    
    # Summary statistics
    if 'punch_item_lead_time' in df.columns:
        avg_lead_time = df['punch_item_lead_time'].mean()
        logger.info(f"📈 Average lead time: {avg_lead_time:.2f} days")
    
    if 'punch_item_documentation_quality_score' in df.columns:
        avg_quality = df['punch_item_documentation_quality_score'].mean()
        logger.info(f"📈 Average documentation quality: {avg_quality:.3f}")
    
    if 'punch_item_risk_score' in df.columns:
        avg_risk = df['punch_item_risk_score'].mean()
        logger.info(f"🚨 Average risk score: {avg_risk:.1f}")
        
        high_risk = (df['punch_item_risk_score'] >= 30).sum()
        logger.info(f"🚨 High-risk punch items: {high_risk}")
    
    return df
