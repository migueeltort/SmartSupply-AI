terraform {
  required_version = "= 1.14.4"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 6.40.0"
    }
  }
}

provider "aws" {
  region              = "eu-west-1"
  allowed_account_ids = [var.account_id]
  default_tags {
    tags = {
      Project     = local.name
      Environment = "portfolio-demo"
      ManagedBy   = "Terraform"
      ReviewBy    = var.review_by
    }
  }
}

locals {
  name = "smartsupply-demo"
}

variable "account_id" {
  type = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id)) && var.account_id != "000000000000"
    error_message = "Supply the approved sandbox account."
  }
}

variable "ami" {
  description = "Reviewed Amazon Linux 2023 x86_64 AMI in Ireland."
  type        = string
  validation {
    condition     = can(regex("^ami-[a-f0-9]{17}$", var.ami))
    error_message = "Pin a regional AMI ID."
  }
}

variable "review_by" {
  type = string
  validation {
    condition     = can(formatdate("YYYY-MM-DD", "${var.review_by}T00:00:00Z"))
    error_message = "Use an ISO review date."
  }
}

variable "email" {
  sensitive = true
  type      = string
  validation {
    condition     = can(regex("^[^ @]+@[^ @]+[.][^ @]+$", var.email))
    error_message = "Supply a monitored billing and incident email."
  }
}

variable "budget_usd" {
  type = number
  validation {
    condition     = var.budget_usd > 0 && var.budget_usd <= 20
    error_message = "Set a positive alert budget at most USD 20."
  }
}

variable "enable_https" {
  description = "Only after private acceptance and separate exposure approval."
  type        = bool
  default     = false
}

resource "aws_budgets_budget" "account" {
  name         = local.name
  budget_type  = "COST"
  limit_amount = tostring(var.budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  dynamic "notification" {
    for_each = { half = 50, review = 80, stop = 100, forecast = 100 }
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = notification.key == "forecast" ? "FORECASTED" : "ACTUAL"
      subscriber_email_addresses = [var.email]
    }
  }
}

resource "aws_vpc" "demo" {
  cidr_block           = "10.74.0.0/24"
  enable_dns_support   = true
  enable_dns_hostnames = true
}

resource "aws_subnet" "host" {
  vpc_id                  = aws_vpc.demo.id
  cidr_block              = "10.74.0.0/28"
  map_public_ip_on_launch = false
}

resource "aws_internet_gateway" "demo" {
  vpc_id = aws_vpc.demo.id
}

resource "aws_route_table" "demo" {
  vpc_id = aws_vpc.demo.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.demo.id
  }
}

resource "aws_route_table_association" "demo" {
  subnet_id      = aws_subnet.host.id
  route_table_id = aws_route_table.demo.id
}

resource "aws_security_group" "edge" {
  name   = local.name
  vpc_id = aws_vpc.demo.id
}

resource "aws_vpc_security_group_egress_rule" "tls" {
  security_group_id = aws_security_group.edge.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_vpc_security_group_ingress_rule" "https" {
  count             = var.enable_https ? 1 : 0
  security_group_id = aws_security_group.edge.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_instance" "host" {
  ami                    = var.ami
  instance_type          = "t3a.small"
  subnet_id              = aws_subnet.host.id
  vpc_security_group_ids = [aws_security_group.edge.id]
  iam_instance_profile   = aws_iam_instance_profile.host.name
  depends_on             = [aws_budgets_budget.account, aws_iam_role_policy.runtime]

  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
    instance_metadata_tags      = "disabled"
  }
  credit_specification {
    cpu_credits = "standard"
  }
  root_block_device {
    encrypted             = true
    volume_type           = "gp3"
    volume_size           = 20
    delete_on_termination = true
  }
  tags = { Name = local.name }
}

resource "aws_eip" "demo" {
  domain     = "vpc"
  instance   = aws_instance.host.id
  depends_on = [aws_route_table_association.demo]
}

output "session_target" {
  value = aws_instance.host.id
}

output "dns_a_record" {
  value = aws_eip.demo.public_ip
}

output "repositories" {
  value = { for key, repo in aws_ecr_repository.release : key => repo.repository_url }
}
