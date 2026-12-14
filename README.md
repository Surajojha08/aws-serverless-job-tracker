# AWS Serverless Job Application Tracker

A Python REST API for recording job applications, looking them up by ID, and updating their status as they move through interviews and offers.

```mermaid
flowchart LR
  Client["Client with AWS credentials"] --> Gateway["Amazon API Gateway HTTP API"]
  Gateway --> Function["AWS Lambda · Python"]
  Function --> Table["Amazon DynamoDB"]
  Function --> Logs["Amazon CloudWatch Logs"]
```

AWS SAM defines the stack in [template.yaml](template.yaml). API Gateway requires IAM-signed requests. Lambda can read, create, and update items only in the tracker table. DynamoDB conditional writes prevent updates from creating missing applications.

## API

| Method | Route | Body | Success |
| --- | --- | --- | --- |
| POST | `/applications` | `{"company":"Example Co","role":"Cloud Associate"}` | `201` with generated ID |
| GET | `/applications/{id}` | | `200` with application |
| PATCH | `/applications/{id}` | `{"status":"interviewing"}` | `200` with updated application |

Status values are `applied`, `interviewing`, `offer`, `rejected`, and `withdrawn`. Invalid input returns `400`. Looking up or updating an unknown ID returns `404`. This stack is intended for one tracker owner. Give invoke access only to principals that should share the same tracker data.

## Run tests locally

From the repository root, run these unit tests with Python 3.13 or newer. The tests mock DynamoDB and require no AWS account or external dependencies.

```sh
python -m unittest -v
```

## Deploy to AWS

Install the AWS SAM CLI and Python 3.13, and configure AWS credentials with permissions to deploy the stack. AWS resources may incur usage charges.

```sh
sam validate --lint
sam build
sam deploy --guided --stack-name aws-job-tracker
```

Copy the `ApiUrl` stack output. To call it, install `awscurl`, use AWS credentials authorized for `execute-api:Invoke`, and replace the placeholders below with your output URL, deployment region, and the ID returned by POST.

```sh
awscurl --service execute-api --region REGION -X POST \
  -H 'Content-Type: application/json' \
  -d '{"company":"Example Co","role":"Cloud Associate"}' API_URL/applications

awscurl --service execute-api --region REGION -X PATCH \
  -H 'Content-Type: application/json' \
  -d '{"status":"interviewing"}' API_URL/applications/APPLICATION_ID

awscurl --service execute-api --region REGION API_URL/applications/APPLICATION_ID
```

Remove the stack after trying it. Deleting the stack also deletes the tracker table and its records.

```sh
sam delete --stack-name aws-job-tracker --region REGION
```

[AWS SAM HTTP API documentation](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-resource-httpapi.html) · [AWS SAM SimpleTable documentation](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-resource-simpletable.html)
