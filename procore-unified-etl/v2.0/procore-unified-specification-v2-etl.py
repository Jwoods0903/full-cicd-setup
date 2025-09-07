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
    Lambda function for procore-unified-specification-v2-etl
    Converts Glue job to standardized Lambda template configuration
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Specification V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Specification file from S3...")
        
        # Download specification file
        spec_key = f"{input_prefix}/specification_PRESERVED.xlsx"
        spec_obj = s3_client.get_object(Bucket=bucket_name, Key=spec_key)
        spec_df = pd.read_excel(io.BytesIO(spec_obj['Body'].read()))
        logger.info(f"📊 Loaded Specification: {len(spec_df)} rows and {len(spec_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        project_cols = set(projects_df.columns)
        spec_cols = set(spec_df.columns)
        common_cols = project_cols & spec_cols
        
        special_cols = {'company_id', 'project_id'}
        common_to_rename = common_cols - special_cols
        
        logger.info(f"Common columns found: {sorted(common_cols)}")
        logger.info(f"Special columns (keep unchanged): {sorted(special_cols)}")
        logger.info(f"Columns to rename: {sorted(common_to_rename)}")
        
        # Rename conflicting columns
        projects_rename_map = {col: f'project_{col}' for col in common_to_rename if col in projects_df.columns}
        spec_rename_map = {col: f'specification_{col}' for col in common_to_rename if col in spec_df.columns}
        
        projects_df_renamed = projects_df.rename(columns=projects_rename_map)
        spec_df_renamed = spec_df.rename(columns=spec_rename_map)
        
        logger.info(f"Renamed {len(projects_rename_map)} columns in projects data with 'project_' prefix")
        logger.info(f"Renamed {len(spec_rename_map)} columns in specification data with 'specification_' prefix")
        
        # Data type standardization
        mixed_type_columns = ['owner_type', 'project_number', 'address', 'city', 'state_name', 'zip', 'county', 'description']
        
        for col in mixed_type_columns:
            if col in projects_df_renamed.columns:
                projects_df_renamed[col] = projects_df_renamed[col].astype(str)
                logger.info(f"✅ Converted projects.{col} to string type")
            spec_col = f'specification_{col}'
            if spec_col in spec_df_renamed.columns:
                spec_df_renamed[spec_col] = spec_df_renamed[spec_col].astype(str)
                logger.info(f"✅ Converted specification.{spec_col} to string type")
        
        # Perform LEFT JOIN
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        logger.info(f"Before join - Specification: {len(spec_df_renamed)} rows, Projects: {len(projects_df_renamed)} rows")
        
        unified_df = spec_df_renamed.merge(projects_df_renamed, on='project_id', how='left', suffixes=('', '_project_dup'))
        
        # Drop duplicate columns
        duplicate_cols = [col for col in unified_df.columns if col.endswith('_project_dup')]
        if duplicate_cols:
            unified_df = unified_df.drop(columns=duplicate_cols)
            logger.info(f"✅ Dropped {len(duplicate_cols)} duplicate columns from project source")
        
        logger.info(f"After join - Unified: {len(unified_df)} rows and {len(unified_df.columns)} columns")
        logger.info(f"✅ LEFT JOIN completed - all {len(spec_df_renamed)} specifications preserved")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Reorder columns
        logger.info("🔄 Reordering columns: Project → Specification → Calculated fields...")
        
        project_cols_renamed = [col for col in projects_df_renamed.columns if col != 'project_id']
        spec_cols_renamed = [col for col in spec_df_renamed.columns if col != 'project_id']
        calculated_cols = ['spec_complexity_score', 'spec_documentation_quality_score']
        
        final_column_order = ['project_id'] + project_cols_renamed + spec_cols_renamed + calculated_cols
        final_column_order = [col for col in final_column_order if col in unified_df.columns]
        
        unified_df = unified_df[final_column_order]
        
        logger.info(f"✅ Columns reordered: {len(project_cols_renamed)} project + {len(spec_cols_renamed)} specification + {len(calculated_cols)} calculated = {len(final_column_order)} total")
        
        # Sample data display
        logger.info("📈 Sample of unified data:")
        sample_cols = ['project_id', 'name', 'project_type', 'specification_created_at', 'specification_title']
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
            unified_df.to_excel(writer, index=False, sheet_name='unified_specifications')
        excel_buffer.seek(0)
        
        # Upload to S3
        output_key = f"{output_prefix}/unified_specifications_{timestamp}.xlsx"
        s3_client.put_object(
            Bucket=bucket_name,
            Key=output_key,
            Body=excel_buffer.getvalue(),
            ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
        output_path = f"s3://{bucket_name}/{output_key}"
        logger.info(f"📤 Excel uploaded to: {output_path}")
        
        # Summary statistics
        logger.info("✅ Procore Unified Specification V2 ETL complete!")
        logger.info(f"📄 Output saved to: {output_path}")
        logger.info(f"📊 Final dataset: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        logger.info("\n📈 Summary Statistics:")
        logger.info(f"Total specifications processed: {len(unified_df)}")
        logger.info(f"Specifications with project data: {unified_df['name'].notna().sum()}")
        if 'specification_created_at' in unified_df.columns:
            logger.info(f"Specifications with creation date: {unified_df['specification_created_at'].notna().sum()}")
        logger.info(f"Number of unique projects: {unified_df['project_id'].nunique()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Specification V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Specification V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Specification V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for specification data based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for specifications...")
    
    # spec_complexity_score calculation
    complexity_fields = ['file_size', 'page_count', 'sections_count', 'version']
    
    def calculate_spec_complexity(row):
        score = 0
        total_fields = len(complexity_fields)
        
        for field in complexity_fields:
            field_to_check = field
            if field not in df.columns and f'specification_{field}' in df.columns:
                field_to_check = f'specification_{field}'
            
            if field_to_check in df.columns:
                value = row[field_to_check]
                if pd.notna(value) and str(value) != '' and str(value) != 'nan':
                    try:
                        numeric_value = float(value)
                        # Complexity scoring thresholds
                        if field in ['file_size']:
                            score += min(numeric_value / 1000000.0, 1.0)  # Normalize by 1MB
                        elif field in ['page_count']:
                            score += min(numeric_value / 50.0, 1.0)  # Normalize by 50 pages
                        elif field in ['sections_count']:
                            score += min(numeric_value / 20.0, 1.0)  # Normalize by 20 sections
                        elif field in ['version']:
                            score += min(numeric_value / 10.0, 1.0)  # Normalize by version 10
                    except (ValueError, TypeError):
                        pass  # Skip non-numeric values
        
        return score / total_fields if total_fields > 0 else 0
    
    df['spec_complexity_score'] = df.apply(calculate_spec_complexity, axis=1)
    logger.info("✅ Created spec_complexity_score")
    
    # spec_documentation_quality_score calculation
    doc_fields = ['title', 'description', 'category', 'status']
    
    def calculate_spec_doc_score(row):
        score = 0
        for field in doc_fields:
            field_to_check = field
            if field not in df.columns and f'specification_{field}' in df.columns:
                field_to_check = f'specification_{field}'
            
            if field_to_check in df.columns:
                value = row[field_to_check]
                if pd.notna(value) and str(value) != '' and str(value) != 'nan':
                    score += 1
        return score / len(doc_fields)
    
    df['spec_documentation_quality_score'] = df.apply(calculate_spec_doc_score, axis=1)
    logger.info("✅ Created spec_documentation_quality_score")
    
    avg_complexity = df['spec_complexity_score'].mean()
    avg_doc_quality = df['spec_documentation_quality_score'].mean()
    logger.info(f"📈 Average complexity score: {avg_complexity:.3f}")
    logger.info(f"📈 Average documentation quality score: {avg_doc_quality:.3f}")
    
    complex_specs = (df['spec_complexity_score'] > 0.7).sum()
    perfect_docs = (df['spec_documentation_quality_score'] == 1.0).sum()
    logger.info(f"📋 High complexity specifications (score>0.7): {complex_specs}")
    logger.info(f"📋 Specifications with perfect documentation (score=1.0): {perfect_docs}")
    
    logger.info("✅ All calculated fields created successfully!")
    return df
