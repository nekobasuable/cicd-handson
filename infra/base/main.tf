# 土台：毎晩の自動削除では消さないもの。
# 人が管理者権限で適用する。GitHub Actionsからは変更できない。

terraform {
  required_version = "~> 1.17.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.75"
    }
  }
  # バケット名はアカウントIDを含むため、ここには書かず、init のときに渡す
  backend "s3" {
    key          = "base/terraform.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}

provider "aws" {
  region = "ap-northeast-1"
}

data "aws_caller_identity" "current" {}

locals {
  account_id   = data.aws_caller_identity.current.account_id
  state_bucket = "cicd-handson-tfstate-${local.account_id}"
  oidc_host    = "token.actions.githubusercontent.com"

  # 所有者とリポジトリの番号は公開情報。mainブランチだけを許可する
  github_sub = "repo:nekobasuable@73263886/cicd-handson@1511044687:ref:refs/heads/main"
}

# ---- 1-3で手作業で作ったものを、作り直さずに取り込む ----

import {
  to = aws_iam_openid_connect_provider.github
  id = "arn:aws:iam::${local.account_id}:oidc-provider/${local.oidc_host}"
}

import {
  to = aws_iam_role.ci
  id = "cicd-handson-ci"
}

import {
  to = aws_ecr_repository.app
  id = "cicd-handson"
}

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://${local.oidc_host}"
  client_id_list = ["sts.amazonaws.com"]

  lifecycle {
    prevent_destroy = true
  }
}

# 誰が使えるか（信頼ポリシー）
data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.oidc_host}:sub"
      values   = [local.github_sub]
    }
  }
}

resource "aws_iam_role" "ci" {
  name               = "cicd-handson-ci"
  assume_role_policy = data.aws_iam_policy_document.trust.json

  lifecycle {
    prevent_destroy = true
  }
}

# 何をできるか（許可ポリシー）。環境の種類が増えるたびに、ここへ足していく
data "aws_iam_policy_document" "ci" {
  statement {
    sid       = "ListStateBucket"
    actions   = ["s3:ListBucket"]
    resources = ["arn:aws:s3:::${local.state_bucket}"]
  }

  # 「環境」の状態ファイルだけ。土台の状態ファイルには触れない
  statement {
    sid       = "ReadWriteEnvState"
    actions   = ["s3:GetObject", "s3:PutObject"]
    resources = ["arn:aws:s3:::${local.state_bucket}/env/terraform.tfstate"]
  }
  statement {
    sid       = "LockEnvState"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["arn:aws:s3:::${local.state_bucket}/env/terraform.tfstate.tflock"]
  }

  statement {
    sid = "ManageHandsonLogs"
    actions = [
      "logs:CreateLogGroup",
      "logs:DeleteLogGroup",
      "logs:PutRetentionPolicy",
      "logs:ListTagsForResource",
      "logs:TagResource",
      "logs:UntagResource",
    ]
    resources = ["arn:aws:logs:ap-northeast-1:${local.account_id}:log-group:/cicd-handson/*"]
  }
  statement {
    sid       = "FindLogGroups"
    actions   = ["logs:DescribeLogGroups"]
    resources = ["*"]
  }

  # ECR：送ることと検査はできる。消すことと、設定を変えることはできない
  statement {
    sid       = "LoginToEcr"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }
  statement {
    sid = "PushAndScanImage"
    actions = [
      "ecr:BatchCheckLayerAvailability",
      "ecr:InitiateLayerUpload",
      "ecr:UploadLayerPart",
      "ecr:CompleteLayerUpload",
      "ecr:PutImage",
      "ecr:BatchGetImage",
      "ecr:ListImages",
      "ecr:StartImageScan",
      "ecr:DescribeImageScanFindings",
    ]
    resources = [aws_ecr_repository.app.arn]
  }
}

resource "aws_iam_role_policy" "ci" {
  name   = "cicd-handson-ci"
  role   = aws_iam_role.ci.id
  policy = data.aws_iam_policy_document.ci.json
}

# ---- 1-5で手作業で作ったイメージの置き場所 ----
# 承認したイメージが毎晩消えないよう、「環境」ではなく「土台」に置く

resource "aws_ecr_repository" "app" {
  name                 = "cicd-handson"
  image_tag_mutability = "IMMUTABLE"

  encryption_configuration {
    encryption_type = "AES256"
  }

  # 検査はパイプラインから明示的に始めるので、自動では行わない
  image_scanning_configuration {
    scan_on_push = false
  }

  lifecycle {
    prevent_destroy = true
  }
}

# 保存料を抑えるため、新しい20個だけ残す
resource "aws_ecr_lifecycle_policy" "app" {
  repository = aws_ecr_repository.app.name
  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the latest 20 images"
      selection = {
        tagStatus   = "any"
        countType   = "imageCountMoreThan"
        countNumber = 20
      }
      action = { type = "expire" }
    }]
  })
}
