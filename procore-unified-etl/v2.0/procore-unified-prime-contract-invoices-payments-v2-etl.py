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
    Lambda function for procore-unified-prime-contract-invoices-payments-v2-etl
    Standardized Lambda template configuration: 3008MB / 900s / openpyxl layer
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Prime Contract Invoices & Payments V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Invoices file from S3...")
        
        # Download invoices file
        invoices_key = f"{input_prefix}/invoices.xlsx"
        invoices_obj = s3_client.get_object(Bucket=bucket_name, Key=invoices_key)
        invoices_df = pd.read_excel(io.BytesIO(invoices_obj['Body'].read()))
        logger.info(f"📊 Loaded Invoices: {len(invoices_df)} rows and {len(invoices_df.columns)} columns")
        
        logger.info("📥 Reading Payments file from S3...")
        
        # Download payments file
        payments_key = f"{input_prefix}/payments.xlsx"
        payments_obj = s3_client.get_object(Bucket=bucket_name, Key=payments_key)
        payments_df = pd.read_excel(io.BytesIO(payments_obj['Body'].read()))
        logger.info(f"📊 Loaded Payments: {len(payments_df)} rows and {len(payments_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Merge invoices and payments first
        logger.info("🔗 Merging invoices and payments...")
        
        # Identify common columns between invoices and payments
        common_cols = set(invoices_df.columns) & set(payments_df.columns)
        logger.info(f"🔍 Common columns found: {common_cols}")
        
        # Rename payment columns to avoid conflicts
        payments_df_renamed = payments_df.copy()
        for col in payments_df.columns:
            if col in invoices_df.columns and col not in ['project_id', 'invoice_id']:
                payments_df_renamed = payments_df_renamed.rename(columns={col: f'payment_{col}'})
        
        # Merge invoices with payments on invoice_id or similar key
        merge_key = None
        for key in ['invoice_id', 'id']:
            if key in invoices_df.columns and key in payments_df_renamed.columns:
                merge_key = key
                break
        
        if merge_key:
            combined_df = pd.merge(invoices_df, payments_df_renamed, on=merge_key, how='left', suffixes=('', '_payment'))
            logger.info(f"✅ Merged on {merge_key}: {len(combined_df)} rows")
        else:
            # If no common key, concatenate by project_id
            logger.info("⚠️ No common merge key found, combining by project_id")
            invoices_df['data_type'] = 'invoice'
            payments_df['data_type'] = 'payment'
            combined_df = pd.concat([invoices_df, payments_df], ignore_index=True, sort=False)
        
        # Column conflict resolution with projects
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        if 'name' in combined_df.columns and 'name' in projects_df.columns:
            projects_df = projects_df.rename(columns={'name': 'project_name'})
            logger.info("✅ Renamed projects.name → project_name")
        
        if 'number' in combined_df.columns and 'number' in projects_df.columns:
            projects_df = projects_df.rename(columns={'number': 'project_number'})
            logger.info("✅ Renamed projects.number → project_number")
        
        if 'city' in combined_df.columns and 'city' in projects_df.columns:
            projects_df = projects_df.rename(columns={'city': 'project_city'})
            logger.info("✅ Renamed projects.city → project_city")
        
        if 'state' in combined_df.columns and 'state' in projects_df.columns:
            projects_df = projects_df.rename(columns={'state': 'project_state'})
            logger.info("✅ Renamed projects.state → project_state")
        
        # Perform LEFT JOIN on project_id
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        unified_df = pd.merge(combined_df, projects_df, on='project_id', how='left')
        logger.info(f"📊 After JOIN: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Save to S3
        logger.info("💾 Saving unified invoices and payments data to S3...")
        output_path = f"{output_prefix}/output/unified-invoices-and-payments/unified_invoices_and_payments_{timestamp}.xlsx"
        
        # Convert to Excel
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            unified_df.to_excel(writer, index=False, sheet_name='Unified_Invoices_Payments')
        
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
        logger.info(f"Total records processed: {len(unified_df)}")
        logger.info(f"Records with project data: {unified_df['project_name'].notna().sum()}")
        if 'amount' in unified_df.columns:
            total_amount = pd.to_numeric(unified_df['amount'], errors='coerce').sum()
            logger.info(f"Total amount: ${total_amount:,.2f}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Prime Contract Invoices & Payments V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Prime Contract Invoices & Payments V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Prime Contract Invoices & Payments V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for prime contract invoices and payments based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for invoices and payments...")
    
    # invoice_payment_status (Fully Paid/Partially Paid/Approved - Pending Payment/Unpaid)
    logger.info("📊 Creating invoice_payment_status field...")
    
    # Try to determine payment status based on available data
    if 'status' in df.columns:
        # Use existing status if available
        df['invoice_payment_status'] = df['status'].astype(str)
    elif 'payment_amount' in df.columns and 'amount' in df.columns:
        # Calculate based on payment vs invoice amounts
        payment_amount = pd.to_numeric(df['payment_amount'], errors='coerce').fillna(0)
        invoice_amount = pd.to_numeric(df['amount'], errors='coerce').fillna(0)
        
        df['invoice_payment_status'] = np.where(
            payment_amount >= invoice_amount, 'Fully Paid',
            np.where(payment_amount > 0, 'Partially Paid',
                    np.where(df.get('approved', False), 'Approved - Pending Payment', 'Unpaid'))
        )
    elif 'paid_date' in df.columns or 'payment_date' in df.columns:
        # Use payment date presence
        payment_date_col = 'paid_date' if 'paid_date' in df.columns else 'payment_date'
        df['invoice_payment_status'] = np.where(
            df[payment_date_col].notna(), 'Fully Paid', 'Unpaid'
        )
    else:
        # Default status
        df['invoice_payment_status'] = 'Unknown'
        logger.warning("⚠️ Insufficient data to determine payment status")
    
    # invoice_amount_formatted
    logger.info("📊 Creating invoice_amount_formatted field...")
    if 'amount' in df.columns:
        invoice_amount = pd.to_numeric(df['amount'], errors='coerce').fillna(0)
        df['invoice_amount_formatted'] = invoice_amount.apply(lambda x: f"${x:,.2f}")
    elif 'invoice_amount' in df.columns:
        invoice_amount = pd.to_numeric(df['invoice_amount'], errors='coerce').fillna(0)
        df['invoice_amount_formatted'] = invoice_amount.apply(lambda x: f"${x:,.2f}")
    else:
        df['invoice_amount_formatted'] = "$0.00"
        logger.warning("⚠️ No amount column found for invoice_amount_formatted")
    
    # payment_amount_formatted
    logger.info("📊 Creating payment_amount_formatted field...")
    if 'payment_amount' in df.columns:
        payment_amount = pd.to_numeric(df['payment_amount'], errors='coerce').fillna(0)
        df['payment_amount_formatted'] = payment_amount.apply(lambda x: f"${x:,.2f}")
    elif 'paid_amount' in df.columns:
        payment_amount = pd.to_numeric(df['paid_amount'], errors='coerce').fillna(0)
        df['payment_amount_formatted'] = payment_amount.apply(lambda x: f"${x:,.2f}")
    else:
        df['payment_amount_formatted'] = "$0.00"
        logger.warning("⚠️ No payment amount column found for payment_amount_formatted")
    
    logger.info("✅ All calculated fields created successfully!")
    
    # Summary statistics
    if 'invoice_payment_status' in df.columns:
        status_counts = df['invoice_payment_status'].value_counts()
        logger.info(f"📊 Payment status distribution: {status_counts.to_dict()}")
    
    if 'amount' in df.columns:
        total_invoice_amount = pd.to_numeric(df['amount'], errors='coerce').sum()
        logger.info(f"💰 Total invoice amount: ${total_invoice_amount:,.2f}")
    
    if 'payment_amount' in df.columns:
        total_payment_amount = pd.to_numeric(df['payment_amount'], errors='coerce').sum()
        logger.info(f"💰 Total payment amount: ${total_payment_amount:,.2f}")
    
    return df
