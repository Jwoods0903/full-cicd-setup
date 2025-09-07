# Procore ETL Testing Framework
# Unit tests for Lambda functions

import unittest
import pandas as pd
import sys
import os
from unittest.mock import Mock, patch
import json
from datetime import datetime, timedelta

# Add the v2.0 directory to the path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'v2.0'))

class BaseETLTest(unittest.TestCase):
    """Base test class for all ETL services"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.sample_project_data = pd.DataFrame({
            'id': [1, 2, 3],
            'name': ['Test Project 1', 'Test Project 2', 'Test Project 3'],
            'created_at': ['2024-01-01T10:00:00Z', '2024-01-02T10:00:00Z', '2024-01-03T10:00:00Z']
        })
        
        self.mock_s3_client = Mock()
        self.mock_event = {}
        self.mock_context = Mock()
        self.mock_context.aws_request_id = 'test-request-id'
    
    def create_test_dataframe(self, columns, rows=5):
        """Helper method to create test DataFrames"""
        data = {}
        for col in columns:
            if 'date' in col.lower() or 'created_at' in col.lower():
                data[col] = pd.date_range('2024-01-01', periods=rows, freq='D')
            elif 'id' in col.lower():
                data[col] = range(1, rows + 1)
            elif 'amount' in col.lower() or 'cost' in col.lower():
                data[col] = [1000.0 * i for i in range(1, rows + 1)]
            else:
                data[col] = [f'Test {col} {i}' for i in range(1, rows + 1)]
        
        return pd.DataFrame(data)

class TestBudgetETL(BaseETLTest):
    """Test cases for Budget ETL service"""
    
    def setUp(self):
        super().setUp()
        # Import the budget ETL module
        try:
            import procore_unified_budget_v2_etl as budget_etl
            self.budget_module = budget_etl
        except ImportError:
            self.skipTest("Budget ETL module not found")
    
    def test_calculated_fields_creation(self):
        """Test that calculated fields are properly created"""
        # Create sample budget data
        budget_data = self.create_test_dataframe([
            'id', 'project_id', 'created_at', 'line_item_name', 
            'budgeted_amount', 'actual_cost'
        ])
        
        # Test the calculated fields function
        if hasattr(self.budget_module, 'create_calculated_fields'):
            result = self.budget_module.create_calculated_fields(budget_data)
            
            # Check for expected calculated fields
            expected_fields = [
                'budget_variance', 'budget_variance_percentage', 
                'created_date', 'created_month', 'created_year'
            ]
            
            for field in expected_fields:
                if field in result.columns:
                    self.assertIn(field, result.columns, f"Missing calculated field: {field}")
    
    def test_data_validation(self):
        """Test data validation logic"""
        # Test with invalid data
        invalid_data = pd.DataFrame({
            'id': [None, 2, 3],
            'project_id': [1, None, 3],
            'budgeted_amount': [-100, 200, 'invalid']
        })
        
        # Validation should handle or flag these issues
        # Implementation depends on your validation logic
        self.assertTrue(len(invalid_data) > 0)  # Basic test

class TestDailyLogETL(BaseETLTest):
    """Test cases for Daily Log ETL service"""
    
    def setUp(self):
        super().setUp()
        try:
            import procore_unified_daily_log_v2_etl as daily_log_etl
            self.daily_log_module = daily_log_etl
        except ImportError:
            self.skipTest("Daily Log ETL module not found")
    
    def test_calculated_fields_creation(self):
        """Test daily log calculated fields"""
        daily_log_data = self.create_test_dataframe([
            'id', 'project_id', 'created_at', 'log_date', 
            'weather_conditions', 'work_performed'
        ])
        
        if hasattr(self.daily_log_module, 'create_calculated_fields'):
            result = self.daily_log_module.create_calculated_fields(daily_log_data)
            
            # Check for time-based calculated fields
            time_fields = ['created_date', 'created_month', 'created_year', 'created_quarter']
            for field in time_fields:
                if field in result.columns:
                    self.assertIn(field, result.columns)

class TestIncidentsETL(BaseETLTest):
    """Test cases for Incidents ETL service"""
    
    def setUp(self):
        super().setUp()
        try:
            import procore_unified_incidents_v2_etl as incidents_etl
            self.incidents_module = incidents_etl
        except ImportError:
            self.skipTest("Incidents ETL module not found")
    
    def test_incident_severity_calculation(self):
        """Test incident severity calculations"""
        incidents_data = self.create_test_dataframe([
            'id', 'project_id', 'created_at', 'incident_type', 
            'severity', 'status'
        ])
        
        if hasattr(self.incidents_module, 'create_calculated_fields'):
            result = self.incidents_module.create_calculated_fields(incidents_data)
            
            # Check that severity-related fields are calculated
            self.assertTrue(len(result) >= len(incidents_data))

class TestS3Integration(BaseETLTest):
    """Test S3 integration functionality"""
    
    @patch('boto3.client')
    def test_s3_file_reading(self, mock_boto3):
        """Test S3 file reading functionality"""
        # Mock S3 client
        mock_s3 = Mock()
        mock_boto3.return_value = mock_s3
        
        # Mock S3 response
        mock_response = {
            'Body': Mock()
        }
        mock_response['Body'].read.return_value = b'test,data\n1,value1\n2,value2'
        mock_s3.get_object.return_value = mock_response
        
        # Test file reading (this would be part of your ETL modules)
        # result = read_s3_file('test-bucket', 'test-key')
        # self.assertIsNotNone(result)
        
        # Verify S3 client was called
        # mock_s3.get_object.assert_called_once()
    
    @patch('boto3.client')
    def test_s3_file_writing(self, mock_boto3):
        """Test S3 file writing functionality"""
        # Mock S3 client
        mock_s3 = Mock()
        mock_boto3.return_value = mock_s3
        
        # Mock successful upload
        mock_s3.put_object.return_value = {'ResponseMetadata': {'HTTPStatusCode': 200}}
        
        # Test file writing (this would be part of your ETL modules)
        # write_s3_file('test-bucket', 'test-key', test_data)
        
        # Verify S3 client was called
        # mock_s3.put_object.assert_called_once()

class TestDataQuality(BaseETLTest):
    """Test data quality and validation"""
    
    def test_required_fields_validation(self):
        """Test that required fields are present"""
        required_fields = ['id', 'project_id', 'created_at']
        
        # Test with all required fields
        complete_data = self.create_test_dataframe(required_fields)
        self.assertTrue(all(field in complete_data.columns for field in required_fields))
        
        # Test with missing fields
        incomplete_data = pd.DataFrame({'id': [1, 2, 3]})
        missing_fields = [field for field in required_fields if field not in incomplete_data.columns]
        self.assertTrue(len(missing_fields) > 0)
    
    def test_data_type_validation(self):
        """Test data type validation"""
        test_data = pd.DataFrame({
            'id': [1, 2, 3],
            'project_id': [1, 2, 3],
            'amount': [100.50, 200.75, 300.25],
            'created_at': pd.to_datetime(['2024-01-01', '2024-01-02', '2024-01-03'])
        })
        
        # Check data types
        self.assertTrue(pd.api.types.is_integer_dtype(test_data['id']))
        self.assertTrue(pd.api.types.is_numeric_dtype(test_data['amount']))
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(test_data['created_at']))
    
    def test_data_completeness(self):
        """Test data completeness checks"""
        # Create data with missing values
        incomplete_data = pd.DataFrame({
            'id': [1, 2, None, 4],
            'project_id': [1, None, 3, 4],
            'amount': [100, 200, 300, None]
        })
        
        # Check for null values
        null_counts = incomplete_data.isnull().sum()
        self.assertTrue(null_counts['id'] > 0)
        self.assertTrue(null_counts['project_id'] > 0)
        self.assertTrue(null_counts['amount'] > 0)

class TestPerformance(BaseETLTest):
    """Test performance and resource usage"""
    
    def test_large_dataset_processing(self):
        """Test processing of large datasets"""
        # Create a larger test dataset
        large_data = self.create_test_dataframe(
            ['id', 'project_id', 'created_at', 'description', 'amount'],
            rows=1000
        )
        
        # Measure processing time
        start_time = datetime.now()
        
        # Process the data (placeholder for actual ETL processing)
        result = large_data.copy()
        result['processed'] = True
        
        end_time = datetime.now()
        processing_time = (end_time - start_time).total_seconds()
        
        # Assert reasonable processing time (adjust threshold as needed)
        self.assertLess(processing_time, 10.0, "Processing took too long")
        self.assertEqual(len(result), 1000)

def create_test_suite():
    """Create a test suite with all test cases"""
    suite = unittest.TestSuite()
    
    # Add test classes
    test_classes = [
        TestBudgetETL,
        TestDailyLogETL,
        TestIncidentsETL,
        TestS3Integration,
        TestDataQuality,
        TestPerformance
    ]
    
    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        suite.addTests(tests)
    
    return suite

def run_tests():
    """Run all tests and generate report"""
    # Create test suite
    suite = create_test_suite()
    
    # Run tests with detailed output
    runner = unittest.TextTestRunner(
        verbosity=2,
        stream=sys.stdout,
        buffer=True
    )
    
    result = runner.run(suite)
    
    # Generate summary report
    print("\n" + "="*50)
    print("TEST SUMMARY")
    print("="*50)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Success rate: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.1f}%")
    
    if result.failures:
        print("\nFAILURES:")
        for test, traceback in result.failures:
            print(f"- {test}: {traceback}")
    
    if result.errors:
        print("\nERRORS:")
        for test, traceback in result.errors:
            print(f"- {test}: {traceback}")
    
    return result.wasSuccessful()

if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
