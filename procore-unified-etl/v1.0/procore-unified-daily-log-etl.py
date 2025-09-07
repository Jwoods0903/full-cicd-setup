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
from awsglue.context import GlueCon    # Perform LEFT JOIN between projects and consolidated daily logs
    print("🔗 Performing LEFT JOIN (projects + consolidated daily logs)...")xt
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
    Create calculated fields for daily log data
    Expects standardized column names: daily_log_created_at, date, actual_start_date, projected_finish_date
    """
    
    print(f"� Creating calculated fields...")
    print(f"🔍 Available columns: {list(df.columns)}")
    
    # Ensure all required date columns are in datetime format
    required_date_columns = ['daily_log_created_at', 'date', 'actual_start_date', 'projected_finish_date']
    available_date_columns = [col for col in required_date_columns if col in df.columns]
    
    print(f"🔍 Converting date columns to datetime: {available_date_columns}")
    
    for col in available_date_columns:
        print(f"   Converting {col} to datetime...")
        df[col] = pd.to_datetime(df[col], errors='coerce')
        print(f"   ✅ Converted {col} - data type: {df[col].dtype}")
    
    # Create daily_log_days_until_created
    if 'daily_log_created_at' in df.columns and 'date' in df.columns:
        print(f"🧮 Creating daily_log_days_until_created: daily_log_created_at - date")
        df['daily_log_days_until_created'] = (df['daily_log_created_at'] - df['date']).dt.days
        
        # Apply bounds (0-30 days)
        df['daily_log_days_until_created'] = np.where(
            df['daily_log_days_until_created'].notna(),
            np.clip(df['daily_log_days_until_created'], 0, 30),
            df['daily_log_days_until_created']
        )
        
        non_null_count = df['daily_log_days_until_created'].notna().sum()
        print(f"✅ Created daily_log_days_until_created: {non_null_count}/{len(df)} non-null values")
        
        # Show sample values
        sample_values = df[['daily_log_created_at', 'date', 'daily_log_days_until_created']].dropna().head(3)
        if len(sample_values) > 0:
            print("   Sample calculations:")
            for idx, row in sample_values.iterrows():
                print(f"   {row['daily_log_created_at'].date()} - {row['date'].date()} = {row['daily_log_days_until_created']} days")
    else:
        print(f"❌ Cannot create daily_log_days_until_created - missing required columns")
        print(f"   daily_log_created_at in columns: {'daily_log_created_at' in df.columns}")
        print(f"   date in columns: {'date' in df.columns}")
        df['daily_log_days_until_created'] = np.nan
    
    # Create daily_log_perc_into_proj
    required_proj_cols = ['daily_log_created_at', 'actual_start_date', 'projected_finish_date']
    if all(col in df.columns for col in required_proj_cols):
        print(f"🧮 Creating daily_log_perc_into_proj using project timeline")
        
        numerator = df['daily_log_created_at'] - df['actual_start_date']
        denominator = df['projected_finish_date'] - df['actual_start_date']
        
        df['daily_log_perc_into_proj'] = np.where(
            (df['daily_log_created_at'].notna()) & 
            (df['actual_start_date'].notna()) & 
            (df['projected_finish_date'].notna()) & 
            (denominator.dt.days > 0),
            numerator.dt.days / denominator.dt.days,
            np.nan
        )
        
        # Apply bounds (-0.5 to 1.5)
        df['daily_log_perc_into_proj'] = np.where(
            df['daily_log_perc_into_proj'].notna(),
            np.clip(df['daily_log_perc_into_proj'], -0.5, 1.5),
            df['daily_log_perc_into_proj']
        )
        
        non_null_count = df['daily_log_perc_into_proj'].notna().sum()
        print(f"✅ Created daily_log_perc_into_proj: {non_null_count}/{len(df)} non-null values")
        
        # Show sample values
        sample_values = df[required_proj_cols + ['daily_log_perc_into_proj']].dropna().head(3)
        if len(sample_values) > 0:
            print("   Sample calculations:")
            for idx, row in sample_values.iterrows():
                days_elapsed = (row['daily_log_created_at'] - row['actual_start_date']).days
                total_days = (row['projected_finish_date'] - row['actual_start_date']).days
                print(f"   {days_elapsed}/{total_days} days = {row['daily_log_perc_into_proj']:.3f}")
    else:
        print(f"❌ Cannot create daily_log_perc_into_proj - missing required columns")
        for col in required_proj_cols:
            print(f"   {col} in columns: {col in df.columns}")
        df['daily_log_perc_into_proj'] = np.nan
    
    print("✅ All calculated fields processing completed!")
    
    return df

def process_daily_log_file(s3_client, file_name, log_type, log_date_column):
    """
    Process a single daily log file and extract essential columns
    Returns a DataFrame with: project_id, daily_log_created_at, date, daily_log_type
    """
    
    print(f"📥 Processing {file_name} as {log_type}...")
    
    try:
        # Check if file exists in S3 first
        try:
            s3_client.head_object(Bucket='procore-construction-data-prod-837107980418', 
                                Key=f'customers/Haugland Group LLC/{file_name}')
        except s3_client.exceptions.NoSuchKey:
            print(f"⚠️ File {file_name} not found in S3 - skipping")
            return None
        except Exception as e:
            print(f"⚠️ Error checking if {file_name} exists: {e} - skipping")
            return None
        
        temp_file = f"/tmp/{file_name}"
        s3_client.download_file('procore-construction-data-prod-837107980418', 
                               f'customers/Haugland Group LLC/{file_name}', 
                               temp_file)
        
        # All files are now CSV format
        daily_log_df = pd.read_csv(temp_file)
        
        print(f"📊 Loaded {file_name}: {len(daily_log_df)} rows and {len(daily_log_df.columns)} columns")
        
        # Check if the file is empty
        if len(daily_log_df) == 0:
            print(f"⚠️ File {file_name} is empty - skipping")
            return None
        
        # Extract the 3 essential columns for the temp table
        essential_cols = ['project_id', 'created_at', log_date_column]
        available_cols = [col for col in essential_cols if col in daily_log_df.columns]
        
        if 'project_id' not in available_cols:
            print(f"❌ project_id not found in daily log data - skipping {file_name}")
            return None
            
        if 'created_at' not in available_cols:
            print(f"❌ created_at not found in daily log data - skipping {file_name}")
            return None
            
        if log_date_column not in available_cols:
            print(f"❌ {log_date_column} not found in daily log data - skipping {file_name}")
            return None
        
        # Extract essential data
        daily_log_essential = daily_log_df[essential_cols].copy()
        daily_log_essential = daily_log_essential.dropna(subset=['project_id'])
        
        if len(daily_log_essential) == 0:
            print(f"⚠️ No valid project_id data in {file_name} - skipping")
            return None
        
        # Standardize column names and ensure consistent data types
        daily_log_essential = daily_log_essential.rename(columns={
            'created_at': 'daily_log_created_at',
            log_date_column: 'date'  # Standardize all date columns to 'date'
        })
        
        # Add daily_log_type column immediately
        daily_log_essential['daily_log_type'] = log_type
        
        # Ensure consistent datetime formatting
        print(f"🔄 Converting date columns to consistent datetime format...")
        date_columns = ['daily_log_created_at', 'date']
        for col in date_columns:
            if col in daily_log_essential.columns:
                print(f"   Converting {col}...")
                daily_log_essential[col] = pd.to_datetime(daily_log_essential[col], errors='coerce')
                # Remove any rows where date conversion failed
                before_count = len(daily_log_essential)
                daily_log_essential = daily_log_essential.dropna(subset=[col])
                after_count = len(daily_log_essential)
                if before_count != after_count:
                    print(f"   ⚠️ Removed {before_count - after_count} rows with invalid {col} dates")
        
        print(f"✅ Processed {file_name}: {len(daily_log_essential)} rows with columns: {list(daily_log_essential.columns)}")
        print(f"   Date range for daily_log_created_at: {daily_log_essential['daily_log_created_at'].min()} to {daily_log_essential['daily_log_created_at'].max()}")
        print(f"   Date range for date: {daily_log_essential['date'].min()} to {daily_log_essential['date'].max()}")
        
        return daily_log_essential
        
    except Exception as e:
        print(f"❌ Error processing {file_name}: {e} - skipping")
        return None

def main():
    """Main ETL process for unified Daily Log data"""
    
    print("🚀 Starting Procore Unified Daily Log ETL Job...")
    
    s3_client = boto3.client('s3')
    
    print("📥 Reading Projects file from S3...")
    projects_temp_file = "/tmp/projects.csv"
    s3_client.download_file('procore-construction-data-prod-837107980418', 
                           'customers/Haugland Group LLC/projects.csv', 
                           projects_temp_file)
    projects_df = pd.read_csv(projects_temp_file)
    print(f"📊 Loaded Projects: {len(projects_df)} rows and {len(projects_df.columns)} columns")
    
    # Ensure project date columns are in datetime format
    print("🔄 Converting project date columns to datetime format...")
    project_date_columns = ['actual_start_date', 'projected_finish_date', 'estimated_start_date', 'estimated_completion_date']
    for col in project_date_columns:
        if col in projects_df.columns:
            print(f"   Converting {col}...")
            projects_df[col] = pd.to_datetime(projects_df[col], errors='coerce')
    
    daily_log_files = [
        ('accident_logs.csv', 'accident_log', 'date'),
        ('delay_logs.csv', 'delay_log', 'date'),
        ('delivery_logs.csv', 'delivery_log', 'date'),
        ('dumpster_logs.csv', 'dumpster_log', 'date'),
        ('inspection_logs.csv', 'inspection_log', 'date'),
        ('manpower_logs.csv', 'manpower_log', 'date'),
        ('notes_logs.csv', 'note_log', 'date'),
        ('weather_logs.csv', 'weather_log', 'date'),
        ('call_logs.csv', 'phone_call_log', 'date'),
        ('productivity_logs.csv', 'productivity_log', 'date'),
        ('quantity_logs.csv', 'quantity_log', 'date'),
        ('safety_violation_logs.csv', 'safety_violation_log', 'date'),
        ('work_logs.csv', 'scheduled_work_log', 'date'),
        ('visitor_logs.csv', 'visitor_log', 'date'),
        ('waste_logs.csv', 'waste_log', 'date')
    ]
    
    print(f"📋 STEP 1: Processing {len(daily_log_files)} daily log files to create consolidated temp table...")
    
    daily_log_temp_tables = []
    successful_files = []
    skipped_files = []
    
    # Process each daily log file to create temp tables
    for file_name, log_type, log_date_column in daily_log_files:
        processed_df = process_daily_log_file(s3_client, file_name, log_type, log_date_column)
        if processed_df is not None:
            daily_log_temp_tables.append(processed_df)
            successful_files.append((file_name, log_type, len(processed_df)))
            print(f"✅ Successfully processed {file_name} - {len(processed_df)} rows")
        else:
            skipped_files.append((file_name, log_type))
            print(f"⚠️ Skipped {file_name} due to processing error or missing file")
    
    print(f"\n📊 Daily Log Processing Summary:")
    print(f"   ✅ Successfully processed: {len(successful_files)} files")
    print(f"   ⚠️ Skipped files: {len(skipped_files)} files")
    
    if successful_files:
        print(f"\n✅ Successfully processed files:")
        for file_name, log_type, row_count in successful_files:
            print(f"   - {file_name} ({log_type}): {row_count} rows")
    
    if skipped_files:
        print(f"\n⚠️ Skipped files:")
        for file_name, log_type in skipped_files:
            print(f"   - {file_name} ({log_type}): Missing or empty")
    
    if not daily_log_temp_tables:
        print("❌ No daily log files were successfully processed!")
        print("⚠️ Creating empty output file with project data structure only...")
        
        # Create an empty unified dataset with just the project structure and required calculated fields
        empty_df = projects_df.copy()
        empty_df['daily_log_days_until_created'] = None
        empty_df['daily_log_perc_into_proj'] = None  
        empty_df['daily_log_type'] = None
        
        # Clear all rows but keep the structure
        empty_df = empty_df.iloc[0:0]
        
        print("💾 Converting empty structure to CSV format...")
        temp_csv = "/tmp/procore-unified-daily-logs.csv"
        empty_df.to_csv(temp_csv, index=False)
        
        output_path = "s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-daily-logs.csv"
        print(f"📤 Uploading empty CSV structure to: {output_path}")
        
        s3_client.upload_file(temp_csv, 
                             'procore-construction-data-prod-837107980418', 
                             'procore-unified-data/procore-unified-daily-logs.csv')
        
        print("✅ Empty structure saved - job completed without errors despite missing files")
        return
    
    print(f"\n� STEP 2: Consolidating {len(daily_log_temp_tables)} daily log temp tables...")
    
    # Combine all daily log temp tables into one consolidated table
    consolidated_daily_logs = pd.concat(daily_log_temp_tables, ignore_index=True, sort=False)
    
    print(f"✅ Consolidated daily log temp table: {len(consolidated_daily_logs)} rows, {len(consolidated_daily_logs.columns)} columns")
    print(f"   Columns: {list(consolidated_daily_logs.columns)}")
    
    # Verify data types are consistent
    print(f"🔍 Data type verification:")
    for col in consolidated_daily_logs.columns:
        print(f"   {col}: {consolidated_daily_logs[col].dtype}")
    
    # Show distribution by log type
    print(f"📊 Daily Log Type Distribution in temp table:")
    type_counts = consolidated_daily_logs['daily_log_type'].value_counts()
    for log_type, count in type_counts.items():
        print(f"   - {log_type}: {count}")
    
    print(f"\n� STEP 3: Joining consolidated daily logs with projects data...")
    
    # Perform INNER JOIN between projects and consolidated daily logs
    print("� Performing INNER JOIN (projects + consolidated daily logs)...")
    unified_df = projects_df.merge(consolidated_daily_logs, on='project_id', how='left')
    
    print(f"✅ After join: {len(unified_df)} rows, {len(unified_df.columns)} columns")
    
    if len(unified_df) == 0:
        print("❌ No data after merge - no matching project_ids between projects and daily logs!")
        return
    
    print(f"\n📋 STEP 4: Creating calculated fields...")
    
    # Create calculated fields using the unified dataset
    unified_df = create_calculated_fields(unified_df)
    
    print(f"� After calculated fields - checking calculated columns:")
    calc_fields = ['daily_log_days_until_created', 'daily_log_perc_into_proj']
    for field in calc_fields:
        if field in unified_df.columns:
            non_null = unified_df[field].notna().sum()
            print(f"   {field}: {non_null}/{len(unified_df)} non-null values")
    
    # Remove the 'date' column as it's no longer needed after calculations
    if 'date' in unified_df.columns:
        unified_df = unified_df.drop(columns=['date'])
        print(f"🗑️ Dropped 'date' column after calculations")
    
    print(f"\n📋 STEP 5: Final output preparation...")
    
    print(f"✅ Final dataset: {len(unified_df)} rows and {len(unified_df.columns)} columns")
    
    print("📈 Sample of unified data:")
    sample_cols = ['project_id', 'name', 'project_type', 'daily_log_type', 'daily_log_days_until_created', 'daily_log_perc_into_proj']
    available_cols = [col for col in sample_cols if col in unified_df.columns]
    if available_cols:
        print(unified_df[available_cols].head(5).to_string(index=False))
    else:
        print("Sample columns not available - showing first few columns instead")
        print(unified_df.iloc[:5, :8].to_string(index=False))
    
    print("📊 Final Daily Log Type Distribution:")
    if 'daily_log_type' in unified_df.columns:
        type_counts = unified_df['daily_log_type'].value_counts()
        for log_type, count in type_counts.items():
            print(f"   - {log_type}: {count}")
    
    print("💾 Converting to CSV format...")
    temp_csv = "/tmp/procore-unified-daily-logs.csv"
    unified_df.to_csv(temp_csv, index=False)
    
    output_path = "s3://procore-construction-data-prod-837107980418/procore-unified-data/procore-unified-daily-logs.csv"
    print(f"📤 Uploading CSV to: {output_path}")
    
    s3_client.upload_file(temp_csv, 
                         'procore-construction-data-prod-837107980418', 
                         'procore-unified-data/procore-unified-daily-logs.csv')
    
    print("✅ Procore Unified Daily Log ETL complete!")
    print(f"📄 Output saved to: {output_path}")
    print(f"📊 Final dataset: {len(unified_df)} rows, {len(unified_df.columns)} columns")
    
    print("\n📈 Summary Statistics:")
    print(f"Total daily log entries processed: {len(unified_df)}")
    if 'name' in unified_df.columns:
        print(f"Daily log entries with project data: {unified_df['name'].notna().sum()}")
    print(f"Number of daily log types: {unified_df['daily_log_type'].nunique()}")
    print(f"Number of unique projects: {unified_df['project_id'].nunique()}")
    
    # Show calculated field summary
    if 'daily_log_days_until_created' in unified_df.columns:
        days_stats = unified_df['daily_log_days_until_created'].describe()
        print(f"\nDaily Log Days Until Created Stats:")
        print(f"   Mean: {days_stats['mean']:.1f} days")
        print(f"   Min: {days_stats['min']:.0f} days, Max: {days_stats['max']:.0f} days")
    
    if 'daily_log_perc_into_proj' in unified_df.columns:
        perc_stats = unified_df['daily_log_perc_into_proj'].describe()
        print(f"\nDaily Log Percentage Into Project Stats:")
        print(f"   Mean: {perc_stats['mean']:.3f} ({perc_stats['mean']*100:.1f}%)")
        print(f"   Min: {perc_stats['min']:.3f}, Max: {perc_stats['max']:.3f}")

if __name__ == "__main__":
    main()

job.commit()
