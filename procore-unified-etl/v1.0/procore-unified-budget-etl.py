import sys
import subprocess

try:
    import openpyxl
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "openpyxl"])
    import openpyxl

from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
import boto3
import pandas as pd
import numpy as np

args = getResolvedOptions(sys.argv, ['JOB_NAME'])

sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)
job.init(args['JOB_NAME'], args)

def create_calculated_fields(df):
    """
    Create calculated fields for budget data
    """
    
    print("🔄 Creating calculated fields...")
    
    date_columns = ['budget_created_at', 'budget_updated_at', 'actual_start_date', 'projected_finish_date']
    for col in date_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
            print(f"✅ Converted {col} to datetime")
    
    if 'budget_created_at' in df.columns and 'budget_updated_at' in df.columns:
        df['budget_revision'] = np.where(
            (df['budget_created_at'].notna()) & (df['budget_updated_at'].notna()),
            np.where(df['budget_created_at'] < df['budget_updated_at'], 1, 0),
            np.nan
        )
        print("✅ Created budget_revision")
    
    if all(col in df.columns for col in ['budget_created_at', 'actual_start_date', 'projected_finish_date']):
        numerator = df['budget_created_at'] - df['actual_start_date']
        denominator = df['projected_finish_date'] - df['actual_start_date']
        
        df['budget_perc_into_proj'] = np.where(
            (df['budget_created_at'].notna()) & (df['actual_start_date'].notna()) & (df['projected_finish_date'].notna()) & (denominator.dt.days > 0),
            numerator.dt.days / denominator.dt.days,
            np.nan
        )
        
        df['budget_perc_into_proj'] = np.where(
            df['budget_perc_into_proj'].notna(),
            np.clip(df['budget_perc_into_proj'], -1.0, 1.5),
            df['budget_perc_into_proj']
        )
        print("✅ Created budget_perc_into_proj with bounds (-1.0 to 1.5)")
    
    print("✅ All calculated fields created successfully!")
    
    return df

def main():
    """Main ETL process for unified Budget-Project data"""
    
    print("🚀 Starting Procore Unified Budget ETL Job...")
    
    s3_client = boto3.client('s3')
    
    print("📥 Reading Budget Line Items file from S3...")
    budget_temp_file = "/tmp/budget_line_items.xlsx"
    s3_client.download_file('procore-construction-data-prod-837107980418', 
                           'customers/Haugland Group LLC/budget_line_items.xlsx', 
                           budget_temp_file)
    budget_df = pd.read_excel(budget_temp_file)
    print(f"📊 Loaded Budget Line Items: {len(budget_df)} rows and {len(budget_df.columns)} columns")
    
    print("📥 Reading Projects file from S3...")
    projects_temp_file = "/tmp/projects_PRESERVED.xlsx"
    s3_client.download_file('procore-construction-data-prod-837107980418', 
                           'customers/Haugland Group LLC/projects_PRESERVED.xlsx', 
                           projects_temp_file)
    projects_df = pd.read_excel(projects_temp_file)
    print(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
    
    print("🏷️ Renaming common columns to avoid duplicates...")
    
    project_cols = set(projects_df.columns)
    budget_cols = set(budget_df.columns)
    common_cols = project_cols & budget_cols
    
    special_cols = {'company_id', 'project_id'}
    common_to_rename = common_cols - special_cols
    
    print(f"Common columns found: {sorted(common_cols)}")
    print(f"Special columns (keep from project only): {sorted(special_cols)}")
    print(f"Columns to rename: {sorted(common_to_rename)}")
    print(f"Note: project_id kept in both for join, but final output will use project source only")
    
    special_cols_to_drop = {'company_id'}
    budget_df_cleaned = budget_df.drop(columns=[col for col in special_cols_to_drop if col in budget_df.columns])
    print(f"Dropped {len(special_cols_to_drop & budget_cols)} special columns from budget data (kept project_id for join)")
    
    projects_rename_map = {col: f'project_{col}' for col in common_to_rename if col in projects_df.columns}
    budget_rename_map = {col: f'budget_{col}' for col in common_to_rename if col in budget_df_cleaned.columns}
    
    projects_df_renamed = projects_df.rename(columns=projects_rename_map)
    budget_df_renamed = budget_df_cleaned.rename(columns=budget_rename_map)
    
    print(f"Renamed {len(projects_rename_map)} columns in projects data with 'project_' prefix")
    print(f"Renamed {len(budget_rename_map)} columns in budget data with 'budget_' prefix")
    
    mixed_type_columns = ['owner_type', 'project_number', 'address', 'city', 'state_name', 'zip', 'county', 'description']
    
    for col in mixed_type_columns:
        if col in projects_df_renamed.columns:
            projects_df_renamed[col] = projects_df_renamed[col].astype(str)
            print(f"✅ Converted projects.{col} to string type")
        if col in budget_df_renamed.columns:
            budget_df_renamed[col] = budget_df_renamed[col].astype(str)
            print(f"✅ Converted budget.{col} to string type")
    
    print("🔗 Performing LEFT JOIN on project_id...")
    print(f"Before join - Budget Line Items: {len(budget_df_renamed)} rows, Projects: {len(projects_df_renamed)} rows")
    
    unified_df = budget_df_renamed.merge(projects_df_renamed, on='project_id', how='left', suffixes=('_budget_dup', ''))
    
    if 'project_id_budget_dup' in unified_df.columns:
        unified_df = unified_df.drop(columns=['project_id_budget_dup'])
        print("✅ Dropped duplicate project_id from budget source")
    
    print(f"After join - Unified: {len(unified_df)} rows and {len(unified_df.columns)} columns")
    print(f"✅ LEFT JOIN completed - all {len(budget_df_renamed)} budget line items preserved")
    
    unified_df = create_calculated_fields(unified_df)
    
    print("🔄 Reordering columns: Project → Budget → Calculated fields...")
    
    project_cols_renamed = [col for col in projects_df_renamed.columns if col != 'project_id']
    budget_cols_renamed = [col for col in budget_df_renamed.columns if col != 'project_id']
    calculated_cols = ['budget_revision', 'budget_perc_into_proj']
    
    final_column_order = ['project_id'] + project_cols_renamed + budget_cols_renamed + calculated_cols
    
    final_column_order = [col for col in final_column_order if col in unified_df.columns]
    
    unified_df = unified_df[final_column_order]
    
    print(f"✅ Columns reordered: {len(project_cols_renamed)} project + {len(budget_cols_renamed)} budget + {len(calculated_cols)} calculated = {len(final_column_order)} total")
    
    print("📈 Sample of unified data:")
    sample_cols = ['project_id', 'name', 'project_type', 'budget_line_item_id', 'original_budget_amount', 
                   'project_created_at', 'budget_created_at']
    available_cols = [col for col in sample_cols if col in unified_df.columns]
    if available_cols:
        print(unified_df[available_cols].head(3).to_string(index=False))
    else:
        print("Sample columns not available - showing first few columns instead")
        print(unified_df.iloc[:3, :5].to_string(index=False))
    
    print("💾 Converting to CSV format...")
    temp_csv = "/tmp/procore-unified-budget.csv"
    unified_df.to_csv(temp_csv, index=False)
    
    output_path = "s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-budget.csv"
    print(f"📤 Uploading CSV to: {output_path}")
    
    s3_client.upload_file(temp_csv, 
                         'procore-construction-data-prod-837107980418', 
                         'procore-unified-data/procore-unified-budget.csv')
    
    print("✅ Procore Unified Budget ETL complete!")
    print(f"📄 Output saved to: {output_path}")
    print(f"📊 Final dataset: {len(unified_df)} rows, {len(unified_df.columns)} columns")
    
    print("\n📈 Summary Statistics:")
    print(f"Total budget line items processed: {len(unified_df)}")
    if 'name' in unified_df.columns:
        print(f"Budget line items with project data: {unified_df['name'].notna().sum()}")
    if 'original_budget_amount' in unified_df.columns:
        total_budget = unified_df['original_budget_amount'].sum()
        print(f"Total budget amount: ${total_budget:,.2f}")
        print(f"Average line item amount: ${unified_df['original_budget_amount'].mean():,.2f}")

if __name__ == "__main__":
    main()

job.commit()
