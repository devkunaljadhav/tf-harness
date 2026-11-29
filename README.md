# AI-Powered Terraform Deployment with Harness

An end-to-end DevSecOps demonstration that provisions AWS infrastructure through Terraform and validates every change with Harness CI/CD, Checkov, and a local Ollama AI model.

![Architecture](architecture.png)

## What this project demonstrates

- Infrastructure as Code with Terraform and a versioned AWS provider
- Remote Terraform state in private, encrypted Amazon S3
- IAM role-based AWS authentication instead of stored access keys
- Harness Docker Delegate execution on Amazon EC2
- Static security analysis with Checkov
- Local AI-assisted risk review using Ollama and Llama 3.2
- Manual approval gates for apply and destroy
- Slack deployment notifications
- Repeatable plan, apply, and cleanup workflows

## Architecture

```text
Developer
   |
   | git push
   v
GitHub
   |
   v
Harness Pipeline
   |
   v
Harness Docker Delegate (EC2)
   |-- terraform fmt / validate
   |-- checkov
   |-- terraform plan
   |-- terraform show -json
   |-- Ollama AI review
   |-- manual approval
   |-- terraform apply / destroy
   |-- Slack notification
   |
   v
AWS
   |-- EC2 instance
   |-- security group
   `-- S3 remote state
```

Ollama runs on the EC2 host. The Docker Delegate calls it through the host gateway, for example `http://172.17.0.1:11434/api/generate`.

## Repository layout

```text
.
├── architecture.png
├── .env.example
├── scripts/
│   └── ai_terraform_review_ollama.py
├── terraform/
│   └── ec2-secure/
│       ├── backend.tf
│       ├── main.tf
│       ├── outputs.tf
│       ├── provider.tf
│       ├── terraform.tfvars.example
│       └── variables.tf
└── Screenshoots/
```

## Technology stack

| Area | Technology |
|---|---|
| Infrastructure as Code | Terraform |
| Cloud provider | AWS |
| CI/CD | Harness |
| Delegate | Harness Docker Delegate |
| Host | Amazon Linux 2023 on EC2 |
| Security analysis | Checkov |
| AI review | Ollama with `llama3.2:1b` |
| State storage | Amazon S3 |
| Notifications | Slack incoming webhook |
| Automation | Bash and Python |

## Deployed AWS resources

- One EC2 instance using the latest Amazon Linux 2023 AMI
- One security group with restricted SSH ingress
- HTTPS-only outbound security group traffic
- Encrypted 8 GB root volume
- Required EC2 instance metadata service v2
- CloudWatch detailed monitoring
- S3-backed Terraform state

All resources are tagged with `Environment`, `ManagedBy`, and `Project`.

## Prerequisites

- AWS account with permissions to manage EC2, S3, IAM role metadata, and security groups
- Amazon Linux 2023 EC2 host with Docker
- Harness account and a Docker Delegate
- GitHub repository
- Terraform 1.10.x or another Terraform version satisfying `>= 1.5.0`
- Python 3.11+
- Ollama and the `llama3.2:1b` model
- Checkov
- Slack incoming webhook, if notifications are enabled

> Create or update AWS resources only in an account and region you control. Do not commit webhook URLs, access keys, or personal IP values.

## AWS setup

Create a private S3 bucket with:

- S3-managed or KMS encryption
- Bucket versioning enabled
- Public access blocking enabled
- Appropriate IAM permissions for Terraform

Example bucket and state key used by this repository:

```text
Bucket: kunal-harness-ai-terraform-state-2026
Key: dev/ec2-secure/terraform.tfstate
Region: ap-south-1
```

Change these values in `terraform/ec2-secure/backend.tf` and `state-bucket.txt` if you use a different bucket.

## Delegate setup

1. Launch an Amazon Linux 2023 EC2 host and attach an IAM role.
2. Set EC2 metadata hop limit to `2` when the Delegate runs in Docker.
3. Install Docker, Git, jq, curl, Python, pip, AWS CLI, and Ollama on the host.
4. Enable Ollama to listen on `0.0.0.0:11434`.
5. Pull the model:

```bash
ollama pull llama3.2:1b
```

6. Install Terraform, Checkov, Git, jq, curl, and Python inside the Harness Docker Delegate.
7. Confirm the Delegate can call the AWS metadata service and reach Ollama on the host gateway.

Grant the EC2 role only the permissions required for the Terraform resources and S3 state bucket.

## Local validation

```bash
cd terraform/ec2-secure

terraform fmt -check -recursive
terraform init -input=false
terraform validate

terraform plan \
  -var-file=terraform.tfvars.example \
  -out=tfplan
```

Run the security policy subset used by the pipeline:

```bash
checkov \
  -d terraform/ec2-secure \
  --check CKV_AWS_24,CKV_AWS_8 \
  -o json \
  > ../../checkov-report.json || true

python3 -m json.tool ../../checkov-report.json >/dev/null
```

Generate the plan in JSON format:

```bash
terraform show -json tfplan > ../../plan.json
python3 -m json.tool ../../plan.json >/dev/null
```

Run the AI review:

```bash
cd ../..
set -a
. ./.env.example
set +a
python3 scripts/ai_terraform_review_ollama.py
```

The review is written to `reports/ai-review.md`. Set `ENFORCE_AI_DECISION=true` to make the script exit with status `2` when the model recommends `REJECT`.

## Harness pipeline

Use a Custom stage with a Harness Docker Delegate selector and the following sequence:

1. **Validate and Review**
   - Clone GitHub
   - Run Terraform format check and validation
   - Run Checkov
   - Generate and export the Terraform plan
   - Run the Ollama review script
2. **Approval Gate**
   - Require approval before apply
3. **Terraform Apply**
   - Reinitialize the remote backend
   - Create a plan
   - Apply the plan
   - Read Terraform outputs
4. **Slack Notification**
   - Send instance ID and network details
5. **Destroy Approval**
   - Require a separate approval
6. **Terraform Destroy**
   - Verify remote state
   - Create a destroy plan
   - Apply it safely

Store the Slack webhook as a Harness text secret:

```text
Name: SLACK_WEBHOOK_URL
```

Do not reference AWS access keys when the EC2 IAM role is available.

## Pipeline security controls

- Use the EC2 instance role or short-lived AWS credentials
- Never print or store AWS secret values in pipeline logs
- Block public S3 access and enable state versioning
- Limit SSH access with a current `/32` public IP CIDR
- Enable EC2 IMDSv2
- Encrypt the root EBS volume
- Fail Checkov findings according to the selected policies
- Require human approval before infrastructure changes
- Use a separate approval before destroy

## Operational screenshots

| Pipeline | AI Review |
|---|---|
| ![Harness pipeline](Screenshoots/harness-pipeline.png) | ![Ollama review](Screenshoots/ollama-review.png) |

| Working pipeline | Ollama execution |
|---|---|
| ![Working pipeline](Screenshoots/working-pipeline.png) | ![Ollama working](Screenshoots/ollama-working.png) |

| EC2 | S3 |
|---|---|
| ![EC2 instances](Screenshoots/ec2-instances.png) | ![S3 bucket](Screenshoots/s3-bucket.png) |

| Slack notification |
|---|
| ![Slack notification](Screenshoots/slack-notification.png) |

## Cleanup

Run Terraform destroy only after reviewing the remote state and obtaining approval:

```bash
cd terraform/ec2-secure
terraform init -reconfigure -input=false
terraform destroy
```

Keep the S3 bucket until you are certain it is no longer needed. This project does not disable or delete the bucket automatically.

## Cost awareness

Running EC2, EBS, S3, and a large Docker host may incur AWS charges. Destroy the infrastructure when the demo is no longer needed, and verify that no resources or state buckets remain.

## Resume summary

Built an AI-assisted Infrastructure as Code deployment pipeline using Terraform, Harness CI/CD, AWS, Checkov, Ollama, S3 remote state, and Slack notifications. Automated Terraform validation and plan generation, implemented local AI risk analysis, and added approval-based apply and destroy workflows with IAM role authentication and no long-lived AWS credentials.
