# 環境：毎晩すべて消すもの。GitHub Actionsが作り、GitHub Actionsが消す。

terraform {
  required_version = "~> 1.17.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.75"
    }
  }
  backend "s3" {
    key          = "env/terraform.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}

provider "aws" {
  region = "ap-northeast-1"

  # ここで作るものすべてに付く目印
  default_tags {
    tags = {
      Project   = "cicd-handson"
      ManagedBy = "terraform-env"
    }
  }
}

# 1-4では、置くだけなら無料のロググループで仕組みを試す。1-6からECSなどを足す
resource "aws_cloudwatch_log_group" "app" {
  name              = "/cicd-handson/dev/app"
  retention_in_days = 1
}
