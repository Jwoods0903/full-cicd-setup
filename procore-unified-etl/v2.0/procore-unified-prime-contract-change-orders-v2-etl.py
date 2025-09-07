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
    Lambda function for procore-unified-prime-contract-change-orders-v2-etl
    Standardized Lambda template configuration: 3008MB / 900s / openpyxl layer
    """
    
    try:
        logger.info("🚀 Starting Procore Unified Prime Contract Change Orders V2 ETL Lambda...")
        
        # Initialize AWS clients
        s3_client = boto3.client('s3')
        
        # Configuration
        bucket_name = 'procore-construction-data-prod-837107980418'
        input_prefix = 'customers/Haugland Group LLC'
        output_prefix = 'procore-unified-data'
        
        # Generate timestamp for output file
        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        
        logger.info("📥 Reading Prime Contract Change Orders file from S3...")
        
        # Download change orders file
        change_orders_key = f"{input_prefix}/prime-contract-change-orders.xlsx"
        change_orders_obj = s3_client.get_object(Bucket=bucket_name, Key=change_orders_key)
        change_orders_df = pd.read_excel(io.BytesIO(change_orders_obj['Body'].read()))
        logger.info(f"📊 Loaded Change Orders: {len(change_orders_df)} rows and {len(change_orders_df.columns)} columns")
        
        logger.info("📥 Reading Projects file from S3...")
        
        # Download projects file
        projects_key = f"{input_prefix}/projects_PRESERVED.xlsx"
        projects_obj = s3_client.get_object(Bucket=bucket_name, Key=projects_key)
        projects_df = pd.read_excel(io.BytesIO(projects_obj['Body'].read()))
        logger.info(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
        
        # Column conflict resolution
        logger.info("🏷️ Renaming common columns to avoid duplicates...")
        
        if 'name' in change_orders_df.columns and 'name' in projects_df.columns:
            projects_df = projects_df.rename(columns={'name': 'project_name'})
            logger.info("✅ Renamed projects.name → project_name")
        
        if 'number' in change_orders_df.columns and 'number' in projects_df.columns:
            projects_df = projects_df.rename(columns={'number': 'project_number'})
            logger.info("✅ Renamed projects.number → project_number")
        
        if 'city' in change_orders_df.columns and 'city' in projects_df.columns:
            projects_df = projects_df.rename(columns={'city': 'project_city'})
            logger.info("✅ Renamed projects.city → project_city")
        
        if 'state' in change_orders_df.columns and 'state' in projects_df.columns:
            projects_df = projects_df.rename(columns={'state': 'project_state'})
            logger.info("✅ Renamed projects.state → project_state")
        
        # Perform LEFT JOIN on project_id
        logger.info("🔗 Performing LEFT JOIN on project_id...")
        unified_df = pd.merge(change_orders_df, projects_df, on='project_id', how='left')
        logger.info(f"📊 After JOIN: {len(unified_df)} rows, {len(unified_df.columns)} columns")
        
        # Create calculated fields
        unified_df = create_calculated_fields(unified_df)
        
        # Save to S3
        logger.info("💾 Saving unified change orders data to S3...")
        output_path = f"{output_prefix}/output/unified-prime-contract-change-orders/unified_prime_contract_change_orders_{timestamp}.xlsx"
        
        # Convert to Excel
        excel_buffer = io.BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            unified_df.to_excel(writer, index=False, sheet_name='Unified_Change_Orders')
        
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
        logger.info(f"Total change orders processed: {len(unified_df)}")
        logger.info(f"Change orders with project data: {unified_df['project_name'].notna().sum()}")
        if 'grand_total' in unified_df.columns:
            total_amount = unified_df['grand_total'].sum()
            logger.info(f"Total change order amount: ${total_amount:,.2f}")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Procore Unified Prime Contract Change Orders V2 ETL completed successfully',
                'output_file': output_path,
                'records_processed': len(unified_df),
                'columns_count': len(unified_df.columns),
                'timestamp': timestamp
            })
        }
        
    except Exception as e:
        logger.error(f"❌ Error in Prime Contract Change Orders V2 ETL: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e),
                'message': 'Prime Contract Change Orders V2 ETL failed'
            })
        }

def create_calculated_fields(df):
    """
    Create calculated fields for prime contract change orders based on production requirements
    """
    
    logger.info("🔄 Creating calculated fields for prime contract change orders...")
    
    # PC_CO_documentation_quality_score (8 fields, uses revised_substantial_completion_date)
    logger.info("📊 Creating PC_CO_documentation_quality_score...")
    quality_fields = [
        'title', 'description', 'created_at', 'grand_total', 
        'status', 'revised_substantial_completion_date', 'change_reason', 'approver'
    ]
    
    # Try alternative field names
    alternative_fields = {
        'revised_substantial_completion_date': 'completion_date',
        'grand_total': 'amount',
        'change_reason': 'reason',
        'approver': 'approved_by'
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
        df['PC_CO_documentation_quality_score'] = sum(score_components) / len(available_fields)
    else:
        df['PC_CO_documentation_quality_score'] = 0
        logger.warning("⚠️ No valid fields found for PC_CO_documentation_quality_score")
    
    # PC_CO_ID_risky (prime_contract_change_order_id + " - " + title)
    logger.info("📊 Creating PC_CO_ID_risky field...")
    id_field = None
    for field in ['prime_contract_change_order_id', 'change_order_id', 'id']:
        if field in df.columns:
            id_field = field
            break
    
    if id_field and 'title' in df.columns:
        df['PC_CO_ID_risky'] = df[id_field].astype(str) + " - " + df['title'].astype(str).fillna('')
    else:
        df['PC_CO_ID_risky'] = df.get('title', '').astype(str)
        logger.warning("⚠️ Missing change order ID or title columns")
    
    # PC_CO_risk_score (complex logic: 0 if approved/invoiced, else 20/40/60/80/100 based on grand_total)
    logger.info("📊 Creating PC_CO_risk_score field...")
    
    # Initialize risk score
    df['PC_CO_risk_score'] = 0
    
    if 'status' in df.columns:
        # Set to 0 if approved or invoiced
        approved_statuses = ['APPROVED', 'INVOICED', 'COMPLETE', 'CLOSED']
        is_approved = df['status'].astype(str).str.upper().isin(approved_statuses)
        
        if 'grand_total' in df.columns:
            # Risk based on amount for non-approved items
            grand_total = pd.to_numeric(df['grand_total'], errors='coerce').fillna(0)
            
            # Risk tiers based on amount
            risk_score = np.where(
                grand_total < 10000, 20,
                np.where(grand_total < 25000, 40,
                        np.where(grand_total < 50000, 60,
                                np.where(grand_total < 100000, 80, 100)))
            )
            
            # Apply risk only to non-approved items
            df['PC_CO_risk_score'] = np.where(is_approved, 0, risk_score)
        else:
            # Default risk for non-approved items when no amount available
            df['PC_CO_risk_score'] = np.where(is_approved, 0, 50)
            logger.warning("⚠️ Missing grand_total column for detailed risk calculation")
    else:
        # Default medium risk if no status available
        df['PC_CO_risk_score'] = 50
        logger.warning("⚠️ Missing status column for PC_CO_risk_score")
    
    logger.info("✅ All calculated fields created successfully!")
    
    # Summary statistics
    if 'PC_CO_documentation_quality_score' in df.columns:
        avg_quality = df['PC_CO_documentation_quality_score'].mean()
        logger.info(f"📈 Average documentation quality: {avg_quality:.3f}")
    
    if 'PC_CO_risk_score' in df.columns:
        avg_risk = df['PC_CO_risk_score'].mean()
        logger.info(f"🚨 Average risk score: {avg_risk:.1f}")
        
        high_risk = (df['PC_CO_risk_score'] >= 80).sum()
        logger.info(f"🚨 High-risk change orders (score ≥80): {high_risk}")
    
    if 'grand_total' in df.columns:
        total_value = pd.to_numeric(df['grand_total'], errors='coerce').sum()
        logger.info(f"💰 Total change order value: ${total_value:,.2f}")
    
    return df
