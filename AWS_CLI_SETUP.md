# AWS CLI Setup and Troubleshooting Guide

## Issue Diagnosis

Based on the diagnostic checks, here are the problems found:

### Problem 1: AWS CLI Not Installed
- **Symptom**: `aws --version` returns "command not recognized"
- **Solution**: Install AWS CLI

### Problem 2: Incomplete Credentials
- **Symptom**: Credentials file exists but keys appear truncated
- **Current Access Key ID**: `121033846327` (looks incomplete - should be ~20 characters)
- **Current Secret Key**: `fcbH2033_!` (looks incomplete - should be ~40 characters)
- **Solution**: Get new, complete credentials from AWS Console

## Step-by-Step Fix

### Step 1: Install AWS CLI

**Option A: Using MSI Installer (Recommended)**
1. Download AWS CLI v2 for Windows: https://awscli.amazonaws.com/AWSCLIV2.msi
2. Run the installer
3. Follow the installation wizard
4. Restart PowerShell/Command Prompt after installation
5. Verify: `aws --version` should show version 2.x.x

**Option B: Using PowerShell (Alternative)**
```powershell
# Download and install AWS CLI
$msiPath = "$env:TEMP\AWSCLIV2.msi"
Invoke-WebRequest -Uri "https://awscli.amazonaws.com/AWSCLIV2.msi" -OutFile $msiPath
Start-Process msiexec.exe -ArgumentList "/i $msiPath /quiet" -Wait
Remove-Item $msiPath
```

### Step 2: Get Valid AWS Credentials

1. **Go to AWS Console**: https://console.aws.amazon.com
2. **Navigate to IAM**:
   - Click on your username (top right)
   - Go to "Security credentials" tab
   - OR go directly to: https://console.aws.amazon.com/iam/home#/security_credentials
3. **Create Access Key**:
   - Scroll to "Access keys" section
   - Click "Create access key"
   - Choose "Command Line Interface (CLI)"
   - Click "Next" → "Create access key"
   - **IMPORTANT**: Copy both values immediately:
     - **Access Key ID**: Should be ~20 characters (e.g., `AKIAIOSFODNN7EXAMPLE`)
     - **Secret Access Key**: Should be ~40 characters (e.g., `wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY`)
   - Click "Done" (you won't see the secret key again!)

### Step 3: Configure AWS CLI

1. **Open PowerShell** (as Administrator if possible)
2. **Run configuration**:
   ```powershell
   aws configure
   ```
3. **Enter the following when prompted**:
   - **AWS Access Key ID**: Paste your full ~20 character access key
   - **AWS Secret Access Key**: Paste your full ~40 character secret key
   - **Default region name**: `us-east-1` (or your preferred region)
   - **Default output format**: `json`

### Step 4: Verify Configuration

Test that credentials work:
```powershell
aws sts get-caller-identity
```

**Expected output** (if successful):
```json
{
    "UserId": "AIDAIOSFODNN7EXAMPLE",
    "Account": "123456789012",
    "Arn": "arn:aws:iam::123456789012:user/your-username"
}
```

**If you still get errors**:
- Double-check you copied the FULL keys (no truncation)
- Ensure no extra spaces before/after the keys
- Verify the keys are active in AWS Console
- Check if your IAM user has necessary permissions

### Step 5: Get Your Account ID

Once credentials work, get your account ID:
```powershell
aws sts get-caller-identity --query Account --output text
```

Save this value - you'll need it for ECR repository URLs.

## Common Issues and Solutions

### Issue: "InvalidClientTokenId" Error
**Causes**:
- Incomplete credentials (truncated keys)
- Wrong credentials (typo or wrong keys)
- Expired/deactivated credentials

**Solution**:
1. Get new credentials from AWS Console
2. Re-run `aws configure`
3. Ensure you paste the COMPLETE keys

### Issue: "Access Denied" Error
**Cause**: IAM user doesn't have necessary permissions

**Solution**: Ensure your IAM user has:
- `ecr:*` permissions (for pushing images)
- `lambda:*` permissions (for updating functions)
- Or attach `PowerUserAccess` policy (for testing)

### Issue: AWS CLI Not Found After Installation
**Solution**:
1. Close and reopen PowerShell/Command Prompt
2. Check if AWS CLI is in PATH: `$env:PATH -split ';' | Select-String 'aws'`
3. Restart your computer if needed
4. Manually add to PATH if necessary

## Next Steps After Fix

Once AWS CLI is working:
1. Build Docker image: `docker build -f Dockerfile.lambda -t audio-quality-analyzer:lambda .`
2. Create ECR repository
3. Push image to ECR
4. Update Lambda function

See `LAMBDA_DEPLOYMENT.md` for complete deployment steps.
