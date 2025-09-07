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
    Create calculated fields for photo data
    """
    
    print("🔄 Creating calculated fields for photos...")
    
    date_columns = ['photo_created_at', 'actual_start_date', 'projected_finish_date']
    for col in date_columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
            print(f"✅ Converted {col} to datetime")
    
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
        print("✅ Created photo_perc_into_proj with bounds (-0.5 to 1.5)")
    else:
        print("❌ Cannot create photo_perc_into_proj - missing required date columns")
    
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
    print("✅ Created photo_documentation_quality_score")
    
    print("✅ All calculated fields created successfully!")
    return df

def main():
    """Main ETL process for unified Photo-Project data"""
    
    print("🚀 Starting Procore Unified Photo ETL Job...")
    
    s3_client = boto3.client('s3')
    
    print("📥 Reading Photos file from S3...")
    photos_temp_file = "/tmp/photo_PRESERVED.xlsx"
    s3_client.download_file('procore-construction-data-prod-837107980418', 
                           'customers/Haugland Group LLC/photo_PRESERVED.xlsx', 
                           photos_temp_file)
    photos_df = pd.read_excel(photos_temp_file)
    print(f"📊 Loaded Photos: {len(photos_df)} rows and {len(photos_df.columns)} columns")
    
    print("📥 Reading Projects file from S3...")
    projects_temp_file = "/tmp/projects_PRESERVED.xlsx"
    s3_client.download_file('procore-construction-data-prod-837107980418', 
                           'customers/Haugland Group LLC/projects_PRESERVED.xlsx', 
                           projects_temp_file)
    projects_df = pd.read_excel(projects_temp_file)
    print(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
    
    print("🏷️ Renaming common columns to avoid duplicates...")
    
    project_cols = set(projects_df.columns)
    photo_cols = set(photos_df.columns)
    common_cols = project_cols & photo_cols
    
    special_cols = {'company_id', 'project_id'}
    common_to_rename = common_cols - special_cols
    
    print(f"Common columns found: {sorted(common_cols)}")
    print(f"Special columns (keep unchanged): {sorted(special_cols)}")
    print(f"Columns to rename: {sorted(common_to_rename)}")
    
    projects_rename_map = {col: f'project_{col}' for col in common_to_rename if col in projects_df.columns}
    photos_rename_map = {col: f'photo_{col}' for col in common_to_rename if col in photos_df.columns}
    
    projects_df_renamed = projects_df.rename(columns=projects_rename_map)
    photos_df_renamed = photos_df.rename(columns=photos_rename_map)
    
    print(f"Renamed {len(projects_rename_map)} columns in projects data with 'project_' prefix")
    print(f"Renamed {len(photos_rename_map)} columns in photo data with 'photo_' prefix")
    
    mixed_type_columns = ['owner_type', 'project_number', 'address', 'city', 'state_name', 'zip', 'county', 'description']
    
    for col in mixed_type_columns:
        if col in projects_df_renamed.columns:
            projects_df_renamed[col] = projects_df_renamed[col].astype(str)
            print(f"✅ Converted projects.{col} to string type")
        photo_col = f'photo_{col}'
        if photo_col in photos_df_renamed.columns:
            photos_df_renamed[photo_col] = photos_df_renamed[photo_col].astype(str)
            print(f"✅ Converted photos.{photo_col} to string type")
    
    print("🔗 Performing LEFT JOIN on project_id...")
    print(f"Before join - Photos: {len(photos_df_renamed)} rows, Projects: {len(projects_df_renamed)} rows")
    
    unified_df = photos_df_renamed.merge(projects_df_renamed, on='project_id', how='left', suffixes=('', '_project_dup'))
    
    duplicate_cols = [col for col in unified_df.columns if col.endswith('_project_dup')]
    if duplicate_cols:
        unified_df = unified_df.drop(columns=duplicate_cols)
        print(f"✅ Dropped {len(duplicate_cols)} duplicate columns from project source")
    
    print(f"After join - Unified: {len(unified_df)} rows and {len(unified_df.columns)} columns")
    print(f"✅ LEFT JOIN completed - all {len(photos_df_renamed)} photos preserved")
    
    unified_df = create_calculated_fields(unified_df)
    
    print("🔄 Reordering columns: Project → Photo → Calculated fields...")
    
    project_cols_renamed = [col for col in projects_df_renamed.columns if col != 'project_id']
    photo_cols_renamed = [col for col in photos_df_renamed.columns if col != 'project_id']
    calculated_cols = ['photo_perc_into_proj', 'photo_documentation_quality_score']
    
    final_column_order = ['project_id'] + project_cols_renamed + photo_cols_renamed + calculated_cols
    
    final_column_order = [col for col in final_column_order if col in unified_df.columns]
    
    unified_df = unified_df[final_column_order]
    
    print(f"✅ Columns reordered: {len(project_cols_renamed)} project + {len(photo_cols_renamed)} photo + {len(calculated_cols)} calculated = {len(final_column_order)} total")
    
    print("📈 Sample of unified data:")
    sample_cols = ['project_id', 'name', 'project_type', 'photo_created_at', 'photo_description']
    available_cols = [col for col in sample_cols if col in unified_df.columns]
    if available_cols:
        print(unified_df[available_cols].head(3).to_string(index=False))
    else:
        print("Sample columns not available - showing first few columns instead")
        print(unified_df.iloc[:3, :8].to_string(index=False))
    
    print("💾 Converting to CSV format...")
    temp_csv = "/tmp/procore-unified-photo.csv"
    unified_df.to_csv(temp_csv, index=False)
    
    output_path = "s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-photo.csv"
    print(f"📤 Uploading CSV to: {output_path}")
    
    s3_client.upload_file(temp_csv, 
                         'procore-construction-data-prod-837107980418', 
                         'procore-unified-data/procore-unified-photo.csv')
    
    print("✅ Procore Unified Photo ETL complete!")
    print(f"📄 Output saved to: {output_path}")
    print(f"📊 Final dataset: {len(unified_df)} rows, {len(unified_df.columns)} columns")
    
    print("\n📈 Summary Statistics:")
    print(f"Total photos processed: {len(unified_df)}")
    print(f"Photos with project data: {unified_df['name'].notna().sum()}")
    if 'photo_created_at' in unified_df.columns:
        print(f"Photos with creation date: {unified_df['photo_created_at'].notna().sum()}")
    print(f"Number of unique projects: {unified_df['project_id'].nunique()}")

if __name__ == "__main__":
    main()

job.commit()
