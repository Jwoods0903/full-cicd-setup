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
    Lambda function for procore-unified-photo-v2-etl
    Converts Glue job to standardized Lambda template configuration
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Photo V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Photos file from S3...")
        
        # Download photos file
        photos_key = f"{input_prefix}/photo_PRESERVED.xlsx"
        photos_obj = s3_client.get_object(Bucket=bucket_name, Key=photos_key)
        photos_df = pd.read_excel(io.BytesIO(photos_obj['Body'].read()))
        logger.info(f"📊 Loaded Photos: {len(photos_df)} rows and {len(photos_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        project_cols = set(projects_df.columns)
        photo_cols = set(photos_df.columns)
        common_cols = project_cols & photo_cols
        
        special_cols = {'company_id', 'project_id'}
        common_to_rename = common_cols - special_cols
        
        logger.info(f"Common columns found: {sorted(common_cols)}")
        logger.info(f"Special columns (keep unchanged): {sorted(special_cols)}")
        logger.info(f"Columns to rename: {sorted(common_to_rename)}")
        
        # Rename conflicting columns
        projects_rename_map = {col: f'project_{col}' for col in common_to_rename if col in projects_df.columns}
        photos_rename_map = {col: f'photo_{col}' for col in common_to_rename if col in photos_df.columns}
        
        projects_df_renamed = projects_df.rename(columns=projects_rename_map)
        photos_df_renamed = photos_df.rename(columns=photos_rename_map)
        
        logger.info(f"Renamed {len(projects_rename_map)} columns in projects data with 'project_' prefix")
        logger.info(f"Renamed {len(photos_rename_map)} columns in photo data with 'photo_' prefix")
        
        # Data type standardization
        mixed_type_columns = ['owner_type', 'project_number', 'address', 'city', 'state_name', 'zip', 'county', 'description']
        
        for col in mixed_type_columns:
            if col in projects_df_renamed.columns:
                projects_df_renamed[col] = projects_df_renamed[col].astype(str)
                logger.info(f"✅ Converted projects.{col} to string type")
            photo_col = f'photo_{col}'
            if photo_col in photos_df_renamed.columns:
                photos_df_renamed[photo_col] = photos_df_renamed[photo_col].astype(str)
                logger.info(f"✅ Converted photos.{photo_col} to string type")
        
        # Perform LEFT JOIN
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        logger.info(f"Before join - Photos: {len(photos_df_renamed)} rows, Projects: {len(projects_df_renamed)} rows")
        
        unified_df = photos_df_renamed.merge(projects_df_renamed, on='project_id', how='left', suffixes=('', '_project_dup'))
        
        # Drop duplicate columns
        duplicate_cols = [col for col in unified_df.columns if col.endswith('_project_dup')]
        if duplicate_cols:
            unified_df = unified_df.drop(columns=duplicate_cols)
            logger.info(f"✅ Dropped {len(duplicate_cols)} duplicate columns from project source")
        
        logger.info(f"After join - Unified: {len(unified_df)} rows and {len(unified_df.columns)} columns")
        logger.info(f"✅ LEFT JOIN completed - all {len(photos_df_renamed)} photos preserved")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Reorder columns
        logger.info("🔄 Reordering columns: Project → Photo → Calculated fields...")
        
        project_cols_renamed = [col for col in projects_df_renamed.columns if col != 'project_id']
        photo_cols_renamed = [col for col in photos_df_renamed.columns if col != 'project_id']
        calculated_cols = ['photo_perc_into_proj', 'photo_documentation_quality_score']
        
        final_column_order = ['project_id'] + project_cols_renamed + photo_cols_renamed + calculated_cols
        final_column_order = [col for col in final_column_order if col in unified_df.columns]
        
        unified_df = unified_df[final_column_order]
        
        logger.info(f"✅ Columns reordered: {len(project_cols_renamed)} project + {len(photo_cols_renamed)} photo + {len(calculated_cols)} calculated = {len(final_column_order)} total")
        
        # Sample data display
        logger.info("📈 Sample of unified data:")
        sample_cols = ['project_id', 'name', 'project_type', 'photo_created_at', 'photo_description']
        available_cols = [col for col in sample_cols if col in unified_df.columns]
        if available_cols:
            logger.info(unified_df[available_cols].head(3).to_string(index=False))
        else:
            logger.info("Sample columns not available - showing first few columns instead")
            logger.info(unified_df.iloc[:3, :8].to_string(index=False))
        
        # Convert to Excel and upload to S3
        logger.info("💾 Converting to Excel format...")
        
        # Create Excel buffer
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            unified_df.to_excel(writer, index=False, sheet_name='unified_photos')
        excel_buffer.seek(0)
        
        # Upload to S3
        output_key = f"{output_prefix}/unified_photos_{timestamp}.xlsx"
        s3_client.put_object(
            Bucket=bucket_name,
            Key=output_key,
            Body=excel_buffer.getvalue(),
            ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
        output_path = f"s3://{bucket_name}/{output_key}"
        logger.info(f"📤 Excel uploaded to: {output_path}")
        
        # Summary statistics
        logger.info("✅ Procore Unified Photo V2 ETL complete!")
        logger.info(f"📄 Output saved to: {output_path}")
        logger.info(f"📊 Final dataset: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        logger.info("\n📈 Summary Statistics:")
        logger.info(f"Total photos processed: {len(unified_df)}")
        logger.info(f"Photos with project data: {unified_df['name'].notna().sum()}")
        if 'photo_created_at' in unified_df.columns:
            logger.info(f"Photos with creation date: {unified_df['photo_created_at'].notna().sum()}")
        logger.info(f"Number of unique projects: {unified_df['project_id'].nunique()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Photo V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Photo V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Photo V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for photo data based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for photos...")
    
    # Convert date columns
    date_columns = ['photo_created_at', 'actual_start_date', 'projected_finish_date']
    for col in date_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
            logger.info(f"✅ Converted {col} to datetime")
    
    # photo_perc_into_proj calculation
    if all(col in df.columns for col in ['photo_created_at', 'actual_start_date', 'projected_finish_date']):
        numerator = df['photo_created_at'] - df['actual_start_date']
        denominator = df['projected_finish_date'] - df['actual_start_date']
        
        df['photo_perc_into_proj'] = np.where(
            (df['photo_created_at'].notna()) & (df['actual_start_date'].notna()) & (df['projected_finish_date'].notna()) & (denominator.dt.days > 0),
            numerator.dt.days / denominator.dt.days,
            np.nan
        )
        
        df['photo_perc_into_proj'] = np.where(
            df['photo_perc_into_proj'].notna(),
            np.clip(df['photo_perc_into_proj'], -0.5, 1.5),
            df['photo_perc_into_proj']
        )
        logger.info("✅ Created photo_perc_into_proj with bounds (-0.5 to 1.5)")
    else:
        logger.info("❌ Cannot create photo_perc_into_proj - missing required date columns")
    
    # photo_documentation_quality_score calculation
    doc_fields = ['description', 'exposure_date', 'location_id', 'origin_id']
    
    def calculate_photo_doc_score(row):
        score = 0
        for field in doc_fields:
            field_to_check = field
            if field not in df.columns and f'photo_{field}' in df.columns:
                field_to_check = f'photo_{field}'
            
            if field_to_check in df.columns:
                value = row[field_to_check]
                if pd.notna(value) and str(value) != '' and str(value) != 'nan':
                    score += 1
        return score / 4.0
    
    df['photo_documentation_quality_score'] = df.apply(calculate_photo_doc_score, axis=1)
    logger.info("✅ Created photo_documentation_quality_score")
    
    avg_score = df['photo_documentation_quality_score'].mean()
    logger.info(f"📈 Average documentation quality score: {avg_score:.3f}")
    
    perfect_docs = (df['photo_documentation_quality_score'] == 1.0).sum()
    logger.info(f"📋 Photos with perfect documentation (score=1.0): {perfect_docs}")
    
    logger.info("✅ All calculated fields created successfully!")
    return df
