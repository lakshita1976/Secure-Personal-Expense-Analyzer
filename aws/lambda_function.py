# Original AWS Lambda function "ExpenseProcessor" (Figure 1.5 of the report).
# Kept here for reference; the local app (app.py) reproduces the same behaviour.
import json
import boto3
import datetime

s3 = boto3.client('s3')

BUCKET = "expense-analyzer-veronica"

def lambda_handler(event, context):

    expense_data = json.loads(event['body'])

    file_name = "expenses/" + str(datetime.datetime.now()) + ".json"

    s3.put_object(
        Bucket=BUCKET,
        Key=file_name,
        Body=json.dumps(expense_data)
    )

    return {
        'statusCode': 200,
        'body': json.dumps('Expense saved successfully')
    }
