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
    Create calculated fields for meetings based on user requirements
    """
    
    print("🔄 Creating calculated fields for meetings...")
    
    # meetings_documentation_quality_score = (if(attendees="", 0, 1) + if(item_count="", 0, 1) + if(location="", 0, 1) + if(meeting_date="", 0, 1) + if(overview="", 0, 1))/5
    print("📊 Creating meetings_documentation_quality_score...")
    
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
    
    print(f"✅ meetings_documentation_quality_score created for {len(df)} meetings")
    
    avg_score = df['meetings_documentation_quality_score'].mean()
    print(f"📈 Average documentation quality score: {avg_score:.3f}")
    
    perfect_docs = (df['meetings_documentation_quality_score'] == 1.0).sum()
    print(f"📋 Meetings with perfect documentation (score=1.0): {perfect_docs}")
    
    print("✅ All calculated fields created successfully!")
    return df

def main():
    """Main ETL process for unified Meeting-Project data"""
    
    print("🚀 Starting Procore Unified Meeting ETL Job...")
    
    s3_client = boto3.client('s3')
    
    print("📥 Reading Meetings file from S3...")
    meetings_temp_file = "/tmp/meeting_PRESERVED.xlsx"
    s3_client.download_file('procore-construction-data-prod-837107980418', 
                           'customers/Haugland Group LLC/meeting_PRESERVED.xlsx', 
                           meetings_temp_file)
    meetings_df = pd.read_excel(meetings_temp_file)
    print(f"📊 Loaded Meetings: {len(meetings_df)} rows and {len(meetings_df.columns)} columns")
    
    print("📥 Reading Projects file from S3...")
    projects_temp_file = "/tmp/projects_PRESERVED.xlsx"
    s3_client.download_file('procore-construction-data-prod-837107980418', 
                           'customers/Haugland Group LLC/projects_PRESERVED.xlsx', 
                           projects_temp_file)
    projects_df = pd.read_excel(projects_temp_file)
    print(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
    
    print("🏷️ Renaming common columns to avoid duplicates...")
    
    project_cols = set(projects_df.columns)
    meeting_cols = set(meetings_df.columns)
    common_cols = project_cols & meeting_cols
    
    special_cols = {'company_id', 'project_id'}
    common_to_rename = common_cols - special_cols
    
    print(f"Common columns found: {sorted(common_cols)}")
    print(f"Special columns (keep from project only): {sorted(special_cols)}")
    print(f"Columns to rename: {sorted(common_to_rename)}")
    print(f"Note: project_id kept in both for join, but final output will use project source only")
    
    special_cols_to_drop = {'company_id'}
    meetings_df_cleaned = meetings_df.drop(columns=[col for col in special_cols_to_drop if col in meetings_df.columns])
    print(f"Dropped {len(special_cols_to_drop & meeting_cols)} special columns from meeting data (kept project_id for join)")
    
    projects_rename_map = {col: f'project_{col}' for col in common_to_rename if col in projects_df.columns}
    meetings_rename_map = {col: f'meeting_{col}' for col in common_to_rename if col in meetings_df_cleaned.columns}
    
    projects_df_renamed = projects_df.rename(columns=projects_rename_map)
    meetings_df_renamed = meetings_df_cleaned.rename(columns=meetings_rename_map)
    
    print(f"Renamed {len(projects_rename_map)} columns in projects data with 'project_' prefix")
    print(f"Renamed {len(meetings_rename_map)} columns in meeting data with 'meeting_' prefix")
    
    mixed_type_columns = ['owner_type', 'project_number', 'address', 'city', 'state_name', 'zip', 'county', 'description']
    
    for col in mixed_type_columns:
        if col in projects_df_renamed.columns:
            projects_df_renamed[col] = projects_df_renamed[col].astype(str)
            print(f"✅ Converted projects.{col} to string type")
        if col in meetings_df_renamed.columns:
            meetings_df_renamed[col] = meetings_df_renamed[col].astype(str)
            print(f"✅ Converted meetings.{col} to string type")
    
    print("🔗 Performing LEFT JOIN on project_id...")
    print(f"Before join - Meetings: {len(meetings_df_renamed)} rows, Projects: {len(projects_df_renamed)} rows")
    
    unified_df = meetings_df_renamed.merge(projects_df_renamed, on='project_id', how='left', suffixes=('_meeting_dup', ''))
    
    if 'project_id_meeting_dup' in unified_df.columns:
        unified_df = unified_df.drop(columns=['project_id_meeting_dup'])
        print("✅ Dropped duplicate project_id from meeting source")
    
    print(f"After join - Unified: {len(unified_df)} rows and {len(unified_df.columns)} columns")
    print(f"✅ LEFT JOIN completed - all {len(meetings_df_renamed)} meetings preserved")
    
    unified_df = create_calculated_fields(unified_df)
    
    print("🔄 Reordering columns: Project → Meeting → Calculated fields...")
    
    project_cols_renamed = [col for col in projects_df_renamed.columns if col != 'project_id']
    meeting_cols_renamed = [col for col in meetings_df_renamed.columns if col != 'project_id']
    calculated_cols = ['meetings_documentation_quality_score']
    
    final_column_order = ['project_id'] + project_cols_renamed + meeting_cols_renamed + calculated_cols
    
    final_column_order = [col for col in final_column_order if col in unified_df.columns]
    
    unified_df = unified_df[final_column_order]
    
    print(f"✅ Columns reordered: {len(project_cols_renamed)} project + {len(meeting_cols_renamed)} meeting + {len(calculated_cols)} calculated = {len(final_column_order)} total")
    
    print("📈 Sample of unified data:")
    sample_cols = ['project_id', 'name', 'project_type', 'title', 'meeting_date', 
                   'project_created_at', 'meeting_created_at']
    available_cols = [col for col in sample_cols if col in unified_df.columns]
    print(unified_df[available_cols].head(3).to_string(index=False))
    
    print("💾 Converting to CSV format...")
    temp_csv = "/tmp/procore-unified-meeting.csv"
    unified_df.to_csv(temp_csv, index=False)
    
    output_path = "s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-meeting.csv"
    print(f"📤 Uploading CSV to: {output_path}")
    
    s3_client.upload_file(temp_csv, 
                         'procore-construction-data-prod-837107980418', 
                         'procore-unified-data/procore-unified-meeting.csv')
    
    print("✅ Procore Unified Meeting ETL complete!")
    print(f"📄 Output saved to: {output_path}")
    print(f"📊 Final dataset: {len(unified_df)} rows, {len(unified_df.columns)} columns")
    
    print("\n📈 Summary Statistics:")
    print(f"Total meetings processed: {len(unified_df)}")
    print(f"Meetings with project data: {unified_df['name'].notna().sum()}")
    if 'meeting_date' in unified_df.columns:
        print(f"Meetings with dates: {unified_df['meeting_date'].notna().sum()}")

if __name__ == "__main__":
    main()

job.commit()
