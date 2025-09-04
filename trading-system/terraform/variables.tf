# Variables for Trading System Infrastructure

variable "project_name" {
  description = "Name of the project"
  type        = string
  default     = "trading-system"
}

variable "environment" {
  description = "Environment name (production, staging, development)"
  type        = string
  default     = "production"
  
  validation {
    condition     = contains(["production", "staging", "development"], var.environment)
    error_message = "Environment must be one of: production, staging, development."
  }
}

variable "aws_region" {
  description = "AWS region for resources"
  type        = string
  default     = "us-west-2"
}

variable "kubernetes_version" {
  description = "Kubernetes version for EKS cluster"
  type        = string
  default     = "1.28"
}

# Database Configuration
variable "db_instance_class" {
  description = "RDS instance class"
  type        = string
  default     = "db.t3.large"
  
  validation {
    condition = can(regex("^db\\.", var.db_instance_class))
    error_message = "DB instance class must start with 'db.'."
  }
}

variable "db_allocated_storage" {
  description = "Initial allocated storage for RDS instance (GB)"
  type        = number
  default     = 100
  
  validation {
    condition     = var.db_allocated_storage >= 20 && var.db_allocated_storage <= 65536
    error_message = "DB allocated storage must be between 20 and 65536 GB."
  }
}

variable "db_max_allocated_storage" {
  description = "Maximum allocated storage for RDS instance (GB)"
  type        = number
  default     = 1000
  
  validation {
    condition     = var.db_max_allocated_storage >= var.db_allocated_storage
    error_message = "DB max allocated storage must be greater than or equal to allocated storage."
  }
}

variable "db_backup_retention_period" {
  description = "Number of days to retain database backups"
  type        = number
  default     = 7
  
  validation {
    condition     = var.db_backup_retention_period >= 0 && var.db_backup_retention_period <= 35
    error_message = "DB backup retention period must be between 0 and 35 days."
  }
}

# Redis Configuration
variable "redis_node_type" {
  description = "ElastiCache Redis node type"
  type        = string
  default     = "cache.t3.medium"
  
  validation {
    condition = can(regex("^cache\\.", var.redis_node_type))
    error_message = "Redis node type must start with 'cache.'."
  }
}

variable "redis_num_cache_clusters" {
  description = "Number of cache clusters in Redis replication group"
  type        = number
  default     = 3
  
  validation {
    condition     = var.redis_num_cache_clusters >= 2 && var.redis_num_cache_clusters <= 6
    error_message = "Redis number of cache clusters must be between 2 and 6."
  }
}

# EKS Node Groups Configuration
variable "general_node_instance_types" {
  description = "Instance types for general node group"
  type        = list(string)
  default     = ["t3.large"]
}

variable "general_node_min_size" {
  description = "Minimum size for general node group"
  type        = number
  default     = 2
  
  validation {
    condition     = var.general_node_min_size >= 1
    error_message = "General node min size must be at least 1."
  }
}

variable "general_node_max_size" {
  description = "Maximum size for general node group"
  type        = number
  default     = 10
  
  validation {
    condition     = var.general_node_max_size >= var.general_node_min_size
    error_message = "General node max size must be greater than or equal to min size."
  }
}

variable "general_node_desired_size" {
  description = "Desired size for general node group"
  type        = number
  default     = 3
  
  validation {
    condition = var.general_node_desired_size >= var.general_node_min_size && var.general_node_desired_size <= var.general_node_max_size
    error_message = "General node desired size must be between min and max size."
  }
}

variable "trading_node_instance_types" {
  description = "Instance types for trading node group"
  type        = list(string)
  default     = ["c5.xlarge"]
}

variable "trading_node_min_size" {
  description = "Minimum size for trading node group"
  type        = number
  default     = 1
  
  validation {
    condition     = var.trading_node_min_size >= 1
    error_message = "Trading node min size must be at least 1."
  }
}

variable "trading_node_max_size" {
  description = "Maximum size for trading node group"
  type        = number
  default     = 5
  
  validation {
    condition     = var.trading_node_max_size >= var.trading_node_min_size
    error_message = "Trading node max size must be greater than or equal to min size."
  }
}

variable "trading_node_desired_size" {
  description = "Desired size for trading node group"
  type        = number
  default     = 2
  
  validation {
    condition = var.trading_node_desired_size >= var.trading_node_min_size && var.trading_node_desired_size <= var.trading_node_max_size
    error_message = "Trading node desired size must be between min and max size."
  }
}

# DNS and SSL Configuration
variable "manage_dns" {
  description = "Whether to manage DNS with Route53"
  type        = bool
  default     = false
}

variable "domain_name" {
  description = "Domain name for the application"
  type        = string
  default     = "trading.example.com"
  
  validation {
    condition = can(regex("^[a-z0-9.-]+\\.[a-z]{2,}$", var.domain_name))
    error_message = "Domain name must be a valid domain format."
  }
}

# Monitoring Configuration
variable "enable_monitoring" {
  description = "Enable monitoring stack (Prometheus, Grafana)"
  type        = bool
  default     = true
}

variable "monitoring_retention_days" {
  description = "Number of days to retain monitoring data"
  type        = number
  default     = 30
  
  validation {
    condition     = var.monitoring_retention_days >= 1 && var.monitoring_retention_days <= 365
    error_message = "Monitoring retention days must be between 1 and 365."
  }
}

# Security Configuration
variable "enable_encryption" {
  description = "Enable encryption at rest for all services"
  type        = bool
  default     = true
}

variable "enable_deletion_protection" {
  description = "Enable deletion protection for critical resources"
  type        = bool
  default     = true
}

variable "allowed_cidr_blocks" {
  description = "CIDR blocks allowed to access the application"
  type        = list(string)
  default     = ["0.0.0.0/0"]
  
  validation {
    condition = alltrue([
      for cidr in var.allowed_cidr_blocks : can(cidrhost(cidr, 0))
    ])
    error_message = "All CIDR blocks must be valid CIDR notation."
  }
}

# Backup Configuration
variable "backup_retention_days" {
  description = "Number of days to retain backups"
  type        = number
  default     = 30
  
  validation {
    condition     = var.backup_retention_days >= 1 && var.backup_retention_days <= 365
    error_message = "Backup retention days must be between 1 and 365."
  }
}

# Cost Optimization
variable "enable_spot_instances" {
  description = "Enable spot instances for non-critical workloads"
  type        = bool
  default     = false
}

variable "enable_scheduled_scaling" {
  description = "Enable scheduled scaling for predictable workloads"
  type        = bool
  default     = true
}

# Application Configuration
variable "api_image_tag" {
  description = "Docker image tag for the API"
  type        = string
  default     = "latest"
}

variable "web_image_tag" {
  description = "Docker image tag for the web dashboard"
  type        = string
  default     = "latest"
}

variable "api_replicas" {
  description = "Number of API replicas"
  type        = number
  default     = 3
  
  validation {
    condition     = var.api_replicas >= 1 && var.api_replicas <= 20
    error_message = "API replicas must be between 1 and 20."
  }
}

variable "web_replicas" {
  description = "Number of web dashboard replicas"
  type        = number
  default     = 2
  
  validation {
    condition     = var.web_replicas >= 1 && var.web_replicas <= 10
    error_message = "Web replicas must be between 1 and 10."
  }
}

# Resource Limits
variable "api_cpu_request" {
  description = "CPU request for API pods"
  type        = string
  default     = "500m"
}

variable "api_cpu_limit" {
  description = "CPU limit for API pods"
  type        = string
  default     = "2000m"
}

variable "api_memory_request" {
  description = "Memory request for API pods"
  type        = string
  default     = "1Gi"
}

variable "api_memory_limit" {
  description = "Memory limit for API pods"
  type        = string
  default     = "4Gi"
}

variable "web_cpu_request" {
  description = "CPU request for web pods"
  type        = string
  default     = "100m"
}

variable "web_cpu_limit" {
  description = "CPU limit for web pods"
  type        = string
  default     = "500m"
}

variable "web_memory_request" {
  description = "Memory request for web pods"
  type        = string
  default     = "128Mi"
}

variable "web_memory_limit" {
  description = "Memory limit for web pods"
  type        = string
  default     = "512Mi"
}

# Auto-scaling Configuration
variable "api_hpa_min_replicas" {
  description = "Minimum replicas for API HPA"
  type        = number
  default     = 3
}

variable "api_hpa_max_replicas" {
  description = "Maximum replicas for API HPA"
  type        = number
  default     = 10
}

variable "api_hpa_cpu_threshold" {
  description = "CPU threshold for API HPA scaling"
  type        = number
  default     = 70
  
  validation {
    condition     = var.api_hpa_cpu_threshold >= 1 && var.api_hpa_cpu_threshold <= 100
    error_message = "API HPA CPU threshold must be between 1 and 100."
  }
}

variable "api_hpa_memory_threshold" {
  description = "Memory threshold for API HPA scaling"
  type        = number
  default     = 80
  
  validation {
    condition     = var.api_hpa_memory_threshold >= 1 && var.api_hpa_memory_threshold <= 100
    error_message = "API HPA memory threshold must be between 1 and 100."
  }
}

# Feature Flags
variable "enable_web_dashboard" {
  description = "Enable web dashboard deployment"
  type        = bool
  default     = true
}

variable "enable_ml_services" {
  description = "Enable ML services deployment"
  type        = bool
  default     = true
}

variable "enable_advanced_monitoring" {
  description = "Enable advanced monitoring features"
  type        = bool
  default     = true
}

variable "enable_disaster_recovery" {
  description = "Enable disaster recovery features"
  type        = bool
  default     = true
}

# External Services
variable "external_market_data_endpoint" {
  description = "External market data service endpoint"
  type        = string
  default     = ""
}

variable "external_notification_webhook" {
  description = "External notification webhook URL"
  type        = string
  default     = ""
}

# Compliance and Governance
variable "enable_compliance_logging" {
  description = "Enable compliance logging features"
  type        = bool
  default     = true
}

variable "enable_audit_trail" {
  description = "Enable audit trail logging"
  type        = bool
  default     = true
}

variable "data_retention_policy_days" {
  description = "Data retention policy in days"
  type        = number
  default     = 2555  # 7 years for financial data
  
  validation {
    condition     = var.data_retention_policy_days >= 365
    error_message = "Data retention policy must be at least 365 days for financial compliance."
  }
}

# Tags
variable "additional_tags" {
  description = "Additional tags to apply to all resources"
  type        = map(string)
  default     = {}
}
