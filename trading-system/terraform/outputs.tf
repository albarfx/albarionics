# Outputs for Trading System Infrastructure

# VPC Outputs
output "vpc_id" {
  description = "ID of the VPC"
  value       = module.vpc.vpc_id
}

output "vpc_cidr_block" {
  description = "CIDR block of the VPC"
  value       = module.vpc.vpc_cidr_block
}

output "private_subnets" {
  description = "List of IDs of private subnets"
  value       = module.vpc.private_subnets
}

output "public_subnets" {
  description = "List of IDs of public subnets"
  value       = module.vpc.public_subnets
}

output "database_subnets" {
  description = "List of IDs of database subnets"
  value       = module.vpc.database_subnets
}

# EKS Cluster Outputs
output "cluster_id" {
  description = "EKS cluster ID"
  value       = module.eks.cluster_id
}

output "cluster_arn" {
  description = "EKS cluster ARN"
  value       = module.eks.cluster_arn
}

output "cluster_endpoint" {
  description = "Endpoint for EKS control plane"
  value       = module.eks.cluster_endpoint
}

output "cluster_security_group_id" {
  description = "Security group ID attached to the EKS cluster"
  value       = module.eks.cluster_security_group_id
}

output "cluster_iam_role_name" {
  description = "IAM role name associated with EKS cluster"
  value       = module.eks.cluster_iam_role_name
}

output "cluster_iam_role_arn" {
  description = "IAM role ARN associated with EKS cluster"
  value       = module.eks.cluster_iam_role_arn
}

output "cluster_certificate_authority_data" {
  description = "Base64 encoded certificate data required to communicate with the cluster"
  value       = module.eks.cluster_certificate_authority_data
}

output "cluster_primary_security_group_id" {
  description = "Cluster security group that was created by Amazon EKS for the cluster"
  value       = module.eks.cluster_primary_security_group_id
}

output "cluster_version" {
  description = "The Kubernetes version for the EKS cluster"
  value       = module.eks.cluster_version
}

# EKS Node Groups
output "eks_managed_node_groups" {
  description = "Map of attribute maps for all EKS managed node groups created"
  value       = module.eks.eks_managed_node_groups
  sensitive   = true
}

output "node_security_group_id" {
  description = "ID of the node shared security group"
  value       = module.eks.node_security_group_id
}

# RDS Database Outputs
output "db_instance_address" {
  description = "RDS instance hostname"
  value       = module.rds.db_instance_address
  sensitive   = true
}

output "db_instance_arn" {
  description = "RDS instance ARN"
  value       = module.rds.db_instance_arn
}

output "db_instance_availability_zone" {
  description = "RDS instance availability zone"
  value       = module.rds.db_instance_availability_zone
}

output "db_instance_endpoint" {
  description = "RDS instance endpoint"
  value       = module.rds.db_instance_endpoint
  sensitive   = true
}

output "db_instance_id" {
  description = "RDS instance ID"
  value       = module.rds.db_instance_id
}

output "db_instance_port" {
  description = "RDS instance port"
  value       = module.rds.db_instance_port
}

output "db_instance_name" {
  description = "RDS instance name"
  value       = module.rds.db_instance_name
}

output "db_instance_username" {
  description = "RDS instance root username"
  value       = module.rds.db_instance_username
  sensitive   = true
}

output "db_subnet_group_id" {
  description = "RDS subnet group ID"
  value       = module.rds.db_subnet_group_id
}

output "db_subnet_group_arn" {
  description = "RDS subnet group ARN"
  value       = module.rds.db_subnet_group_arn
}

output "db_parameter_group_id" {
  description = "RDS parameter group ID"
  value       = module.rds.db_parameter_group_id
}

output "db_parameter_group_arn" {
  description = "RDS parameter group ARN"
  value       = module.rds.db_parameter_group_arn
}

# ElastiCache Redis Outputs
output "redis_cluster_address" {
  description = "Address of the replication group configuration endpoint"
  value       = aws_elasticache_replication_group.redis.configuration_endpoint_address
  sensitive   = true
}

output "redis_cluster_id" {
  description = "ID of the ElastiCache replication group"
  value       = aws_elasticache_replication_group.redis.id
}

output "redis_cluster_arn" {
  description = "ARN of the ElastiCache replication group"
  value       = aws_elasticache_replication_group.redis.arn
}

output "redis_cluster_port" {
  description = "Port number on which the configuration endpoint will accept connections"
  value       = aws_elasticache_replication_group.redis.port
}

output "redis_auth_token" {
  description = "Redis AUTH token"
  value       = random_password.redis_auth.result
  sensitive   = true
}

output "redis_security_group_id" {
  description = "ID of the Redis security group"
  value       = aws_security_group.redis.id
}

# Load Balancer Outputs
output "load_balancer_arn" {
  description = "ARN of the load balancer"
  value       = aws_lb.main.arn
}

output "load_balancer_dns_name" {
  description = "DNS name of the load balancer"
  value       = aws_lb.main.dns_name
}

output "load_balancer_zone_id" {
  description = "Canonical hosted zone ID of the load balancer"
  value       = aws_lb.main.zone_id
}

output "load_balancer_security_group_id" {
  description = "ID of the load balancer security group"
  value       = aws_security_group.alb.id
}

# S3 Bucket Outputs
output "alb_logs_bucket_id" {
  description = "Name of the S3 bucket for ALB logs"
  value       = aws_s3_bucket.alb_logs.id
}

output "alb_logs_bucket_arn" {
  description = "ARN of the S3 bucket for ALB logs"
  value       = aws_s3_bucket.alb_logs.arn
}

# KMS Key Outputs
output "eks_kms_key_arn" {
  description = "ARN of the KMS key used for EKS encryption"
  value       = aws_kms_key.eks.arn
}

output "eks_kms_key_id" {
  description = "ID of the KMS key used for EKS encryption"
  value       = aws_kms_key.eks.key_id
}

output "rds_kms_key_arn" {
  description = "ARN of the KMS key used for RDS encryption"
  value       = aws_kms_key.rds.arn
}

output "rds_kms_key_id" {
  description = "ID of the KMS key used for RDS encryption"
  value       = aws_kms_key.rds.key_id
}

# DNS and SSL Outputs (conditional)
output "route53_zone_id" {
  description = "Route53 hosted zone ID"
  value       = var.manage_dns ? aws_route53_zone.main[0].zone_id : null
}

output "route53_zone_name_servers" {
  description = "Route53 hosted zone name servers"
  value       = var.manage_dns ? aws_route53_zone.main[0].name_servers : null
}

output "acm_certificate_arn" {
  description = "ARN of the ACM certificate"
  value       = var.manage_dns ? aws_acm_certificate.main[0].arn : null
}

output "acm_certificate_domain_name" {
  description = "Domain name of the ACM certificate"
  value       = var.manage_dns ? aws_acm_certificate.main[0].domain_name : null
}

# Security Group Outputs
output "rds_security_group_id" {
  description = "ID of the RDS security group"
  value       = aws_security_group.rds.id
}

# CloudWatch Log Group Outputs
output "redis_log_group_name" {
  description = "Name of the Redis CloudWatch log group"
  value       = aws_cloudwatch_log_group.redis.name
}

output "redis_log_group_arn" {
  description = "ARN of the Redis CloudWatch log group"
  value       = aws_cloudwatch_log_group.redis.arn
}

# Kubernetes Configuration
output "kubectl_config" {
  description = "kubectl config as generated by the module"
  value = {
    cluster_name                     = module.eks.cluster_id
    endpoint                        = module.eks.cluster_endpoint
    certificate_authority_data      = module.eks.cluster_certificate_authority_data
    region                         = var.aws_region
    cluster_security_group_id      = module.eks.cluster_security_group_id
    node_security_group_id         = module.eks.node_security_group_id
  }
  sensitive = true
}

# Application Configuration
output "application_config" {
  description = "Configuration values for the trading application"
  value = {
    database_host     = module.rds.db_instance_address
    database_port     = module.rds.db_instance_port
    database_name     = module.rds.db_instance_name
    redis_host        = aws_elasticache_replication_group.redis.configuration_endpoint_address
    redis_port        = aws_elasticache_replication_group.redis.port
    load_balancer_dns = aws_lb.main.dns_name
    cluster_name      = module.eks.cluster_id
    region           = var.aws_region
    environment      = var.environment
  }
  sensitive = true
}

# Monitoring Configuration
output "monitoring_config" {
  description = "Configuration for monitoring setup"
  value = {
    cluster_name           = module.eks.cluster_id
    region                = var.aws_region
    vpc_id                = module.vpc.vpc_id
    private_subnets       = module.vpc.private_subnets
    redis_log_group       = aws_cloudwatch_log_group.redis.name
    enable_monitoring     = var.enable_monitoring
    retention_days        = var.monitoring_retention_days
  }
}

# Backup Configuration
output "backup_config" {
  description = "Backup configuration information"
  value = {
    rds_backup_retention_period = var.db_backup_retention_period
    redis_snapshot_retention    = aws_elasticache_replication_group.redis.snapshot_retention_limit
    s3_lifecycle_days          = 30
    backup_retention_days      = var.backup_retention_days
  }
}

# Network Configuration
output "network_config" {
  description = "Network configuration details"
  value = {
    vpc_id              = module.vpc.vpc_id
    vpc_cidr           = module.vpc.vpc_cidr_block
    private_subnets    = module.vpc.private_subnets
    public_subnets     = module.vpc.public_subnets
    database_subnets   = module.vpc.database_subnets
    availability_zones = local.azs
    nat_gateway_ids    = module.vpc.natgw_ids
    internet_gateway_id = module.vpc.igw_id
  }
}

# Security Configuration
output "security_config" {
  description = "Security configuration details"
  value = {
    cluster_security_group_id = module.eks.cluster_security_group_id
    node_security_group_id    = module.eks.node_security_group_id
    rds_security_group_id     = aws_security_group.rds.id
    redis_security_group_id   = aws_security_group.redis.id
    alb_security_group_id     = aws_security_group.alb.id
    eks_kms_key_arn          = aws_kms_key.eks.arn
    rds_kms_key_arn          = aws_kms_key.rds.arn
    encryption_enabled       = var.enable_encryption
  }
}

# Cost Optimization
output "cost_optimization" {
  description = "Cost optimization settings"
  value = {
    spot_instances_enabled     = var.enable_spot_instances
    scheduled_scaling_enabled  = var.enable_scheduled_scaling
    deletion_protection       = var.enable_deletion_protection
    environment              = var.environment
  }
}

# Compliance and Governance
output "compliance_config" {
  description = "Compliance and governance configuration"
  value = {
    compliance_logging_enabled = var.enable_compliance_logging
    audit_trail_enabled       = var.enable_audit_trail
    data_retention_days       = var.data_retention_policy_days
    backup_retention_days     = var.backup_retention_days
    environment              = var.environment
  }
}

# Resource Tags
output "common_tags" {
  description = "Common tags applied to all resources"
  value = merge(local.common_tags, var.additional_tags)
}

# Deployment Information
output "deployment_info" {
  description = "Deployment information and next steps"
  value = {
    cluster_name     = module.eks.cluster_id
    region          = var.aws_region
    environment     = var.environment
    kubernetes_version = var.kubernetes_version
    deployment_time = timestamp()
    next_steps = [
      "Configure kubectl: aws eks update-kubeconfig --region ${var.aws_region} --name ${module.eks.cluster_id}",
      "Apply Kubernetes manifests from k8s/ directory",
      "Configure monitoring stack",
      "Set up backup procedures",
      "Configure DNS records (if managing DNS externally)"
    ]
  }
}
