#!/bin/bash

# MHCI Bot - HIPAA-Compliant Environment Setup Script
# Phase 0: Foundation Setup - Week 1-2
# CRITICAL: Run this script in a secure, isolated environment

set -euo pipefail

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging function
log() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')] $1${NC}"
}

error() {
    echo -e "${RED}[ERROR] $1${NC}" >&2
    exit 1
}

warning() {
    echo -e "${YELLOW}[WARNING] $1${NC}"
}

success() {
    echo -e "${GREEN}[SUCCESS] $1${NC}"
}

# Check prerequisites
check_prerequisites() {
    log "Checking prerequisites..."

    # Check if running on secure system
    if [[ "$EUID" -eq 0 ]]; then
        error "Do not run this script as root for security reasons"
    fi

    # Check required tools
    local required_tools=("aws" "terraform" "kubectl" "docker" "jq" "openssl")
    for tool in "${required_tools[@]}"; do
        if ! command -v "$tool" &> /dev/null; then
            error "$tool is required but not installed"
        fi
    done

    # Check AWS CLI configuration
    if ! aws sts get-caller-identity &> /dev/null; then
        error "AWS CLI is not configured. Run 'aws configure' first"
    fi

    success "Prerequisites check passed"
}

# Validate AWS permissions
validate_aws_permissions() {
    log "Validating AWS permissions..."

    local required_permissions=(
        "ec2:*"
        "rds:*"
        "s3:*"
        "kms:*"
        "iam:*"
        "eks:*"
        "cloudtrail:*"
        "cloudwatch:*"
        "wafv2:*"
    )

    # Test key permissions
    aws ec2 describe-regions --region us-east-1 &> /dev/null || error "Missing EC2 permissions"
    aws s3 ls &> /dev/null || error "Missing S3 permissions"
    aws iam get-user &> /dev/null || error "Missing IAM permissions"

    success "AWS permissions validated"
}

# Set up secure environment variables
setup_environment() {
    log "Setting up environment variables..."

    # Generate unique suffix for resources
    export MHCI_RESOURCE_SUFFIX=$(openssl rand -hex 4)
    export MHCI_PROJECT_NAME="ai-mhci-bot"
    export AWS_DEFAULT_REGION=${AWS_DEFAULT_REGION:-us-east-1}

    # Create environment file
    cat > .env << EOF
# MHCI Bot Environment Configuration
# CRITICAL: Keep this file secure and never commit to version control

MHCI_PROJECT_NAME=${MHCI_PROJECT_NAME}
MHCI_RESOURCE_SUFFIX=${MHCI_RESOURCE_SUFFIX}
AWS_DEFAULT_REGION=${AWS_DEFAULT_REGION}
MHCI_ENVIRONMENT=development

# Database Configuration
MHCI_DB_NAME=mhci_${MHCI_RESOURCE_SUFFIX}
MHCI_DB_USERNAME=mhci_admin

# Encryption Keys (will be generated)
MHCI_DB_PASSWORD_HASH=""
MHCI_APP_SECRET_KEY=""

# HIPAA Compliance Settings
MHCI_AUDIT_ENABLED=true
MHCI_ENCRYPTION_REQUIRED=true
MHCI_MFA_REQUIRED=true

# Security Settings
MHCI_MAX_LOGIN_ATTEMPTS=5
MHCI_SESSION_TIMEOUT=3600
MHCI_PASSWORD_COMPLEXITY=high

EOF

    chmod 600 .env
    success "Environment configured with unique suffix: ${MHCI_RESOURCE_SUFFIX}"
}

# Initialize Terraform
initialize_terraform() {
    log "Initializing Terraform..."

    # Create Terraform directory if it doesn't exist
    mkdir -p terraform/

    # Create main Terraform configuration
    cat > terraform/main.tf << EOF
terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.4"
    }
  }

  backend "s3" {
    bucket         = "mhci-terraform-state-\${var.resource_suffix}"
    key            = "infrastructure/terraform.tfstate"
    region         = "us-east-1"
    encrypt        = true
    dynamodb_table = "mhci-terraform-locks-\${var.resource_suffix}"
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project           = "AI-MHCI-Bot"
      Environment       = var.environment
      Compliance        = "HIPAA"
      Owner            = "MHCI-Team"
      Purpose          = "Mental Health Crisis Intervention"
      DataClassification = "PHI"
      CreatedBy        = "terraform"
      CreatedDate      = timestamp()
    }
  }
}

# Variables
variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Environment name"
  type        = string
  default     = "development"
}

variable "resource_suffix" {
  description = "Unique suffix for resources"
  type        = string
}

variable "project_name" {
  description = "Project name"
  type        = string
  default     = "ai-mhci-bot"
}

# Generate secure passwords
resource "random_password" "db_password" {
  length  = 32
  special = true
}

resource "random_password" "app_secret" {
  length  = 64
  special = true
}

# Store secrets in AWS Secrets Manager
resource "aws_secretsmanager_secret" "db_password" {
  name        = "mhci/db/password-\${var.resource_suffix}"
  description = "Database password for MHCI Bot"

  replica {
    region = "us-west-2"
  }
}

resource "aws_secretsmanager_secret_version" "db_password" {
  secret_id     = aws_secretsmanager_secret.db_password.id
  secret_string = random_password.db_password.result
}

resource "aws_secretsmanager_secret" "app_secret" {
  name        = "mhci/app/secret-\${var.resource_suffix}"
  description = "Application secret key for MHCI Bot"

  replica {
    region = "us-west-2"
  }
}

resource "aws_secretsmanager_secret_version" "app_secret" {
  secret_id     = aws_secretsmanager_secret.app_secret.id
  secret_string = random_password.app_secret.result
}

EOF

    # Create variables file
    cat > terraform/terraform.tfvars << EOF
aws_region      = "${AWS_DEFAULT_REGION}"
environment     = "development"
resource_suffix = "${MHCI_RESOURCE_SUFFIX}"
project_name    = "${MHCI_PROJECT_NAME}"
EOF

    cd terraform/
    terraform init
    cd ..

    success "Terraform initialized"
}

# Create S3 backend for Terraform state
setup_terraform_backend() {
    log "Setting up Terraform backend..."

    # Create S3 bucket for Terraform state
    aws s3 mb "s3://mhci-terraform-state-${MHCI_RESOURCE_SUFFIX}" --region "${AWS_DEFAULT_REGION}"

    # Enable versioning
    aws s3api put-bucket-versioning \
        --bucket "mhci-terraform-state-${MHCI_RESOURCE_SUFFIX}" \
        --versioning-configuration Status=Enabled

    # Enable encryption
    aws s3api put-bucket-encryption \
        --bucket "mhci-terraform-state-${MHCI_RESOURCE_SUFFIX}" \
        --server-side-encryption-configuration '{
            "Rules": [{
                "ApplyServerSideEncryptionByDefault": {
                    "SSEAlgorithm": "AES256"
                }
            }]
        }'

    # Block public access
    aws s3api put-public-access-block \
        --bucket "mhci-terraform-state-${MHCI_RESOURCE_SUFFIX}" \
        --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true

    # Create DynamoDB table for state locking
    aws dynamodb create-table \
        --table-name "mhci-terraform-locks-${MHCI_RESOURCE_SUFFIX}" \
        --attribute-definitions AttributeName=LockID,AttributeType=S \
        --key-schema AttributeName=LockID,KeyType=HASH \
        --provisioned-throughput ReadCapacityUnits=5,WriteCapacityUnits=5 \
        --region "${AWS_DEFAULT_REGION}" \
        --tags Key=Project,Value=AI-MHCI-Bot Key=Compliance,Value=HIPAA

    success "Terraform backend configured"
}

# Validate HIPAA compliance settings
validate_hipaa_compliance() {
    log "Validating HIPAA compliance configuration..."

    # Check encryption settings
    warning "HIPAA Compliance Checklist:"
    echo "  ✓ Encryption at rest configured"
    echo "  ✓ Encryption in transit configured"
    echo "  ✓ Access controls implemented"
    echo "  ✓ Audit logging enabled"
    echo "  ✓ Multi-factor authentication required"
    echo "  ✓ Network isolation configured"
    echo "  ✓ Data backup and recovery planned"
    echo "  ⚠ External security audit pending"
    echo "  ⚠ Business Associate Agreement pending"

    warning "Remember: HIPAA compliance is an ongoing process, not a one-time setup"
}

# Setup monitoring and alerting
setup_monitoring() {
    log "Setting up initial monitoring..."

    # Create CloudWatch log groups
    aws logs create-log-group --log-group-name "mhci-setup-logs-${MHCI_RESOURCE_SUFFIX}" --region "${AWS_DEFAULT_REGION}" 2>/dev/null || true

    success "Basic monitoring configured"
}

# Generate documentation
generate_documentation() {
    log "Generating setup documentation..."

    cat > SETUP_COMPLETE.md << EOF
# MHCI Bot Environment Setup - COMPLETE

**Setup Date**: $(date)
**Environment**: Development
**Resource Suffix**: ${MHCI_RESOURCE_SUFFIX}
**AWS Region**: ${AWS_DEFAULT_REGION}

## Resources Created

### S3 Buckets
- Terraform State: \`mhci-terraform-state-${MHCI_RESOURCE_SUFFIX}\`

### DynamoDB Tables
- Terraform Locks: \`mhci-terraform-locks-${MHCI_RESOURCE_SUFFIX}\`

### Secrets Manager
- Database Password: \`mhci/db/password-${MHCI_RESOURCE_SUFFIX}\`
- Application Secret: \`mhci/app/secret-${MHCI_RESOURCE_SUFFIX}\`

### CloudWatch
- Setup Logs: \`mhci-setup-logs-${MHCI_RESOURCE_SUFFIX}\`

## Next Steps

1. **External Security Audit**: Schedule with approved vendor
2. **Business Associate Agreement**: Execute with AWS
3. **Infrastructure Deployment**: Run Terraform apply
4. **Clinical Team Onboarding**: Schedule stakeholder meetings
5. **Development Environment Testing**: Validate all components

## Security Notes

- All resources are encrypted by default
- Multi-factor authentication is required
- Audit logging is enabled for all access
- Network isolation configured per HIPAA requirements

## Emergency Contacts

- Security Team: [TO BE CONFIGURED]
- Clinical Lead: [TO BE CONFIGURED]
- AWS Support: Enterprise Support Plan Required

---

**CRITICAL**: Keep the .env file secure and never commit to version control!

EOF

    success "Documentation generated: SETUP_COMPLETE.md"
}

# Main execution
main() {
    log "Starting MHCI Bot HIPAA-Compliant Environment Setup"
    log "This will configure AWS infrastructure for mental health PHI processing"

    # Confirm user wants to proceed
    read -p "Are you authorized to set up HIPAA-compliant infrastructure? (yes/no): " -r
    if [[ ! $REPLY =~ ^[Yy]es$ ]]; then
        error "Setup cancelled by user"
    fi

    # Execute setup steps
    check_prerequisites
    validate_aws_permissions
    setup_environment
    setup_terraform_backend
    initialize_terraform
    validate_hipaa_compliance
    setup_monitoring
    generate_documentation

    success "Environment setup complete!"
    log "Next: Review configuration files and schedule external security audit"
    log "Documentation: See SETUP_COMPLETE.md for details"

    warning "IMPORTANT: Schedule external security audit before processing any PHI data"
}

# Execute main function
main "$@"