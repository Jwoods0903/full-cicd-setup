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
    Lambda function for procore-unified-meeting-v2-etl
    Converts Glue job to standardized Lambda template configuration
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Meeting V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Meetings file from S3...")
        
        # Download meetings file
        meetings_key = f"{input_prefix}/meeting_PRESERVED.xlsx"
        meetings_obj = s3_client.get_object(Bucket=bucket_name, Key=meetings_key)
        meetings_df = pd.read_excel(io.BytesIO(meetings_obj['Body'].read()))
        logger.info(f"📊 Loaded Meetings: {len(meetings_df)} rows and {len(meetings_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        project_cols = set(projects_df.columns)
        meeting_cols = set(meetings_df.columns)
        common_cols = project_cols & meeting_cols
        
        special_cols = {'company_id', 'project_id'}
        common_to_rename = common_cols - special_cols
        
        logger.info(f"Common columns found: {sorted(common_cols)}")
        logger.info(f"Special columns (keep from project only): {sorted(special_cols)}")
        logger.info(f"Columns to rename: {sorted(common_to_rename)}")
        
        # Drop company_id from meetings to avoid conflicts
        special_cols_to_drop = {'company_id'}
        meetings_df_cleaned = meetings_df.drop(columns=[col for col in special_cols_to_drop if col in meetings_df.columns])
        logger.info(f"Dropped {len(special_cols_to_drop & meeting_cols)} special columns from meeting data")
        
        # Rename conflicting columns
        projects_rename_map = {col: f'project_{col}' for col in common_to_rename if col in projects_df.columns}
        meetings_rename_map = {col: f'meeting_{col}' for col in common_to_rename if col in meetings_df_cleaned.columns}
        
        projects_df_renamed = projects_df.rename(columns=projects_rename_map)
        meetings_df_renamed = meetings_df_cleaned.rename(columns=meetings_rename_map)
        
        logger.info(f"Renamed {len(projects_rename_map)} columns in projects data with 'project_' prefix")
        logger.info(f"Renamed {len(meetings_rename_map)} columns in meeting data with 'meeting_' prefix")
        
        # Data type standardization
        mixed_type_columns = ['owner_type', 'project_number', 'address', 'city', 'state_name', 'zip', 'county', 'description']
        
        for col in mixed_type_columns:
            if col in projects_df_renamed.columns:
                projects_df_renamed[col] = projects_df_renamed[col].astype(str)
                logger.info(f"✅ Converted projects.{col} to string type")
            if col in meetings_df_renamed.columns:
                meetings_df_renamed[col] = meetings_df_renamed[col].astype(str)
                logger.info(f"✅ Converted meetings.{col} to string type")
        
        # Perform LEFT JOIN
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        logger.info(f"Before join - Meetings: {len(meetings_df_renamed)} rows, Projects: {len(projects_df_renamed)} rows")
        
        unified_df = meetings_df_renamed.merge(projects_df_renamed, on='project_id', how='left', suffixes=('_meeting_dup', ''))
        
        # Drop duplicate project_id if it exists
        if 'project_id_meeting_dup' in unified_df.columns:
            unified_df = unified_df.drop(columns=['project_id_meeting_dup'])
            logger.info("✅ Dropped duplicate project_id from meeting source")
        
        logger.info(f"After join - Unified: {len(unified_df)} rows and {len(unified_df.columns)} columns")
        logger.info(f"✅ LEFT JOIN completed - all {len(meetings_df_renamed)} meetings preserved")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Reorder columns
        logger.info("🔄 Reordering columns: Project → Meeting → Calculated fields...")
        
        project_cols_renamed = [col for col in projects_df_renamed.columns if col != 'project_id']
        meeting_cols_renamed = [col for col in meetings_df_renamed.columns if col != 'project_id']
        calculated_cols = ['meetings_documentation_quality_score']
        
        final_column_order = ['project_id'] + project_cols_renamed + meeting_cols_renamed + calculated_cols
        final_column_order = [col for col in final_column_order if col in unified_df.columns]
        
        unified_df = unified_df[final_column_order]
        
        logger.info(f"✅ Columns reordered: {len(project_cols_renamed)} project + {len(meeting_cols_renamed)} meeting + {len(calculated_cols)} calculated = {len(final_column_order)} total")
        
        # Sample data display
        logger.info("📈 Sample of unified data:")
        sample_cols = ['project_id', 'name', 'project_type', 'title', 'meeting_date', 'project_created_at', 'meeting_created_at']
        available_cols = [col for col in sample_cols if col in unified_df.columns]
        if available_cols:
            logger.info(unified_df[available_cols].head(3).to_string(index=False))
        
        # Convert to Excel and upload to S3
        logger.info("💾 Converting to Excel format...")
        
        # Create Excel buffer
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            unified_df.to_excel(writer, index=False, sheet_name='unified_meetings')
        excel_buffer.seek(0)
        
        # Upload to S3
        output_key = f"{output_prefix}/unified_meetings_{timestamp}.xlsx"
        s3_client.put_object(
            Bucket=bucket_name,
            Key=output_key,
            Body=excel_buffer.getvalue(),
            ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
        output_path = f"s3://{bucket_name}/{output_key}"
        logger.info(f"📤 Excel uploaded to: {output_path}")
        
        # Summary statistics
        logger.info("✅ Procore Unified Meeting V2 ETL complete!")
        logger.info(f"📄 Output saved to: {output_path}")
        logger.info(f"📊 Final dataset: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        logger.info("\n📈 Summary Statistics:")
        logger.info(f"Total meetings processed: {len(unified_df)}")
        logger.info(f"Meetings with project data: {unified_df['name'].notna().sum()}")
        if 'meeting_date' in unified_df.columns:
            logger.info(f"Meetings with dates: {unified_df['meeting_date'].notna().sum()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Meeting V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Meeting V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Meeting V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for meetings based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for meetings...")
    
    # meetings_documentation_quality_score = (attendees + item_count + location + meeting_date + overview) / 5.0
    logger.info("📊 Creating meetings_documentation_quality_score...")
    
    attendees_score = df['attendees'].notna() & (df['attendees'].astype(str) != '') & (df['attendees'].astype(str) != 'nan')
    item_count_score = df['item_count'].notna() & (df['item_count'].astype(str) != '') & (df['item_count'].astype(str) != 'nan')
    location_score = df['location'].notna() & (df['location'].astype(str) != '') & (df['location'].astype(str) != 'nan')
    meeting_date_score = df['meeting_date'].notna() & (df['meeting_date'].astype(str) != '') & (df['meeting_date'].astype(str) != 'nan')
    overview_score = df['overview'].notna() & (df['overview'].astype(str) != '') & (df['overview'].astype(str) != 'nan')
    
    df['meetings_documentation_quality_score'] = (
        attendees_score.astype(int) + 
        item_count_score.astype(int) + 
        location_score.astype(int) + 
        meeting_date_score.astype(int) + 
        overview_score.astype(int)
    ) / 5.0
    
    logger.info(f"✅ meetings_documentation_quality_score created for {len(df)} meetings")
    
    avg_score = df['meetings_documentation_quality_score'].mean()
    logger.info(f"📈 Average documentation quality score: {avg_score:.3f}")
    
    perfect_docs = (df['meetings_documentation_quality_score'] == 1.0).sum()
    logger.info(f"📋 Meetings with perfect documentation (score=1.0): {perfect_docs}")
    
    logger.info("✅ All calculated fields created successfully!")
    return df
