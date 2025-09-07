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
    Lambda function for procore-unified-projects-payments-v2-etl
    Converts Glue job to standardized Lambda template configuration
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Projects Payments V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        logger.info("📥 Reading Prime Contract Payments file from S3...")
        
        # Download prime contract payments file
        payments_key = f"{input_prefix}/prime_contract_payments_PRESERVED.xlsx"
        payments_obj = s3_client.get_object(Bucket=bucket_name, Key=payments_key)
        payments_df = pd.read_excel(io.BytesIO(payments_obj['Body'].read()))
        logger.info(f"📊 Loaded Prime Contract Payments: {len(payments_df)} rows and {len(payments_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        project_cols = set(projects_df.columns)
        payments_cols = set(payments_df.columns)
        common_cols = project_cols & payments_cols
        
        special_cols = {'company_id', 'project_id'}
        common_to_rename = common_cols - special_cols
        
        logger.info(f"Common columns found: {sorted(common_cols)}")
        logger.info(f"Special columns (keep unchanged): {sorted(special_cols)}")
        logger.info(f"Columns to rename: {sorted(common_to_rename)}")
        
        # Rename conflicting columns
        projects_rename_map = {col: f'project_{col}' for col in common_to_rename if col in projects_df.columns}
        payments_rename_map = {col: f'payment_{col}' for col in common_to_rename if col in payments_df.columns}
        
        projects_df_renamed = projects_df.rename(columns=projects_rename_map)
        payments_df_renamed = payments_df.rename(columns=payments_rename_map)
        
        logger.info(f"Renamed {len(projects_rename_map)} columns in projects data with 'project_' prefix")
        logger.info(f"Renamed {len(payments_rename_map)} columns in payments data with 'payment_' prefix")
        
        # Data type standardization
        mixed_type_columns = ['owner_type', 'project_number', 'address', 'city', 'state_name', 'zip', 'county', 'description']
        
        for col in mixed_type_columns:
            if col in projects_df_renamed.columns:
                projects_df_renamed[col] = projects_df_renamed[col].astype(str)
                logger.info(f"✅ Converted projects.{col} to string type")
            payment_col = f'payment_{col}'
            if payment_col in payments_df_renamed.columns:
                payments_df_renamed[payment_col] = payments_df_renamed[payment_col].astype(str)
                logger.info(f"✅ Converted payments.{payment_col} to string type")
        
        # Perform INNER JOIN
        logger.info("🔗 Performing INNER JOIN on project_id...")
        logger.info(f"Before join - Projects: {len(projects_df_renamed)} rows, Payments: {len(payments_df_renamed)} rows")
        
        unified_df = projects_df_renamed.merge(payments_df_renamed, on='project_id', how='inner', suffixes=('', '_payment_dup'))
        
        # Drop duplicate columns
        duplicate_cols = [col for col in unified_df.columns if col.endswith('_payment_dup')]
        if duplicate_cols:
            unified_df = unified_df.drop(columns=duplicate_cols)
            logger.info(f"✅ Dropped {len(duplicate_cols)} duplicate columns from payment source")
        
        logger.info(f"After join - Unified: {len(unified_df)} rows and {len(unified_df.columns)} columns")
        logger.info(f"✅ INNER JOIN completed - only projects with payments included")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Reorder columns
        logger.info("🔄 Reordering columns: Project → Payment → Calculated fields...")
        
        project_cols_renamed = [col for col in projects_df_renamed.columns if col != 'project_id']
        payments_cols_renamed = [col for col in payments_df_renamed.columns if col != 'project_id']
        calculated_cols = ['payment_efficiency_score', 'project_payment_coverage_ratio', 'payment_frequency_score']
        
        final_column_order = ['project_id'] + project_cols_renamed + payments_cols_renamed + calculated_cols
        final_column_order = [col for col in final_column_order if col in unified_df.columns]
        
        unified_df = unified_df[final_column_order]
        
        logger.info(f"✅ Columns reordered: {len(project_cols_renamed)} project + {len(payments_cols_renamed)} payment + {len(calculated_cols)} calculated = {len(final_column_order)} total")
        
        # Sample data display
        logger.info("📈 Sample of unified data:")
        sample_cols = ['project_id', 'name', 'project_type', 'amount', 'payment_date']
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
            unified_df.to_excel(writer, index=False, sheet_name='unified_projects_payments')
        excel_buffer.seek(0)
        
        # Upload to S3
        output_key = f"{output_prefix}/unified_projects_payments_{timestamp}.xlsx"
        s3_client.put_object(
            Bucket=bucket_name,
            Key=output_key,
            Body=excel_buffer.getvalue(),
            ContentType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
        output_path = f"s3://{bucket_name}/{output_key}"
        logger.info(f"📤 Excel uploaded to: {output_path}")
        
        # Summary statistics
        logger.info("✅ Procore Unified Projects Payments V2 ETL complete!")
        logger.info(f"📄 Output saved to: {output_path}")
        logger.info(f"📊 Final dataset: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        logger.info("\n📈 Summary Statistics:")
        logger.info(f"Total project-payment records: {len(unified_df)}")
        logger.info(f"Number of unique projects with payments: {unified_df['project_id'].nunique()}")
        if 'amount' in unified_df.columns:
            total_amount = unified_df['amount'].sum()
            avg_amount = unified_df['amount'].mean()
            logger.info(f"Total payment amount: ${total_amount:,.2f}")
            logger.info(f"Average payment amount: ${avg_amount:,.2f}")
        if 'payment_date' in unified_df.columns:
            logger.info(f"Payments with dates: {unified_df['payment_date'].notna().sum()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Projects Payments V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Projects Payments V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Projects Payments V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for projects payments data based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for projects payments...")
    
    # Convert date columns
    date_columns = ['payment_date', 'actual_start_date', 'projected_finish_date', 'payment_created_at']
    for col in date_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
            logger.info(f"✅ Converted {col} to datetime")
    
    # Convert amount to numeric
    amount_columns = ['amount', 'original_contract_amount', 'remaining_balance_amount']
    for col in amount_columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
            logger.info(f"✅ Converted {col} to numeric")
    
    # payment_efficiency_score calculation
    efficiency_fields = ['payment_date', 'amount', 'status', 'check_number']
    
    def calculate_payment_efficiency(row):
        score = 0
        total_fields = len(efficiency_fields)
        
        for field in efficiency_fields:
            field_to_check = field
            if field not in df.columns and f'payment_{field}' in df.columns:
                field_to_check = f'payment_{field}'
            
            if field_to_check in df.columns:
                value = row[field_to_check]
                if pd.notna(value) and str(value) != '' and str(value) != 'nan':
                    score += 1
        
        return score / total_fields if total_fields > 0 else 0
    
    df['payment_efficiency_score'] = df.apply(calculate_payment_efficiency, axis=1)
    logger.info("✅ Created payment_efficiency_score")
    
    # project_payment_coverage_ratio calculation
    if all(col in df.columns for col in ['amount', 'original_contract_amount']):
        df['project_payment_coverage_ratio'] = np.where(
            (df['amount'].notna()) & (df['original_contract_amount'].notna()) & (df['original_contract_amount'] > 0),
            df['amount'] / df['original_contract_amount'],
            np.nan
        )
        logger.info("✅ Created project_payment_coverage_ratio")
    else:
        df['project_payment_coverage_ratio'] = np.nan
        logger.info("❌ Cannot create project_payment_coverage_ratio - missing amount or contract amount columns")
    
    # payment_frequency_score calculation
    if 'project_id' in df.columns and 'payment_date' in df.columns:
        # Count payments per project
        payment_counts = df.groupby('project_id').size().reset_index(name='payment_count')
        df = df.merge(payment_counts, on='project_id', how='left')
        
        # Normalize payment frequency (more payments = higher score, capped at 1.0)
        df['payment_frequency_score'] = np.where(
            df['payment_count'].notna(),
            np.clip(df['payment_count'] / 12.0, 0, 1.0),  # Normalize by 12 payments (monthly for a year)
            0
        )
        
        # Drop the intermediate column
        df = df.drop(columns=['payment_count'])
        logger.info("✅ Created payment_frequency_score")
    else:
        df['payment_frequency_score'] = 0
        logger.info("❌ Cannot create payment_frequency_score - missing project_id or payment_date")
    
    avg_efficiency = df['payment_efficiency_score'].mean()
    avg_coverage = df['project_payment_coverage_ratio'].mean() if 'project_payment_coverage_ratio' in df.columns else 0
    avg_frequency = df['payment_frequency_score'].mean()
    
    logger.info(f"📈 Average payment efficiency score: {avg_efficiency:.3f}")
    logger.info(f"📈 Average payment coverage ratio: {avg_coverage:.3f}")
    logger.info(f"📈 Average payment frequency score: {avg_frequency:.3f}")
    
    efficient_payments = (df['payment_efficiency_score'] == 1.0).sum()
    high_coverage = (df['project_payment_coverage_ratio'] > 0.8).sum() if 'project_payment_coverage_ratio' in df.columns else 0
    logger.info(f"📋 Payments with perfect efficiency (score=1.0): {efficient_payments}")
    logger.info(f"📋 Payments with high coverage (>80%): {high_coverage}")
    
    logger.info("✅ All calculated fields created successfully!")
    return df
