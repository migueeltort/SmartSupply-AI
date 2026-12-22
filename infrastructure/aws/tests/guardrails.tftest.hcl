mock_provider "aws" {}

variables {
  account_id = "123456789012"
  ami        = "ami-0123456789abcdef0"
  review_by  = "2030-01-01"
  email      = "test@example.invalid"
  budget_usd = 15
}

run "closed" {
  command = plan
  assert {
    condition     = length(aws_vpc_security_group_ingress_rule.https) == 0 && !aws_subnet.host.map_public_ip_on_launch
    error_message = "No public listener by default."
  }
  assert {
    condition     = aws_instance.host.metadata_options[0].http_tokens == "required" && one(aws_instance.host.root_block_device).encrypted
    error_message = "Require IMDSv2 and encrypted storage."
  }
  assert {
    condition     = length(aws_budgets_budget.account.notification) == 4 && alltrue([for r in aws_ecr_repository.release : r.image_tag_mutability == "IMMUTABLE" && !r.force_delete])
    error_message = "Keep billing alerts and immutable releases."
  }
}

run "https_only" {
  command = plan
  variables {
    enable_https = true
  }
  assert {
    condition     = aws_vpc_security_group_ingress_rule.https[0].from_port == 443 && aws_vpc_security_group_ingress_rule.https[0].to_port == 443
    error_message = "Only HTTPS may be opened."
  }
}

run "invalid_budget" {
  command = plan
  variables {
    budget_usd = 0
  }
  expect_failures = [var.budget_usd]
}
