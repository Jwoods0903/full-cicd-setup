import json
import boto3
import pandas as pd
import numpy as np
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def lambda_handler(event, context):
    """
    AWS Lambda function for Procore Unified Prime Contract Invoices & Payments ETL
    Combines invoices and payments data with project context and calculated fields
    """
    
    try:
        print("🚀 Starting Procore Unified Prime Contract Invoices & Payments ETL...")
        
        s3_client = boto3.client('s3')
        
        # Load Projects data
        print("📥 Loading Projects reference data...")
        projects_temp_file = "/tmp/projects_PRESERVED.xlsx"
        s3_client.download_file('procore-construction-data-prod-837107980418', 
                               'customers/Haugland Group LLC/projects_PRESERVED.xlsx', 
                               projects_temp_file)
        projects_df = pd.read_excel(projects_temp_file)
        print(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Load Prime Contract Invoices data
        print("📥 Loading Prime Contract Invoices data...")
        invoices_temp_file = "/tmp/prime_contract_invoices_PRESERVED.xlsx"
        s3_client.download_file('procore-construction-data-prod-837107980418', 
                               'customers/Haugland Group LLC/prime_contract_invoices_PRESERVED.xlsx', 
                               invoices_temp_file)
        invoices_df = pd.read_excel(invoices_temp_file)
        print(f"📊 Loaded Prime Contract Invoices: {len(invoices_df)} rows and {len(invoices_df.columns)} columns")
        
        # Load Prime Contract Payments data
        print("📥 Loading Prime Contract Payments data...")
        payments_temp_file = "/tmp/prime_contract_payments_PRESERVED.xlsx"
        s3_client.download_file('procore-construction-data-prod-837107980418', 
                               'customers/Haugland Group LLC/prime_contract_payments_PRESERVED.xlsx', 
                               payments_temp_file)
        payments_df = pd.read_excel(payments_temp_file)
        print(f"📊 Loaded Prime Contract Payments: {len(payments_df)} rows and {len(payments_df.columns)} columns")
        
        # Rename common columns to avoid conflicts
        print("🏷️ Renaming common columns to avoid duplicates...")
        
        # Find common columns between all datasets
        project_cols = set(projects_df.columns)
        invoice_cols = set(invoices_df.columns)
        payment_cols = set(payments_df.columns)
        
        # Special columns that link datasets
        special_cols = {'company_id', 'project_id', 'prime_contract_id'}
        
        # Common columns that need prefixing
        invoice_common = (project_cols & invoice_cols) - special_cols
        payment_common = (project_cols & payment_cols) - special_cols
        invoice_payment_common = (invoice_cols & payment_cols) - special_cols
        
        print(f"Invoice-Project common columns: {sorted(invoice_common)}")
        print(f"Payment-Project common columns: {sorted(payment_common)}")
        print(f"Invoice-Payment common columns: {sorted(invoice_payment_common)}")
        
        # Rename columns with prefixes
        projects_rename_map = {}
        for col in (invoice_common | payment_common):
            if col in projects_df.columns:
                projects_rename_map[col] = f'project_{col}'
        
        invoices_rename_map = {}
        for col in (invoice_common | invoice_payment_common):
            if col in invoices_df.columns:
                invoices_rename_map[col] = f'invoice_{col}'
        
        payments_rename_map = {}
        for col in (payment_common | invoice_payment_common):
            if col in payments_df.columns:
                payments_rename_map[col] = f'payment_{col}'
        
        # Apply renaming
        projects_df_renamed = projects_df.rename(columns=projects_rename_map)
        invoices_df_renamed = invoices_df.rename(columns=invoices_rename_map)
        payments_df_renamed = payments_df.rename(columns=payments_rename_map)
        
        print(f"Renamed {len(projects_rename_map)} project columns")
        print(f"Renamed {len(invoices_rename_map)} invoice columns") 
        print(f"Renamed {len(payments_rename_map)} payment columns")
        
        # Join Invoices with Projects
        print("🔗 Performing LEFT JOIN: Invoices with Projects...")
        print(f"Before join - Invoices: {len(invoices_df_renamed)} rows, Projects: {len(projects_df_renamed)} rows")
        
        unified_df = invoices_df_renamed.merge(projects_df_renamed, on='project_id', how='left', suffixes=('', '_project_dup'))
        
        # Remove duplicate columns from project source
        duplicate_cols = [col for col in unified_df.columns if col.endswith('_project_dup')]
        if duplicate_cols:
            unified_df = unified_df.drop(columns=duplicate_cols)
            print(f"✅ Dropped {len(duplicate_cols)} duplicate columns from project source")
        
        print(f"After invoice-project join: {len(unified_df)} rows and {len(unified_df.columns)} columns")
        
        # Join with Payments data
        print("🔗 Performing LEFT JOIN: Invoice-Project data with Payments...")
        print(f"Before join - Unified: {len(unified_df)} rows, Payments: {len(payments_df_renamed)} rows")
        
        # Join on both project_id and prime_contract_id for more precise matching
        join_keys = ['project_id']
        if 'prime_contract_id' in unified_df.columns and 'prime_contract_id' in payments_df_renamed.columns:
            join_keys.append('prime_contract_id')
            print(f"Using join keys: {join_keys}")
        
        final_df = unified_df.merge(payments_df_renamed, on=join_keys, how='left', suffixes=('', '_payment_dup'))
        
        # Remove duplicate columns from payment source
        duplicate_cols = [col for col in final_df.columns if col.endswith('_payment_dup')]
        if duplicate_cols:
            final_df = final_df.drop(columns=duplicate_cols)
            print(f"✅ Dropped {len(duplicate_cols)} duplicate columns from payment source")
        
        print(f"After final join: {len(final_df)} rows and {len(final_df.columns)} columns")
        print(f"✅ All {len(invoices_df_renamed)} invoices preserved in final dataset")
        
        # Create calculated fields
        final_df = create_calculated_fields(final_df)
        
        # Reorder columns: Project → Invoice → Payment → Calculated
        print("🔄 Reordering columns: Project → Invoice → Payment → Calculated fields...")
        
        project_cols_renamed = [col for col in projects_df_renamed.columns if col not in join_keys]
        invoice_cols_renamed = [col for col in invoices_df_renamed.columns if col not in join_keys]
        payment_cols_renamed = [col for col in payments_df_renamed.columns if col not in join_keys]
        calculated_cols = ['invoice_payment_documentation_quality_score', 'invoice_payment_financial_risk_score', 'invoice_payment_status_summary']
        
        final_column_order = join_keys + project_cols_renamed + invoice_cols_renamed + payment_cols_renamed + calculated_cols
        final_column_order = [col for col in final_column_order if col in final_df.columns]
        
        final_df = final_df[final_column_order]
        
        print(f"✅ Columns reordered: {len(join_keys)} keys + {len(project_cols_renamed)} project + {len(invoice_cols_renamed)} invoice + {len(payment_cols_renamed)} payment + {len(calculated_cols)} calculated = {len(final_column_order)} total")
        
        # Generate output filename with timestamp
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        output_filename = f"unified_prime_contract_invoices_payments_{timestamp}.xlsx"
        temp_output_path = f"/tmp/{output_filename}"
        
        # Save to Excel format
        print("💾 Converting to Excel format...")
        final_df.to_excel(temp_output_path, index=False, engine='openpyxl')
        
        # Upload to S3
        output_s3_key = f"procore-unified-data/output/unified-prime-contract-invoices-payments/{output_filename}"
        print(f"📤 Uploading to S3: s3://procore-construction-data-prod-837107980418/{output_s3_key}")
        
        s3_client.upload_file(temp_output_path, 
                             'procore-construction-data-prod-837107980418', 
                             output_s3_key)
        
        print("✅ Procore Unified Prime Contract Invoices & Payments ETL complete!")
        print(f"📄 Output saved to: s3://procore-construction-data-prod-837107980418/{output_s3_key}")
        print(f"📊 Final dataset: {len(final_df)} rows, {len(final_df.columns)} columns")
        
        # Summary statistics
        print("\n📈 Summary Statistics:")
        print(f"Total invoices processed: {len(final_df)}")
        print(f"Invoices with project data: {final_df['name'].notna().sum()}")
        print(f"Invoices with payment data: {final_df[[col for col in payment_cols_renamed if col in final_df.columns]].notna().any(axis=1).sum()}")
        print(f"Number of unique projects: {final_df['project_id'].nunique()}")
        if 'prime_contract_id' in final_df.columns:
            print(f"Number of unique prime contracts: {final_df['prime_contract_id'].nunique()}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'ETL process completed successfully',
                'output_file': f"s3://procore-construction-data-prod-837107980418/{output_s3_key}",
                'total_records': len(final_df),
                'total_columns': len(final_df.columns)
            })
        }
        
    except Exception as e:
        logger.error(f"Error in ETL process: {str(e)}")
        print(f"❌ Error: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'ETL process failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for prime contract invoices and payments data
    """
    
    print("🔄 Creating calculated fields for prime contract invoices & payments...")
    
    # Invoice Payment Documentation Quality Score
    print("📊 Creating invoice_payment_documentation_quality_score...")
    
    # Fields to check for documentation quality
    doc_fields = ['invoice_date', 'invoice_due_date', 'payment_date', 'invoice_amount', 'payment_amount', 'invoice_status', 'payment_status']
    
    def calculate_doc_quality(row):
        score = 0
        for field in doc_fields:
            # Check both original field names and potential prefixed versions
            field_to_check = field
            if field not in df.columns:
                if f'invoice_{field}' in df.columns:
                    field_to_check = f'invoice_{field}'
                elif f'payment_{field}' in df.columns:
                    field_to_check = f'payment_{field}'
            
            if field_to_check in df.columns:
                value = row[field_to_check]
                if pd.notna(value) and str(value) != '' and str(value) != 'nan':
                    score += 1
        return score / len(doc_fields)
    
    df['invoice_payment_documentation_quality_score'] = df.apply(calculate_doc_quality, axis=1)
    print("✅ Created invoice_payment_documentation_quality_score")
    
    # Invoice Payment Financial Risk Score
    print("📊 Creating invoice_payment_financial_risk_score...")
    
    # Extract amount fields (handle different possible column names)
    invoice_amount_col = None
    payment_amount_col = None
    
    for col in df.columns:
        if 'invoice' in col.lower() and 'amount' in col.lower():
            invoice_amount_col = col
        if 'payment' in col.lower() and 'amount' in col.lower():
            payment_amount_col = col
    
    def calculate_financial_risk(row):
        risk_score = 0
        
        # Check for large invoice amounts (>$100k = higher risk)
        if invoice_amount_col and pd.notna(row.get(invoice_amount_col)):
            try:
                invoice_amt = float(str(row[invoice_amount_col]).replace('$', '').replace(',', ''))
                if invoice_amt > 100000:
                    risk_score += 30
                elif invoice_amt > 50000:
                    risk_score += 20
                elif invoice_amt > 10000:
                    risk_score += 10
            except (ValueError, TypeError):
                pass
        
        # Check for payment discrepancies
        if (invoice_amount_col and payment_amount_col and 
            pd.notna(row.get(invoice_amount_col)) and pd.notna(row.get(payment_amount_col))):
            try:
                invoice_amt = float(str(row[invoice_amount_col]).replace('$', '').replace(',', ''))
                payment_amt = float(str(row[payment_amount_col]).replace('$', '').replace(',', ''))
                if abs(invoice_amt - payment_amt) > (invoice_amt * 0.05):  # >5% difference
                    risk_score += 25
            except (ValueError, TypeError):
                pass
        
        # Check payment status
        payment_status_col = None
        for col in df.columns:
            if 'payment' in col.lower() and 'status' in col.lower():
                payment_status_col = col
                break
        
        if payment_status_col and pd.notna(row.get(payment_status_col)):
            status = str(row[payment_status_col]).lower()
            if any(keyword in status for keyword in ['pending', 'delayed', 'overdue', 'rejected']):
                risk_score += 20
        
        return min(risk_score, 100)  # Cap at 100
    
    df['invoice_payment_financial_risk_score'] = df.apply(calculate_financial_risk, axis=1)
    print("✅ Created invoice_payment_financial_risk_score")
    
    # Invoice Payment Status Summary
    print("📊 Creating invoice_payment_status_summary...")
    
    def create_status_summary(row):
        invoice_status = ''
        payment_status = ''
        
        # Find status columns
        for col in df.columns:
            if 'invoice' in col.lower() and 'status' in col.lower() and pd.notna(row.get(col)):
                invoice_status = str(row[col])
            if 'payment' in col.lower() and 'status' in col.lower() and pd.notna(row.get(col)):
                payment_status = str(row[col])
        
        if invoice_status and payment_status:
            return f"Invoice: {invoice_status} | Payment: {payment_status}"
        elif invoice_status:
            return f"Invoice: {invoice_status} | Payment: N/A"
        elif payment_status:
            return f"Invoice: N/A | Payment: {payment_status}"
        else:
            return "Invoice: N/A | Payment: N/A"
    
    df['invoice_payment_status_summary'] = df.apply(create_status_summary, axis=1)
    print("✅ Created invoice_payment_status_summary")
    
    print("✅ All calculated fields created successfully!")
    return df
