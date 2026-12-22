resource "aws_ecr_repository" "release" {
  for_each             = toset(["db", "api", "web"])
  name                 = "${local.name}/${each.key}"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false
  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_iam_role" "runtime" {
  name = local.name
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "runtime" {
  role = aws_iam_role.runtime.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ssm:UpdateInstanceInformation",
          "ssmmessages:CreateControlChannel", "ssmmessages:CreateDataChannel",
          "ssmmessages:OpenControlChannel", "ssmmessages:OpenDataChannel",
          "ecr:GetAuthorizationToken"
        ]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["sns:Publish"]
        Resource = aws_sns_topic.ops.arn
      },
      {
        Effect   = "Allow"
        Action   = ["ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
        Resource = [for repo in aws_ecr_repository.release : repo.arn]
      }
    ]
  })
}

resource "aws_iam_instance_profile" "host" {
  name = local.name
  role = aws_iam_role.runtime.name
}

resource "aws_sns_topic" "ops" {
  name = local.name
}

resource "aws_sns_topic_subscription" "operator" {
  topic_arn = aws_sns_topic.ops.arn
  protocol  = "email"
  endpoint  = var.email
}

resource "aws_cloudwatch_metric_alarm" "host" {
  for_each            = { StatusCheckFailed = 1, CPUUtilization = 85 }
  alarm_name          = "${local.name}-${each.key}"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = each.value
  period              = 300
  evaluation_periods  = 2
  namespace           = "AWS/EC2"
  metric_name         = each.key
  statistic           = "Maximum"
  dimensions          = { InstanceId = aws_instance.host.id }
  treat_missing_data  = "breaching"
  alarm_actions       = [aws_sns_topic.ops.arn]
  ok_actions          = [aws_sns_topic.ops.arn]
}

output "incident_topic" {
  value = aws_sns_topic.ops.arn
}
