# AWS Lambda Deployment Guide

This guide explains how to deploy the Sound Quality Assessment Tool v1 to AWS Lambda using container images and the AWS Lambda Web Adapter.

## Prerequisites

1. AWS CLI installed and configured
2. Docker installed
3. AWS account with permissions to:
   - Create Lambda functions
   - Push to ECR (Elastic Container Registry)
   - Create IAM roles

## Step 1: Build the Lambda Container Image

```bash
# Build the Lambda-compatible Docker image
docker build -f Dockerfile.lambda -t audio-quality-analyzer:lambda .

# Test locally (optional)
docker run -p 9000:8080 sound-quality-assessment-tool:lambda
```

## Step 2: Create ECR Repository

```bash
# Set your AWS region and account ID
export AWS_REGION=us-east-1
export AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

# Create ECR repository
aws ecr create-repository \
    --repository-name sound-quality-assessment-tool \
    --region $AWS_REGION \
    --image-scanning-configuration scanOnPush=true
```

## Step 3: Push Image to ECR

```bash
# Authenticate Docker to ECR
aws ecr get-login-password --region $AWS_REGION | \
    docker login --username AWS --password-stdin $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com

# Tag the image
docker tag sound-quality-assessment-tool:lambda \
    $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/sound-quality-assessment-tool:latest

# Push to ECR
docker push $AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/sound-quality-assessment-tool:latest
```

## Step 4: Create IAM Role for Lambda

```bash
# Create trust policy
cat > trust-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF

# Create the role
aws iam create-role \
    --role-name lambda-sound-quality-tool-role \
    --assume-role-policy-document file://trust-policy.json

# Attach basic Lambda execution policy
aws iam attach-role-policy \
    --role-name lambda-sound-quality-tool-role \
    --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole

# Get the role ARN (you'll need this for creating the function)
aws iam get-role --role-name lambda-sound-quality-tool-role --query Role.Arn --output text
```

## Step 5: Create Lambda Function

```bash
# Set variables
export LAMBDA_ROLE_ARN="arn:aws:iam::${AWS_ACCOUNT_ID}:role/lambda-sound-quality-tool-role"
export IMAGE_URI="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/sound-quality-assessment-tool:latest"

# Create the Lambda function
aws lambda create-function \
    --function-name sound-quality-assessment-tool \
    --package-type Image \
    --code ImageUri=$IMAGE_URI \
    --role $LAMBDA_ROLE_ARN \
    --timeout 900 \
    --memory-size 3008 \
    --region $AWS_REGION \
    --environment Variables="{
        \"UPLOAD_FOLDER\":\"/tmp/uploads\",
        \"RESULTS_FOLDER\":\"/tmp/output\",
        \"MAX_FILE_SIZE\":\"100000000\"
    }"
```

## Step 6: Create Function URL (Optional - for direct HTTP access)

```bash
# Create a public function URL
aws lambda create-function-url-config \
    --function-name sound-quality-assessment-tool \
    --auth-type NONE \
    --cors '{"AllowOrigins":["*"],"AllowMethods":["*"],"AllowHeaders":["*"]}' \
    --region $AWS_REGION

# Get the function URL
aws lambda get-function-url-config \
    --function-name sound-quality-assessment-tool \
    --region $AWS_REGION \
    --query FunctionUrl \
    --output text
```

## Step 7: Create API Gateway (Recommended for production)

For production use, create an API Gateway HTTP API:

```bash
# Create API Gateway HTTP API
aws apigatewayv2 create-api \
    --name sound-quality-assessment-tool-api \
    --protocol-type HTTP \
    --cors-configuration AllowOrigins="*",AllowMethods="*",AllowHeaders="*" \
    --region $AWS_REGION

# Note: You'll need to create integrations, routes, and stages
# This is best done via the AWS Console or Infrastructure as Code (Terraform/CloudFormation)
```

## Important Configuration Notes

### Memory and Timeout
- **Memory**: Set to 3008 MB (maximum) for PyTorch/audio processing
- **Timeout**: Set to 900 seconds (15 minutes, maximum)
- **Ephemeral Storage**: Can be increased up to 10GB (default is 512MB)

### File Size Limits
- Lambda `/tmp` directory: 512MB to 10GB (depends on memory allocation)
- API Gateway payload limit: 10MB (for direct uploads)
- **Recommendation**: Use S3 for file uploads, then trigger Lambda

### Cold Starts
- First invocation may take 30-60 seconds due to PyTorch loading
- Consider using Provisioned Concurrency for production

### Cost Optimization
- Use S3 for file storage instead of `/tmp`
- Process files in batches
- Consider using Step Functions for long-running workflows

## Testing

### Test via Function URL
```bash
# Get function URL
FUNCTION_URL=$(aws lambda get-function-url-config \
    --function-name sound-quality-assessment-tool \
    --region $AWS_REGION \
    --query FunctionUrl \
    --output text)

# Test health endpoint
curl $FUNCTION_URL/api/health
```

### Test via Direct Invocation
```bash
aws lambda invoke \
    --function-name sound-quality-assessment-tool \
    --payload '{"test": "data"}' \
    --region $AWS_REGION \
    response.json

cat response.json
```

## Updating the Function

```bash
# After pushing a new image to ECR
aws lambda update-function-code \
    --function-name sound-quality-assessment-tool \
    --image-uri $IMAGE_URI \
    --region $AWS_REGION
```

## Troubleshooting

### View Logs
```bash
aws logs tail /aws/lambda/sound-quality-assessment-tool --follow --region $AWS_REGION
```

### Common Issues

1. **Timeout Errors**: Increase timeout or optimize processing
2. **Memory Errors**: Increase memory allocation
3. **File Size Errors**: Use S3 for large files
4. **Cold Start Issues**: Use Provisioned Concurrency

## Architecture Recommendations

For production, consider this architecture:

1. **Client** → **API Gateway** → **Lambda Function**
2. **Client** uploads file to **S3** (via presigned URL)
3. **S3 Event** triggers **Lambda** for processing
4. **Lambda** processes file and stores results in **S3** or **DynamoDB**
5. **Client** polls or receives notification of completion

This approach:
- Handles large files (S3 supports up to 5TB)
- Avoids API Gateway 10MB payload limit
- Provides better scalability
- Reduces Lambda execution time
## Thresholds Configuration

Do not bake `quality_thresholds.yml` into the image. Store it externally and load it at runtime:

- **S3**: download to `/tmp/quality_thresholds.yml` at invocation start
- **SSM Parameter Store**: fetch and write to `/tmp/quality_thresholds.yml`
- **Lambda Layer or EFS**: mount a read-only copy

Then pass the path in the request body:

```json
{
  "config": {
    "thresholds_yaml_path": "/tmp/quality_thresholds.yml"
  }
}
```
